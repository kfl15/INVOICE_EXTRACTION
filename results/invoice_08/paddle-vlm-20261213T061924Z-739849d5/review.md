# Review against invoice 08

- Qwen2.5-VL 3B completed using CPU in about 355 seconds, after PaddleOCR took about 14 seconds.
- It captured the supplier, line amounts, tax rates, tax amounts, total and due date. The invoice number appears at the bottom.
- It omitted the issue date, even though PaddleOCR captured it.
- Its rendering of the handwritten bank change does not reliably preserve the correction. A human should check the original.
- Completion does not establish field accuracy; this is not ready for automatic registration.
