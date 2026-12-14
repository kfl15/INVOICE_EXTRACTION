import copy
import json
import tempfile
import threading
import unittest
import urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import accounting_api
import registration


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.receipts = Path(self.tmp.name) / "receipts"
        self.schema = json.loads((Path(__file__).parent / "invoice_schema.json").read_text())
        self.invoice = {"supplier_name": "株式会社山田製作所", "supplier_registration_number": "T1010001000101",
                        "invoice_number": "YM-2026-0107", "issue_date": "2026-01-07", "due_date": "2026-02-28", "currency": "JPY",
                        "lines": [{"description": "精密部品A-100", "quantity": 120, "unit": "個", "unit_price": 1250, "amount": 150000, "tax_rate_percent": 10},
                                  {"description": "精密部品B-220", "quantity": 40, "unit": "個", "unit_price": 3400, "amount": 136000, "tax_rate_percent": 10},
                                  {"description": "梱包・輸送費", "quantity": None, "unit": "式", "unit_price": None, "amount": 18000, "tax_rate_percent": 10}],
                        "subtotal": 304000, "tax_amount": 30400, "total_amount": 334400, "notes": []}
        accounting_api._records = []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), accounting_api.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        accounting_api._records = []
        self.tmp.cleanup()

    def run_register(self, invoice=None, confirmed=True):
        return registration.register(invoice or self.invoice, self.schema, "", "draft.json", "source.pdf", self.receipts, confirmed, base_url=self.url)

    def test_confirmation_is_required(self):
        with self.assertRaises(registration.RegistrationError) as exc:
            self.run_register(confirmed=False)
        self.assertEqual(exc.exception.code, "REVIEW_REQUIRED")
        self.assertEqual(accounting_api._records, [])

    def test_registers_once_and_blocks_duplicate(self):
        result = self.run_register()
        self.assertEqual(result["record"]["accounting_id"], "ACC-0001")
        receipt = json.loads(Path(result["receipt"]).read_text())
        self.assertEqual(receipt["status"], "registered")
        self.assertEqual(receipt["payload"]["lines"][0]["tax_code"], "T10")
        with self.assertRaises(registration.RegistrationError) as exc:
            self.run_register()
        self.assertEqual(exc.exception.code, "DUPLICATE_INVOICE")
        self.assertEqual(len(accounting_api._records), 1)

    def test_mismatch_is_not_registered(self):
        draft = copy.deepcopy(self.invoice)
        draft["tax_amount"] = 1
        with self.assertRaises(registration.RegistrationError) as exc:
            self.run_register(draft)
        self.assertEqual(exc.exception.code, "CHECKS_FAILED")
        self.assertEqual(accounting_api._records, [])

    def test_mixed_tax_codes_are_mapped(self):
        draft = copy.deepcopy(self.invoice)
        draft.update(supplier_name="東京フーズ株式会社", supplier_registration_number="T3030003000303",
                     invoice_number="TF-2026-0125", subtotal=110000, tax_amount=8936, total_amount=118936,
                     lines=[{"description": "冷凍食材セット", "quantity": 12, "unit": "箱", "unit_price": 8600, "amount": 103200, "tax_rate_percent": 8},
                            {"description": "保冷配送料", "quantity": None, "unit": "式", "unit_price": None, "amount": 6800, "tax_rate_percent": 10}])
        result = self.run_register(draft)
        receipt = json.loads(Path(result["receipt"]).read_text())
        self.assertEqual([line["tax_code"] for line in receipt["payload"]["lines"]], ["T08", "T10"])
        self.assertEqual(result["record"]["total_amount"], 118936)

    def test_demo_confirmation_is_not_recorded_as_human_approval(self):
        result = registration.register(self.invoice, self.schema, "", "demo.json", "source.pdf", self.receipts,
                                       True, base_url=self.url, review_mode="demo")
        receipt = json.loads(Path(result["receipt"]).read_text())
        self.assertTrue(receipt["demo_confirmation"])
        self.assertFalse(receipt["review_confirmed"])

    def test_unknown_outcome_is_not_retried(self):
        original = registration.urllib.request.urlopen
        def timeout_post(req, *args, **kwargs):
            if req.get_method() == "POST":
                raise TimeoutError("simulated lost response")
            return original(req, *args, **kwargs)
        with patch.object(registration.urllib.request, "urlopen", side_effect=timeout_post):
            with self.assertRaises(registration.RegistrationError) as exc:
                self.run_register()
        self.assertEqual(exc.exception.code, "OUTCOME_UNKNOWN")
        with self.assertRaises(registration.RegistrationError) as exc:
            self.run_register()
        self.assertEqual(exc.exception.code, "PREVIOUS_OUTCOME_UNKNOWN")
        self.assertEqual(accounting_api._records, [])


if __name__ == "__main__":
    unittest.main()
