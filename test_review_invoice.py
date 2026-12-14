import json
import unittest
from pathlib import Path

from accounting_api import PARTNERS
from review_invoice import ROOT, check_invoice


class ReviewInvoiceTests(unittest.TestCase):
    def test_known_problem_invoices_are_flagged(self):
        schema = json.loads((ROOT / "invoice_schema.json").read_text(encoding="utf-8"))
        rates = [{"tax_code": "T10", "rate": 0.10}, {"tax_code": "T08", "rate": 0.08}]
        cases = [
            ("invoice_08", "structured-20261213T094515Z-7432c55a", {"SUPPLIER_CONFLICT", "TAX_MISMATCH", "TOTAL_MISMATCH"}),
            ("invoice_12", "structured-20261213T094603Z-e6925a57", {"SUPPLIER_CONFLICT", "POSSIBLE_NEGATIVE", "SUBTOTAL_MISMATCH"}),
        ]
        for invoice, folder_name, expected in cases:
            with self.subTest(invoice=invoice):
                draft = next((ROOT / "results" / invoice).glob(f"*/{folder_name}"))
                data = json.loads((draft / "invoice.json").read_text(encoding="utf-8"))
                ocr = (draft.parent / "paddle.txt").read_text(encoding="utf-8")
                codes = {item["code"] for item in check_invoice(data, schema, ocr, PARTNERS, rates)}
                self.assertTrue(expected <= codes, (expected, codes))
                self.assertIn("HUMAN_REVIEW_REQUIRED", codes)

    def test_malformed_schema_does_not_get_treated_as_valid(self):
        schema = json.loads((ROOT / "invoice_schema.json").read_text(encoding="utf-8"))
        issues = check_invoice({"total_amount": "594000"}, schema, "", PARTNERS, [])
        self.assertTrue(any(item["code"] == "SCHEMA" for item in issues))


if __name__ == "__main__":
    unittest.main()
