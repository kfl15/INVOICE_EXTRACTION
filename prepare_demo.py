"""Create a clearly labelled demo draft from invoice 01's embedded text."""

import hashlib
import json
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


# Create a clearly labelled sample draft for the registration demo.
def main():
    invoice = (ROOT / "invoices" / "invoice_01.pdf").resolve()
    result = subprocess.run(["pdftotext", "-layout", str(invoice), "-"], capture_output=True, text=True, encoding="utf-8", check=True)
    if not all(text in result.stdout for text in ("YM-2026-0107", "T1010001000101", "334,400", "304,000")):
        raise ValueError("The supplied invoice differs from the expected demo source")
    run = ROOT / "results" / "invoice_01" / ("paddle-vlm-demo-" + uuid.uuid4().hex[:8])
    run.mkdir(parents=True)
    (run / "paddle.txt").write_text(result.stdout, encoding="utf-8")
    (run / "vlm.txt").write_text("", encoding="utf-8")
    run_meta = {"invoice": str(invoice), "invoice_sha256": hashlib.sha256(invoice.read_bytes()).hexdigest(),
                "method": "demo-fixture", "status": "success", "demo_only": True,
                "note": "Prepared from invoice 01 text for demonstration. No review or registration is implied."}
    (run / "metadata.json").write_text(json.dumps(run_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    folder = run / "structured-demo"
    folder.mkdir()
    data = {"supplier_name": "株式会社山田製作所", "supplier_registration_number": "T1010001000101",
            "invoice_number": "YM-2026-0107", "issue_date": "2026-01-07", "due_date": "2026-02-28",
            "currency": "JPY", "lines": [
                {"description": "精密部品A-100", "quantity": 120, "unit": "個", "unit_price": 1250, "amount": 150000, "tax_rate_percent": 10},
                {"description": "精密部品B-220", "quantity": 40, "unit": "個", "unit_price": 3400, "amount": 136000, "tax_rate_percent": 10},
                {"description": "梱包・輸送費", "quantity": None, "unit": "式", "unit_price": None, "amount": 18000, "tax_rate_percent": 10}],
            "subtotal": 304000, "tax_amount": 30400, "total_amount": 334400, "notes": []}
    (folder / "invoice.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    meta = {"source_run": str(run), "source_invoice": str(invoice), "demo_only": True, "status": "demo_draft",
            "human_review_required": True, "registered": False,
            "note": "Prepared from the supplied PDF text layer; still requires explicit human confirmation."}
    (folder / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Prepared a demo draft:", folder)


if __name__ == "__main__":
    main()
