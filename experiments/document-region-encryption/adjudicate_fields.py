"""Run with the deep_compare environment: python adjudicate_fields.py dataset.zip."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from PIL import Image, ImageOps
from deep_compare import RapidOCR, ocr, rapid_read, real_fields


def identifier_format(value):
    # Diagnostic score for identifiers/dates: keep every digit and separator.
    return re.sub(r" *([/.,:-]) *", r"\1", value)


def outcome(value, expected):
    if not value:
        return "abstained"
    if value == expected:
        return "exact"
    if identifier_format(value) == identifier_format(expected):
        return "separator_spacing_only"
    return "other_mismatch"


def compare(path, split):
    engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    counts = defaultdict(Counter)
    residuals = []
    pages = set()
    for page, field, crop, expected, overlap in real_fields(path, split):
        pages.add(page)
        first = second = enlarged = ""
        if not overlap:
            padded = ImageOps.expand(crop, 8, fill=255)
            first = ocr(padded, 7)
            second = rapid_read(engine, padded)
            if first and first == second and re.fullmatch(r"[0-9][0-9.,:/%() -]*", first):
                resized = crop.resize((3*crop.width, 3*crop.height), Image.Resampling.LANCZOS)
                enlarged = ocr(ImageOps.expand(resized, 18, fill=255), 7)
        agreed = first if first == second else ""
        guarded = agreed if agreed == enlarged else ""
        for route, candidate in (("tesseract", first), ("rapidocr", second),
                                 ("agreement", agreed), ("numeric_plus_reread", guarded)):
            counts[route][outcome(candidate, expected)] += 1
        if outcome(agreed, expected) == "other_mismatch":
            residuals.append(dict(page=page, field=field, expected=expected,
                                  agreed=agreed, released_after_reread=bool(guarded)))
    return dict(pages=len(pages), scores=counts, residual_agreement_errors=residuals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--split", choices=["testing_data", "training_data"], default="testing_data")
    args = parser.parse_args()
    print(json.dumps(compare(args.archive, args.split), indent=2))
