"""Run or reuse sample drafts and record automatic checks, not ground truth."""

import json
import time
from collections import Counter
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:8090"
REPORT = ROOT / "results" / "sample_evaluation"


# Send a request to the local review app.
def request(path, body=None):
    headers = {"Origin": BASE, "Content-Type": "application/json"}
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.load(response)


# Find an existing usable draft for this sample invoice.
def saved_draft(filename):
    stem = Path(filename).stem
    candidates = []
    for invoice_json in (ROOT / "results" / stem).glob("paddle-vlm-*/structured-*/invoice.json"):
        if invoice_json.parent.name.startswith("structured-manual-"):
            continue
        try:
            metadata = json.loads((invoice_json.parent.parent / "metadata.json").read_text(encoding="utf-8"))
            if metadata.get("status") != "success" or metadata.get("demo_only") or Path(metadata["invoice"]).name != filename:
                continue
            candidates.append(invoice_json.parent)
        except (OSError, ValueError, KeyError):
            continue
    return str(max(candidates).relative_to(ROOT / "results")) if candidates else None


# Save the sample results and automatic findings.
def write_report(records):
    REPORT.mkdir(parents=True, exist_ok=True)
    counts = Counter(code for row in records for code in set(row.get("error_codes", [])))
    groups = {}
    for row in records:
        registration, number = row.get("supplier_registration_number"), row.get("invoice_number")
        if registration and number:
            groups.setdefault((registration, number), []).append(row["invoice"])
    candidates = [{"supplier_registration_number": key[0], "invoice_number": key[1], "files": files}
                  for key, files in groups.items() if len(files) > 1]
    data = {"updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Automatic checks only; all invoices require human review. No invoice was registered.",
            "automatic_error_counts_by_invoice": dict(counts),
            "possible_duplicates_based_on_extracted_fields": candidates, "invoices": records}
    (REPORT / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows = ["# Sample invoice evaluation", "", data["note"], "",
            "| Invoice | Outcome | Automatic findings |", "|---|---|---|"]
    for row in records:
        findings = ", ".join(row.get("error_codes", [])) or ("No automatic errors; human review still required" if row["status"] == "draft_created" else row.get("error", "See processing logs"))
        findings = findings.replace("|", "\\|").replace("\n", " ")
        rows.append(f"| {row['invoice']} | {row['status'].replace('_', ' ')} | {findings} |")
    rows += ["", "## Automatic findings", ""]
    rows += [f"- {code}: {count} invoice(s)" for code, count in counts.most_common()]
    rows += ["", "## Possible duplicates", ""]
    rows += [f"- {', '.join(group['files'])}: same extracted supplier registration number and invoice number ({group['invoice_number']}). Verify against originals." for group in candidates] or ["- None found based on the extracted fields; this does not prove there are no duplicates."]
    rows += ["", "This comparison is an evaluation only. The registration step separately checks for an exact partner-code and invoice-number duplicate.",
             "A draft can still contain incorrect values even when checks pass. Source and model output are linked in results.json.",
             "A supplier or tax warning may reflect extraction error rather than an error on the invoice.", ""]
    (REPORT / "results.md").write_text("\n".join(rows), encoding="utf-8")


# Evaluate the sample invoices and record their results.
def main():
    invoices = request("/api/invoices")["invoices"]
    samples = [f"invoice_{i:02d}." for i in range(1, 13)]
    filenames = [next((f for f in invoices if f.startswith(prefix)), None) for prefix in samples]
    records = []
    write_report(records)
    for index, filename in enumerate(filenames, 1):
        if filename is None:
            records.append({"invoice": samples[index - 1], "status": "source_missing"})
            write_report(records)
            continue
        print(f"[{index}/12] {filename}", flush=True)
        row = {"invoice": filename, "human_review_required": True}
        try:
            draft_id = saved_draft(filename)
            row["source"] = "saved_run" if draft_id else "new_run"
            if not draft_id:
                started = request("/api/process", {"filename": filename})
                job_id = started["job_id"]
                last = None
                while True:
                    job = request("/api/job?id=" + job_id)
                    if job["message"] != last:
                        print("  " + job["message"], flush=True)
                        last = job["message"]
                    if job["status"] == "complete":
                        draft_id = job["draft_id"]
                        break
                    if job["status"] == "failed":
                        row.update(status="processing_failed", error=job["message"])
                        break
                    time.sleep(4)
            if draft_id:
                result = request("/api/draft?id=" + urllib.parse.quote(draft_id, safe=""))
                invoice = result["invoice"]
                row.update(status="draft_created", draft_id=draft_id,
                           invoice_number=invoice.get("invoice_number"),
                           supplier_registration_number=invoice.get("supplier_registration_number"),
                           line_count=len(invoice.get("lines", [])),
                           error_codes=[x["code"] for x in result["issues"] if x["severity"] == "error"],
                           review_codes=[x["code"] for x in result["issues"] if x["severity"] == "review"])
            print("  " + row["status"] + (": " + ", ".join(row.get("error_codes", [])) if row.get("error_codes") else ""), flush=True)
        except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
            row.update(status="evaluation_failed", error=str(exc))
            print("  evaluation_failed: " + str(exc), flush=True)
        records.append(row)
        write_report(records)
    print(f"Saved report: {REPORT / 'results.md'}", flush=True)


if __name__ == "__main__":
    main()
