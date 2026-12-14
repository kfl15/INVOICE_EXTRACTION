"""Process a PDF or image into a saved extraction run and unverified draft."""

import hashlib
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = "dhiltgen/qwen3-vl:2b-instruct-q4_K_M-ggml"


# Extract each page, run the vision model, and create a draft.
def process_invoice(invoice, progress=lambda message: None):
    invoice = Path(invoice).resolve()
    if invoice.suffix.lower() not in (".pdf", ".jpg", ".jpeg", ".png") or not invoice.is_file():
        raise ValueError("Choose a PDF, JPEG or PNG invoice")
    run = ROOT / "results" / invoice.stem / ("paddle-vlm-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    run.mkdir(parents=True)
    metadata = {"invoice": str(invoice), "invoice_sha256": hashlib.sha256(invoice.read_bytes()).hexdigest(),
                "method": "page-text-vlm", "model": MODEL, "status": "running", "pages": [],
                "note": "Unverified draft. All invoices require human review."}
    # Save the current processing status and source details.
    def save_meta():
        (run / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Run one processing step and save any error messages.
    def execute(label, command):
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (run / (label + ".log")).write_text(result.stderr, encoding="utf-8")
        if result.returncode:
            raise RuntimeError(f"{label} failed: {(result.stderr.strip() or result.stdout.strip())[-700:]}")
        return result.stdout
    save_meta()
    try:
        if invoice.suffix.lower() == ".pdf":
            progress("Reading PDF pages")
            info = execute("pdfinfo", ["pdfinfo", str(invoice)])
            match = re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)
            if not match or not 1 <= int(match.group(1)) <= 25:
                raise ValueError("Could not determine page count, or PDF exceeds 25 pages")
            count = int(match.group(1))
            pages_dir = run / "pages"
            pages_dir.mkdir()
            execute("render", ["pdftoppm", "-png", "-r", "130", str(invoice), str(pages_dir / "page")])
            pages = sorted(pages_dir.glob("page-*.png"), key=lambda p: int(p.stem.split("-")[-1]))
            if len(pages) != count:
                raise ValueError("PDF page rendering did not produce every page")
            metadata["page_images"] = [str(p) for p in pages]
        else:
            count, pages = 1, [invoice]
        text_parts, vlm_parts = [], []
        for index, page in enumerate(pages, 1):
            progress(f"Extracting page {index} of {count}")
            text = ""
            method = "paddleocr"
            if invoice.suffix.lower() == ".pdf":
                text = execute(f"page-{index}-pdf-text", ["pdftotext", "-layout", "-f", str(index), "-l", str(index), str(invoice), "-"]).strip()
                if text:
                    method = "pdf-text"
            if not text:
                text = execute(f"page-{index}-ocr", [sys.executable, str(ROOT / "read_scan_paddle.py"), str(page)]).strip()
            if not text:
                raise ValueError(f"Page {index}: no text could be extracted")
            page_text = run / f"page-{index}-text.txt"
            page_text.write_text(text + "\n", encoding="utf-8")
            progress(f"Vision model reading page {index} of {count}")
            vision = execute(f"page-{index}-vlm", [sys.executable, str(ROOT / "read_scan.py"), str(page), "--model", MODEL,
                                                     "--context", "4096", "--output-tokens", "2048", "--ocr-text", str(page_text)]).strip()
            if not vision:
                raise ValueError(f"Page {index}: vision model returned no text")
            (run / f"page-{index}-vlm.txt").write_text(vision + "\n", encoding="utf-8")
            text_parts.append(f"--- Page {index} ({method}) ---\n{text}")
            vlm_parts.append(f"--- Page {index} ---\n{vision}")
            metadata["pages"].append({"page": index, "text_method": method})
            save_meta()
        (run / "paddle.txt").write_text("\n\n".join(text_parts) + "\n", encoding="utf-8")
        (run / "vlm.txt").write_text("\n\n".join(vlm_parts) + "\n", encoding="utf-8")
        metadata["status"] = "structuring"
        save_meta()
        progress("Creating the structured draft")
        execute("structure", [sys.executable, str(ROOT / "structure_invoice.py"), str(run)])
        drafts = list(run.glob("structured-*/invoice.json"))
        if len(drafts) != 1:
            raise RuntimeError("Structured draft was not created")
        metadata["status"] = "success"
        save_meta()
        return drafts[0].parent
    except Exception as exc:
        metadata["status"] = "failed"
        metadata["error"] = str(exc)
        save_meta()
        raise RuntimeError(f"{exc} (details saved in {run.relative_to(ROOT)})") from exc
