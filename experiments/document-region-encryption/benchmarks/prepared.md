# Prepared experiment · awaiting execution

No results have been collected with this revision. Historical runs used different timing and accounting. Keep their JSON as the original record.

## Corrections

The earlier zero speculative release field was assigned by mode. It cannot verify issuer behavior. The stale counter counted attempts even for completed tasks. Neither claim is established by those counters. The earlier plaintext comparison remains a separate observation. The original divergent subset contains 163,840 recoveries across eight configurations. The later repeated experiment changed the branch point.

## New measurement rules

Each issuer counts successful tile share selections before sending the response. A share is early if the simulated user has never requested that tile. The two counters measure separate halves. They measure issuance decisions, not network receipt or independently authenticated human intent. Both must be zero for demand and ciphertext prefetch. Total issuance must reconcile with recovered tiles. Denial probes are excluded.

Foreground storage and share requests run concurrently. Speculative ciphertext uses a separate connection. Stale transfers finish off the foreground path so their traffic and errors remain measurable. Completed and outstanding stale reads are counted separately. This design makes no transport cancellation claim. Session latency ends after the final view. Throughput includes cleanup. Full prediction retains blocking behavior as a historical control. Frame failures now fail the run.

## Manual execution only

Use the [TCP prerequisites](gaze-network.md). Choose a fresh output directory per load. RV_CONCURRENCY defaults to 128. Set it and RV_USERS to 2048 for the high concurrency condition. Set RV_USERS to the total number of sessions per configuration. Use twelve repeats for two randomized blocks containing every mode order once per trace. A partial block is exploratory.

    RV_USERS=128 python gaze_network.py "$PDF" --replicates 12 > fresh.json
    python summarize_trials.py fresh.json > summary.json

The summary reports quartiles of run statistics and a deterministic percentile bootstrap over paired trial ratios. The p95 measures foreground waits after the initial view. Require the upper confidence bound on the median paired p95 ratio to stay at or below 1.05 on both changing paths. Also review unused traffic and issuer counts. Repeated synthetic traces on loopback cannot establish deployment performance.

Next extend to longer recorded traces, independent hosts and authenticated custody. Current experiments do not implement semantic prediction or prove human intent.
