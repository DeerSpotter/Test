**Measurement correction.** Earlier release and cancellation counters cannot establish zero early issuance or successful cancellation. The [revised protocol](prepared.md) awaits execution. Historical tables retain the original counter values.

# Divergent document paths

This adds a branching path workload to the predictive gaze experiment. It checks whether a last-movement predictor remains useful when the next area is chosen from two different branches. Results cover one run per configuration on loopback with 2,048 users. See [predictive study](predict.md) for straight and turn-and-jump baselines.

The path begins with two horizontal views. At the branch, half the users continue horizontally and half turn downward. The predictor extrapolates horizontally. It requests ciphertext and both shares. Three simulated 50 ms processing pauses occur per session. Two prefetched tiles per user were unused.

| Corpus | Concurrent users | Demand median wait ms | Predict median wait ms | Demand p95 ms | Predict p95 ms | Demand MiB | Predict MiB | Demand users/s | Predict users/s | Unused tiles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drawing | 32 | 1.06 | 0.85 | 2.9 | 2.3 | 45.37 | 52.71 | 201 | 203 | 4096 |
| drawing | 2048 | 580.1 | 687.87 | 732.7 | 1145.8 | 46.71 | 54.36 | 533 | 477 | 4096 |
| ledger | 32 | 1.04 | 0.84 | 3.0 | 2.3 | 31.68 | 38.38 | 201 | 203 | 4096 |
| ledger | 2048 | 533.78 | 859.61 | 1008.4 | 1685.8 | 33.01 | 40.05 | 473 | 391 | 4096 |

All 163,840 tile recoveries matched source pixels across the two corpora, two concurrency limits and two methods. Withdrawal and out-of-scope denial checks passed. The earlier failed run is discarded. Its path generator allowed branch positions outside the page bounds. The corrected trace keeps every requested tile inside the page.

At 32 concurrent sessions, median waits were about 0.2 ms lower with prediction, alongside 6.7 MiB more traffic. At 2,048 users, prediction raised median and p95 waits, increased traffic about 16–22%, and reduced throughput. Prediction decrypted 4,096 tiles that were not viewed in each run.

Decision: retain on-demand reads. The prior straight-path result does not extend to divergent tasks. Consider ciphertext-only speculation only after independently validated stable movement, and keep key shares demand-gated. Repeated randomized trials are needed before treating small wait differences as meaningful.

This benchmark uses simulated paths, shares, identities, same-host plaintext TCP and one timing run per condition. It does not represent a learned gaze model or remote deployments.
