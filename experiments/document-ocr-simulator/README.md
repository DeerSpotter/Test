# Document OCR simulator

Read PDF regions in a headless Godot scene using a compact SVG coordinate map, direct native text extraction, and queued Tesseract OCR for image crops. A cached 32 × 32 source pixel grid skips confirmed uniform looks. Three neighboring crops keep numeric readings uncertain when the OCR results disagree.

The pipeline passes through graphics review, SVG conversion, scene translation, simulation processing, and finish. The character continues moving while image OCR runs in the loopback worker.

## Run

Use Linux with Bash, GNU `timeout`, Python 3.12, Godot 4, and Tesseract with English language data. The reference environment used Godot 4.6.3, Tesseract 5.5.0, and the Python versions in `requirements.txt`.

```bash
cd experiments/document-ocr-simulator
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/check-logic.py
bash scripts/run-ab.sh "$(mktemp -d)" 3
```

The comparison starts a fresh bridge for each run, uses the same gaze targets with the grid disabled and enabled, preserves complete diagnostic logs, checks the nonblank readings, and prints median server and Godot latency. Use one repeat for a smoke test.

The logic check runs without Godot, Tesseract, or the reference PDFs. It verifies uniform crop detection, weak and color signal preservation, decimal normalization, disagreeing measurements, and unreadable samples.

## Reference inputs

| PDF supplied by the reference environment | Default absolute path | Override |
| --- | --- | --- |
| STM32H7 schematic | `/usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf` | `OCR_SCHEMATIC_PDF` |
| Edgeberry hardware cartridge guide | `/usr/share/kicad/template/Edgeberry_Cartridge/Hardware_Cartridge_Design_Guide.pdf` | `OCR_GUIDE_PDF` |
| Twemoji artwork catalog | `/usr/share/texlive/texmf-dist/tex/latex/twemojis/all-twemojis.pdf` | `OCR_CATALOG_PDF` |

Point the overrides at the same fixture revisions. Different PDFs require independently labeled targets and adjusted gaze positions in a separate experiment. The guide's skipped assembly illustration is matched by image and mask fingerprints. The reference files remain external inputs.

Set `OCR_PYTHON_BIN`, `OCR_GODOT_BIN`, and `OCR_TESSERACT_BIN` for executable paths. `DOCUMENT_OCR_STRIP_GRAPHICS=0` retains the reviewed assembly illustration. The A/B runner controls `DOCUMENT_OCR_TILE_GATE` for its two routes.

## Accuracy and scope

The reference checks read `AMS1117-3.3V` and `1.6mm`, four pin-to-function associations, and a clear `15.0 mm` raster label. A faint label produces `6.6 mm`, `6.0 mm`, and `6.6 mm` and remains uncertain. The blank look returns no confirmed measurement and invokes OCR only with the tile gate disabled.

The compact SVG holds coordinates and references to source images. Full visual SVG exports have different storage and rendering costs. The worker still decodes an image before skipping OCR on a uniform crop. Matching nearby readings can share an OCR error.

The bundled prototype uses scripted gaze and a recorded visual review as documented stand-ins for autonomous selection and a live vision worker. Its queues process one page at a time. Evaluate live review, unseen document accuracy, and target hardware performance separately.

## CI

The path-filtered CPU workflow runs the logic check and verifies that the eight source blocks in the handoff match the executable files. It publishes captured dependency and test diagnostics into one updated PR comment before enforcing the recorded failure status. Full Godot comparisons run locally with the fixture PDFs.

## Handoff

[The complete Markdown handoff](document_ocr_simulator_handoff.md) includes the eight executable source files, dependencies, extraction command, historical measurements, and remaining work. Update its matching source block whenever a bundled script changes.
