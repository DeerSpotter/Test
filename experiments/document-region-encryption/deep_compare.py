"""Compare recognizers on the FUNSD official test split and a known regression."""
import argparse
from collections import Counter, defaultdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
import random
import re
from statistics import median
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR
from blind_lookup import ocr, words
from font_compression import compress, render_table
from scan_quality import reviewed_read
from reread_quality import verify_digits

ARCHIVE_SHA = "c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f"


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def real_fields(path, split="testing_data"):
    if split not in {"training_data", "testing_data"}:
        raise ValueError("Unknown FUNSD split")
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("FUNSD archive checksum mismatch")
    with ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.startswith(f"dataset/{split}/annotations/") or not name.endswith(".json"):
                continue
            form = json.loads(archive.read(name))["form"]
            image_name = name.replace("/annotations/", "/images/")[:-5]+".png"
            image = Image.open(BytesIO(archive.read(image_name))).convert("L")
            for entity in form:
                expected = entity["text"].strip()
                if entity["label"] != "answer" or not re.fullmatch(r"[0-9][0-9.,:/%() -]*", expected):
                    continue
                box = entity["box"]
                if box[2] <= box[0] or box[3] <= box[1]:
                    continue
                overlap = any(intersects(box, word["box"]) for other in form
                              if other["id"] != entity["id"] for word in other["words"])
                yield Path(name).stem, entity["id"], image.crop(box), expected, overlap


def rapid_read(engine, image):
    result, _ = engine(np.asarray(image.convert("RGB")), use_det=False, use_cls=False)
    return result[0][0].strip() if result else ""


def regression(engine):
    rng = random.Random(952087)
    for _ in range(15):
        labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
        target = rng.choice(labels)
        values = rng.sample(range(10000, 100000), 6)
    original = render_table(labels, values, "cour")
    image = compress(original, 60)
    tokens = words("scan", image)
    answer = reviewed_read(tokens, target, {target})
    repeat = verify_digits(image, tokens, answer)
    report = {"expected": str(values[labels.index(target)]),
              "first": answer and answer["value"], "repeat": repeat and repeat["value"]}
    if answer:
        _, top, _, bottom = answer["label_bounds"]
        x = next(w[1] for w in tokens if w[0] == "Reading")
        matches = [w for w in tokens if w[1] >= x-6 and top <= (w[2]+w[4])/2 <= bottom]
        if len(matches) == 1:
            box = matches[0][1:]
            report["rapid_degraded"] = rapid_read(engine, image.crop(box))
            report["rapid_source"] = rapid_read(engine, original.crop(box))
    return report


def run(path):
    engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    rows = []
    scores, timings = defaultdict(Counter), defaultdict(list)
    for page, field, crop, expected, overlap in real_fields(path):
        row = {"page": page, "field": field, "overlapping_neighbor": overlap}
        candidates = {}
        if not overlap:
            padded = ImageOps.expand(crop, border=8, fill=255)
            for name, reader in (("tesseract", lambda: ocr(padded, 7)),
                                 ("rapidocr", lambda: rapid_read(engine, padded))):
                start = perf_counter()
                candidates[name] = reader()
                timings[name].append((perf_counter()-start)*1000)
        t, r = candidates.get("tesseract", ""), candidates.get("rapidocr", "")
        for name, value in (("tesseract", t), ("rapidocr", r), ("agreement", t if t == r else "")):
            outcome = "abstained" if not value else "exact" if value == expected else "wrong"
            scores[name][outcome] += 1
            row[name] = outcome
        rows.append(row)
    if not rows:
        raise ValueError("No eligible fields")
    return {"fields": len(rows), "pages": len({row["page"] for row in rows}),
            "overlap_withheld": sum(row["overlapping_neighbor"] for row in rows),
            "scores": scores, "median_call_ms": {k: round(median(v), 2) for k,v in timings.items()},
            "regression": regression(engine), "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=Path("deep-results.json"))
    args = parser.parse_args()
    result = run(args.archive)
    args.out.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k != "cases"}, indent=2))
