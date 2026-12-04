**Measurement correction.** Earlier release and cancellation counters cannot establish zero early issuance or successful cancellation. The [revised protocol](prepared.md) awaits execution. Historical tables retain the original counter values.

# Demand, full prediction and ciphertext only prefetch

This implements the first addendum test. Eight randomized mode orders were run per document. Each repeat used 64 simulated sessions, with a maximum of 64 active clients on loopback, and four views per session. The 50 ms simulated processing pause is shared by all modes. Each document and trace is one cell with eight repeats. Reported latency and throughput are medians across repeats. The p95 column is the median of each run’s foreground wait p95.

Modes: demand fetches requested pixels and shares only when viewed. Full prediction speculatively fetches and decrypts both shares after a movement. Ciphertext only waits for two matching movement vectors, fetches ciphertext in the background, attempts to cancel stale requests on path changes, and requests shares only for the visible tiles. Mode order is shuffled with a fixed seed for reproducibility.

| Corpus | Path | Mode | Median wait ms | Median p95 ms | MiB transferred | Sessions/s | Unused ciphertext B | Legacy estimate | Stale attempts |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| drawing | straight | demand | 2.89 | 8.02 | 1.319 | 310.7 | 0 | 0 | 0 |
| drawing | straight | full prediction | 0.75 | 11.18 | 1.318 | 315.2 | 0 | 2048 | 0 |
| drawing | straight | ciphertext only | 3.32 | 7.29 | 1.319 | 311.3 | 0 | 0 | 0 |
| drawing | divergent | demand | 3.63 | 9.89 | 1.409 | 302.5 | 0 | 0 | 0 |
| drawing | divergent | full prediction | 0.96 | 11.81 | 1.471 | 314.0 | 44505 | 2048 | 0 |
| drawing | divergent | ciphertext only | 3.56 | 7.80 | 1.457 | 306.4 | 44505 | 0 | 256 |
| ledger | straight | demand | 3.42 | 9.70 | 1.092 | 301.2 | 0 | 0 | 0 |
| ledger | straight | full prediction | 0.74 | 12.81 | 1.092 | 312.7 | 0 | 2048 | 0 |
| ledger | straight | ciphertext only | 3.95 | 8.36 | 1.092 | 298.8 | 0 | 0 | 0 |
| ledger | divergent | demand | 3.84 | 9.71 | 1.093 | 307.2 | 0 | 0 | 0 |
| ledger | divergent | full prediction | 1.21 | 12.96 | 1.197 | 305.6 | 88330 | 2048 | 0 |
| ledger | divergent | ciphertext only | 4.06 | 8.09 | 1.183 | 304.7 | 88330 | 0 | 256 |

Every recovered tile was checked against source raster hashes across all runs. Every run checked out-of-scope denial and post-withdrawal denial. Ciphertext only recorded no unviewed plaintext. Early share issuance was not independently counted. A changing direction caused 256 stale fetch cancellation attempts in each set of eight 64-user runs.

Straight paths: ciphertext only did not improve median latency over demand. Its p95 improved, with nearly identical traffic. Full prediction lowered median wait but had worse p95 and released keys early.

Divergent paths: ciphertext only improved the median wait slightly for the drawing and was essentially even on the ledger. Its p95 was lower in both. Traffic rose about 3% on the drawing and 8% on the ledger. Full prediction speculatively released keys and decrypted content users did not view.

This is a small single-host experiment. Eight mode orders were randomized, but each cell still uses the same deterministic trace, one source per corpus and shared event loop. Percentile differences at millisecond scale need independent-host tests and more users. The experiment does not establish mTLS, privilege separation, production authorization or real OCR performance.

Reproduce from this directory:

    RV_USERS=64 python gaze_network.py /path/to/STM32H7XX_M_schematics.pdf --replicates 8 > benchmarks/predictive-divergent.json

The run requires Python dependencies from the prior TCP benchmark. The user supplied an addendum proposing this exact three-mode comparison and randomized repetitions.
