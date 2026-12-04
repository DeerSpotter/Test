"""Run python font_compression.py using the scan_quality dependencies."""
from collections import Counter, defaultdict
from io import BytesIO
import json
import random

import fitz
from PIL import Image

from blind_lookup import render, words
from reread_quality import verify_digits
from scan_quality import reviewed_read
from template_transfer import score


def render_table(labels, values, font):
    with fitz.open() as doc:
        page = doc.new_page(width=820, height=270)
        for x, heading in zip((50, 310, 560), ("Station", "Private reference", "Reading (Pa)")):
            page.insert_text((x, 42), heading, fontsize=18)
        for i, label in enumerate(labels):
            y = 100 + 55*i
            page.insert_text((50, y), label, fontsize=18)
            for x, number in ((310, values[i+3]), (560, values[i])):
                page.insert_text((x, y), str(number), fontsize=18, fontname=font)
        return render(page)


def compress(image, quality):
    small = image.resize(tuple(round(d*0.45) for d in image.size), Image.Resampling.LANCZOS)
    if quality:
        stream = BytesIO()
        small.save(stream, format="JPEG", quality=quality)
        small = Image.open(BytesIO(stream.getvalue()))
    return small.resize(image.size, Image.Resampling.BICUBIC)


def benchmark():
    rng = random.Random(952087)
    results = defaultdict(Counter)
    examples = []
    for case in range(20):
        labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
        target = rng.choice(labels)
        values = rng.sample(range(10000, 100000), 6)
        truth = {label: f"{v} Pa" for label, v in zip(labels, values)}
        private = set(map(str, values[3:]))
        for font in ("helv", "tiro", "cour"):
            original = render_table(labels, values, font)
            for quality in (0, 60, 20):
                image = compress(original, quality)
                tokens = words("scan", image)
                first = reviewed_read(tokens, target, {target})
                second = verify_digits(image, tokens, first)
                before = score(first, target, truth, private)
                after = score(second, target, truth, private)
                results[f"{font}/{quality or 'lossless'}"][before + "/" + after] += 1
                if second and after != "exact":
                    examples.append([case, font, quality, truth[target], second["value"], after])
    return {"counts": results, "agreed_errors": examples}


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
