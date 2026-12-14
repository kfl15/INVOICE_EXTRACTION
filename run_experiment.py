"""Save invoice extraction experiments with their inputs and outcomes."""

import argparse
import hashlib
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent


# Run and save an extraction experiment for one invoice.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("invoice", type=Path)
    parser.add_argument("--method", choices=["pdf", "paddle", "vlm", "paddle-vlm"], required=True)
    parser.add_argument("--model", default="dhiltgen/qwen3-vl:2b-instruct-q4_K_M-ggml")
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--output-tokens", type=int, default=2048)
    args = parser.parse_args()
    invoice = args.invoice.resolve()
    if not invoice.is_file():
        parser.error(f"File not found: {invoice}")
    if args.method == "pdf" and invoice.suffix.lower() != ".pdf":
        parser.error("The pdf method requires a PDF file")
    if args.method != "pdf" and invoice.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        parser.error("Image methods require a JPG or PNG file")

    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    folder = ROOT / "results" / invoice.stem / f"{args.method}-{run_id}"
    folder.mkdir(parents=True)
    metadata = {
        "invoice": str(invoice),
        "invoice_sha256": hashlib.sha256(invoice.read_bytes()).hexdigest(),
        "method": args.method,
        "model": args.model if "vlm" in args.method else None,
        "started_at_utc": started.isoformat(),
        "status": "running",
        "steps": [],
        "note": "Raw extraction only; not verified or registered.",
        "script_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in ("extract_pdf.py", "read_scan_paddle.py", "read_scan.py")
        },
    }

    # Run one experiment step and save its output, errors, and timing.
    def execute(name, command):
        tick = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (folder / f"{name}.txt").write_text(result.stdout, encoding="utf-8")
        (folder / f"{name}.log").write_text(result.stderr, encoding="utf-8")
        metadata["steps"].append({"name": name, "command": command, "exit_code": result.returncode, "seconds": round(time.monotonic() - tick, 2)})
        return result.returncode == 0

    try:
        success = True
        if args.method == "pdf":
            success = execute("pdf", [sys.executable, str(ROOT / "extract_pdf.py"), str(invoice)])
        if args.method in ("paddle", "paddle-vlm"):
            success = execute("paddle", [sys.executable, str(ROOT / "read_scan_paddle.py"), str(invoice)])
        if success and args.method in ("vlm", "paddle-vlm"):
            command = [sys.executable, str(ROOT / "read_scan.py"), str(invoice), "--model", args.model,
                       "--context", str(args.context), "--output-tokens", str(args.output_tokens)]
            if args.method == "paddle-vlm":
                command += ["--ocr-text", str(folder / "paddle.txt")]
            success = execute("vlm", command)
        metadata["status"] = "success" if success else "failed"
    except Exception as exc:
        metadata["status"] = "failed"
        metadata["error"] = str(exc)
    finally:
        (folder / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{metadata['status']}: {folder}")
    return 0 if metadata["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
