"""Validate equivalent OCR results and summarize the tile A/B benchmark."""
from pathlib import Path
import re
from statistics import median
import sys

METRICS = re.compile(r"server_ms=([0-9.]+) roundtrip_ms=([0-9.]+)")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def records(log, prefix):
    return [line for line in log if line.startswith(prefix)]


def compare(results, runs):
    measurements = {0: [], 1: []}
    for run in range(1, runs + 1):
        logs = [(results / f"tile-{mode}-{run}.log").read_text().splitlines() for mode in (0, 1)]
        for mode, log in enumerate(logs):
            require("TEST_DONE failures=0" in log, f"Godot checks failed for mode {mode}, run {run}")
            looks = records(log, "OCR focus ")
            require(len(looks) == 3, f"Expected three focus looks in mode {mode}, run {run}")
            require(looks[-1].endswith(f"invoked={str(mode == 0).lower()}"), f"Unexpected blank OCR route in run {run}")
            timings = []
            for line in looks:
                match = METRICS.search(line)
                require(match, f"Focus timing missing: {line}")
                timings.append(tuple(map(float, match.groups())))
            measurements[mode].append(timings)
        for prefix, count in (("OCR_TEXT ", 6), ("MEASUREMENT ", 3)):
            baseline, enabled = (records(log, prefix) for log in logs)
            require(len(baseline) == count and len(enabled) == count, f"Missing {prefix.strip()} records in run {run}")
            require(baseline[:-1] == enabled[:-1], f"Nonblank {prefix.strip()} changed in run {run}")
    print(f"PASS {runs} A/B pairs preserved nonblank OCR and measurement results")
    for look, name in enumerate(("faint", "clear", "blank")):
        times = [tuple(median(run[look][index] for run in measurements[mode]) for index in (0, 1)) for mode in (0, 1)]
        before, after = times
        print(f"{name}: server {before[0]:.2f} -> {after[0]:.2f} ms, Godot {before[1]:.2f} -> {after[1]:.2f} ms")
    print(f"Full logs: {results}")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), int(sys.argv[2]))
