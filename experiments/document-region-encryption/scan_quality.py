"""Paired scan-quality benchmark. Run python scan_quality.py locally."""
from collections import Counter, defaultdict
import json
import random

import fitz
from PIL import Image, ImageFilter
from blind_lookup import render, words
from layout_drift import grouped_read
from template_transfer import score


def fixture(rng):
    labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
    target = rng.choice(labels)
    ids = rng.sample(range(10000, 100000), 6)
    truth, private = {}, set()
    with fitz.open() as doc:
        page = doc.new_page(width=820, height=270)
        def row(y, cells):
            for x, cell in zip((50, 310, 560), cells):
                page.insert_text((x, y), cell, fontsize=18)
        row(42, ("Station", "Private reference", "Reading (Pa)"))
        for i, label in enumerate(labels):
            reading, secret = str(ids[i]), str(ids[i+3])
            truth[label] = reading + " Pa"
            private.add(secret)
            row(100+i*55, (label, secret, reading))
        image = render(page)
    return image, target, truth, private


def variants(image):
    yield "clean", image
    for radius in (0.8, 1.5):
        yield f"blur {radius}", image.filter(ImageFilter.GaussianBlur(radius))
    for angle in (-2, 2):
        yield f"skew {angle}", image.rotate(angle, Image.Resampling.BICUBIC, fillcolor=255)
    for scale in (0.65, 0.45):
        reduced = image.resize(tuple(round(d*scale) for d in image.size), Image.Resampling.LANCZOS)
        yield f"resolution {scale}", reduced.resize(image.size, Image.Resampling.BICUBIC)


def swap_header_locations(tokens):
    # Deliberate OCR metadata fault, applied only to the clean control.
    # Each heading retains valid text but gets the other column's coordinates.
    moved = []
    for text, left, top, right, bottom in tokens:
        offset = 0
        if bottom < 60 and left > 250:
            offset = 250 if left < 530 else -250
        moved.append((text, left+offset, top, right+offset, bottom))
    return moved


def reviewed_read(tokens, target, grants):
    # This particular form has a reviewed, fixed left-to-right column order.
    headings = sorted((w for w in tokens if w[0] in {"Station", "Private", "Reading"}),
                      key=lambda w: w[1])
    if [w[0] for w in headings] != ["Station", "Private", "Reading"]:
        return None
    return grouped_read(tokens, target, grants)


if __name__ == "__main__":
    rng = random.Random(933721)
    results = defaultdict(Counter)
    for _ in range(16):
        image, target, truth, private = fixture(rng)
        for condition, transformed in variants(image):
            tokens = words("scan", transformed)
            cases = [(condition, tokens)]
            if condition == "clean":
                cases.append(("injected heading swap", swap_header_locations(tokens)))
            for case, observed in cases:
                for reader in (grouped_read, reviewed_read):
                    result = reader(observed, target, {target})
                    results[case + "/" + reader.__name__][score(result, target, truth, private)] += 1
    print(json.dumps(results, indent=2))
