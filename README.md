# Local invoice intake prototype

Extract Japanese invoices, review a structured draft, and register a confirmed draft with the supplied mock accounting API. This is a prototype: **every invoice requires human review**, including handwriting and bank changes. API acceptance is not proof that extraction is correct.

## Review screen

![Invoice review screen showing invoice 08 and its extracted text](demo/review-screen.png)

## One-time setup

- Linux, Python 3.12, Poppler (`sudo apt install poppler-utils`), and [Ollama](https://ollama.com/) running locally.
- Install the Python dependencies and local model once:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-ocr.txt
ollama pull dhiltgen/qwen3-vl:2b-instruct-q4_K_M-ggml
```

PaddleOCR downloads its model files on first use. Hardware and model support affect speed; OCR was tested on CPU, while the Ollama model used a combination of GPU and CPU on the development machine.

## Start

```bash
python3 start.py
```

Open **http://127.0.0.1:8090**. The command starts both the review screen and the supplied API; Ctrl+C stops them. Ports 8080 and 8090 must be free. The API stores invoices in memory, so stopping it clears registered records. The launcher creates a labelled demo draft when needed. Ollama must be running separately to process new documents; the saved demo does not need model inference.

The supplied mock API listens on all network interfaces and uses the published demo key. Run it only on a trusted network; this is not production authentication.

## Try it

1. Select or upload a PDF or image and click **Process invoice**. Embedded PDF text is used when available; scanned pages go through PaddleOCR. The vision model receives both the image and extracted text, then creates a structured draft. Processing may take minutes.
2. Compare the original, extracted texts, findings and editable fields. The line-by-line text differences can reflect different reading order, and the two readings are not independent because the model sees the OCR text. Matching text is not proof of correctness. Save changes as a new draft.
3. After a real reviewer checks the original and saved values, confirm review and register. Blocking findings prevent submission. The API matches a supplier code, validates amounts and tax, and rejects exact duplicates. Its response and a local receipt are saved.

To demonstrate registration without claiming actual review, select **DEMO — invoice_01**, check its explicitly labelled simulation confirmation, and register it in the mock system. A second attempt demonstrates the duplicate check. This draft is prepared from sample PDF text, not an AI accuracy result. See [demo guide](demo/README.md).

Failed or interrupted jobs appear under **Manual attention** with the original and any partial extraction. All invoices need review; the system does not automatically detect every handwritten change. The API cannot store bank details, so those must be handled separately. In particular, invoice 08's red handwritten bank change requires human intervention.

The recorded [sample evaluation](results/sample_evaluation/results.md) covers all 12 invoices; it reports automated findings on unverified drafts, not ground-truth accuracy. Source files, logs, drafts and registration receipts are stored under `results/`; uploads go to `invoices/uploads/`. These may contain sensitive invoice data. Some older saved experiment paths are specific to the machine where they were created; reprocess on another machine to create usable local runs. Uncertain registration outcomes block retries until reconciled.

## Checks

```bash
.venv/bin/python -m unittest discover -v
```

See [SUBMISSION.md](SUBMISSION.md) for design decisions, limitations and measured results, and [PLAN.md](PLAN.md) for progress.
