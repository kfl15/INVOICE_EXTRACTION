# Review against invoice 12

Qwen3-VL 2B Instruct completed the VLM step in about 35 seconds. It captured the invoice number, dates, line amounts, tax, and total, but omitted the supplier and registration number. It dropped the triangle indicating that the 30,000 discount is negative. PaddleOCR did capture the triangle, demonstrating why both intermediate outputs must be retained and checked.
