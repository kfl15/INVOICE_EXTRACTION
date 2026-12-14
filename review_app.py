"""Local invoice review screen with explicit mock-accounting registration."""

import hashlib
import base64
import binascii
import json
import mimetypes
import re
import sys
import threading
import urllib.error
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from compare_extractions import compare_extractions
from process_invoice import process_invoice
from registration import RegistrationError, register
from review_invoice import ROOT, check_invoice, get_master

RESULTS = (ROOT / "results").resolve()
INVOICES = (ROOT / "invoices").resolve()
HTML_PATH = ROOT / "review_screen.html"
JOBS = {}
PROCESS_LOCK = threading.Lock()


# Check whether a file is inside an allowed folder.
def inside(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


# Find the saved invoice drafts and corrections.
def draft_paths():
    originals = list(RESULTS.glob("*/paddle-vlm-*/structured-*/invoice.json"))
    revisions = list(RESULTS.glob("*/paddle-vlm-*/structured-*/revision-*/invoice.json"))
    return sorted(p.parent.resolve() for p in originals + revisions if inside(p.resolve(), RESULTS))


# Find a requested draft only if it is in the saved drafts list.
def get_draft(identifier):
    path = (RESULTS / identifier).resolve()
    if path not in draft_paths():
        raise ValueError("Draft not found")
    return path


# List the latest failed processing attempt for each invoice.
def failed_runs():
    latest = {}
    for metadata_path in RESULTS.glob("*/paddle-vlm-*/metadata.json"):
        try:
            run = metadata_path.parent.resolve()
            if not inside(run, RESULTS):
                continue
            meta = json.loads(metadata_path.read_text(encoding="utf-8"))
            if meta.get("demo_only"):
                continue
            image = Path(meta["invoice"]).resolve()
            if meta.get("status") not in ("failed", "success", "running", "structuring") or not inside(image, INVOICES):
                continue
            # Earlier experiments sometimes called extraction alone "success";
            # only a completed structured draft resolves a failed attempt.
            if meta.get("status") == "success" and not any(run.glob("structured-*/invoice.json")):
                continue
            key = str(image)
            if key not in latest or run.name > latest[key][0].name:
                latest[key] = (run, meta, image)
        except (OSError, KeyError, ValueError):
            continue
    result = []
    for run, meta, image in latest.values():
        try:
            if meta.get("status") != "failed":
                continue
            available = image.is_file()
            source_problem = None
            if not available:
                source_problem = "Original invoice is missing; restore it before manual review."
            elif hashlib.sha256(image.read_bytes()).hexdigest() != meta.get("invoice_sha256"):
                available = False
                source_problem = "Original invoice changed since processing; restore it before manual review."
            manual = sorted(run.glob("structured-manual-*/invoice.json"))
            result.append({"id": str(run.relative_to(RESULTS)), "invoice": image.name,
                           "error": meta.get("error") or "Processing did not complete; inspect saved logs.",
                           "available": available, "source_problem": source_problem,
                           "draft_id": str(manual[-1].parent.relative_to(RESULTS)) if manual else None})
        except (OSError, KeyError, ValueError):
            continue
    return sorted(result, key=lambda item: item["id"], reverse=True)


# Read any text saved before a processing failure.
def partial_text(source, full_name, pattern):
    full = source / full_name
    if full.is_file():
        return full.read_text(encoding="utf-8")
    pages = sorted(source.glob(pattern), key=lambda p: int(p.name.split("-")[1]))
    return "\n\n".join(f"--- {p.name} ---\n{p.read_text(encoding='utf-8')}" for p in pages)


# Mark unfinished runs as interrupted when the app restarts.
def recover_interrupted_runs():
    for metadata_path in RESULTS.glob("*/paddle-vlm-*/metadata.json"):
        try:
            meta = json.loads(metadata_path.read_text(encoding="utf-8"))
            if meta.get("method") != "page-text-vlm":
                continue
            status = meta.get("status")
            incomplete_success = status == "success" and not any(metadata_path.parent.glob("structured-*/invoice.json"))
            if status in ("running", "structuring") or incomplete_success:
                meta["status"] = "failed"
                meta["error"] = "Processing was interrupted before a draft was completed. Open the original for manual review or retry."
                metadata_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except (OSError, ValueError):
            continue


# Load a draft, its source invoice, and its extracted text.
def load_draft(path):
    meta = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
    original = path
    if "source_draft" in meta:
        original = Path(meta["source_draft"]).resolve()
        if original != path.parent or not inside(original, RESULTS):
            raise ValueError("Invalid revision source")
        meta = json.loads((original / "metadata.json").read_text(encoding="utf-8"))
    source = Path(meta["source_run"]).resolve()
    image = Path(meta["source_invoice"]).resolve()
    if not inside(source, RESULTS) or not inside(image, INVOICES) or not image.is_file():
        raise ValueError("Invalid invoice source")
    run_meta = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    if hashlib.sha256(image.read_bytes()).hexdigest() != run_meta.get("invoice_sha256"):
        raise ValueError("Original invoice no longer matches the extracted source")
    schema_file = original / "schema.json"
    schema = json.loads((schema_file if schema_file.exists() else ROOT / "invoice_schema.json").read_text(encoding="utf-8"))
    return {
        "draft": json.loads((path / "invoice.json").read_text(encoding="utf-8")),
        "ocr": partial_text(source, "paddle.txt", "page-*-text.txt"),
        "vlm": partial_text(source, "vlm.txt", "page-*-vlm.txt"),
        "image": image,
        "schema": schema,
        "original": original,
        "demo_only": bool(meta.get("demo_only")),
        "source_failure": run_meta.get("error") if meta.get("manual_entry") else None,
    }


# Check the draft using the accounting master data when available.
def findings(data, schema, ocr):
    partners = tax = None
    try:
        partners = get_master("/partners", "http://localhost:8080", "demo-key-1234")["partners"]
        tax = get_master("/tax-codes", "http://localhost:8080", "demo-key-1234")["tax_codes"]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        pass
    return check_invoice(data, schema, ocr, partners, tax)


class Handler(BaseHTTPRequestHandler):
    # Send a response and its content type to the browser.
    def send_content(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    # Send data to the browser as JSON.
    def json_response(self, status, data):
        self.send_content(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    # Handle requests to read the page, drafts, invoices, and other data.
    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/":
                return self.send_content(200, HTML_PATH.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/drafts":
                drafts = []
                counts = {}
                # Sort an invoice’s drafts by their saved date and time.
                def draft_order(path):
                    match = re.search(r"\d{8}T\d{6}Z", path.name)
                    return (path.relative_to(RESULTS).parts[0], match.group() if match else "", str(path))
                for p in sorted(draft_paths(), key=draft_order):
                    try:
                        metadata = json.loads((p / "metadata.json").read_text(encoding="utf-8"))
                        invoice = p.relative_to(RESULTS).parts[0]
                        if metadata.get("demo_only"):
                            label = f"DEMO — {invoice}"
                            if p.name.startswith("revision-"):
                                counts[label] = counts.get(label, 0) + 1
                                label += f" (saved correction {counts[label]})"
                        else:
                            counts[invoice] = counts.get(invoice, 0) + 1
                            label = f"{invoice}_structured_{counts[invoice]}"
                            if p.name.startswith("revision-"):
                                label += " (saved correction)"
                        drafts.append({"id": str(p.relative_to(RESULTS)), "label": label})
                    except (OSError, ValueError):
                        continue
                return self.json_response(200, {"drafts": drafts})
            if url.path == "/api/invoices":
                return self.json_response(200, {"invoices": sorted(p.name for p in INVOICES.iterdir()
                    if p.is_file() and p.suffix.lower() in (".pdf", ".jpg", ".jpeg", ".png"))})
            if url.path == "/api/failed":
                return self.json_response(200, {"invoices": failed_runs()})
            if url.path == "/api/job":
                job_id = parse_qs(url.query).get("id", [""])[0]
                if job_id not in JOBS:
                    return self.json_response(404, {"error": "Processing job not found"})
                return self.json_response(200, JOBS[job_id])
            if url.path in ("/api/draft", "/api/image"):
                identifier = parse_qs(url.query).get("id", [""])[0]
                loaded = load_draft(get_draft(identifier))
                if url.path == "/api/image":
                    image = loaded["image"]
                    return self.send_content(200, image.read_bytes(), mimetypes.guess_type(image.name)[0] or "application/octet-stream")
                return self.json_response(200, {"invoice": loaded["draft"], "ocr": loaded["ocr"], "vlm": loaded["vlm"],
                                                "source_name": loaded["image"].name,
                                                "demo_only": loaded["demo_only"],
                                                "draft_sha256": hashlib.sha256((get_draft(identifier) / "invoice.json").read_bytes()).hexdigest(),
                                                "source_failure": loaded["source_failure"],
                                                "extraction_differences": compare_extractions(loaded["ocr"], loaded["vlm"]) if loaded["ocr"] and loaded["vlm"] else None,
                                                "issues": findings(loaded["draft"], loaded["schema"], loaded["ocr"])})
            return self.json_response(404, {"error": "Not found"})
        except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
            return self.json_response(400, {"error": str(exc)})

    # Handle requests to process, save, or register an invoice.
    def do_POST(self):
        if self.path not in ("/api/save", "/api/process", "/api/manual-draft", "/api/register"):
            return self.json_response(404, {"error": "Not found"})
        origin = self.headers.get("Origin")
        if origin not in ("http://127.0.0.1:8090", "http://localhost:8090"):
            return self.json_response(403, {"error": "Invalid request origin"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            max_size = 30 * 1024 * 1024 if self.path == "/api/process" else 1024 * 1024
            if length <= 0 or length > max_size:
                raise ValueError("Invalid request size")
            body = json.loads(self.rfile.read(length))
            if self.path == "/api/register":
                path = get_draft(body["id"])
                if body.get("confirm_review") is not True:
                    raise RegistrationError("REVIEW_REQUIRED", "Confirm that the invoice was reviewed before registering.")
                expected = body.get("draft_sha256")
                if not expected or hashlib.sha256((path / "invoice.json").read_bytes()).hexdigest() != expected:
                    raise RegistrationError("DRAFT_CHANGED", "This draft has changed. Reload and review it before registering.")
                loaded = load_draft(path)
                result = register(loaded["draft"], loaded["schema"], loaded["ocr"], path, loaded["image"],
                                  ROOT / "results" / "registration_receipts", confirmed=True,
                                  review_mode="demo" if loaded["demo_only"] else "human")
                return self.json_response(200, result)
            if self.path == "/api/manual-draft":
                failure = next((item for item in failed_runs() if item["id"] == body.get("id")), None)
                if failure is None:
                    raise ValueError("Failed invoice not found")
                if not failure["available"]:
                    raise ValueError(failure["source_problem"])
                if failure["draft_id"]:
                    return self.json_response(200, {"draft_id": failure["draft_id"]})
                source = (RESULTS / failure["id"]).resolve()
                source_meta = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
                name = "structured-manual-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
                folder = source / name
                folder.mkdir()
                invoice = {key: None for key in ("supplier_name", "supplier_registration_number", "invoice_number", "issue_date", "due_date", "currency", "subtotal", "tax_amount", "total_amount")}
                invoice["lines"] = [{key: None for key in ("description", "quantity", "unit", "unit_price", "amount", "tax_rate_percent")}]
                invoice["notes"] = []
                (folder / "invoice.json").write_text(json.dumps(invoice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                metadata = {"source_run": str(source), "source_invoice": source_meta["invoice"], "manual_entry": True,
                            "status": "manual_draft", "human_review_required": True, "registered": False}
                (folder / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return self.json_response(201, {"draft_id": str(folder.relative_to(RESULTS))})
            if self.path == "/api/process":
                if not PROCESS_LOCK.acquire(blocking=False):
                    return self.json_response(409, {"error": "An invoice is already being processed"})
                try:
                    if "file_data" in body:
                        filename = Path(body.get("filename", "")).name
                        suffix = Path(filename).suffix.lower()
                        if suffix not in (".pdf", ".jpg", ".jpeg", ".png"):
                            raise ValueError("Choose a PDF, JPEG or PNG")
                        try:
                            file_data = base64.b64decode(body["file_data"], validate=True)
                        except (binascii.Error, ValueError):
                            raise ValueError("Invalid uploaded file")
                        if len(file_data) > 20 * 1024 * 1024 or not file_data:
                            raise ValueError("File must be between 1 byte and 20 MB")
                        valid = ((suffix == ".pdf" and file_data.startswith(b"%PDF-")) or
                                 (suffix in (".jpg", ".jpeg") and file_data.startswith(b"\xff\xd8\xff")) or
                                 (suffix == ".png" and file_data.startswith(b"\x89PNG\r\n\x1a\n")))
                        if not valid:
                            raise ValueError("File contents do not match the selected type")
                        uploads = INVOICES / "uploads"
                        uploads.mkdir(exist_ok=True)
                        invoice = uploads / (uuid.uuid4().hex + suffix)
                        invoice.write_bytes(file_data)
                    else:
                        filename = body.get("filename", "")
                        invoice = (INVOICES / filename).resolve()
                        if invoice.parent != INVOICES or not invoice.is_file() or invoice.suffix.lower() not in (".pdf", ".jpg", ".jpeg", ".png"):
                            raise ValueError("Invoice not found")
                    job_id = uuid.uuid4().hex
                    JOBS[job_id] = {"status": "running", "message": "Starting invoice processing"}
                    # Process an invoice in the background and update its status.
                    def work():
                        try:
                            draft = process_invoice(invoice, lambda message: JOBS[job_id].update(message=message))
                            JOBS[job_id].update(status="complete", message="Draft ready for human review", draft_id=str(draft.relative_to(RESULTS)))
                        except Exception as exc:
                            JOBS[job_id].update(status="failed", message=str(exc))
                        finally:
                            PROCESS_LOCK.release()
                    threading.Thread(target=work, daemon=True).start()
                    return self.json_response(202, {"job_id": job_id})
                except Exception:
                    PROCESS_LOCK.release()
                    raise
            path = get_draft(body["id"])
            loaded = load_draft(path)
            invoice = body["invoice"]
            issues = findings(invoice, loaded["schema"], loaded["ocr"])
            schema_errors = [i for i in issues if i["code"] == "SCHEMA"]
            if schema_errors:
                return self.json_response(400, {"error": "Fix the JSON structure before saving.", "issues": schema_errors})
            name = "revision-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
            folder = loaded["original"] / name
            folder.mkdir()
            (folder / "invoice.json").write_text(json.dumps(invoice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            meta = {"saved_at_utc": datetime.now(timezone.utc).isoformat(), "source_draft": str(loaded["original"]),
                    "previous_revision": str(path),
                    "source_invoice": str(loaded["image"]), "human_review_required": True,
                    "registered": False, "demo_only": loaded["demo_only"], "issues": issues}
            (folder / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return self.json_response(200, {"saved": str(folder.relative_to(ROOT)), "issues": issues})
        except RegistrationError as exc:
            status = 409 if exc.code in ("DUPLICATE_INVOICE", "PREVIOUS_OUTCOME_UNKNOWN", "DRAFT_CHANGED") else 400
            return self.json_response(status, {"error": str(exc), "code": exc.code, "details": exc.details})
        except (ValueError, TypeError, OSError, KeyError, json.JSONDecodeError) as exc:
            return self.json_response(400, {"error": str(exc)})


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8090), Handler)
    except OSError as exc:
        sys.exit(f"Cannot start review screen: {exc}")
    recover_interrupted_runs()
    print("Review screen: http://127.0.0.1:8090", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
