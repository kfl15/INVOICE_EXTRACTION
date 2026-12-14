"""Check an extracted invoice draft and save issues for human review."""

import argparse
import json
import math
import re
import unicodedata
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent


# Make text easier to compare by normalizing characters and spaces.
def normalize(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value or "")).casefold()


# Read data from the accounting API, such as suppliers or tax codes.
def get_master(path, base_url, api_key):
    req = urllib.request.Request(base_url.rstrip("/") + path, headers={"X-API-Key": api_key})
    with urllib.request.urlopen(req, timeout=5) as response:
        body = json.load(response)
    if not body.get("success"):
        raise ValueError(f"{path}: {body.get('error')}")
    return body["data"]


# Check a draft for missing values, master conflicts, and calculation errors.
def check_invoice(data, schema, ocr, partners=None, tax_codes=None):
    issues = []

    # Add one finding to the list of review issues.
    def issue(code, message, severity="error"):
        issues.append({"code": code, "severity": severity, "message": message})

    for error in sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: str(list(e.absolute_path))):
        issue("SCHEMA", f"{'.'.join(map(str, error.absolute_path)) or 'invoice'}: {error.message}")
    if issues:
        return issues

    for key in ("supplier_name", "supplier_registration_number", "invoice_number", "issue_date", "due_date", "currency", "subtotal", "tax_amount", "total_amount"):
        if data[key] is None or data[key] == "":
            issue("MISSING_FIELD", f"{key} is missing")
    dates = {}
    for key in ("issue_date", "due_date"):
        try:
            value = data[key]
            if value and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                dates[key] = date.fromisoformat(value)
            elif value:
                raise ValueError()
        except ValueError:
            issue("INVALID_DATE", f"{key} must be a real date in YYYY-MM-DD format")
    if len(dates) == 2 and dates["due_date"] < dates["issue_date"]:
        issue("DATE_ORDER", "Due date precedes issue date")
    if data["currency"] not in (None, "JPY"):
        issue("CURRENCY", "Accounting API accepts JPY only")

    if partners is None:
        issue("PARTNER_MASTER_UNAVAILABLE", "Supplier could not be checked against the accounting API")
    else:
        reg = normalize(data["supplier_registration_number"])
        name = normalize(data["supplier_name"])
        matches = [p for p in partners if reg and normalize(p.get("registration_no")) == reg]
        if len(matches) != 1:
            issue("SUPPLIER_REGISTRATION_UNMATCHED", "Registration number does not uniquely match the partner master")
        else:
            p = matches[0]
            allowed = [normalize(p["name"])] + [normalize(a) for a in p.get("aliases", [])]
            if name not in allowed:
                issue("SUPPLIER_CONFLICT", f"Supplier name conflicts with registration number; master lists {p['name']} ({p['partner_code']}). Review original before selecting a partner.")

    lines = data["lines"]
    if not lines:
        issue("MISSING_LINES", "Invoice needs at least one line")
    source_values_present = False
    for i, line in enumerate(lines, 1):
        for key in ("description", "unit", "amount", "tax_rate_percent"):
            if line[key] is None or line[key] == "":
                issue("MISSING_LINE_FIELD", f"Line {i}: {key} is missing")
        quantity, unit_price, amount = line["quantity"], line["unit_price"], line["amount"]
        if quantity is not None and unit_price is not None and amount is not None and quantity * unit_price != amount:
            issue("LINE_MULTIPLICATION", f"Line {i}: quantity × unit price does not equal amount")
        if quantity is not None or unit_price is not None:
            source_values_present = True
        if amount is not None and amount > 0:
            ocr_normalized = unicodedata.normalize("NFKC", ocr).replace(",", "")
            if re.search(r"[△▲]\s*" + re.escape(str(amount)) + r"(?!\d)", ocr_normalized):
                issue("POSSIBLE_NEGATIVE", f"Line {i}: OCR contains a triangle before {amount}; check whether it is a negative discount")

    if source_values_present:
        issue("SOURCE_VALUES_REVIEW", "Check line quantities and unit prices against the original; a correct calculation cannot prove the values were printed.", "review")

    if all(isinstance(line["amount"], int) and not isinstance(line["amount"], bool) for line in lines) and lines:
        total_lines = sum(line["amount"] for line in lines)
        if data["subtotal"] is not None and total_lines != data["subtotal"]:
            issue("SUBTOTAL_MISMATCH", f"Line amounts sum to {total_lines:,}; draft subtotal is {data['subtotal']:,}")
    if tax_codes is None:
        issue("TAX_MASTER_UNAVAILABLE", "Tax codes could not be checked against the accounting API")
    else:
        rates = {round(code["rate"] * 100): code["rate"] for code in tax_codes}
        subtotals = {}
        valid = bool(lines)
        for line in lines:
            rate, amount = line["tax_rate_percent"], line["amount"]
            if rate not in rates or amount is None:
                valid = False
                issue("UNKNOWN_TAX_RATE", f"Cannot calculate tax for rate {rate!r}")
            else:
                subtotals[rate] = subtotals.get(rate, 0) + amount
        if valid:
            tax = sum(math.floor(amount * rates[rate]) for rate, amount in subtotals.items())
            if data["tax_amount"] is not None and data["tax_amount"] != tax:
                issue("TAX_MISMATCH", f"API-style tax is {tax:,}; draft tax is {data['tax_amount']:,}")
    if all(data[k] is not None for k in ("subtotal", "tax_amount", "total_amount")):
        if data["subtotal"] + data["tax_amount"] != data["total_amount"]:
            issue("TOTAL_MISMATCH", "Draft subtotal plus tax does not equal its total")
    issue("HUMAN_REVIEW_REQUIRED", "Compare draft to original invoice, including any handwritten changes. Bank details cannot be registered via this API.", "review")
    return issues


# Check a saved draft and write a review report.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path, help="Folder containing invoice.json")
    parser.add_argument("--api-url", default="http://localhost:8080")
    parser.add_argument("--api-key", default="demo-key-1234")
    args = parser.parse_args()
    draft = args.draft.resolve()
    try:
        data = json.loads((draft / "invoice.json").read_text(encoding="utf-8"))
        metadata = json.loads((draft / "metadata.json").read_text(encoding="utf-8"))
        source = Path(metadata["source_run"])
        ocr_path = source / "paddle.txt"
        ocr = ocr_path.read_text(encoding="utf-8") if ocr_path.is_file() else ""
        schema_path = draft / "schema.json"
        schema = json.loads((schema_path if schema_path.exists() else ROOT / "invoice_schema.json").read_text(encoding="utf-8"))
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    partners = tax_codes = None
    try:
        partners = get_master("/partners", args.api_url, args.api_key)["partners"]
        tax_codes = get_master("/tax-codes", args.api_url, args.api_key)["tax_codes"]
    except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
        print(f"Accounting master unavailable: {exc}")
    issues = check_invoice(data, schema, ocr, partners, tax_codes)
    folder = draft / ("review-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    folder.mkdir()
    report = {"draft": str(draft / "invoice.json"), "source_invoice": metadata.get("source_invoice"),
              "review_required": True, "api_registered": False, "issues": issues}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "report.md").write_text("# Invoice review\n\nHuman review is required. No invoice was registered.\n\n" + "".join(f"- **{i['code']}**: {i['message']}\n" for i in issues), encoding="utf-8")
    print(f"{len(issues)} findings saved to {folder}")
    for i in issues:
        print(f"{i['code']}: {i['message']}")


if __name__ == "__main__":
    main()
