# Document region encryption experiment

Test whether an authorized worker can answer a chart question while receiving only the permitted document regions. This is a boundary test for the PDF region-map concept in the document OCR simulator experiment.

The synthetic document has eight presegmented regions. Five describe a pressure-drop chart and its required context. Three carry protected price, customer, and bank canaries. The full and restricted workers must both answer `Connector A: Pressure drop is 42.7 Pa at air speed 2.0 m/s.` The restricted worker must receive no protected canary values.

## Full-document extraction

Godot reads an SVG region map and sends scripted gaze points to a local Python service. The service selects pressure fields, checks grants, verifies scan readings, performs an AES-GCM round trip and returns the batch. Native PDFs use selectable text. Adaptive gaze keeps Tesseract loaded, reuses identical crops within a document, changes magnification by field type and retries disagreements with RapidOCR and Tesseract.

[Extraction driver](complete_extraction.py) · [Godot client](extraction_client.gd) · [Gaze reader](gaze_scan.py) · [Recorded timings](benchmarks/adaptive-gaze.md)

| Image-only run | Median per document | p95 | Correct / 216 | Withheld | Wrong | Complete / 24 |
|---|---:|---:|---:|---:|---:|---:|
| Original seed, earlier sheet gaze | 457.7 ms | 535.5 ms | 209 | 7 | 0 | 18 |
| Original seed, adaptive | 255.5 ms | 332.2 ms | 216 | 0 | 0 | 24 |
| Fresh seed, sheet gaze | 461.3 ms | 554.1 ms | 209 | 7 | 0 | 17 |
| Fresh seed, adaptive | 252.1 ms | 316.4 ms | 216 | 0 | 0 | 24 |

On the fresh seed, adaptive gaze reduced median latency by **45%**. Across both seeds it returned **432/432** correct measurements. Native extraction took about 3.5–3.8 ms per document. Times run from Godot request to parsed response with the service and models loaded. Each synthetic document has three pages and nine requested fields. Both seeds use the same form family. These results apply to clean generated forms and scripted permissions.

## Reproduce locally

Use Python 3.12, Godot 4 on PATH, Tesseract with English data, and DejaVu Sans for the crop test. From the repository root run

```bash
cd experiments/document-region-encryption
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B run.py --out results/result.json
python -m pip install PyMuPDF==1.26.6 pillow==13.0.0 numpy==2.3.5 rapidocr-onnxruntime==1.4.4 onnxruntime==1.32.0 tesserocr==2.13.0
python complete_extraction.py --seed 718362 --tessdata /usr/share/tesseract-ocr/5/tessdata
python complete_extraction.py --seed 718362 --sheet
python complete_extraction.py --seed 718362 --full-page
```

Adjust the English model directory for your installation. Check the printed reader name. Without an explicit directory, the driver selects adaptive gaze when its dependencies are available and otherwise uses sheet gaze. Repeat with seed 982366 for the original documents.

## Other tests and scripts

| Question | Reproduction and evidence |
|---|---|
| Does the broker enforce grants? | [run.py](run.py) passed 25 local checks including all 256 disclosure subsets, ciphertext/context integrity, cache isolation and revocation. Five of eight fields retained the chart answer while reducing worker input from 1,608 to 979 bytes. |
| Does the map speed up retrieval? | Run [speed_broker.py](speed_broker.py) with a selectable PDF path. The [Godot speed client](speed_client.gd) measured 49 µs per authorized map read versus 48 µs directly. Batching 16 reduced map cost to 22.3 µs per field. [Recorded lookup results](benchmarks/godot-map-speed.json) |
| Can a crop disclose neighboring content? | [test_chart_crop.py](test_chart_crop.py) compares pixels and OCR. [blind_lookup.py](blind_lookup.py) compares native, scanned, tight and padded reads. Use `--recovery --pages 64 --seed 831294` for the format-aware test. |
| What happens when columns or revisions change? | [template_transfer.py](template_transfer.py), [layout_drift.py](layout_drift.py) and [revision_trial.py](revision_trial.py) cover misleading private fields, shifted headings, missing revisions, duplicate revisions and denied access. [Revision results](benchmarks/revision-trial.json) |
| Can both reads agree on an error? | [scan_quality.py](scan_quality.py), [reread_quality.py](reread_quality.py) and [font_compression.py](font_compression.py) test blur, skew, downsampling, fonts and JPEG artifacts. Tesseract twice read 70359 as 70389. RapidOCR recovered the original in the regression replay. |

Run individual Python scripts from the experiment directory. The broker, lookup timing and extraction tests exercise distinct paths. Extraction uses ephemeral keys and a local session. The broker test covers cache behavior and revocation separately.

## Real scanned forms

[Download FUNSD](https://guillaumejaume.github.io/FUNSD/dataset.zip) and keep the archive intact. [deep_compare.py](deep_compare.py) and [adjudicate_fields.py](adjudicate_fields.py) use annotated crop locations. The [Colab notebook](deep_compare.ipynb) pins the original recognition comparison. Run the current branch locally for the later scoring audit.

```bash
python deep_compare.py dataset.zip
python adjudicate_fields.py dataset.zip
python adjudicate_fields.py dataset.zip --split training_data
```

Of 47 shared mismatches on 250 test fields, 45 differed only in spacing around separators. The stricter reread withheld both remaining errors. On 773 additional fields, it released 256 exact matches, 83 spacing-only differences and 21 other annotation mismatches, withholding 413. Some annotations conflict with the visible crop. Preserve punctuation and audit disputed cases before using measurements.

[Per-field CPU results](benchmarks/funsd-cpu.json) · [Both scoring runs](benchmarks/funsd-adjudication.json)

The remaining validation target is blind, full-page extraction on independently labeled real engineering templates, including private-field exposure, incorrect releases and withheld requests.

## Broker-only run

Use Python 3.12 with the pinned cryptography package.

```bash
cd experiments/document-region-encryption
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B run.py --out results/result.json
```

The command prints each successful check, writes a JSON result, and exits unsuccessfully with the real traceback when a check fails. The parent sends the disclosed view to a separate scripted worker through standard input. The result measures bytes disclosed and elapsed time including worker startup.

## Encryption and access

Each region receives a random opaque identifier, a fresh AES-256-GCM key, and a random 96-bit nonce. Each key encrypts once in this experiment. Payloads are padded to 512 bytes before encryption, so ciphertext packets have the same length. The document ID, version, region ID, page, and coordinates are authenticated as associated data. The public package carries only opaque identifiers and encrypted packets. The trusted broker holds keys, context, aliases, and permission grants.

The broker checks every requested region before decrypting the group. The caller supplies a server-issued random bearer token, and the broker resolves its grants. The group must include the chart's unit, series, title, and condition along with its value. A missing permission rejects the whole group. Cache entries belong to a token and exact ciphertext. Permissions are checked on every call, tampered packets cannot use an older cache entry, and the broker commits newly decrypted cache entries only after the entire group succeeds. Revocation removes future access and clears that token's cache.

## Checks

- The full and restricted worker produce the expected answer with matching source context.
- Price, customer, bank, forged-session, and unknown-region requests are denied.
- Missing permission for the unit causes zero partial decryptions. The worker also refuses a chart with incomplete context.
- Modified ciphertext, ciphertext moved between regions, and mismatched document, version, region, page, or coordinates fail authentication.
- Failed group reads leave no partial cache entries. Revoked sessions cannot reuse cached plaintext.
- The public package and supplier-visible view, answer, and cache contain no protected canary strings. Public packets use opaque names and equal padding buckets.

## Local observation

A local smoke run passed all 25 checks. The full view disclosed 8 regions and 1,608 bytes. The restricted view disclosed 5 regions and 979 bytes, a 39.12% reduction. Both returned the correct chart answer. The measured full and restricted times were 79.0 ms and 90.9 ms including worker startup. This small run establishes correctness and reduced input exposure. Repeated measurements on a larger fixture are required for a performance conclusion.

## Scope and trusted boundary

This experiment uses real authenticated encryption with a synthetic fixture, a scripted answer worker, a local session issuer, and manually defined region groups. Those are explicit stand-ins for PDF segmentation, model inference, deployed identity, and automatic dependency selection. The worker shares the host and can read the source file, which contains the synthetic fixture. Its subprocess is an input boundary, not an operating system sandbox. The canary checks inspect the specified exported artifacts and do not establish protection against arbitrary reconstruction or side channels.

The broker and its in-memory keys, policy, and context must be trusted. Region count, ciphertext volume, and access timing remain observable. Revocation affects future requests and server cache, and cannot recall plaintext already released. Binding a version authenticates it but does not provide an external monotonic version authority or prevent rollback by a compromised trusted broker. Production identity, persistent key management, signed evidence and isolation between clients and source storage remain open.

## CI

The path-filtered CPU workflow runs this synthetic experiment, posts the real diagnostic and result to one automatically updated PR comment, preserves the log and JSON, and then enforces the recorded failure status. Run it locally with the same command when CI is unavailable.

## Reference

The implementation follows the library's AES-GCM nonce and associated-data contract. Read the [cryptography authenticated encryption documentation](https://cryptography.io/en/stable/hazmat/primitives/aead/) for those requirements. Security or novelty claims require broader analysis than this fixture provides.
