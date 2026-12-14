"""Start the local review screen and the supplied in-memory accounting API."""

import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / "bin" / "python"


# Check setup, then start the review screen and mock accounting API.
def main():
    if not PYTHON.is_file():
        raise SystemExit("Missing .venv; follow the one-time setup in README.md.")
    for command in ("pdftotext", "pdftoppm", "pdfinfo"):
        if not shutil.which(command):
            raise SystemExit(f"Missing {command}; install poppler-utils (see README.md).")
    if subprocess.run([str(PYTHON), "-c", "import jsonschema, paddleocr"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        raise SystemExit("Missing Python dependencies; follow the one-time setup in README.md.")
    for port in (8080, 8090):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise SystemExit(f"Port {port} is occupied. Stop the existing service before starting.")

    # Saved runs contain absolute source paths. Prepare a local demo after a clone
    # or a move, while leaving all previous results untouched.
    invoice = (ROOT / "invoices" / "invoice_01.pdf").resolve()
    demo_exists = False
    for metadata in (ROOT / "results" / "invoice_01").glob("paddle-vlm-*/structured-demo/metadata.json"):
        try:
            data = json.loads(metadata.read_text(encoding="utf-8"))
            demo_exists |= data.get("demo_only") is True and data.get("source_invoice") == str(invoice) and (metadata.parent / "invoice.json").is_file()
        except (OSError, ValueError):
            continue
    if not demo_exists:
        subprocess.run([str(PYTHON), str(ROOT / "prepare_demo.py")], cwd=ROOT, check=True)

    processes = []
    try:
        for script in ("accounting_api.py", "review_app.py"):
            processes.append(subprocess.Popen([str(PYTHON), "-u", str(ROOT / script)], cwd=ROOT))
        print("Open http://127.0.0.1:8090 — press Ctrl+C to stop both services.", flush=True)
        while True:
            for process in processes:
                if process.poll() is not None:
                    raise RuntimeError(f"A service exited with status {process.returncode}.")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping services.", flush=True)
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
