"""Extract the embedded text from every page of a PDF using Poppler."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


# Read and print text already embedded in a PDF.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Path to the PDF invoice")
    args = parser.parse_args()

    if not args.pdf.is_file():
        parser.error(f"File not found: {args.pdf}")
    if not shutil.which("pdftotext"):
        parser.error("pdftotext is required; install the Poppler utilities")

    result = subprocess.run(
        ["pdftotext", "-layout", str(args.pdf), "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        print(result.stderr.strip(), file=sys.stderr)
        return 1
    if not result.stdout.strip():
        print("No embedded text found. This PDF may need OCR.", file=sys.stderr)
        return 2
    print(result.stdout, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
