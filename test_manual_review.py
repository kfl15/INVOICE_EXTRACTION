import hashlib
import json
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import review_app


class ManualReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.invoices = root / "invoices"
        self.results = root / "results"
        self.invoices.mkdir()
        self.results.mkdir()
        (root / "invoice_schema.json").write_text((review_app.ROOT / "invoice_schema.json").read_text())
        self.image = self.invoices / "example.jpg"
        self.image.write_bytes(b"sample original")
        self.run = self.results / "example" / "paddle-vlm-test"
        self.run.mkdir(parents=True)
        self.meta = {"invoice": str(self.image), "invoice_sha256": hashlib.sha256(self.image.read_bytes()).hexdigest(),
                     "method": "page-text-vlm", "status": "failed", "error": "Vision model failed"}
        (self.run / "metadata.json").write_text(json.dumps(self.meta))
        (self.run / "page-1-text.txt").write_text("partial OCR text")
        self.patches = [patch.object(review_app, "ROOT", root), patch.object(review_app, "RESULTS", self.results), patch.object(review_app, "INVOICES", self.invoices),
                        patch.object(review_app, "get_master", side_effect=OSError("API offline"))]
        for p in self.patches:
            p.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), review_app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def request(self, path, data=None):
        options = {}
        if data is not None:
            options = {"data": json.dumps(data).encode(), "headers": {"Content-Type": "application/json", "Origin": "http://127.0.0.1:8090"}}
        with urllib.request.urlopen(urllib.request.Request(self.url + path, **options)) as response:
            return json.load(response)

    def test_failed_invoice_can_be_manually_reviewed_and_saved(self):
        queue = self.request("/api/failed")["invoices"]
        self.assertEqual(queue[0]["error"], "Vision model failed")
        created = self.request("/api/manual-draft", {"id": queue[0]["id"]})
        self.assertEqual(created, self.request("/api/manual-draft", {"id": queue[0]["id"]}))
        draft = self.request("/api/draft?id=" + urllib.parse.quote(created["draft_id"], safe=""))
        self.assertIn("partial OCR text", draft["ocr"])
        self.assertEqual(draft["vlm"], "")
        self.assertIsNone(draft["extraction_differences"])
        self.assertIsNone(draft["invoice"]["supplier_name"])
        self.assertEqual(draft["source_failure"], "Vision model failed")
        saved = self.request("/api/save", {"id": created["draft_id"], "invoice": draft["invoice"]})
        self.assertTrue(any(x["code"] == "HUMAN_REVIEW_REQUIRED" for x in saved["issues"]))
        self.assertTrue(any(x["code"] == "PARTNER_MASTER_UNAVAILABLE" for x in saved["issues"]))

    def test_interrupted_processing_is_added_to_queue(self):
        self.meta["status"] = "structuring"
        (self.run / "metadata.json").write_text(json.dumps(self.meta))
        review_app.recover_interrupted_runs()
        queue = self.request("/api/failed")["invoices"]
        self.assertEqual(len(queue), 1)
        self.assertIn("interrupted", queue[0]["error"])

    def test_failed_attempts_are_grouped_and_later_success_resolves_queue(self):
        newer = self.run.parent / "paddle-vlm-test-z"
        newer.mkdir()
        (newer / "metadata.json").write_text(json.dumps(self.meta))
        queue = self.request("/api/failed")["invoices"]
        self.assertEqual(len(queue), 1)
        self.assertTrue(queue[0]["id"].endswith("paddle-vlm-test-z"))
        self.meta["status"] = "success"
        (newer / "metadata.json").write_text(json.dumps(self.meta))
        draft = newer / "structured-test"
        draft.mkdir()
        (draft / "invoice.json").write_text("{}")
        self.assertEqual(self.request("/api/failed")["invoices"], [])

    def test_processing_failure_does_not_block_next_invoice(self):
        with patch.object(review_app, "process_invoice", side_effect=[RuntimeError("model unavailable"), self.run / "structured-fake"]):
            for expected in ("failed", "complete"):
                job_id = self.request("/api/process", {"filename": self.image.name})["job_id"]
                for _ in range(100):
                    job = self.request("/api/job?id=" + job_id)
                    if job["status"] != "running":
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], expected)


if __name__ == "__main__":
    unittest.main()
