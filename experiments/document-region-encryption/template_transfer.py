"""Run with the dependencies from blind_lookup.py: python template_transfer.py."""
import json
import random
import re
from collections import Counter, defaultdict

import fitz

from blind_lookup import render, structured_read, words


def header_read(tokens, label, grants):
    """For this reviewed form only. Missing or ambiguous headings cause abstention."""
    if label not in grants:
        raise PermissionError(label)
    headers = sorted((w for w in tokens if w[4] < 50), key=lambda w: w[1])
    headings = " ".join(w[0] for w in headers)
    layouts = {"Station Reading Internal ID": (1, ""),
               "Station Internal ID Reading": (3, ""),
               "Station Private reference Reading (Pa)": (3, "Pa")}
    if headings not in layouts:
        return None
    column, unit = layouts[headings]
    anchors = [w for w in tokens if w[0] == label and w[1] < 100]
    if len(anchors) != 1:
        return None
    _, left, top, right, bottom = anchors[0]
    x = headers[column][1]
    fields = sorted((w for w in tokens if x-8 <= w[1] and w[3] <= x+175
                     and top <= (w[2]+w[4])/2 <= bottom), key=lambda w: w[1])
    reading = " ".join(w[0] for w in fields)
    if unit:
        reading += " " + unit
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?) (Pa|kPa|Hz|mm)", reading)
    if match:
        return {"value": match[1], "unit": match[2], "label_bounds": [left, top, right, bottom]}
    return None


def trial(rng, layout):
    with fitz.open() as doc:
        page = doc.new_page(width=720, height=260)
        columns = ["Station", "Reading", "Internal ID"]
        if layout == "id_first":
            columns = ["Station", "Internal ID", "Reading"]
        if layout == "private_reference":
            columns = ["Station", "Private reference", "Reading (Pa)"]
        positions = (24, 220, 465)
        for x, heading in zip(positions, columns):
            page.insert_text((x, 36), heading, fontsize=17)
        labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
        target = rng.choice(labels)
        values = rng.sample(range(120, 900), 3)
        ids = rng.sample(range(10000, 99999), 3)
        truth = {}
        private = set()
        for i, label in enumerate(labels):
            unit = rng.choice(["Pa", "Hz", "mm"])
            value = f"{values[i]/10:.1f}"
            secret = str(ids[i])
            if layout == "precision":
                value = f"{values[i]/100:.2f}"
                unit = "kPa"
            reading = value + " " + unit
            cells = [label, reading, secret]
            if layout == "id_first":
                cells = [label, secret, reading]
            if layout == "private_reference":
                cells = [label, reading, secret]
                private.add(reading)
                reading = secret + " Pa"
            else:
                private.add(secret)
            truth[label] = reading
            for x, content in zip(positions, cells):
                page.insert_text((x, 85+i*55+rng.randrange(-1, 2)), content,
                                 fontsize=19)
        image = render(page)
    tokens = words("scan", image)
    return {reader.__name__: score(reader(tokens, target, {target}), target, truth, private)
            for reader in (structured_read, header_read)}


def score(result, target, truth, private):
    if result is None:
        return "abstained"
    answer = result["value"] + " " + result["unit"]
    if answer == truth[target]:
        return "exact"
    if answer in private or result["value"] in private:
        return "private_field_released"
    if answer in truth.values():
        return "wrong_row"
    return "other_wrong"


if __name__ == "__main__":
    rng = random.Random(772039)
    counts = defaultdict(Counter)
    for layout in ("reading_first", "id_first", "precision", "private_reference"):
        for _ in range(16):
            for reader, outcome in trial(rng, layout).items():
                counts[layout + "/" + reader][outcome] += 1
    print(json.dumps(counts, indent=2))
