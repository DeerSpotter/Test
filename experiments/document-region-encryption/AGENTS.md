# RegionVault agent handoff

These instructions apply to this experiment and its subdirectories. Follow the user's latest scope. Keep unrelated experiments in DeerSpotter/Test untouched.

## Start here

1. Read the current user request. **The standing instruction is preparation only. Leave benchmarks stopped until the user asks to run them.** A request to continue preparation, review code, update documentation or fix tests does not start a performance run. Do not schedule one or trigger a benchmark workflow. Once the user authorizes a run, proceed within that scope without asking again.
2. Check the live PR state, merge status, base, head branch and SHA before editing. Start with [PR 4](https://github.com/DeerSpotter/Test/pull/4). If merged, use the current target branch and a fresh branch for new work. If closed, check for a successor. Preserve concurrent changes. Never force push or merge without authorization.
3. Read [the prepared protocol](benchmarks/prepared.md), [findings](FINDINGS.md), [package guide](REGIONVAULT.md) and the relevant source. The PDF is an earlier snapshot. Check the dates, commit and raw JSON before repeating a claim.
4. Record what exists, what has run and what remains pending. At handoff, revision 99d98b5 prepared new instrumentation and summary tests. Only syntax checks were reported for those changes. Older passing tests do not validate this revision.

## Research objective

Read the [developer invitation](DEVELOPERS.md) for the original design question and a suggested first fixture.

Read [use cases and pilot criteria](USE_CASES.md) before selecting a workload. Treat the catalog as proposed applications. Record the role, requested evidence, prohibited regions and expected abstentions. Keep benchmarks stopped until authorized.

Give a reader the minimum authorized document content needed for its actual task, with enough context to interpret it. Preserve labels, units, signs, conditions, provenance and revision. Treat permission, an explicit request and a prediction as three distinct events.

Keep on-demand retrieval as the default. Godot drives the earlier OCR experiment. The Python TCP harness measures retrieval of prebuilt tiles. RSA distribution is a separate experiment. Never combine percentage gains from different stages into a claimed end-to-end speedup.

## First work when resuming preparation

- Inspect gaze_network.py, summarize_trials.py and tests/test_trial_summary.py. Prioritize missing coverage for issuer accounting, stale transfers, protocol failures and trial completeness. Keep correctness fixtures small and independent of timing.
- Exercise both issuers with an explicit foreground request, an early request, a denied request and withdrawal. Verify the positive control actually registers early issuance on a predictable trace. A counter that always returns zero must fail the control.
- Cover a turn before prediction starts, a turn after two aligned moves, a completed stale transfer and an outstanding stale transfer. Check edges, corners, revisits, partial overlap and movement across pages. Reject invalid coordinates before converting to flat IDs. Never widen grants to make a trace pass.
- Check malformed or incomplete frames, clean shutdown and background task failures. Preserve the original actionable diagnostic. Verify the run fails when a handler fails.
- Check the summarizer rejects missing corpora, duplicate or incomplete pairs, mixed loads, missing issuer fields and unbalanced order. Some checks still require manual review. Document any gaps.
- No monkey patching. Replace faulty logic at its source. Document any test fixtures or stubs and their limits. Never conceal failed runs or relabel historical output.

## Measurement rules

- Demand requests visible tiles only. Full prediction is the comparison that can release shares early. Ciphertext prediction requires two consistent moves. Only encrypted bytes may be fetched speculatively in that mode.
- Count each successful share selection at its issuer against the foreground request history. Report both issuers separately. Never infer issuance from mode. The current check means previously requested in this session. It cannot prove human intent, receipt, freshness or separate custody.
- Reconcile each issuer total with verified tile recoveries under the current one-release-per-tile cache policy. Exclude denial probes. Distinguish early release, eventual nonuse and plaintext exposure. A subsequently viewed tile may still have been released early.
- Keep foreground storage and share requests parallel. Speculation uses a separate socket. Stale work drains at teardown. Report completed and outstanding stale work separately. Claim cancellation only with evidence that work stopped. Count duplicate or late bytes when instrumenting transport.
- Preserve original JSON. The historical zero release field was assigned by mode. Historical cancellation counts included completed requests. The original divergent subset totaled 163,840 recoveries. Later traces branch at a different step. Compare matched runs within one revision.

## Commands for a future authorized run

Run from this directory in a clean Python 3.11+ environment on Linux. Use the KiCad source identified in [the TCP guide](benchmarks/gaze-network.md). Supply PDF as an absolute path. Record its SHA-256, the commit, dependency versions, CPU, memory, descriptor limit, operating system, load, mode order and seed. Keep keys, private input documents and credentials out of Git.

When correctness tests are requested, install the relevant extras and run the small suite separately.

```sh
python -m pip install -e '.[pdf,dev,mcp]'
python -m pytest -q tests
```

Only after benchmark authorization, use a fresh output directory per load. The example below is one load. For the high concurrency condition set both environment values to 2048 and check descriptor capacity first. Preserve stderr on failure and stop before summarizing incomplete output.

```sh
set -eu
: "${PDF:?Set PDF to the source schematic}"
out=$(mktemp -d)
echo "$out"
sha256sum "$PDF" > "$out/source.sha256"
RV_USERS=128 RV_CONCURRENCY=128 python gaze_network.py "$PDF" --replicates 12 > "$out/raw.json"
python summarize_trials.py "$out/raw.json" > "$out/summary.json"
```

Expect two corpora, three traces, three modes and twelve repeats, totaling 216 configurations per load. Verify each group of six repeats uses every mode permutation once per trace. Match by corpus, trace, load and replicate. Report actual concurrency caps and total sessions separately.

## Decision and reporting

- Require exact verified recovery, expected denials, reconciled counts, zero early shares at both issuers and zero unviewed decryptions for demand and ciphertext prediction. Report any failure directly. Never promote a mode with a failed disclosure check.
- Report median, quartiles, foreground p95, first view, throughput, TCP and application bytes, unused ciphertext, unviewed plaintext and stale work. Report uncertainty over paired trials. Avoid treating individual sessions as independent repetitions.
- For ciphertext prediction, require the upper 95% bootstrap bound on the paired p95 ratio to demand to be at most 1.05 on both changing paths for each corpus and load. Passing this tolerance alone does not demonstrate a speedup. Review added traffic and retain demand if evidence is inconclusive.
- State exactly what ran. Distinguish syntax checks, unit tests, measured benchmarks and proposed work. Publish reproducible commands, raw results, limitations and negative findings together when requested. Update the PR description and affected guides. Keep linked reports consistent or label old snapshots.
- Keep CI self-reporting. Publish the first actionable diagnostic in one automatically updated PR comment before failing normally. Preserve full logs and avoid duplicate comments. Do not poll long Actions runs. For private repositories evaluate local or self-hosted alternatives that preserve reporting.

## Subsequent experiments

1. Compare longer recorded paths, sparse lookups, full reads, semantic dependencies and adaptive backoff. Prevent future trace information from reaching predictors.
2. Audit OCR against labeled real fields. Separate exact matches, harmless spacing, critical digit/sign/unit errors and abstentions. Review disagreements against source pixels. Agreement alone cannot establish correctness.
3. Measure authenticated services across independent hosts, including latency, withdrawal and revision changes. Local shared-process tests cannot establish independent custody. Previously disclosed material remains available.
4. Evaluate hierarchical rekeying and post-quantum encapsulation separately. Measure bytes, recipients affected and update time. Avoid claims of stronger RSA, universal logarithmic update cost or novelty without evidence.

At each handoff, leave the current branch, evidence revision, outstanding failures, next authorized action and benchmark authorization status easy to find.

## Lessons from native Creo drawings

Read the [Hub field report](../../github-ideas-review-2026-12-04.md) before transferring RegionVault ideas to native CAD. Its measurements belong to the Hub. Keep them separate from RegionVault benchmarks. The report describes some visual comparison work as planned or in progress.

- Identify the expensive operation first. Native drawings may require sequential decoding before spatial selection is possible. Reuse decoder snapshots during candidate searches. Parallelize independent files and suitable image or scoring operations. Measure hardware transfer costs and compare outputs.
- Equal record bytes can yield different values under different field tables. Default to full decoding for changed sections. Only consider partial replay if input state, outgoing state, offsets and downstream results can be reproduced. Include a case where an early field definition shifts later identifiers.
- Distinguish cold reads, exact repeats and new revisions. Key section caches by content, decoder version and all relevant external decoding inputs. Keep authorization checks current on cache hits. Do not assume document revision reuse from repeat-read timings.
- Track missing sheets, unread dimension slots, table recognition and false field definitions separately from speed. Compare against known answers as well as the previous decoder. Identical output can preserve an existing error.
- For comparisons, load explicitly requested revisions together when authorized. Account separately for any guessed dependencies. Preserve genuine movement as a reported transform. Align for visual difference detection and retain original coordinates.
- Match decoded features across revisions using sheet, view, feature identity, label, units and geometry. Use visual differences to locate discrepancies and flag ambiguous matches. Report changes to values, tolerances, units, formatting and placement separately. Never infer an exact dimension change from a pixel difference alone.

A useful next fixture has three cases. Move an unchanged view, change a tolerance while keeping the nominal value, then renumber decoder fields while preserving the engineering meaning. Require three distinct outcomes. Verify that a restricted viewer can receive an approved title block and BOM without geometry, hidden references or unauthorized cache results.

This is proposed work. The benchmark hold still applies.

## Revision helper status

Read [revision review](REVISION_REVIEW.md) before extending this work. The reviewed comparison, standalone text projection and whole-section cache are opt-in Python helpers with synthetic correctness fixtures. They await runtime validation. The Hub decoder still needs an adapter that captures complete input and output state. Do not infer whole-document equivalence from a selected comparison. The standalone flag governs only the projection helper. Check all other routes before exposing a restricted client.
