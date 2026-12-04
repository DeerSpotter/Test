"""Summarize paired runs without treating sessions as independent trials."""

import json
import random
import statistics as st
import sys
from itertools import product


def interval(values):
    q = st.quantiles(values, method="inclusive")
    return dict(median=st.median(values), q1=q[0], q3=q[2])


def summarize(rows):
    groups = {}
    for row in rows:
        key = row["trace"], row["predict"], row["replicate"]
        if key in groups or row.get("issuer_counts") is None:
            raise ValueError(f"Duplicate or unaudited trial {key}")
        groups[key] = row
    repeats = sorted({k[2] for k in groups})
    if len(repeats) < 12 or len(repeats) % 6:
        raise ValueError("Use at least two complete six-order blocks")
    rng = random.Random(20261204)
    for trace, mode in product(("straight", "turn_jump", "divergent"), (False, True, "ciphertext")):
        trials = [groups[trace, mode, i] for i in repeats]
        ratios = [
            r["p95_wait_ms"] / groups[trace, False, r["replicate"]]["p95_wait_ms"] for r in trials
        ]
        estimates = [st.median(rng.choices(ratios, k=len(ratios))) for _ in range(5000)]
        bounds = st.quantiles(estimates, n=40, method="inclusive")
        yield dict(
            trace=trace,
            mode=mode,
            repeats=len(repeats),
            metrics={
                k: interval([r[k] for r in trials])
                for k in (
                    "median_wait_ms",
                    "p95_wait_ms",
                    "users_s",
                    "loopback_tx",
                    "unused_ciphertext_bytes",
                )
            },
            paired_p95_ratio=st.median(ratios),
            bootstrap95=[bounds[0], bounds[-1]],
            upper_within_five_percent=bounds[-1] <= 1.05,
            issuer_totals={
                k: sum(r["issuer_counts"][k] for r in trials) for k in trials[0]["issuer_counts"]
            },
            unviewed=sum(r["unviewed_plaintext_decryptions"] for r in trials),
        )


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        docs = json.load(source)["documents"]
    print(json.dumps({k: list(summarize(v["runs"])) for k, v in docs.items()}, indent=2))
