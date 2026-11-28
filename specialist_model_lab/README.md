# Specialist model evaluation lab

Independent, local-first evaluation tools for engineering specialists. No company data or credentials are included. This repository is public; keep real engineering datasets and generated responses outside it.

## Extracted components

The following files are unchanged reference snapshots from the archived [Heretic repository](https://github.com/p-e-w/heretic), under `upstream/` with the upstream AGPL-3.0 license and copyright headers. They require the rest of Heretic and its dependencies; they are not standalone modules or stubs.

| Component | Purpose | Upstream blob SHA |
|---|---|---|
| scorer.py | Scorer and baseline interface | b3a2772fb0a404ac7dd4645faf3a5405f003d830 |
| response_length.py | Mean output length with short-output penalty | 5dd85532ec8ababf216fd4c281acc4bd7ec68f32 |
| kl_divergence.py | First-token KL divergence relative to baseline | b68dacb79b635796e25aaab6e5387934f1453790 |
| benchmark_score.py | lm-eval benchmark adapter | 8232ecbc938e9c099c94ac2fee3ef7312d50b7e0 |

## Standalone tools

`evaluate.py` is a Python 3.10+ standard-library adaptation and engineering-specific evaluation harness. It does not import Heretic or mutate model weights. It can compare local model versions, prompt configurations, decoding settings, or separately trained candidates. Unlike pure length minimization, efficiency is measured only on correct responses, and pairwise comparisons use the same correctly answered cases. First-token KL is optional, requires same vocabulary order and explicit vocabulary ID, and is not a substitute for task correctness. The benchmark-score adapter is provided as upstream reference only.

### Run locally

Start an OpenAI-compatible local inference server with your actual model. From this directory:

```sh
python evaluate.py run examples.jsonl /tmp/baseline.jsonl --endpoint http://127.0.0.1:8000/v1/chat/completions --model YOUR_LOCAL_MODEL
python evaluate.py run examples.jsonl /tmp/candidate.jsonl --endpoint http://127.0.0.1:8000/v1/chat/completions --model YOUR_CANDIDATE_MODEL
python evaluate.py compare examples.jsonl /tmp/baseline.jsonl /tmp/candidate.jsonl
```

Choose paths outside the repository (on Windows, use a local temp directory instead of /tmp). Output files must not exist. HTTP errors and malformed results are raised normally. The comparison prints the report before exiting nonzero when any previously correct case regresses. No hosted CI or GPU jobs are added; local execution avoids Actions costs. This is an evaluation tool, not production release approval.

Offline scoring accepts JSONL records with id and response. Optional latency_s, completion_tokens, logits and vocabulary_id can be provided by your inference harness. The local API runner does not request logits or execute any actual tool calls. Tool-selection cases are evaluated as JSON text only. The supplied cases are synthetic examples, not validated engineering benchmarks.

## Next experiment

Use separate development and held-out evaluation datasets for each specialist. Establish the baseline, compare candidates on identical source snapshots, and record correctness, latency, output size, regressions and optional model drift. For model changes, use a separately reviewed training or configuration process; no refusal-removal workflows, default Heretic configurations, weight-ablation code, monkey patching, or production write integrations are included. Exact local model IDs and supported inference API remain to be confirmed.

License: the adapted evaluator and upstream extracts use AGPL-3.0-or-later (see upstream/LICENSE). Review licensing before any corporate integration. No private files are necessary to run this lab.
