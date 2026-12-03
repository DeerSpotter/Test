"""Run python revision_trial.py with the blind_lookup dependencies."""
from collections import Counter, defaultdict
import json
import random
import re
from statistics import median
from time import perf_counter

import fitz
from blind_lookup import render, words
from deep_compare import RapidOCR, rapid_read
import onnxruntime


def line(tokens, anchor):
    return sorted((w for w in tokens if anchor[2] <= (w[2]+w[4])/2 <= anchor[4]),
                  key=lambda w: w[1])


def unique(tokens, text):
    matches = [w for w in tokens if w[0] == text]
    return matches[0] if len(matches) == 1 else None


def read(pages, request, grants):
    if request not in grants:
        return None
    doc, rev, station = request
    selected = []
    for i, tokens in enumerate(pages):
        anchor = unique(tokens, "Document")
        if anchor and [w[0] for w in line(tokens, anchor)] == ["Document", doc, "Revision", rev]:
            selected.append((i, tokens))
    if len(selected) != 1:
        return None
    index, tokens = selected[0]
    header, label = unique(tokens, "Station"), unique(tokens, station)
    if not header or not label:
        return None
    headings = line(tokens, header)
    if sorted(w[0] for w in headings) != ["Pressure", "Private", "Station"]:
        return None
    cells = {}
    for word in line(tokens, label):
        nearest = min(headings, key=lambda h: abs(h[1]-word[1]))
        key = nearest[0]
        if abs(nearest[1]-word[1]) > 100:
            return None
        cells.setdefault(key, []).append(word)
    field = cells.get("Pressure", [])
    if [w[0] for w in cells.get("Station", [])] != [station] or len(field) != 2:
        return None
    number, unit = field
    if not re.fullmatch(r"-?[0-9]+\.[0-9]{2}", number[0]) or unit[0] not in {"Pa","kPa"}:
        return None
    return (index, doc, rev, station, number[0], unit[0], number[1], unit[3], (number[2]+number[4])/2)


def page_data(rng, doc, revision, reverse, offset):
    with fitz.open() as pdf:
        page = pdf.new_page(width=830, height=360)
        x = [45+offset, 300+offset, 550+offset]
        page.insert_text((x[0], 45), f"Document {doc}    Revision {revision}", fontsize=19)
        headings = ["Station", "Private", "Pressure"] if reverse else ["Station", "Pressure", "Private"]
        for left, text in zip(x, headings):
            page.insert_text((left, 108), text, fontsize=20)
        truth, secrets = {}, set()
        stations = ["Alpha", "Bravo", "Delta"]
        rng.shuffle(stations)
        for j, station in enumerate(stations):
            number = f"{rng.randint(-990,990)/100:.2f}"
            secret = f"{rng.randint(1500,9900)/100:.2f}"
            unit = rng.choice(["Pa","kPa"])
            entries = {"Station":station, "Pressure":number+" "+unit, "Private":secret+" "+unit}
            for left, key in zip(x, headings):
                page.insert_text((left, 165+55*j), entries[key], fontsize=20)
            truth[station] = (number, unit, x[headings.index("Pressure")], 165+55*j)
            secrets.add(secret)
        return pdf.tobytes(), render(page), truth, secrets


def run():
    rng = random.Random(220139)
    onnxruntime.disable_telemetry_events()
    engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    mismatches = []
    scores = defaultdict(Counter)
    times = defaultdict(list)
    for i in range(24):
        bundles = [(d,r,page_data(rng,d,r,bool((i+j)%2),rng.randrange(35)))
                   for j,(d,r) in enumerate([("P417","A"),("P417","B"),("P812","B")])]
        rng.shuffle(bundles)
        station = rng.choice(["Alpha","Bravo","Delta"])
        for source in ("pdf","scan"):
            start = perf_counter()
            pages = [words(source,b[2][int(source=="scan")]) for b in bundles]
            for scenario,doc,rev,allow in [
                ("valid","P417","B",True),("missing","P417","C",True),
                ("denied","P417","B",False),("duplicate","P417","B",True)]:
                req = (doc,rev,station)
                target = next(j for j,b in enumerate(bundles) if b[:2] == ("P417","B"))
                inputs = pages+[pages[target]] if scenario=="duplicate" else pages
                result = read(inputs,req,{req} if allow else set())
                if scenario=="valid":
                    times[source].append(1000*(perf_counter()-start))
                outcome = "abstained"
                if result:
                    idx, d, r, s, value, unit, left, right, center_y = result
                    n,u,x,y = bundles[target][2][2][station]
                    outcome = "incorrect_release"
                    if value in set.union(*(b[2][3] for b in bundles)):
                        outcome = "private_value"
                    elif scenario=="valid" and (idx,d,r,s,value,unit)==(target,doc,rev,station,n,u) and x-4 <= left < right <= x+115 and y-22 <= center_y <= y+4:
                        outcome = "exact"
                scores[source+"/"+scenario][outcome]+=1
                if source == "scan" and scenario == "valid" and result:
                    token = next(w for w in pages[idx] if w[0] == value and w[1] == left
                                 and (w[2]+w[4])/2 == center_y)
                    reread = rapid_read(engine, bundles[idx][2][1].crop(token[1:]))
                    scores["scan/verified_valid"][outcome if reread == value else "abstained"] += 1
                    if outcome != "exact":
                        mismatches.append({"case": i, "expected": n, "first": value, "second": reread})
                elif source == "scan" and scenario == "valid":
                    scores["scan/verified_valid"]["abstained"] += 1
    return {"mismatches":mismatches,"scores":scores,"median_ms_three_page_lookup":{s:round(median(t),1) for s,t in times.items()}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
