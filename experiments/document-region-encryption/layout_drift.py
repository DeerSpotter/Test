"""Exercise the reviewed pressure table under layout drift. Run python layout_drift.py."""
import json
import random
import re
from collections import Counter, defaultdict

import fitz
from blind_lookup import render, words
from template_transfer import header_read, score


def grouped_read(tokens, label, grants):
    if label not in grants:
        raise PermissionError(label)
    stations = [w for w in tokens if w[0] == "Station"]
    if len(stations) != 1:
        return None
    station = stations[0]
    band = [w for w in tokens if station[2]-4 <= w[2] <= station[2]+30]
    starts = sorted((w for w in band if w[0] in {"Station", "Private", "Reading"}),
                    key=lambda w: w[1])
    if sorted(w[0] for w in starts) != ["Private", "Reading", "Station"]:
        return None
    columns = {}
    for i, start in enumerate(starts):
        left = start[1]-6
        right = starts[i+1][1]-6 if i+1 < len(starts) else float("inf")
        group = [w for w in band if left <= w[1] and w[3] < right]
        # The heading may span two lines. Read its words in line order.
        group.sort(key=lambda w: (round((w[2]-station[2])/10), w[1]))
        columns[start[0]] = (" ".join(w[0] for w in group), left, right)
    if [columns[k][0] for k in ("Station", "Private", "Reading")] != [
            "Station", "Private reference", "Reading (Pa)"]:
        return None
    _, left, right = columns["Station"]
    anchors = [w for w in tokens if w[0] == label and left <= w[1] and w[3] < right]
    if len(anchors) != 1:
        return None
    anchor = anchors[0]
    _, left, right = columns["Reading"]
    row = [w for w in tokens if anchor[2] <= (w[2]+w[4])/2 <= anchor[4]]
    if any(w[1] < left < w[3] or w[1] < right < w[3] for w in row):
        return None
    fields = [w for w in row if left <= w[1] and w[3] < right]
    if len(fields) != 1 or not re.fullmatch(r"[0-9]+", fields[0][0]):
        return None
    return {"value": fields[0][0], "unit": "Pa", "label_bounds": anchor[1:]}


def trial(rng, layout):
    with fitz.open() as doc:
        page = doc.new_page(width=850, height=340)
        xs = (rng.randrange(105, 146), rng.randrange(290, 355), rng.randrange(540, 615))
        y = rng.randrange(30, 57)
        names = ["Station", "Private reference", "Reading (Pa)"]
        if layout == "missing":
            names[2] = "(Pa)"
        if layout == "duplicate":
            names[1] = "Reading (Pa)"
        for x, name in zip(xs, names):
            lines = name.split() if layout == "wrapped" else [name]
            for j, line in enumerate(lines):
                page.insert_text((x, y+22*j), line, fontsize=17)
        labels = rng.sample(["Alpha", "Bravo", "Delta", "Gamma"], 3)
        target = rng.choice(labels)
        values = rng.sample(range(10000, 99999), 6)
        truth, private = {}, set()
        for i, label in enumerate(labels):
            reading, secret = str(values[i]), str(values[i+3])
            truth[label] = reading + " Pa"
            private.add(secret)
            for x, content in zip(xs, (label, secret, reading)):
                page.insert_text((x, y+76+55*i), content, fontsize=19)
        tokens = words("scan", render(page))
    return {reader.__name__: score(reader(tokens, target, {target}), target, truth, private)
            for reader in (header_read, grouped_read)}


if __name__ == "__main__":
    rng = random.Random(8293561)
    counts = defaultdict(Counter)
    for layout in ("shifted", "wrapped", "missing", "duplicate"):
        for _ in range(16):
            for reader, outcome in trial(rng, layout).items():
                counts[layout + "/" + reader][outcome] += 1
    print(json.dumps(counts, indent=2), flush=True)
    for layout in ("shifted", "wrapped", "missing", "duplicate"):
        expected = "abstained" if layout in {"duplicate", "missing"} else "exact"
        if counts[layout + "/grouped_read"][expected] != 16:
            raise SystemExit("Layout acceptance criterion failed: " + layout)
