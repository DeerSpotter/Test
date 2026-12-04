# On-demand user shares

Run the [TCP experiment](gaze-network.md) with the same dependencies and source PDF. Append the flag below to replace the full-page control with on-demand gaze. Omit it to reproduce the earlier comparison.

    python gaze_network.py /usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf --demand > demand.json

The client requests ciphertext and both shares concurrently for each uncached tile. A trusted in-memory issuer generates one independent random pair per user and tile when either share is first requested. Requests reuse that pair. Only ten pairs per user are generated, checked before withdrawal probes. All modes verify decrypted raster hashes.

The initial share payload falls from 16,384 bytes per user for eight pages to 320 bytes across four views. Four provisioning exchanges replace one. Transport overhead and scheduling still matter. First-view latency includes connection setup and any upfront provisioning. Session throughput includes teardown. Each row is one run with 2,048 simulated users. See [raw counters](demand.json).

This measures local TCP with shared-process services, plaintext transport and simulated identities. Both endpoints consult the same issuer and policy. Independent custody, remote latency and production authentication remain untested. The issuer retains pairs until the run ends. Withdrawal blocks future requests and cannot erase earlier disclosures.

| Document | Limit | Mode | TCP MiB | First view median ms | Session p95 ms | Sessions/s |
|---|---:|---|---:|---:|---:|---:|
| drawing | 32 | online_gaze | 35.78 | 10.8 | 39.4 | 1018.1 |
| drawing | 32 | split_gaze | 68.96 | 33.8 | 60.9 | 558.7 |
| drawing | 32 | split_demand | 38.35 | 15.1 | 46.4 | 769.2 |
| drawing | 256 | online_gaze | 36.21 | 96.4 | 262.2 | 972.6 |
| drawing | 256 | split_gaze | 69.89 | 288.0 | 498.6 | 521.7 |
| drawing | 256 | split_demand | 39.43 | 146.7 | 337.9 | 702.3 |
| drawing | 2048 | online_gaze | 37.40 | 1078.3 | 3235.8 | 594.5 |
| drawing | 2048 | split_gaze | 70.78 | 3069.0 | 4751.2 | 400.0 |
| drawing | 2048 | split_demand | 40.79 | 1328.3 | 3401.3 | 547.2 |
| ledger | 32 | online_gaze | 31.54 | 11.6 | 40.4 | 959.6 |
| ledger | 32 | split_gaze | 64.71 | 36.6 | 70.0 | 520.5 |
| ledger | 32 | split_demand | 34.11 | 16.2 | 52.2 | 716.6 |
| ledger | 256 | online_gaze | 32.05 | 107.2 | 286.8 | 911.1 |
| ledger | 256 | split_gaze | 65.67 | 307.1 | 480.7 | 509.0 |
| ledger | 256 | split_demand | 35.20 | 154.5 | 395.5 | 666.0 |
| ledger | 2048 | online_gaze | 33.11 | 1157.9 | 2616.9 | 720.7 |
| ledger | 2048 | split_gaze | 66.50 | 2465.0 | 4129.8 | 455.6 |
| ledger | 2048 | split_demand | 36.54 | 1401.9 | 3312.1 | 565.9 |

At 2,048 concurrent users, on-demand shares reduced TCP traffic by 42–45% and median first-view latency by 43–57% versus upfront provisioning. Ordinary gaze remained fastest. All 368,640 tile checks passed across 18 runs.
