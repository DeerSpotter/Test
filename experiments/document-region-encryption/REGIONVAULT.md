# RegionVault development preview

RegionVault exposes permitted document fields to a local MCP client. The trusted service owns the key, archive and grant file. Each response uses opaque region IDs so repeated aliases retain every value. This preview is installable from the PR branch.

## Install from the experiment directory

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install '.[pdf,mcp,dev]'
python -m pytest -q tests test_region_store.py
python run.py --out results/result.json
```

For scan work also install `python -m pip install '.[ocr]'`, English Tesseract data and the Tesseract executable. Godot 4 is required for the simulation benchmarks. The Python wheel contains the archive SDK, operator CLI, crop OCR and MCP server. Run Godot from the repository checkout.

## Import and review

Set PDF to an input path. Use a private working directory outside the checkout. The draft contains plaintext. Review labels, boundaries, dependencies and values before approving them. Split mixed blocks into separate fields. Candidate pattern matches are hints. They confer no grants.

```bash
umask 077
work=$(mktemp -d)
regionvault key "$work/master.key"
regionvault draft "$PDF" > "$work/review.json"
```

Edit the draft's fields array. Page indices start at zero, bounds use PDF points, and each ID must be unique within the draft. For example, a reviewed value may require a separate unit.

```json
[
  {"id":"unit","alias":"unit","page":0,"bounds":[150,40,175,65],"value":"Pa"},
  {"id":"reading","alias":"pressure","page":0,"bounds":[80,40,145,65],"value":"42.7","depends_on":["unit"]}
]
```

Retain the document digest in the surrounding draft. For an unrotated scan, supply the field bounds and replace its value property with `"ocr":true`. Pass `--tessdata /path/to/tessdata` before the reviewed subcommand. The crop must produce matching nonempty Tesseract and RapidOCR strings. Agreement can still be wrong.

```bash
regionvault reviewed "$work/master.key" --pdf "$PDF" --revision B --fields "$work/review.json" --out "$work/doc.sqlite" > "$work/receipt.json"
id=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["archive"])' "$work/receipt.json")
regionvault inventory "$work/master.key" --archive "$work/doc.sqlite" --id "$id" --revision B
```

Keep the trusted receipt and key separately from shared content. Use fresh output paths. Existing compact v1/v2 archives open directly. Ordinary `regionvault import` still defaults to v2 word records. Reviewed v3 adds an encrypted dependency graph and aliases to the compact manifest. HKDF combines the field key with declared dependency keys for dependent records. Group reads check the entire transitive grant set before decrypting fields. The operator remains responsible for assigning the correct semantic relationships.

## Connect an MCP client

Create a separate operator-controlled policy JSON for each client using the receipt ID, exact revision and handles from inventory. Include all required dependencies.

```json
{"archive":"RECEIPT_ID","revision":"B","allow":["VALUE_HANDLE","UNIT_HANDLE"]}
```

Configure a trusted stdio launcher with the installed executable and these arguments.

```bash
regionvault-mcp --archive "$work/doc.sqlite" --key "$work/master.key" --id "$id" --revision B --policy "$work/supplier.json"
```

Use absolute paths in client configuration. The tools are `list_authorized_regions()` and `read_region_group(region_ids=[...])`. A successful read returns every required record keyed by handle. Aliases are metadata. Replace the grant file atomically to change future permissions. Previously returned plaintext remains available to its recipients.

One process represents one operator-configured policy. The local prototype assumes the client cannot independently access the source, key, review draft or policy files. Running them under a shared unrestricted account provides no such isolation. The tests establish scoped tool behavior under that assumption. Production identity, process isolation, key custody, independent signatures and rollback control remain deployment work.

## Save Godot readings

```bash
python complete_extraction.py --seed 718362 --archive-dir "$work/scans" --archive-key "$work/master.key"
```

This runs the synthetic three-page benchmark. Each scan with accepted fields produces a v3 archive and receipt. The bundle revision is benchmark-1. Each record carries the measured document revision, station, value, unit, page and crop bounds together. Read these archives with inventory and MCP. The benchmark uses scripted gaze and grants. On one local CPU run with export enabled, 24 scans yielded 216 correct fields, zero wrong and zero withheld. Median time was 264.5 ms per scan document with models loaded. A fresh process reopened all 216 fields.

## Migrate the uploaded RegionArchive format

```bash
regionvault migrate "$work/master.key" --archive old.sqlite --document ORIGINAL_ID --revision B --out "$work/new.sqlite"
```

Use the original key and a trusted source archive. Check the old aliases and dependency assignments before granting access. The converter reads the original in read-only mode, converts one-based pages to zero-based, and issues new handles. Rebuild grants from the new inventory. Legacy provenance is labeled with the original document ID because the uploaded format did not require a PDF digest. The original package's Python object interface is replaced by Store.read_group and build_reviewed.

## Validation scope

The suite includes the supplied packet tests and ports the archive and broker scenarios to the new API. It exercises repeated aliases, transitive grants, revocation through a running stdio MCP session, revision checks, compatibility and CLI ingestion. A separate local check imported 1,553 schematic blocks and returned three distinct records with the same alias. No general prompt-injection resistance or production security certification is claimed. Historical storage and OCR comparisons are in the [experiment README](README.md).
