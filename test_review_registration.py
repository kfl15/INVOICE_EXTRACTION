import hashlib
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import accounting_api
import registration
import review_app


class ReviewRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        invoices, results = root / "invoices", root / "results"
        invoices.mkdir()
        results.mkdir()
        (root / "invoice_schema.json").write_text((review_app.ROOT / "invoice_schema.json").read_text())
        image = invoices / "source.jpg"
        image.write_bytes(b"source")
        run = results / "sample" / "paddle-vlm-test"
        self.draft = run / "structured-test"
        self.draft.mkdir(parents=True)
        (run / "metadata.json").write_text(json.dumps({"invoice": str(image), "invoice_sha256": hashlib.sha256(image.read_bytes()).hexdigest(), "status": "success"}))
        (run / "paddle.txt").write_text("text")
        (run / "vlm.txt").write_text("text")
        invoice = {"supplier_name": "株式会社山田製作所", "supplier_registration_number": "T1010001000101", "invoice_number": "DEMO-1",
                   "issue_date": "2026-01-01", "due_date": "2026-02-01", "currency": "JPY", "subtotal": 100, "tax_amount": 10, "total_amount": 110,
                   "lines": [{"description": "item", "quantity": 1, "unit": "個", "unit_price": 100, "amount": 100, "tax_rate_percent": 10}], "notes": []}
        (self.draft / "invoice.json").write_text(json.dumps(invoice, ensure_ascii=False))
        (self.draft / "metadata.json").write_text(json.dumps({"source_run": str(run), "source_invoice": str(image)}))
        self.draft_id = str(self.draft.relative_to(results))
        accounting_api._records = []
        self.accounting = ThreadingHTTPServer(("127.0.0.1", 0), accounting_api.Handler)
        self.accounting_thread = threading.Thread(target=self.accounting.serve_forever, daemon=True)
        self.accounting_thread.start()
        mock_url = f"http://127.0.0.1:{self.accounting.server_port}"
        def register_local(*args, **kwargs):
            return registration.register(*args, **kwargs, base_url=mock_url)
        self.patches = [patch.object(review_app, "ROOT", root), patch.object(review_app, "RESULTS", results),
                        patch.object(review_app, "INVOICES", invoices), patch.object(review_app, "findings", return_value=[]),
                        patch.object(review_app, "register", side_effect=register_local)]
        for p in self.patches:
            p.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), review_app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        self.accounting.shutdown(); self.accounting.server_close(); self.accounting_thread.join()
        for p in reversed(self.patches):
            p.stop()
        accounting_api._records = []
        self.tmp.cleanup()

    def post(self, body):
        req = urllib.request.Request(self.url + "/api/register", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:8090"})
        try:
            with urllib.request.urlopen(req) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            return exc.code, json.load(exc)

    def test_confirmation_hash_and_registration(self):
        sha = hashlib.sha256((self.draft / "invoice.json").read_bytes()).hexdigest()
        base = {"id": self.draft_id, "draft_sha256": sha}
        status, body = self.post({**base, "confirm_review": False})
        self.assertEqual((status, body["code"]), (400, "REVIEW_REQUIRED"))
        status, body = self.post({**base, "confirm_review": True, "draft_sha256": "wrong"})
        self.assertEqual((status, body["code"]), (409, "DRAFT_CHANGED"))
        self.assertEqual(len(accounting_api._records), 0)
        status, body = self.post({**base, "confirm_review": True})
        self.assertEqual(status, 200)
        self.assertEqual(body["record"]["accounting_id"], "ACC-0001")
        status, body = self.post({**base, "confirm_review": True})
        self.assertEqual((status, body["code"]), (409, "DUPLICATE_INVOICE"))
        self.assertEqual(len(accounting_api._records), 1)


if __name__ == "__main__":
    unittest.main()
