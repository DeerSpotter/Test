# Document region encryption experiment

Test whether an authorized worker can answer a chart question while receiving only the permitted document regions. This is a boundary test for the PDF region-map concept in the document OCR simulator experiment.

The synthetic document has eight presegmented regions. Five describe a pressure-drop chart and its required context. Three carry protected price, customer, and bank canaries. The full and restricted workers must both answer `Connector A: Pressure drop is 42.7 Pa at air speed 2.0 m/s.` The restricted worker must receive no protected canary values.

## Run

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

A local smoke run passed all 23 checks. The full view disclosed 8 regions and 1,608 bytes. The restricted view disclosed 5 regions and 979 bytes, a 39.12% reduction. Both returned the correct chart answer. The measured full and restricted times were 79.0 ms and 90.9 ms including worker startup. This small run establishes correctness and reduced input exposure. Repeated measurements on a larger fixture are required for a performance conclusion.

## Scope and trusted boundary

This experiment uses real authenticated encryption with a synthetic fixture, a scripted answer worker, a local session issuer, and manually defined region groups. Those are explicit stand-ins for PDF segmentation, model inference, deployed identity, and automatic dependency selection. The worker shares the host and can read the source file, which contains the synthetic fixture. Its subprocess is an input boundary, not an operating system sandbox. The canary checks inspect the specified exported artifacts and do not establish protection against arbitrary reconstruction or side channels.

The broker and its in-memory keys, policy, and context must be trusted. Region count, ciphertext volume, and access timing remain observable. Revocation affects future requests and server cache, and cannot recall plaintext already released. Binding a version authenticates it but does not provide an external monotonic version authority or prevent rollback by a compromised trusted broker. Independently verifiable evidence signatures, real authentication, OCR crops, thumbnails, embeddings, a live model, Godot integration, and deployment isolation require separate integration tests.

## Next integration test

Place the broker between Godot's gaze queue and the OCR worker from `experiments/document-ocr-simulator` when that experiment is available. Label the allowed regions on an unseen synthetic or authorized PDF, keep complete chart context in one permission group, and request actual cropped pixels. Scan the generated previews, OCR cache, evidence, and worker inputs for excluded content. Measure incorrect answers, forbidden requests, false disclosures, encrypted package size, and total latency.

## CI

The path-filtered CPU workflow runs this synthetic experiment, posts the real diagnostic and result to one automatically updated PR comment, preserves the log and JSON, and then enforces the recorded failure status. Run it locally with the same command when CI is unavailable.

## Reference

The implementation follows the library's AES-GCM nonce and associated-data contract. Read the [cryptography authenticated encryption documentation](https://cryptography.io/en/stable/hazmat/primitives/aead/) for those requirements. Security or novelty claims require broader analysis than this fixture provides.
