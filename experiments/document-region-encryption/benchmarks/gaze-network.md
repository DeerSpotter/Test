# RegionVault experiment 4 · split keys and gaze retrieval

## Measured results

Each row covers 2,048 sessions. TCP MiB is the loopback transmit counter delta. App MiB includes provisioning. Latencies cover an entire four-view session.

| Corpus | Limit | Method | TCP MiB | App MiB | Sessions/s | Median ms | p95 ms |
|---|---:|---|---:|---:|---:|---:|---:|
| drawing | 32 | online_gaze | 35.78 | 32.26 | 990.8 | 26.7 | 41.0 |
| drawing | 32 | split_gaze | 68.96 | 64.28 | 519.2 | 54.6 | 72.7 |
| drawing | 32 | split_page | 187.22 | 183.02 | 227.1 | 87.2 | 134.1 |
| drawing | 256 | online_gaze | 36.49 | 32.26 | 870.4 | 259.3 | 285.6 |
| drawing | 256 | split_gaze | 70.06 | 64.28 | 472.6 | 479.4 | 527.1 |
| drawing | 256 | split_page | 211.43 | 183.02 | 222.2 | 666.5 | 1124.9 |
| drawing | 2048 | online_gaze | 37.40 | 32.26 | 653.2 | 2805.9 | 2900.4 |
| drawing | 2048 | split_gaze | 70.78 | 64.28 | 469.2 | 3937.9 | 4011.6 |
| drawing | 2048 | split_page | 211.82 | 183.02 | 214.0 | 5892.7 | 8848.4 |
| ledger | 32 | online_gaze | 31.54 | 28.02 | 1052.8 | 25.8 | 37.7 |
| ledger | 32 | split_gaze | 64.73 | 60.04 | 491.2 | 54.5 | 87.3 |
| ledger | 32 | split_page | 215.13 | 209.97 | 224.7 | 89.5 | 136.8 |
| ledger | 256 | online_gaze | 32.08 | 28.02 | 850.8 | 257.9 | 340.6 |
| ledger | 256 | split_gaze | 65.70 | 60.04 | 498.7 | 463.4 | 484.5 |
| ledger | 256 | split_page | 259.10 | 209.97 | 236.4 | 680.7 | 1041.4 |
| ledger | 2048 | online_gaze | 33.16 | 28.02 | 801.0 | 2271.8 | 2358.7 |
| ledger | 2048 | split_gaze | 66.54 | 60.04 | 435.0 | 4147.3 | 4326.4 |
| ledger | 2048 | split_page | 259.45 | 209.97 | 194.6 | 6755.5 | 9812.5 |

Across 36,864 sessions, all 1,032,192 tile recoveries matched. Each split run sends 32 MiB of user share material plus framing. Both gaze modes request the same ciphertext and the same number of authority bytes. The extra provisioning traffic buys a second required input. Selective reading explains the savings against page retrieval.

Next test a bounded provisioning window and compare repeated sessions with fresh enrollment. Measure time to first view separately. Repeat across independent hosts with authenticated transport and realistic latency before making deployment claims.

## Four ideas

1. Spatial encryption groups nearby fields with matching grants. The [RSA experiment](spatial-rsa.md) measured key distribution separately.
2. Visual shares reconstruct a picture by alignment. Pixel expansion and contrast matter for this approach. It remains a proposal.
3. Binary shares divide a random tile key between two holders. Reconstruction uses XOR and preserves the original raster exactly.
4. Combine binary shares with a moving viewport. Fetch the missing encrypted tiles and complementary shares in parallel, then reuse overlaps locally. This experiment tests that combination.

## Design and controls

Each tile has a fresh AES-256-GCM key. The authenticated context includes corpus type and tile index. A trusted provisioning endpoint generates independent random user shares for 512 permitted tiles and retains complementary shares for the authority. The client combines shares only for requested tiles. There is no RSA operation in this isolated read experiment.

* Online gaze returns complete keys through the same authority interface. This controls for online access and isolates splitting costs.
* Split gaze provisions shares, then reads four overlapping 2×2 views, fetching ten distinct tiles.
* Split page uses identical provisioning and fetches all 64 tiles of the viewed page once. Later views hit cache. This controls for splitting and isolates selective reads.

The deterministic gaze trace moves right by one tile per step. It adapts requests to cache contents. There is no learned attention model, OCR accuracy test or Godot runtime. Recovery compares SHA-256 of each decrypted, decompressed tile against the source raster.

## Workload

Two generated 192-page PDFs use repeated KiCad schematic pages with sheet labels and a synthetic dense numeric ledger. Each yields 192 MiB grayscale before compression, divided into 12,288 tiles. Repetition limits generalization. Each run reuses the same 2,048 simulated identities with eight-page grants. Concurrency is capped at 32, 256 or 2,048 sessions. These are closed-loop clients sharing one Python event loop with the servers.

TCP runs over Linux loopback. Interface transmit counters include protocol overhead and can include unrelated traffic or miss late teardown packets. Application counters count framed requests and replies, excluding one close marker per connection. Session timings include connections, provisioning, reads and verification, excluding admission queue time and teardown. Throughput includes teardown. PDF generation, rasterization and encryption precede timing. Each configuration runs once. Scheduling and host contention affect timings.

## Trust boundaries

This is an isolated performance harness. Endpoints share memory and the provisioner sees complete keys. Numeric identities are simulated, sockets are plaintext and the process holds all test material. Never expose this server or use confidential inputs. Separate processes, authenticated encrypted channels, independent custody, document/version binding and lifecycle controls are prerequisites for deployment. Tile requests reveal access patterns.

After each run the harness checks an out-of-scope denial and an allowed request followed by denial after withdrawal. Previously delivered shares, keys and pixels remain usable. These checks do not demonstrate secure authentication or independent custody.

## Reproduce on Linux

From the experiment directory with Python 3.11+ and sufficient file descriptors (tested with 16384), install the PDF extra and supply the KiCad source matching the hash in [raw results](gaze-network.json).

```sh
python -m pip install -e '.[pdf]'
python gaze_network.py /usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf > results.json
```

The script exits on verification failure. Keys are ephemeral. No generated PDF or secret is committed.
