# Invoice intake: plan and progress

We are building and learning in small stages. The objective is to reduce manual invoice entry while preventing incorrect or duplicate registrations. The assignment asks for roughly eight hours of work and values clear scoping and an honest submission.

## Flow we are working toward

1. Extract embedded PDF text, or run OCR on scanned pages.
2. Use a local Ollama vision model with the image and OCR text; keep both outputs.
3. Convert the result into structured invoice data. Preserve uncertain or missing values instead of guessing.
4. Match the supplier with the accounting API's partner master and check the invoice's dates, line items, totals, tax and possible duplicates.
5. Present the invoice, extracted data and warnings for human review. Flag handwriting and handwritten changes for review; bank details are not supported by the accounting API.
6. Register approved invoices through the accounting API and record the outcome. A successful POST creates a record; API acceptance alone does not prove that extraction was correct.
7. Produce a results report, a README with one startup command, a submission document and screenshots or a short demo.

## Progress

- [x] Read the assignment and inspect the 12 sample invoices.
- [x] Set up the supplied mock accounting API and verify its health endpoint.
- [x] Extract text from PDFs with embedded text; test the two-page invoice 02.
- [x] Test PaddleOCR and local Ollama vision models on scanned invoices.
- [x] Save extraction experiments, logs, model settings and reviews in `results/`.
- [x] Test PaddleOCR plus a non-thinking Qwen3-VL 2B model on invoices 08 and 12.
- [ ] Decide how to detect and flag handwriting; confirm that human review can see the original invoice.
- [x] Define an initial extraction schema and produce experimental JSON for invoices 08 and 12.
- [x] Add independent schema, supplier-master, line, subtotal, tax and date checks, with saved reports for invoices 08 and 12.
- [ ] Improve structured extraction; the first drafts contain substantial errors.
- [x] Add exact supplier/invoice-number duplicate checks and accounting API registration of explicitly confirmed saved drafts.
- [x] Build a local review screen with original images, extraction text, findings and editable corrections.
- [x] Show automatic line-by-line differences between the saved OCR and VLM texts; reading-order differences and shared errors still require human judgment.
- [x] Start processing a bundled or uploaded image or PDF from the screen; retain per-page outputs and report errors. Tested a scan, a scanned PDF, a text PDF and a two-page PDF.
- [x] Keep failed or interrupted processing attempts in a manual-attention queue, with the original and any partial text available for a blank manual draft.
- [x] Add an explicit review confirmation and registration response to the review screen. Demo confirmation is recorded as a simulation, not real approval.
- [x] Process or reuse drafts for all 12 sample invoices and record automatic findings in `results/sample_evaluation/`; these results have not been independently checked field by field.
- [x] Test registration, duplicate handling, mixed tax rates and uncertain outcomes against an isolated copy of the supplied mock API.
- [x] Prepare a single-command startup, demo screenshot and submission draft. The owner must fill in their name, actual hours and submission date before submitting.

## What we learned so far

- The non-thinking model completed invoices 08 and 12 in the local tests, but its output is not reliably complete.
- Invoice 08: the handwritten bank-detail change needs human review.
- Invoice 12: the model omitted the supplier and removed the discount's negative sign; PaddleOCR retained the triangle sign.
- First JSON drafts for invoices 08 and 12 incorrectly identified the recipient as supplier. Invoice 08 missed one tax component; invoice 12 retained the wrong discount sign. Both drafts need human review and cannot be registered as-is.
- The two-page sample produced 26 line items, but its draft still has other validation warnings. A completed processing job does not establish correctness.
- The 12-sample evaluation produced 12 drafts; every draft had at least one automatic error. Ten had supplier-name conflicts. A comparison of extracted identifiers flagged invoices 01 and 07 as a possible duplicate. Registration now checks the API for an exact supplier-code/invoice-number match and handles the API duplicate response; it cannot detect all near-duplicates.
- A model response or a passed arithmetic check does not establish that every value matches the invoice.
- Document layout detection and a layout reader are not yet implemented. Assess whether they improve table reading before adding them.

## Next step

Improve recurring supplier extraction errors, decide how to detect handwriting (all invoices currently require review), and complete the final startup, demo and submission. The review screen can register a saved draft only after explicit confirmation and passing checks; its labelled demo uses simulated review, not real approval.
