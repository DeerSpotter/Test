# Predicting the next document view

Run from the experiment directory with the [TCP benchmark prerequisites](gaze-network.md). The [raw results](predict.json) include session latency, throughput, interface and application counters.

    python gaze_network.py /usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf --predict > results.json

Each configuration runs once with 2,048 simulated users and four views each. The paired control uses [on-demand shares](demand.md) and the same 50 ms simulated processing pause between views. The predictor extrapolates the last displacement by one step, stays on the page and skips cached tiles. It has no prediction for the first move. The second path turns vertically and then moves to a reflected coordinate. These are synthetic stress cases.

The client fetches ciphertext and both shares concurrently and decrypts predicted tiles during the pause. A pending prediction finishes before a correction starts. A miss can therefore delay the actual request. The wait metric starts at the scheduled end of each pause and includes event-loop delays. It excludes first-view time. Session time includes all three pauses. TCP counts are Linux loopback transmit deltas.

All tiles are permission checked and verified against source pixels. Speculation can expose authorized plaintext the user never views. Avoid it where access must follow explicit requests. The shared-process test uses simulated identities, plaintext sockets and a common issuer. It cannot establish independent custody, WAN performance or real model behavior.

## Paired measurements

Each pair shows demand → prediction. Unused counts predicted tiles never viewed across all sessions in that row.

| Corpus | Users active up to | Path | Median wait ms | p95 wait ms | TCP MiB | Sessions/s | Unused |
|---|---:|---|---:|---:|---:|---:|---:|
| drawing | 32 | straight | 1.29 → 0.73 | 3.24 → 2.37 | 39.26 → 39.27 | 199.94 → 201.35 | 0 |
| drawing | 32 | turn_jump | 1.35 → 1.30 | 4.25 → 3.90 | 45.82 → 61.63 | 198.67 → 199.23 | 7317 |
| drawing | 2048 | straight | 926.80 → 830.61 | 1164.58 → 958.36 | 40.79 → 40.78 | 350.53 → 419.10 | 0 |
| drawing | 2048 | turn_jump | 718.80 → 1391.36 | 973.37 → 1555.16 | 47.31 → 63.68 | 448.95 → 361.00 | 7317 |
| ledger | 32 | straight | 1.27 → 0.70 | 3.86 → 2.07 | 35.02 → 35.02 | 198.49 → 201.99 | 0 |
| ledger | 32 | turn_jump | 1.32 → 1.30 | 3.54 → 3.45 | 39.86 → 51.87 | 199.66 → 200.13 | 7317 |
| ledger | 2048 | straight | 664.39 → 660.59 | 782.44 → 782.79 | 36.55 → 36.53 | 459.81 → 546.02 | 0 |
| ledger | 2048 | turn_jump | 631.70 → 1215.01 | 917.19 → 1328.53 | 41.37 → 53.93 | 481.08 → 391.41 | 7317 |

Across 16 runs, all 384,988 tile recoveries matched. At 2,048 concurrent sessions prediction raised straight-path throughput by about 19% with zero unused tiles. On changing paths median wait nearly doubled and traffic rose 30–35%. Keep demand as the default. Test ciphertext-only speculation after repeated consistent movement, with foreground requests taking priority.
