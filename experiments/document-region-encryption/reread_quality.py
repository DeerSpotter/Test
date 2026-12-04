"""Run python reread_quality.py using the scan_quality dependencies."""
from collections import Counter
import json
import random

from PIL import Image, ImageOps
from blind_lookup import ocr, words
from scan_quality import fixture, reviewed_read, variants
from template_transfer import score


def verify_digits(image, tokens, answer):
    if answer is None:
        return None
    _, top, _, bottom = answer["label_bounds"]
    heading = next(word for word in tokens if word[0] == "Reading")
    candidates = [word for word in tokens if word[0] == answer["value"]
                  and word[1] >= heading[1]-6 and top <= (word[2]+word[4])/2 <= bottom]
    if len(candidates) != 1:
        return None
    crop = image.crop(candidates[0][1:])
    enlarged = crop.resize((crop.width*3, crop.height*3), Image.Resampling.LANCZOS)
    second = ocr(ImageOps.expand(enlarged, border=18, fill=255), 7)
    return answer if second == answer["value"] else None


def compare(seed, pages):
    rng = random.Random(seed)
    transitions = Counter()
    for _ in range(pages):
        original, target, truth, private = fixture(rng)
        image = dict(variants(original))["resolution 0.45"]
        tokens = words("scan", image)
        first = reviewed_read(tokens, target, {target})
        verified = verify_digits(image, tokens, first)
        before = score(first, target, truth, private)
        after = score(verified, target, truth, private)
        transitions[f"{before} -> {after}"] += 1
    return transitions


if __name__ == "__main__":
    print(json.dumps({"original_16": compare(933721, 16),
                      "fresh_32": compare(202731, 32)}, indent=2))
