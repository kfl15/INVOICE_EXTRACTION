"""Map a confirmed draft and register it against the supplied accounting API."""

import json
import threading
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from review_invoice import check_invoice, get_master, normalize

REGISTER_LOCK = threading.Lock()


class RegistrationError(Exception):
    # Store an error code, message, and optional details.
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code, self.details = code, details


# Match supplier and tax codes, then prepare data for the accounting API.
def map_payload(invoice, partners, tax_codes):
    registration = normalize(invoice["supplier_registration_number"])
    matches = [p for p in partners if normalize(p.get("registration_no")) == registration and registration]
    if len(matches) != 1:
        raise RegistrationError("PARTNER_NOT_FOUND", "The supplier registration number does not uniquely match the partner master.")
    partner = matches[0]
    name = normalize(invoice["supplier_name"])
    if name not in [normalize(partner["name"])] + [normalize(alias) for alias in partner.get("aliases", [])]:
        raise RegistrationError("SUPPLIER_CONFLICT", "The supplier name and registration number do not match the same master record.")
    rates = {}
    for code in tax_codes:
        rate = round(code["rate"] * 100)
        if rate in rates:
            raise RegistrationError("AMBIGUOUS_TAX_CODE", "A tax rate maps to more than one tax code.")
        rates[rate] = code["tax_code"]
    lines = []
    for index, line in enumerate(invoice["lines"], 1):
        optional_values = {}
        for field in ("quantity", "unit_price"):
            value = line[field]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not float(value).is_integer()):
                raise RegistrationError("UNSUPPORTED_VALUE", f"Line {index}: {field} must be a whole number or blank for this API.")
            optional_values[field] = int(value) if value is not None else None
        if line["tax_rate_percent"] not in rates:
            raise RegistrationError("UNKNOWN_TAX_CODE", f"Line {index}: tax rate has no matching code.")
        lines.append({"description": line["description"], "quantity": optional_values["quantity"],
                      "unit": line["unit"], "unit_price": optional_values["unit_price"],
                      "amount": line["amount"], "tax_code": rates[line["tax_rate_percent"]]})
    return {"partner_code": partner["partner_code"], "invoice_number": invoice["invoice_number"],
            "issue_date": invoice["issue_date"], "due_date": invoice["due_date"], "currency": invoice["currency"],
            "lines": lines, "subtotal": invoice["subtotal"], "tax_amount": invoice["tax_amount"],
            "total_amount": invoice["total_amount"]}


# Save the registration record safely to a file.
def write_receipt(path, receipt):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


# Check a confirmed draft, prevent duplicates, and register it with the API.
def register(invoice, schema, ocr, draft_path, source_path, receipts_dir, confirmed,
             base_url="http://localhost:8080", api_key="demo-key-1234", review_mode="human"):
    if review_mode not in ("human", "demo"):
        raise RegistrationError("INVALID_REVIEW_MODE", "Unknown review mode.")
    if confirmed is not True:
        raise RegistrationError("REVIEW_REQUIRED", "Confirm that the original invoice and any handwritten changes were reviewed.")
    with REGISTER_LOCK:
        try:
            partners = get_master("/partners", base_url, api_key)["partners"]
            tax_codes = get_master("/tax-codes", base_url, api_key)["tax_codes"]
            existing = get_master("/invoices", base_url, api_key)["invoices"]
        except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
            raise RegistrationError("API_UNAVAILABLE", f"Could not read accounting records: {exc}") from exc
        issues = check_invoice(invoice, schema, ocr, partners, tax_codes)
        errors = [i for i in issues if i["severity"] == "error"]
        if errors:
            raise RegistrationError("CHECKS_FAILED", "Resolve the detected errors before registering.", errors)
        payload = map_payload(invoice, partners, tax_codes)
        key = (payload["partner_code"], payload["invoice_number"])
        if any((x.get("partner_code"), x.get("invoice_number")) == key for x in existing):
            raise RegistrationError("DUPLICATE_INVOICE", "An invoice with this supplier and invoice number is already registered.")
        receipts_dir = Path(receipts_dir)
        receipts_dir.mkdir(parents=True, exist_ok=True)
        for previous in receipts_dir.glob("*.json"):
            try:
                record = json.loads(previous.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise RegistrationError("RECEIPT_UNREADABLE", f"Cannot safely check registration history: {previous.name}") from exc
            old_key = (record.get("payload", {}).get("partner_code"), record.get("payload", {}).get("invoice_number"))
            if old_key == key and record.get("status") in ("pending", "uncertain"):
                raise RegistrationError("PREVIOUS_OUTCOME_UNKNOWN", "A previous registration outcome is unknown. Reconcile it with accounting staff before retrying.")
        receipt_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        receipt_path = receipts_dir / (receipt_id + ".json")
        receipt = {"review_mode": review_mode, "review_confirmed": review_mode == "human",
                   "demo_confirmation": review_mode == "demo", "confirmed_at_utc": datetime.now(timezone.utc).isoformat(),
                   "draft": str(draft_path), "source_invoice": str(source_path), "payload": payload,
                   "status": "pending", "api_response": None}
        write_receipt(receipt_path, receipt)
        req = urllib.request.Request(base_url.rstrip("/") + "/invoices", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-API-Key": api_key}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                status = response.status
                body = json.load(response)
            if status != 201 or body.get("success") is not True or not isinstance(body.get("data"), dict):
                raise ValueError("Unexpected API response")
            receipt.update(status="registered", api_response=body)
            write_receipt(receipt_path, receipt)
            return {"record": body["data"], "receipt": str(receipt_path), "review_mode": review_mode,
                    "message": "Invoice registered in the mock accounting system."}
        except urllib.error.HTTPError as exc:
            try:
                body = json.load(exc)
            except (ValueError, OSError):
                body = {"error": {"code": "HTTP_ERROR", "message": str(exc)}}
            receipt.update(status="rejected" if 400 <= exc.code < 500 else "uncertain", api_response=body)
            write_receipt(receipt_path, receipt)
            if receipt["status"] == "uncertain":
                raise RegistrationError("OUTCOME_UNKNOWN", "The accounting response was uncertain. Reconcile before retrying.", body) from exc
            error = body.get("error") or {}
            raise RegistrationError(error.get("code", "HTTP_ERROR"), error.get("message", "Accounting system rejected the invoice."), error.get("details")) from exc
        except (OSError, urllib.error.URLError, ValueError) as exc:
            receipt.update(status="uncertain", error=str(exc))
            write_receipt(receipt_path, receipt)
            raise RegistrationError("OUTCOME_UNKNOWN", "Could not confirm whether the invoice was registered. Reconcile before retrying.") from exc
