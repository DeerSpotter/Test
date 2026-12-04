**Measurement correction.** Earlier release and cancellation counters cannot establish zero early issuance or successful cancellation. The [revised protocol](benchmarks/prepared.md) awaits execution. Historical tables retain the original counter values.

# RegionVault research findings

December 4, 2026 · Development preview · Evidence through commit 58988b7

## 1. Summary and decision

The original idea was to let a simulated reader look only where a document contains useful information. The strongest result came from applying that same rule to computation, network transfers and key delivery. A small moving window can avoid substantial work when the task needs only part of a page.

**Recommended default.** Read native text where available. For image-only fields, use targeted OCR with verification and abstention. Retrieve encrypted regions on demand. Use split shares when a second authorization decision is required and independently enforceable. Keep speculative decryption disabled by default.

| Research question | Finding |
|---|---|
| Does the map itself accelerate lookup? | Direct and mapped reads were nearly tied. Batching helped. |
| Can selective OCR improve speed? | Median time fell 45% on a fresh synthetic seed. Real scans remain harder. |
| Can spatial grouping improve RSA workflows? | Estimated query overhead fell 19–22% against tuned document order. |
| Can gaze reduce transfer? | Split gaze used 63–75% fewer TCP bytes than split whole-page retrieval. |
| Can we remove upfront share costs? | Ten shares replaced 512. Total traffic fell 42–45% at peak concurrency. |
| Should we predict every move? | Straight paths benefited. Wrong predictions delayed reads and exposed unused pixels. |

### Evidence boundary

The OCR, archive, RSA and network experiments measure different stages. Their percentage gains cannot be multiplied into an end-to-end speedup. The later network harness runs in Python without Godot, OCR or RSA in its timed path. No production deployment or independent security review is claimed.

Across 52 network configurations, 106,496 sessions produced 1,785,820 successful pixel comparisons and 104 expected denial checks. Identities and content repeat. These counts measure execution and recovery, not independent users or recognition accuracy.

## 2. From simulated vision to document extraction

The proposed pipeline was to identify dispensable graphics, convert a PDF into a compact SVG or SVGZ map, translate coordinates, then queue regions for a simulated reader. Godot exercised scripted gaze against a Python service. Coordinates locate content. A label for every pixel adds bookkeeping. The tested implementations use field bounds or indexed tiles.

A vector map can guide sampling without choosing one global rendering resolution. Image recognition still depends on available detail, crop boundaries and magnification. The experiments establish no universal SVG compression ratio, lossless graphic-removal rule or simulation-based GPU speedup. Preserve the original when chart geometry or surrounding context matters.

### Extraction results

Each synthetic document had three pages and nine requested measurements. Timings cover a warm Godot request through the parsed response. Adaptive reading reuses identical crops, keeps recognition loaded, varies magnification and retries disagreements.

| Seed and reader | Median ms | p95 ms | Correct / 216 | Complete / 24 |
|---|---:|---:|---:|---:|
| Original sheet | 457.7 | 535.5 | 209 | 18 |
| Original adaptive | 255.5 | 332.2 | 216 | 24 |
| Fresh sheet | 461.3 | 554.1 | 209 | 17 |
| Fresh adaptive | 252.1 | 316.4 | 216 | 24 |

Both sheet runs withheld seven readings and released no incorrect values. Adaptive returned 432/432 across two seeds of one form family. Native extraction took roughly 3.5–3.8 ms per document. These were requested measurements, not every visual element.

### Where recognition failed

Two Tesseract reads agreed on 70389 when the source was 70359. RapidOCR recovered that example. Agreement alone is insufficient. On 250 annotated FUNSD crops, 45 of 47 shared mismatches involved separator spacing. A stricter reread withheld the remaining two.

On 773 additional annotated fields, 256 matched exactly, 83 differed only in spacing, 21 had other discrepancies and 413 were withheld. Some labels were disputed. Known crop locations simplify the task. Preserve punctuation, report withheld values and independently review ambiguous measurements. See the [extraction evidence](README.md).

## 3. Access control, persistence and RSA

### What the broker demonstrated

The original fixture exercised 256 disclosure subsets. Five of eight fields preserved the chart answer while reducing worker input from 1,608 to 979 bytes. The map read took 49 microseconds versus 48 directly. Batching 16 reduced mapped cost to 22.3 microseconds per field.

A fresh process reopened encrypted records after import. On 2,879 schematic words, v2 reduced median archive size from 1,323,008 to 491,520 bytes across three imports per format. Coordinates and text matched. The archive contains extracted fields. Graphics remain in the PDF. Smaller padding buckets reveal finer length ranges.

The [package guide](REGIONVAULT.md) covers the CLI, migration, reviewed dependency groups and MCP grants. Review aliases, neighboring fields and dependencies before release. Encryption cannot correct a mistaken grant or guarantee prompt-injection immunity.

### Key distribution experiment

RSA-3072 OAEP protected keys. AES-256-GCM protected individual fields. Three recipients had synthetic grants. The benchmark tuned group capacity on 32 request centers and evaluated 32 other centers. Each query requested 16 nearby authorized fields. Neighborhoods could overlap.

| Method | Ordered bytes | Shuffled bytes | Ordered cold ms |
|---|---:|---:|---:|
| Individual wraps | 6,208 | 6,208 | 13.425 |
| Whole recipient bundle | 63,052 | 63,052 | 0.965 |
| Permission groups in PDF order | 8,792 | 9,746 | 0.824 |
| Spatial permission groups | 6,830 | 7,874 | 0.847 |
| Signed spatial proofs | 13,390 | 14,434 | 1.015 |

Bytes are modeled key and proof overhead excluding common content and transport. Individual wraps minimized bytes but required 6,628 wraps across recipients. All bundled designs used three. Spatial grouping reduced transfer within equal permissions. Cached unsigned reads converged near 25–32 microseconds.

One ordered grant edit changed an estimated 6,237 spatial bytes versus 167,205 bundle bytes. Signed Merkle proofs add membership verification under a trusted public key. Freshness and source interpretation remain separate concerns. See [RSA methods and raw data](benchmarks/spatial-rsa.md).

## 4. Visual shares and measured TCP transfers

The transparency demonstration suggested dividing information between two holders. Physical overlays remained a concept. The machine experiment split a random tile key into a random pad and its XOR complement. Recombining both restores the key. Authenticated decryption then recovers the compressed raster.

The client requests a 2-by-2 window, caches overlap and retrieves missing ciphertext and shares. Four straight views touch ten distinct tiles. The full-page control loads all 64 tiles once. Every user has an eight-page grant covering 512 tiles.

### Workload and controls

Two generated 192-page PDFs repeat a KiCad drawing source or contain synthetic numeric rows. The PDFs themselves are small, about 0.41 and 0.66 MB. Each expands to 192 MiB of grayscale, divided into 12,288 tiles. This tests large raster workloads with repeated structure.

Linux loopback counters measure real TCP traffic including protocol overhead. Application counters separately track framed requests and replies. Clients and services share one event loop. No WAN latency, TLS, independent servers or production authentication were measured. Session latency excludes admission queue time. Timed reads exclude PDF creation, rendering and initial content encryption.

### At 2,048 concurrent simulated sessions

| Study and method | Drawing MiB | Ledger MiB |
|---|---:|---:|
| Initial split whole page | 211.82 | 259.45 |
| Initial split gaze | 70.78 | 66.54 |
| Follow-up upfront split gaze | 70.78 | 66.50 |
| Follow-up on-demand split gaze | 40.79 | 36.54 |
| Follow-up ordinary online gaze | 37.40 | 33.11 |

Upfront provisioning sent 16,384 user-share bytes per session. On-demand delivery sent 320 across four exchanges, a 98.05% reduction in that component. Total traffic remained about 9–10% above ordinary gaze. Median first-view time fell from 3.07 to 1.33 seconds on drawings and 2.47 to 1.40 seconds on ledgers.

On-demand split throughput reached 547 and 566 sessions/s versus 595 and 721 for ordinary gaze. Use the simpler online path when a second holder serves no policy purpose. See [initial TCP study](benchmarks/gaze-network.md) and [on-demand study](benchmarks/demand.md).

## 5. Predictive gaze and the cost of mistakes

The predictor continues the last movement by one step within the page. While the model is simulated as busy for 50 ms, the client retrieves ciphertext and both shares and decrypts predicted tiles. It waits for outstanding speculation before correcting a miss. The paired control uses the same pause.

Wait begins at the scheduled end of that pause, including event-loop delay. First-view time is excluded. Throughput includes all three pauses. Each row compares demand with prediction at 2,048 concurrent sessions.

| Workload | Median wait ms | p95 wait ms | Sessions/s |
|---|---:|---:|---:|
| Drawing straight | 927 to 831 | 1,165 to 958 | 351 to 419 |
| Ledger straight | 664 to 661 | 782 to 783 | 460 to 546 |
| Drawing turn and jump | 719 to 1,391 | 973 to 1,555 | 449 to 361 |
| Ledger turn and jump | 632 to 1,215 | 917 to 1,329 | 481 to 391 |

### When prediction worked

Straight paths increased throughput about 19% at peak concurrency without fetching unused tiles. Drawing median wait improved 10%. Ledger median wait improved less than 1%. At 32 concurrent users, median straight-path waits fell about 44%, saving roughly half a millisecond. Throughput barely changed at that load.

### When prediction failed

At peak concurrency, changing direction nearly doubled median wait and raised traffic about 30–35%. Each changing-path configuration decrypted 7,317 authorized tiles that nobody viewed in the corresponding sessions. These reads matter even if bandwidth is inexpensive.

A correct permission check answers whether a user may read a tile. It does not establish that the user asked to see it. Where disclosure must follow explicit intent, prefetching both shares violates that design goal.

### Decision

Keep on-demand retrieval as the default. Test speculative ciphertext alone after repeated consistent moves. Defer both shares until an actual request. Give foreground reads priority and discard stale predictions. This alternative remains unmeasured. See [all paired results](benchmarks/predict.md).

## 6. Security, novelty and the next decision

### What the tests establish

The network harness compared each recovered tile digest with the original raster. Every configuration checked one out-of-grant denial and one denial after withdrawal. Nine local regression tests passed in the latest implementation run. Historical broker and package tests cover different revisions. No hosted CI outcome is inferred.

The results support selective processing and lower distribution overhead. They do not demonstrate stronger RSA, quantum resistance, a new cipher, patent novelty or independently enforced dual control. The research contribution worth investigating is how spatial access, disclosure policy and scheduling interact under measured workloads.

### What remains exposed

The prototype issuer sees full keys and retains complementary material. Both endpoints use the same simulated identity and policy. Sockets carry plaintext protocol messages. Splitting shares in this arrangement does not protect against compromise of the common issuer. Keep the harness isolated and use synthetic inputs.

Withdrawal can block future responses. It cannot recall released keys, pixels, screenshots or prior copies. Access timing, coordinates, lengths and neighboring content can disclose information. The network fixture binds corpus kind and tile index. Deployment needs explicit document and revision binding, authenticated identities, independent custody, protected transport, cache expiry and auditable release decisions.

### Next experiments in priority order

1. Compare demand, current prediction and ciphertext-only prediction. Randomize run order, repeat trials and report uncertainty. Count unused bytes, unnecessary key releases and foreground p95. Require zero speculative key releases for the proposed policy.
2. Separate the issuer, user and authorization service across hosts. Measure authenticated transport under varied latency, bandwidth and revocation timing. Track memory, CPU, queue delay and time to first useful result.
3. Test blind full-page recognition on independently labeled engineering documents. Score exact values, units, wrong releases, abstentions and neighboring disclosures. Include sparse searches and complete-document reads.
4. Compare alternatives on real access traces before enabling prediction. Prefer demand whenever tail latency, unnecessary disclosure or transfer cost worsens.

### Reproduction

Use the linked study guides for dependencies, source hashes, commands and raw JSON. Run the network driver separately in default, --demand and --predict modes. Compare within each study. Configurations were timed once, so small differences may reflect scheduling. No single run combines all subsystems.


## 7. Divergent tasks

A new branching workload tested the earlier prediction result. The trace begins with two horizontal views, then half of users turn down while the other half continue horizontally. The predictor extrapolates the initial direction.

At 32 concurrent users, the median wait fell by about 0.2 ms, with 6.7 MiB more traffic. At 2,048 concurrent users, median and p95 waits increased, traffic rose 16–22%, and throughput fell. Each predictive run decrypted two tiles per user that were never viewed. This supports demand retrieval for branching work. Keep any future prediction conservative and key shares demand gated.

The first run failed because the generated path could leave its page bounds. It was discarded. The corrected trace stayed in bounds. Eight configurations passed tile and denial checks. Results are single-run synthetic loopback measurements. See [full results](benchmarks/divergent.md).


## 8. Ciphertext only prediction and addendum review

The user supplied a design addendum proposing randomized demand, full prediction and ciphertext only comparisons. Eight randomized order repetitions per trace and corpus were run with 64 synthetic sessions. Ciphertext only waited for two matching movement vectors, fetched ciphertext without shares, and attempted to cancel stale requests on turns. No unviewed plaintext was recorded in that mode. Early share issuance was not measured. The nine existing regression tests passed.

At this scale ciphertext only did not improve median wait over demand on straight paths. Median p95 was lower in the tested cells, but each cell is small and same host. On branching paths, p95 improved in these runs while traffic increased roughly 3% on drawings and 8% on the ledger. Avoid claiming a general speedup. See [eight randomized trials](benchmarks/predictive-divergent.md).

The proposed two tier OCR audit remains pending because the FUNSD archive is not present locally. Whitespace normalization must preserve digit, sign and unit differences, and OCR engine agreement is not ground truth. A third engine can also share errors. Fail closed on critical readings until checked against labeled samples.

The addendum’s privilege separation is directionally useful. Same host sockets do not establish split custody. Validate OS identities, protected IPC, authenticated peers, request scoping and revocation. Do not describe container separation as protection from a compromised host.

An LKH may reduce some rekey work under a suitable membership model, but O(log N) tree depth alone does not prove logarithmic revocation cost for arbitrary spatial grants. Measure recipients rekeyed, bytes, tree state and update time, then test revocation against all old keys. ML-KEM is a separate key encapsulation choice and requires an interoperable protocol design; it does not itself fix the tree or access policy.
