import unittest
from pathlib import Path

from compare_extractions import compare_extractions


class CompareExtractionsTests(unittest.TestCase):
    def test_discount_sign_difference_is_visible(self):
        run = Path(__file__).resolve().parent / "results/invoice_12/paddle-vlm-20261213T063506Z-2aba2028"
        differences = compare_extractions((run / "paddle.txt").read_text(), (run / "vlm.txt").read_text())
        self.assertTrue(any("△30,000" in d["ocr"] and "30,000" in d["vlm"] for d in differences))

    def test_whitespace_and_width_are_normalized(self):
        self.assertEqual([], compare_extractions("合計： １００\n", "合計:100\n"))


if __name__ == "__main__":
    unittest.main()
