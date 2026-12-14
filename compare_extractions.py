"""Compare two transcriptions as text; differences are not truth judgments."""

import difflib
import re
import unicodedata


# Clean up a line so small spacing differences are ignored.
def normalized(line):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", line))


# Compare extracted text and vision text, and return their differences.
def compare_extractions(ocr, vlm):
    left = [line.strip() for line in ocr.splitlines() if line.strip()]
    right = [line.strip() for line in vlm.splitlines() if line.strip()]
    matcher = difflib.SequenceMatcher(None, [normalized(x) for x in left],
                                      [normalized(x) for x in right], autojunk=False)
    differences = []
    for operation, a, b, c, d in matcher.get_opcodes():
        if operation != "equal":
            differences.append({"ocr": left[a:b], "vlm": right[c:d]})
    return differences
