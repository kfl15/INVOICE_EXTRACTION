# Review against invoice 08

- PaddleOCR captured the invoice number, total, both line amounts, 8% and 10% rates, and tax amounts 8,256 and 680.
- It misread part of the supplier name and item description.
- The handwritten bank detail change is not accurately preserved. This needs human review; the accounting API has no bank-detail field.
- The VLM returned no transcription and hit its output limit. The combined extraction therefore failed.
