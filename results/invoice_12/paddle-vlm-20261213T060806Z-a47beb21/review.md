# Review against invoice 12

- PaddleOCR captured the invoice number, total 594,000, tax 54,000, and the discount notation △30,000.
- The triangle means this discount is negative; structured data must retain it as -30,000.
- It missed characters in the supplier name and a product description, and scrambled the table's reading order.
- The VLM returned no transcription. The combined extraction therefore failed; the recorded response did not provide a finish reason.
