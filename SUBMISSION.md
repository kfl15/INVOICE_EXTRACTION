# Submission

- Name: Kazi Fahim Lateef
- Submission date (YYYY-MM-DD): [add the actual submission date]
- Hours actually spent: [add your actual total, including work with AI]
- Repository / how to run it: https://github.com/kfl15/INVOICE_EXTRACTION — see README; after one-time setup, run `python3 start.py`.

## 1. Understanding the request

The client wants less manual entry and fewer duplicate payments without replacing its accounting system. I built a local invoice intake prototype that proposes structured data, exposes the original and possible errors for review, and registers explicitly confirmed invoices in the supplied mock API. I prioritized avoiding unsupported automatic decisions over claiming full automation.

## 2. What you would have asked the client

| What I wanted to ask | The assumption I made | Why |
|---|---|---|
| What file formats and layouts will the invoices have? | I assumed invoices would arrive as PDFs or images, with different supplier layouts, and could include scans or handwriting. | The supplied samples contain these variations. |
| Which invoice fields are most important and need extra attention? | I prioritized supplier details, invoice number, dates, line items, tax and totals, and required review of handwritten changes. | These details affect registration, duplicate detection or payment. |
| Do you have a preferred format for the extracted data? | I used a structured JSON draft for review and converted it to the accounting API's required format for registration. | The API defines what it accepts, but the client did not specify a separate draft format. |

## 3. Scoping decisions

**What I built**

I built PDF text and OCR extraction, local vision-assisted transcription, structured drafts, automatic checks, a review screen, explicit registration, duplicate handling and saved outcomes. Failed processing retains partial data for manual attention. I evaluated 12 sample drafts with automated checks and tested registration against an isolated mock.

**What I left out, and why**

I left out automatic approval, bank-account updates, production authentication, a durable database, automatic handwriting detection, and layout detection/reading. These need validated accuracy and client requirements; the original remains available to a reviewer. Near-duplicate detection and fully reliable supplier identification remain open. The assignment asks for eight hours; my actual effort is recorded above.

## 4. Design and technology choices

![Invoice processing flow](docs/invoice-flow.svg)

[Open the editable diagram](docs/invoice-flow.drawio).

I chose local processing mainly to protect invoice privacy: invoice data stays on the machine instead of being sent to an external model provider. Poppler reads embedded PDF text; PaddleOCR 3.3.3 reads scans on CPU; and Ollama runs `dhiltgen/qwen3-vl:2b-instruct-q4_K_M-ggml`. The VLM sees the OCR and the image, so the two transcriptions are not independent. I chose the smaller non-thinking model because of the available hardware and after a thinking variant exhausted its output budget; it completes examples but still makes errors. A more powerful machine could let me test larger local models. A cloud model might improve extraction, but it would send invoice data to a third party; I did not test one and cannot claim it would be more accurate.

## 5. How you used AI, and how you checked it

**What I delegated to AI**

I used an AI coding assistant to help build and test the prototype and local VLM prompts to transcribe and structure invoices. The prompts supply extracted text and the source image and request a fixed schema; output is treated as a draft. The coding assistant also helped draft documentation for my review.

**How I verified the output**

Schema, master, date, line arithmetic, tax and total checks flag suspect drafts; the UI shows the source and transcription differences. The supplier master and arithmetic can catch mistakes but cannot prove a field was printed. Automated tests exercise confirmation, registration, duplicates and failure handling. The 12-sample evaluation is not a field-by-field ground-truth accuracy study; each draft has at least one error-level finding. Human review remains mandatory.

**A case where the AI got it wrong**

On invoice 12, a model output omitted the supplier and lost a discount's negative sign; OCR preserved the triangle sign. The system flags a possible negative for review rather than assuming the positive value is safe. Invoice 08's red handwritten bank change also requires human intervention; the API cannot record it.

## 6. Integrating with the accounting system

The application reads the partner and tax-code masters, maps a confirmed supplier and tax rates to codes, checks JPY integer amounts, dates, per-code tax and exact duplicates, and POSTs only after explicit confirmation. A successful POST registers the invoice; it is more than a validation call. API errors are shown and attempts recorded. An uncertain POST outcome requires reconciliation before retry. The in-memory mock loses records on restart.

| Invoice | Result | How I handled it |
|---|---|---|
| 01 | AI draft had supplier and line findings; a separately prepared PDF-based demo draft exercises mock registration. | Demo confirmation is simulated, never a claim of actual human approval. |
| 07 | Extracted identifiers suggest a duplicate of 01. | Confirm against originals; registration checks the actual API for exact partner/invoice duplicates. |
| 08 | Draft has supplier and tax/total findings; handwritten bank change. | Block detected errors, require review and handle bank details outside this API. |
| 09 | Printed totals differ by one yen from the subtotal plus tax. | Flag for investigation; do not silently change source values. |
| 10 | Supplier is not in the supplied master. | Stop registration until an authorized master resolution; do not invent a partner. |
| 12 | Possible negative discount and other draft findings. | Show the source and block detected errors for review. |

Results refer to automatic checks and observed sample data, not completed Japanese-language human approval. See `results/sample_evaluation/results.md` for all 12.

## 7. Cost, limits, and risk in production

- **Privacy and model choice:** I kept OCR and model processing local to avoid sending invoice data to an external company. This reduces exposure to a third-party model provider, but the machine and saved invoice files still need appropriate access controls and protection.
- **Hardware and accuracy:** My hardware limited the local model size I could use. A higher-end machine could support testing larger models or faster inference, but better accuracy would need to be measured. A cloud API could offer stronger models without buying that hardware, but it would send invoice data outside the organization. I did not compare cloud accuracy or pricing in this project.
- **Cost per invoice and at 1,000 invoices per month:** Local models have no per-invoice cloud API fee. The main costs are suitable hardware, human review and maintenance; I have not measured them well enough to provide a reliable estimate.
- **Processing time per invoice:** One invoice 08 experiment recorded OCR 14.82 s, VLM transcription 39.84 s and a separate structured-model call 40.94 s, about 95.6 s combined. These are separate recorded stages, not a full end-to-end latency benchmark; multi-page documents, hardware and retries change the result.
- **Where this breaks first:** Accuracy: all 12 evaluated drafts had error-level findings, often supplier conflicts. The local single-user server, in-memory API, limited context, expensive retries, missing handwriting detection and absent layout analysis also limit scale.
- **How I would find out if something was registered incorrectly:** I would retain the source, draft, API request/response and receipt, reconcile them against the accounting system, and have a reviewer investigate. The prototype lacks production monitoring, durable audit storage and an automated correction workflow.

## 8. What you would do with another 8 hours

1. Try the LandingAI API on the sample invoices and compare its results with my local system.
2. Try another document-processing API and compare its accuracy, speed, cost and privacy tradeoffs.
3. Test a different local approach: use layout detection, Microsoft's LayoutReader and an LLM to extract and structure the invoices, then compare the results.
