"""Local benchmark: pip install PyMuPDF Pillow cryptography; install Tesseract English."""
import argparse
import csv
import io
import json
import math
import random
import re
import secrets
import statistics
import subprocess
from collections import Counter, defaultdict
from time import perf_counter

import fitz
from PIL import Image, ImageChops, ImageOps
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def png(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def render(page):
    pix = page.get_pixmap(colorspace=fitz.csGRAY)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def fixture(rng, gap, distinct=False):
    doc = fitz.open()
    page = doc.new_page(width=680, height=220)
    labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
    target = rng.choice(labels)
    value = f"{rng.uniform(10, 90):.1f}"
    secret_rows = []
    for i, label in enumerate(labels):
        y = 55 + i * 58 + rng.randrange(-5, 6)
        size = rng.choice([18, 20, 22])
        unit = rng.choice(["Pa", "mm", "Hz"])
        row_value = f"{float(value) + i:.1f}" if distinct else value
        field = row_value + " " + unit
        x = rng.randrange(205, 230)
        page.insert_text((30, y), label, fontsize=size)
        page.insert_text((x, y), field, fontsize=size)
        end = x + fitz.get_text_length(field, fontsize=size)
        secret_rows.append((end + gap, y, size, str(rng.randrange(10000, 99999))))
        if target == label:
            expected = field
    clean = render(page)
    for x, y, size, secret in secret_rows:
        page.insert_text((x, y), secret, fontsize=size)
    actual = render(page)
    return doc.tobytes(), actual, target, expected, ImageChops.difference(clean, actual)


def ocr(image, mode, tsv=False):
    cmd = ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(mode)]
    if tsv:
        cmd.append("tsv")
    result = subprocess.run(cmd, input=png(image), capture_output=True, timeout=20)
    if result.returncode:
        raise RuntimeError(result.stderr.decode())
    return result.stdout.decode().strip()


def words(source, data):
    if source == "pdf":
        with fitz.open(stream=data, filetype="pdf") as doc:
            return [(w[4], *w[:4]) for w in doc[0].get_text("words")]
    rows = csv.DictReader(io.StringIO(ocr(data, 6, True)), delimiter="\t")
    boxes = []
    for row in rows:
        if row["level"] == "5" and row["text"]:
            x, y, w, h = (int(row[k]) for k in ("left", "top", "width", "height"))
            boxes.append((row["text"], x, y, x+w, y+h))
    return boxes


def locate(boxes, label):
    anchors = [w for w in boxes if w[0] == label]
    if len(anchors) != 1:
        return None
    _, _, top, right, bottom = anchors[0]
    row = sorted((w for w in boxes if w[1] >= right and top <= (w[2]+w[4])/2 <= bottom),
                 key=lambda w: w[1])
    if len(row) < 2 or not re.fullmatch(r"\d+\.\d", row[0][0]) or row[1][0] not in {"Pa","mm","Hz"}:
        return None
    return (math.floor(row[0][1]), math.floor(min(w[2] for w in row[:2])),
            math.ceil(row[1][3]), math.ceil(max(w[4] for w in row[:2])))


def benchmark(n, seed):
    rng = random.Random(seed)
    counts, times = defaultdict(Counter), defaultdict(list)
    for i in range(n):
        gap = [0, 2, 8, 16][i % 4]
        pdf, image, label, expected, mask = fixture(rng, gap)
        for source, data in (("pdf", pdf), ("scan", image)):
            start = perf_counter()
            boxes = words(source, data)
            box = locate(boxes, label)
            detection = perf_counter() - start
            times[source + "/direct_lookup"].append(detection)
            direct = counts[source + "/direct_lookup"]
            if box is None:
                direct["abstain"] += 1
            else:
                candidate = sorted((w for w in boxes if box[0] <= w[1] and w[3] <= box[2]
                                    and box[1] <= w[2] and w[4] <= box[3]), key=lambda w: w[1])
                direct["exact" if " ".join(w[0] for w in candidate) == expected else "wrong"] += 1
            for mode in ("tight", "white_margin", "source_margin"):
                name = source + "/" + mode
                result = counts[name]
                if box is None:
                    result["abstain"] += 1
                    continue
                start = perf_counter()
                left, top, right, bottom = box
                selected = (left, top, right+12, bottom) if mode == "source_margin" else box
                if source == "pdf":
                    with fitz.open(stream=pdf, filetype="pdf") as doc:
                        crop = render(doc[0]).crop(selected)
                else:
                    crop = image.crop(selected)
                if mode == "white_margin":
                    crop = ImageOps.expand(crop, border=12, fill=255)
                key = AESGCM.generate_key(256)
                cipher = AESGCM(key)
                nonce = secrets.token_bytes(12)
                aad = json.dumps([i, label, selected]).encode()
                packet = cipher.encrypt(nonce, png(crop), aad)
                prep = perf_counter() - start
                grants = {label}
                for phase in ("cold", "warm"):
                    start = perf_counter()
                    if label not in grants:
                        raise PermissionError(label)
                    plain = cipher.decrypt(nonce, packet, aad)
                    answer = ocr(Image.open(io.BytesIO(plain)), 7)
                    elapsed = perf_counter() - start
                    times[name+"/"+phase].append(elapsed + (detection+prep if phase=="cold" else 0))
                    if phase == "cold":
                        result["exact" if answer == expected else "wrong"] += 1
                if mask.crop(selected).getbbox():
                    result["exposed"] += 1
    return {"pages": n, "seed": seed, "counts": counts,
            "median_ms": {k: round(statistics.median(v)*1000,1) for k,v in times.items()}}


def structured_read(boxes, label, grants):
    """Trusted lookup for rows with a decimal, known unit and five-digit private field."""
    if label not in grants:
        raise PermissionError(label)
    anchors = [w for w in boxes if w[0] == label]
    if len(anchors) != 1:
        return None
    _, left, top, right, bottom = anchors[0]
    row = sorted((w for w in boxes if w[1] >= right and top <= (w[2]+w[4])/2 <= bottom),
                 key=lambda w: w[1])
    line = " ".join(w[0] for w in row)
    match = re.fullmatch(r"([0-9]+\.[0-9]) *(Pa|mm|Hz) *[0-9]{5}", line)
    if match is None:
        return None
    # The coordinates identify the label. A merged OCR box may contain private pixels.
    return {"value": match[1], "unit": match[2], "label_bounds": [left, top, right, bottom]}


def compare_recovery(n, seed, distinct):
    rng = random.Random(seed)
    scores = Counter()
    for i in range(n):
        _, image, label, expected, _ = fixture(rng, [0, 2, 8, 16][i % 4], distinct)
        boxes = words("scan", image)
        box = locate(boxes, label)
        result = structured_read(boxes, label, {label})
        if box is None:
            scores["baseline_abstain"] += 1
        else:
            tokens = sorted((w for w in boxes if box[0] <= w[1] and w[3] <= box[2]
                             and box[1] <= w[2] and w[4] <= box[3]), key=lambda w: w[1])
            scores["baseline_exact" if " ".join(w[0] for w in tokens) == expected else "baseline_wrong"] += 1
        if result is None:
            scores["abstain"] += 1
        elif result["value"] + " " + result["unit"] == expected:
            scores["exact"] += 1
            if box is None:
                scores["recovered"] += 1
        else:
            scores["wrong"] += 1
    return dict(scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=24)
    parser.add_argument("--seed", type=int, default=417892)
    parser.add_argument("--recovery", action="store_true")
    args = parser.parse_args()
    if args.recovery:
        print(json.dumps({"original": compare_recovery(24, 417892, False),
                          "distinct": compare_recovery(args.pages, args.seed, True)}, indent=2))
        raise SystemExit(0)
    print(json.dumps(benchmark(args.pages, args.seed), indent=2))
