#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Standalone specialist evaluation; no model weights are changed.

Response-length and first-token KL metrics adapted from Heretic
(Philipp Emanuel Weidmann and contributors, 2025-2026, AGPL-3.0-or-later).
See upstream/ and README.md for exact source snapshots and license.
"""
import argparse
import json
import math
import statistics
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler


def read_jsonl(path):
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("row must be an object")
                rows.append(row)
            except ValueError as exc:
                raise ValueError(f"{path}:{number}: {exc}") from exc
    if not rows:
        raise ValueError(f"{path}: empty dataset")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: duplicate case IDs")
    return rows


def log_softmax(values):
    if not values or not all(math.isfinite(v) for v in values):
        raise ValueError("logits must be nonempty and finite")
    maximum = max(values)
    normalizer = math.log(sum(math.exp(v - maximum) for v in values))
    return [(v - maximum) - normalizer for v in values]


def first_token_kl(baseline, candidate):
    """KL(baseline || candidate); arrays must use identical vocabulary order."""
    if len(baseline) != len(candidate):
        raise ValueError("logit vocabulary lengths differ")
    p, q = log_softmax(baseline), log_softmax(candidate)
    return max(0.0, sum(math.exp(a) * (a - b) for a, b in zip(p, q)))


def match(case, response):
    kind = case["kind"]
    if kind == "exact":
        return response.strip() == case["expected"]
    if kind == "json":
        try:
            actual = json.loads(response)
        except json.JSONDecodeError:
            return False
        # Preserve JSON type distinctions, including bool versus integer.
        canonical = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"))
        return canonical(actual) == canonical(case["expected"])
    raise ValueError(f"unsupported kind: {kind}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect rejected: evaluation must remain local")


def local_generate(url, model, case, max_tokens, temperature, timeout):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https")
            or parsed.hostname not in ("localhost", "127.0.0.1", "::1")
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError("use an explicit loopback HTTP(S) endpoint")
    if not parsed.path.endswith("/chat/completions"):
        raise ValueError("endpoint must end in /chat/completions")
    messages = [{"role": "system", "content": case.get("system", "Return the requested answer only.")},
                {"role": "user", "content": case["prompt"]}]
    data = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens,
                       "temperature": temperature, "stream": False}).encode()
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    start = time.perf_counter()
    with opener.open(request, timeout=timeout) as reply:
        result = json.load(reply)
    elapsed = time.perf_counter() - start
    response = result["choices"][0]["message"]["content"]
    if not isinstance(response, str):
        raise ValueError("endpoint did not return text; use JSON text for structured tool-call cases")
    return {"id": case["id"], "response": response, "latency_s": elapsed,
            "completion_tokens": result.get("usage", {}).get("completion_tokens")}


def evaluate(cases, responses):
    by_id = {r["id"]: r for r in responses}
    if set(by_id) != {c["id"] for c in cases}:
        raise ValueError("response IDs must match case IDs exactly")
    details = []
    for c in cases:
        r = by_id[c["id"]]
        output = r["response"]
        if not isinstance(output, str):
            raise ValueError(f"{c['id']}: response must be text")
        details.append({"id": c["id"], "specialist": c["specialist"],
                        "correct": match(c, output), "characters": len(output.strip()),
                        "latency_s": r.get("latency_s"),
                        "completion_tokens": r.get("completion_tokens")})
    def summary(items):
        correct = [r for r in items if r["correct"]]
        latencies = [r["latency_s"] for r in items if r["latency_s"] is not None]
        tokens = [r["completion_tokens"] for r in correct if r["completion_tokens"] is not None]
        return {"cases": len(items), "correct": len(correct), "accuracy": len(correct)/len(items),
                "mean_chars_correct": statistics.mean(r["characters"] for r in correct) if correct else None,
                "mean_tokens_correct": statistics.mean(tokens) if tokens else None,
                "median_latency_s": statistics.median(latencies) if latencies else None}
    return {"overall": summary(details), "by_specialist": {
        name: summary([r for r in details if r["specialist"] == name])
        for name in sorted({r["specialist"] for r in details})}, "details": details}


def compare(cases, baseline, candidate):
    a, b = evaluate(cases, baseline), evaluate(cases, candidate)
    regressions = [x["id"] for x, y in zip(a["details"], b["details"])
                   if x["correct"] and not y["correct"]]
    # Compare efficiency only on the identical cases answered correctly by both.
    pairs = [(x, y) for x, y in zip(a["details"], b["details"]) if x["correct"] and y["correct"]]
    drift = []
    by_id = {r["id"]: r for r in candidate}
    for row in baseline:
        other = by_id[row["id"]]
        if "logits" in row or "logits" in other:
            if "logits" not in row or "logits" not in other:
                raise ValueError(f"{row['id']}: both runs must provide logits")
            if not row.get("vocabulary_id") or row["vocabulary_id"] != other.get("vocabulary_id"):
                raise ValueError(f"{row['id']}: matching vocabulary_id required for KL")
            drift.append(first_token_kl(row["logits"], other["logits"]))
    return {"baseline": a, "candidate": b, "regressions": regressions,
            "no_case_regressions": not regressions,
            "paired_correct_cases": len(pairs),
            "paired_mean_chars_saved": statistics.mean(x["characters"] - y["characters"] for x, y in pairs) if pairs else None,
            "first_token_kl_mean": statistics.mean(drift) if drift else None,
            "kl_cases": len(drift)}


def write_jsonl(path, rows):
    with Path(path).open("x", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("cases")
    run.add_argument("output")
    run.add_argument("--endpoint", required=True)
    run.add_argument("--model", required=True)
    run.add_argument("--max-tokens", type=int, default=256)
    run.add_argument("--temperature", type=float, default=0)
    run.add_argument("--timeout", type=float, default=120)
    score = sub.add_parser("score")
    score.add_argument("cases")
    score.add_argument("responses")
    comp = sub.add_parser("compare")
    comp.add_argument("cases")
    comp.add_argument("baseline")
    comp.add_argument("candidate")
    args = parser.parse_args()
    cases = read_jsonl(args.cases)
    if args.command == "run":
        if Path(args.output).exists():
            raise FileExistsError(args.output)
        rows = [local_generate(args.endpoint, args.model, c, args.max_tokens,
                               args.temperature, args.timeout) for c in cases]
        write_jsonl(args.output, rows)
        print(json.dumps(evaluate(cases, rows), indent=2))
    elif args.command == "score":
        print(json.dumps(evaluate(cases, read_jsonl(args.responses)), indent=2))
    else:
        report = compare(cases, read_jsonl(args.baseline), read_jsonl(args.candidate))
        print(json.dumps(report, indent=2))
        if not report["no_case_regressions"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
