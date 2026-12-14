"""Read text from an image with PaddleOCR's Japanese recognition model."""

import argparse
from pathlib import Path

from paddleocr import PaddleOCR


# Use PaddleOCR to read text from an invoice image.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Path to an invoice image")
    args = parser.parse_args()
    if not args.image.is_file():
        parser.error(f"File not found: {args.image}")

    ocr = PaddleOCR(
        lang="japan",
        ocr_version="PP-OCRv5",
        device="cpu",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    for page in ocr.predict(str(args.image)):
        for text in page["rec_texts"]:
            print(text)


if __name__ == "__main__":
    main()
