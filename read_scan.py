"""Ask a local Ollama vision model to transcribe an invoice image."""

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path


PROMPT = (
    "Transcribe all visible text from this Japanese invoice. Preserve Japanese text, "
    "numbers, line items and their order. Do not translate, calculate, correct, "
    "or invent missing text. Mark unreadable text as [unclear]."
)


# Send an invoice image and optional OCR text to the local vision model.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Path to an invoice image")
    parser.add_argument("--model", default="dhiltgen/qwen3-vl:2b-instruct-q4_K_M-ggml")
    parser.add_argument("--ocr-text", type=Path, help="PaddleOCR text file to use as a reference")
    parser.add_argument("--context", type=int, default=4096, help="Ollama context size")
    parser.add_argument("--output-tokens", type=int, default=2048, help="Maximum generated tokens")
    args = parser.parse_args()
    if not args.image.is_file():
        parser.error(f"File not found: {args.image}")
    prompt = PROMPT
    if args.ocr_text:
        if not args.ocr_text.is_file():
            parser.error(f"OCR text file not found: {args.ocr_text}")
        ocr_text = args.ocr_text.read_text(encoding="utf-8")
        prompt = (
            "Transcribe the invoice using image and OCR. Give the transcription "
            "directly. OCR may contain errors. OCR: " + ocr_text
        )
    payload = {
        "model": args.model,
        "prompt": prompt,
        "images": [base64.b64encode(args.image.read_bytes()).decode("ascii")],
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "num_ctx": args.context, "num_predict": args.output_tokens},
    }
    request = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            result = json.load(response)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Ollama request failed: {exc}", file=sys.stderr)
        return 1
    print("Ollama usage: " + json.dumps({key: result.get(key) for key in
          ("done_reason", "prompt_eval_count", "eval_count", "total_duration")}), file=sys.stderr)
    output = result.get("response", "").strip()
    if not output:
        print(f"The model returned no transcription (reason: {result.get('done_reason')}).", file=sys.stderr)
        return 1
    print(output)
    if result.get("done_reason") == "length":
        print("Warning: the model output may be truncated.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
