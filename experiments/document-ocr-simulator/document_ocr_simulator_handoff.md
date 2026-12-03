# Document OCR Simulator Handoff

## Resume the work

> Use @test-document-ocr-simulator to rerun the Godot baseline. Then test the attached PDF with independently labeled targets. Report what changed in accuracy, OCR work, and end-to-end timing.

The installed skill contains the Godot harness, comparison runner, and baseline fixtures' locations. This handoff records the approach, measured results, and the next experiment.

## How the character reads

1. **Review graphics.** Identify what serves the reading task and record a reason for each exclusion. Preserve unknown graphics and technical content such as dimensions, pinouts, QR codes, and source information. A product illustration can be skipped for text extraction and still matter for assembly.
2. **Convert.** Build a compact SVG page map with text, geometry, and image region references. The original PDF supplies source pixels on demand. Convert the requested page first.
3. **Translate into scene regions.** Load the SVG regions into Godot in page coordinates so the character's gaze can select a region.
4. **Process the look.** Read native text and usable geometry directly. For an image, use a cached 32 × 32 source-pixel tile index to check for potentially useful detail. Skip OCR only after confirming the selected crop is uniform. Pass the original image crop to OCR for any remaining signal, including weak contrast or color differences. Page coordinates and source pixels define the look.
5. **Finish.** For a numeric image reading, batch the centered crop and two nearby crops into one OCR call. Compare the number and unit after normalizing decimal separators. Accept agreement, preserve the raw readings, and flag disagreement or unreadable evidence as uncertain. Finish the page after its scheduled reads resolve.

## Measured baselines

| Experiment | Result |
|---|---|
| Startup on a synthetic 180 MB, 96-page PDF | First page map was **471 compressed bytes** and ready in **about 5 ms**. All 96 compact maps took **184 ms** and totaled **45 KB**. A full visual SVG export took **12.7 seconds**. The map and full export store different amounts of information. |
| Late-page navigation in Godot | Page **3,689** of an already-open PDF produced a **218-byte compressed map** in **8–10 ms**. |
| Graphic exclusion | Skipping one reviewed assembly illustration reduced the full compressed SVG from **285 KB to 180 KB**. The compact map saved **19 bytes**. Nine OCR and measurement records matched with filtering enabled and disabled. |
| Blank look | Median Godot round trip fell from **150 ms to 33 ms** over three comparisons. The tile gate skipped OCR. |
| Clear and faint labels | Both paths accepted **15.0 mm** and marked the faint **6.6 mm** label uncertain after crops returned **6.6, 6.0, and 6.6 mm**. OCR looks took **about 160 ms**. |
| Pinout table | All four checked associations survived the changes. Pin 14 mapped to GPIO 25, pin 26 to UART Rx, and pins 31 and 32 to 5V Power. |

## Rerun and extend

From the installed skill directory or the project extracted below, run the Godot comparison into a fresh results directory.

```bash
bash scripts/run-ab.sh /absolute/path/to/new-results 3
```

The reference run uses Godot 4, Tesseract with English data, Python with PyMuPDF, Pillow and NumPy, and the original reference PDFs. If Godot or the PDFs are unavailable, run the logic check.

```bash
python3 scripts/check-logic.py
```

For a new PDF, label the expected words, values, units, and chart or table associations before running the test. Include a blank region and a difficult raster label. Compare the same input and targets with the change enabled and disabled. Record first-page readiness, compressed map size, OCR invocations, cache state, end-to-end latency, false skips, and incorrect values accepted as certain.

## Current limits

The tested harness uses scripted gaze, recorded graphics decisions, and CPU OCR. The current blank path still decodes the source image before skipping OCR. Nearby crops test repeatability, so a consistent OCR error can pass. Live vision review, general accuracy on unseen PDFs, and performance on lower-end hardware remain open. Test those separately and keep the reference run as the control.

## Dependencies

The reference harness runs on Linux and uses CPU OCR. These are the versions used to verify this handoff.

| Dependency | Verified version or requirement |
|---|---|
| Python | 3.12.14 |
| PyMuPDF | 1.26.6 |
| Pillow | 13.0.0 |
| NumPy | 2.3.5 |
| Godot | 4.6.3, callable in headless mode |
| Tesseract | 5.5.0 with English language data (`eng`) |
| Shell and utilities | Bash 5.2 and GNU coreutils, including `timeout` |

Install the Python dependencies into a virtual environment. Install Godot and Tesseract as system executables, then verify that Tesseract lists English language data.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'PyMuPDF==1.26.6' 'Pillow==13.0.0' 'numpy==2.3.5'
godot --version
tesseract --version
tesseract --list-langs
```

Set `OCR_GODOT_BIN`, `OCR_TESSERACT_BIN`, or `OCR_PYTHON_BIN` to an absolute executable path if a tool has a different name or location. The harness starts a local bridge on a loopback port. The logic-only check needs only Python and the three Python packages.

### Reference PDF fixtures

The PDFs are separate inputs supplied by the reference environment's KiCad and TeX Live installations. Use the overrides to point to the same files at different absolute paths. A different PDF revision can change the scripted gaze positions, expected readings, or image fingerprints.

| Fixture | Default path | Override |
|---|---|---|
| STM32H7 schematics | `/usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf` | `OCR_SCHEMATIC_PDF` |
| Edgeberry hardware cartridge guide | `/usr/share/kicad/template/Edgeberry_Cartridge/Hardware_Cartridge_Design_Guide.pdf` | `OCR_GUIDE_PDF` |
| Twemoji artwork catalog | `/usr/share/texlive/texmf-dist/tex/latex/twemojis/all-twemojis.pdf` | `OCR_CATALOG_PDF` |

## Rebuild the project from this Markdown

Save this Markdown file locally. Run the following block from the directory containing it, or change the input path. The destination must be a new directory.

```bash
python3 - document_ocr_simulator_handoff.md ./document-ocr-harness <<'PY'
from pathlib import Path
import re
import sys

markdown, destination = map(Path, sys.argv[1:])
marker = "## Embedded source code\n"
_, separator, source = markdown.read_text(encoding="utf-8").partition(marker)
if not separator:
    raise SystemExit("Embedded source section is missing.")

expected = {
    "assets/harness/bench.gd",
    "assets/harness/bridge.py",
    "assets/harness/project.godot",
    "assets/harness/run.sh",
    "assets/harness/scene.tscn",
    "scripts/check-logic.py",
    "scripts/compare-logs.py",
    "scripts/run-ab.sh",
}
blocks = re.findall(r"^### `([^`]+)`\n\n```[^\n]*\n(.*?)^```$", source, re.M | re.S)
if len(blocks) != len(expected) or {name for name, _ in blocks} != expected:
    raise SystemExit("Expected exactly the eight harness files.")

destination.mkdir(parents=True, exist_ok=False)
for name, code in blocks:
    path = destination / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(code.encode("utf-8"))
print(f"Extracted {len(blocks)} files to {destination}")
PY
```

Run the baseline from the extracted project root. Use one repeat for a smoke test and three for the timing comparison.

```bash
cd ./document-ocr-harness
python3 scripts/check-logic.py
bash scripts/run-ab.sh "$(mktemp -d)" 1
```

## Embedded source code

These eight files are the complete current Godot harness and comparison scripts. The 180 MB startup result above comes from an earlier synthetic benchmark.


### `assets/harness/bench.gd`

```gdscript
extends Node2D

var actor := CharacterBody2D.new()
var request := HTTPRequest.new()
var regions: Array[Dictionary] = []
var ticks := 0
var port := 0
var failures := 0
var approaching := false
var gaze_target := Vector2.ZERO
var review_queue: Array[Dictionary] = []
var conversion_queue: Array[Dictionary] = []
var translation_queue: Array[Dictionary] = []
var simulation_queue: Array[Dictionary] = []
var active_page: Dictionary = {}

func _physics_process(delta: float) -> void:
	ticks += 1
	if approaching:
		actor.velocity = (gaze_target - actor.position).limit_length(120.0 * delta) / delta
	actor.move_and_slide()

func _ready() -> void:
	add_child(actor)
	var camera := Camera2D.new()
	actor.add_child(camera)
	request.use_threads = true
	request.timeout = 5
	add_child(request)
	port = OS.get_cmdline_user_args()[0].to_int()
	run()

func check(pass_condition: bool, message: String) -> void:
	if pass_condition:
		print("PASS ", message)
	else:
		push_error("FAIL " + message)
		failures += 1

func api(path: String) -> Dictionary:
	var start := Time.get_ticks_usec()
	var first_tick := ticks
	var code := request.request("http://127.0.0.1:%d%s" % [port, path])
	if code != OK:
		check(false, "HTTP submission error " + str(code))
		return {}
	var reply: Array = await request.request_completed
	if reply[0] != HTTPRequest.RESULT_SUCCESS or reply[1] != 200:
		check(false, "HTTP result " + str(reply.slice(0, 2)))
		return {}
	var decoded: Dictionary = JSON.parse_string(reply[3].get_string_from_utf8())
	decoded["godot_ms"] = (Time.get_ticks_usec() - start) / 1000.0
	decoded["physics_ticks"] = ticks - first_tick
	return decoded

func import_map(svg: String) -> void:
	regions.clear()
	var parser := XMLParser.new()
	if parser.open_buffer(svg.to_utf8_buffer()) != OK:
		check(false, "SVG parser open")
		return
	while parser.read() == OK:
		if parser.get_node_type() != XMLParser.NODE_ELEMENT:
			continue
		var name := parser.get_node_name()
		if name != "text" and name != "rect":
			continue
		var rect := Rect2(
			parser.get_named_attribute_value("x").to_float(),
			parser.get_named_attribute_value("y").to_float(),
			parser.get_named_attribute_value("width").to_float(),
			parser.get_named_attribute_value("height").to_float()
		)
		if name == "text":
			parser.read()
			regions.append({"kind":"text", "rect":rect, "text":parser.get_node_data()})
		else:
			var kind := parser.get_named_attribute_value("data-kind")
			var index := parser.get_named_attribute_value_safe("data-index").to_int()
			regions.append({"kind":kind, "rect":rect, "index":index})

func open_page(key: String, page: int) -> Dictionary:
	finish_page()
	review_queue.push_back({"doc": key, "page": page, "stages": []})
	var job: Dictionary = review_queue.pop_front()
	var page_query := "?doc=%s&page=%d" % [job["doc"], job["page"]]
	var review := await api("/review" + page_query)
	if review.is_empty():
		return {}
	job["stages"].append("graphics review")
	job["review"] = review
	conversion_queue.push_back(job)

	job = conversion_queue.pop_front()
	var response := await api("/map" + page_query)
	if response.is_empty():
		return response
	check(job["review"]["excluded_graphics"] == response["excluded_graphics"], "conversion honored the graphics review")
	job["stages"].append("conversion")
	job["map"] = response
	translation_queue.push_back(job)

	job = translation_queue.pop_front()
	var start := Time.get_ticks_usec()
	import_map(job["map"]["svg"])
	job["stages"].append("scene translation")
	simulation_queue.push_back(job)

	active_page = simulation_queue.pop_front()
	active_page["stages"].append("simulation")
	print("MAP ", key, " page=", page + 1, "/", int(response["page_count"]),
		" svgz_bytes=", int(response["svgz_bytes"]), " server_ms=", response["map_ms"],
		" roundtrip_ms=", response["godot_ms"], " godot_parse_ms=", (Time.get_ticks_usec() - start) / 1000.0,
		" regions=", regions.size(), " draws=", int(response["drawings"]),
		" images=", int(response["image_count"]), " excluded=", JSON.stringify(response["excluded_graphics"]))
	return response

func finish_page() -> void:
	if active_page.is_empty():
		return
	var stages: Array = active_page["stages"]
	stages.append("finish")
	check(stages == ["graphics review", "conversion", "scene translation", "simulation", "finish"],
		"page passed all pipeline stages in order")
	print("PIPELINE ", active_page["doc"], ":", int(active_page["page"]) + 1,
		" source=", active_page["review"]["review_source"], " stages=", JSON.stringify(stages))
	active_page = {}

func look(point: Vector2) -> Dictionary:
	actor.position = point - Vector2(10, 0)
	gaze_target = point
	approaching = true
	for i in range(6):
		await get_tree().physics_frame
	await get_tree().process_frame
	approaching = false
	actor.velocity = Vector2.ZERO
	var hit := actor.get_global_transform() * Vector2(0, 0)
	for kind in ["text", "image", "geometry"]:
		for entry in regions:
			if entry["kind"] == kind and entry["rect"].has_point(hit):
				var target := entry.duplicate()
				target["focus"] = hit
				return target
	return {}

func raster(doc: String, entry: Dictionary, mode: String, size := Vector2i(76, 25)) -> Dictionary:
	if entry.get("kind") != "image":
		check(false, "camera acquired raster " + mode)
		return {}
	actor.velocity = Vector2(90, 0)
	var before := actor.position
	var path := "/ocr?doc=%s&page=0&region=%d&mode=%s" % [doc, entry["index"], mode]
	if mode == "focus":
		var point: Vector2 = entry["focus"]
		path += "&x=%.4f&y=%.4f&w=%d&h=%d" % [point.x, point.y, size.x, size.y]
		print("CAMERA_FOCUS ", point)
	var response := await api(path)
	actor.velocity = Vector2.ZERO
	if response.is_empty():
		return response
	print("OCR ", mode, " server_ms=", response["job_ms"], " roundtrip_ms=", response["godot_ms"],
		" ticks=", int(response["physics_ticks"]), " movement=", actor.position.distance_to(before),
		" source_pixels=", response["image_px"], " cached=", response["cache_hit"], " invoked=", response["ocr_invoked"])
	print("OCR_TEXT ", JSON.stringify(response["ocr"]))
	if response.has("pixel_gate"):
		print("PIXEL_GATE ", JSON.stringify(response["pixel_gate"]))
	if response.has("verification"):
		print("MEASUREMENT ", JSON.stringify(response["verification"]))
	if response["ocr_invoked"] and not response["cache_hit"]:
		check(response["physics_ticks"] >= 2 and actor.position.x > before.x, "actor kept moving during " + mode + " OCR")
	return response

func run() -> void:
	var schematic := await open_page("schematic", 0)
	check(int(schematic.get("image_count", 0)) == 2, "kept both schematic QR graphics")
	var label := await look(Vector2(102.0, 59.5))
	check(label.get("text", "") == "AMS1117-3.3V", "native schematic label " + str(label.get("text", "")))
	var guide := await open_page("guide", 0)
	var expected_strip := not OS.has_environment("DOCUMENT_OCR_STRIP_GRAPHICS") or OS.get_environment("DOCUMENT_OCR_STRIP_GRAPHICS") == "1"
	var excluded: Array = guide.get("excluded_graphics", [])
	check(excluded.size() == int(expected_strip), "expected preflight exclusions")
	check(int(guide.get("image_count", 0)) == 4 - int(expected_strip), "retained expected guide graphics")
	var illustration := await look(Vector2(200, 205))
	check((illustration.get("kind") == "image") != expected_strip, "illustration OCR target matches preflight decision")
	var value := await look(Vector2(59.0, 440.0))
	check(value.get("text", "").trim_suffix(".") == "1.6mm", "native guide measurement " + str(value.get("text", "")))
	var table := await look(Vector2(220, 672))
	var report := await raster("guide", table, "table")
	var ocr_text: String = report.get("ocr", "")
	var patterns := ["14[^0-9\\n]*GPIO\\s*25", "26\\s+UART\\s+Rx", "31\\s+5V\\s+Power", "32\\s+5V\\s+Power"]
	for pattern in patterns:
		var expr := RegEx.new()
		expr.compile(pattern)
		check(expr.search(ocr_text) != null, "same-row pin association " + pattern)
	var repeat := await raster("guide", table, "table")
	check(repeat.get("cache_hit", false) and repeat.get("ocr") == ocr_text, "repeat look returned identical cached result")
	var dimensions := await look(Vector2(420, 412))
	var diagram := await raster("guide", dimensions, "contrast")
	var diagram_text: String = diagram.get("ocr", "")
	print("DIMENSION_IN_WHOLE_IMAGE ", "6.6 mm" in diagram_text.replace(",", "."))
	var focused := await look(Vector2(363.32, 492.35))
	var dimension := await raster("guide", focused, "focus")
	var disputed: Dictionary = dimension.get("verification", {})
	check(disputed.get("status") == "uncertain" and disputed.get("reason") == "disagreement"
		and disputed.get("value") == null, "nearby disagreement blocked the 6.6 mm reading")
	var candidates: Array[String] = []
	for sample in disputed.get("samples", []):
		candidates.append(str(sample["reading"]))
	check("6.6 mm" in candidates and "6.0 mm" in candidates, "kept both conflicting readings for review")
	var clear_label := await look(Vector2(376.53, 286.66))
	var clear_read := await raster("guide", clear_label, "focus", Vector2i(120, 25))
	var verified: Dictionary = clear_read.get("verification", {})
	check(verified.get("status") == "accepted" and verified.get("value") == "15.0 mm",
		"three matching readings accepted 15.0 mm")
	var blank_area := await look(Vector2(420, 412))
	var blank_read := await raster("guide", blank_area, "focus")
	var missing: Dictionary = blank_read.get("verification", {})
	var gate_enabled := not OS.has_environment("DOCUMENT_OCR_TILE_GATE") or OS.get_environment("DOCUMENT_OCR_TILE_GATE") == "1"
	var expected_blank_reason := "blank_tiles" if gate_enabled else "unreadable_sample"
	check(missing.get("status") == "uncertain" and missing.get("reason") == expected_blank_reason
		and missing.get("value") == null, "blank crop yielded no confirmed measurement")
	check(blank_read.get("ocr_invoked") == (not gate_enabled), "blank look used expected OCR route")
	var catalog := await open_page("catalog", 3688)
	check(int(catalog.get("page_count", 0)) == 3689 and int(catalog.get("drawings", 0)) > 0, "on-demand jump to vector-only page 3,689")
	if regions.size() > 0:
		var rect: Rect2 = regions[0]["rect"]
		var shape := await look(rect.get_center())
		check(shape.get("kind") == "geometry", "character hit a region on the vector-only page")
	finish_page()
	print("TEST_DONE failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
```

### `assets/harness/bridge.py`

```python
from decimal import Decimal
from functools import lru_cache
from gzip import compress
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from json import dumps
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit, parse_qs
import os
import re
import subprocess

import fitz
import numpy as np
from PIL import Image, ImageOps

PATHS = {
    "schematic": os.environ.get("OCR_SCHEMATIC_PDF", "/usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf"),
    "guide": os.environ.get("OCR_GUIDE_PDF", "/usr/share/kicad/template/Edgeberry_Cartridge/Hardware_Cartridge_Design_Guide.pdf"),
    "catalog": os.environ.get("OCR_CATALOG_PDF", "/usr/share/texlive/texmf-dist/tex/latex/twemojis/all-twemojis.pdf"),
}
CACHE = {}
OCR_CACHE = {}
PIXEL_TILE_CACHE = {}
USE_TILE_GATE = os.environ.get("DOCUMENT_OCR_TILE_GATE", "1") == "1"
TILE_SIZE = 32
TILE_CONTRAST = 24
STRIP_GRAPHICS = os.environ.get("DOCUMENT_OCR_STRIP_GRAPHICS", "1") == "1"
# Reviewed for the text, measurements, and pinout reading task. Unknown assets
# stay available. Fingerprints prevent applying the decision to a changed image.
REVIEWED_GRAPHICS = {
    ("guide", 0, 4): {
        "role": "product assembly illustration",
        "sha256": "54b4a69ad06891f0b985ec3bb0cc3d12731653bc080aed067002b07f2c076103",
        "mask_sha256": "f75cc7ff35733ebc1e7661cb2dfc2f7aad0e509080a00931ccb85e768ec8df0f",
    },
}
FOCUS_OFFSETS = (0, 1, -1)
MEASUREMENT = re.compile(r"([+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+))\s*([A-Za-zµμ°%]+)")
os.environ["OMP_THREAD_LIMIT"] = "1"


@lru_cache(maxsize=3)
def pdf_for(key):
    return fitz.open(PATHS[key])


def preflight_graphics(key, page, strip_graphics):
    retained = []
    excluded = []
    for entry in page.get_images(full=True):
        xref, mask_xref = entry[:2]
        decision = REVIEWED_GRAPHICS.get((key, page.number, xref)) if strip_graphics else None
        if decision and mask_xref:
            image = page.parent.xref_stream_raw(xref)
            mask = page.parent.xref_stream_raw(mask_xref)
            if sha256(image).hexdigest() == decision["sha256"] and sha256(mask).hexdigest() == decision["mask_sha256"]:
                excluded.append({"role": decision["role"], "xref": xref, "resource": entry[7],
                                 "source_bytes": len(image) + len(mask)})
                continue
        retained.append(entry)
    return retained, excluded


@lru_cache(maxsize=64)
def review_page(key, page_id, strip_graphics=STRIP_GRAPHICS):
    # This prototype replays the recorded visual review above. A live model
    # worker can produce the review decisions before conversion is enqueued.
    return preflight_graphics(key, pdf_for(key)[page_id], strip_graphics)


def svg_map(key, page_id, strip_graphics=STRIP_GRAPHICS):
    cache_key = (key, page_id, strip_graphics)
    if cache_key in CACHE:
        return CACHE[cache_key]
    t = perf_counter()
    doc = pdf_for(key)
    page = doc[page_id]
    image_entries, excluded = review_page(key, page_id, strip_graphics)
    h, w = page.rect.height, page.rect.width
    text = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}">']
    refs = []
    words = page.get_text("words")
    for x0,y0,x1,y1,word,*_ in words:
        text.append(f'<text x="{x0:.2f}" y="{y0:.2f}" width="{x1-x0:.2f}" height="{y1-y0:.2f}">{escape(word)}</text>')
    for entry in image_entries:
        bounds = page.get_image_bbox(entry)
        if bounds.is_infinite or bounds.is_empty:
            continue
        text.append(f'<rect x="{bounds.x0:.2f}" y="{bounds.y0:.2f}" width="{bounds.width:.2f}" height="{bounds.height:.2f}" data-kind="image" data-index="{len(refs)}"/>')
        refs.append((entry[0], bounds))
    drawings = page.get_cdrawings()
    if not words:
        for drawing in drawings:
            x0,y0,x1,y1 = drawing["rect"]
            text.append(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1-x0:.2f}" height="{y1-y0:.2f}" data-kind="geometry"/>')
    svg = "".join(text + ["</svg>"])
    out = {"svg": svg, "svgz_bytes": len(compress(svg.encode(), compresslevel=6)),
           "page_count": len(doc), "map_ms": (perf_counter()-t)*1000,
           "image_count": len(refs), "excluded_graphics": excluded, "native_words": len(words),
           "drawings": len(drawings)}
    CACHE[cache_key] = (out, refs)
    return out, refs


def focus_boxes(image, bounds, focus, size):
    width, height = size
    if not (0 < width <= image.width and 0 < height <= image.height):
        raise ValueError("Invalid focus crop size")
    cx = round((focus[0] - bounds.x0) / bounds.width * image.width)
    cy = round((focus[1] - bounds.y0) / bounds.height * image.height)
    boxes = []
    for offset in FOCUS_OFFSETS:
        y = cy + offset
        boxes.append((max(0, cx - width // 2), max(0, y - height // 2),
                      min(image.width, cx + (width + 1) // 2), min(image.height, y + (height + 1) // 2)))
    return boxes


def pixel_tile_index(grayscale):
    pixels = np.asarray(grayscale)
    height, width = pixels.shape
    padded = np.pad(pixels, ((0, -height % TILE_SIZE), (0, -width % TILE_SIZE)), mode="edge")
    tiles = padded.reshape(padded.shape[0] // TILE_SIZE, TILE_SIZE, padded.shape[1] // TILE_SIZE, TILE_SIZE)
    return tiles.max(axis=(1, 3)) - tiles.min(axis=(1, 3)) >= TILE_CONTRAST


def tile_look_has_signal(image, tiles, boxes):
    left, _, right, _ = boxes[0]
    top = min(box[1] for box in boxes)
    bottom = max(box[3] for box in boxes)
    overlapping = tiles[top // TILE_SIZE:(bottom - 1) // TILE_SIZE + 1,
                        left // TILE_SIZE:(right - 1) // TILE_SIZE + 1]
    if overlapping.any():
        return True
    # Preserve even weak or color-only signals before declaring a look blank.
    return any(low != high for low, high in image.crop((left, top, right, bottom)).getextrema())


def verify_measurement(text):
    raw_samples = text.split("\f")
    if len(raw_samples) != len(FOCUS_OFFSETS):
        raise RuntimeError(f"OCR returned {len(raw_samples)} pages for {len(FOCUS_OFFSETS)} crops")
    samples = []
    candidates = set()
    for offset, raw in zip(FOCUS_OFFSETS, raw_samples):
        raw = raw.strip()
        match = MEASUREMENT.fullmatch(raw)
        reading = None
        if match:
            number, unit = match.groups()
            amount = Decimal(number.replace(",", "."))
            candidates.add((amount, unit))
            reading = f"{amount:f} {unit}"
        samples.append({"y_offset_px": offset, "raw": raw, "reading": reading})
    if len(candidates) > 1:
        return {"status": "uncertain", "reason": "disagreement", "value": None, "samples": samples}
    if any(sample["reading"] is None for sample in samples):
        return {"status": "uncertain", "reason": "unreadable_sample", "value": None, "samples": samples}
    return {"status": "accepted", "value": samples[0]["reading"], "samples": samples}


def read_image(key, page_id, region, mode, focus, size):
    job = key, page_id, region, mode, focus, size
    if job in OCR_CACHE:
        return {**OCR_CACHE[job], "cache_hit": True}
    t = perf_counter()
    doc = pdf_for(key)
    _, refs = svg_map(key, page_id)
    xref, bounds = refs[region]
    source = doc.extract_image(xref)
    original = Image.open(BytesIO(source["image"])).convert("RGB")
    if source["smask"]:
        mask = Image.open(BytesIO(doc.extract_image(source["smask"])["image"])).convert("L")
        img = Image.new("RGB", original.size, "white")
        img.paste(original, mask=mask)
    else:
        img = original
    grayscale = ImageOps.grayscale(img)
    blob = BytesIO()
    gate = None
    if mode == "focus":
        boxes = focus_boxes(img, bounds, focus, size)
        left, top, right, bottom = boxes[0]
        source_pixels = [right - left, bottom - top]
        if USE_TILE_GATE:
            index_start = perf_counter()
            asset_key = key, xref
            tiles = PIXEL_TILE_CACHE.get(asset_key)
            index_reused = tiles is not None
            if tiles is None:
                tiles = pixel_tile_index(grayscale)
                PIXEL_TILE_CACHE[asset_key] = tiles
            has_signal = tile_look_has_signal(img, tiles, boxes)
            gate = {"decision": "ocr" if has_signal else "skip_blank", "index_reused": index_reused,
                    "check_ms": (perf_counter()-index_start)*1000}
            if not has_signal:
                out = {"ocr": "", "image_px": source_pixels, "cache_hit": False, "ocr_invoked": False,
                       "pixel_gate": gate, "job_ms": (perf_counter()-t)*1000,
                       "verification": {"status": "uncertain", "reason": "blank_tiles", "value": None, "samples": []}}
                OCR_CACHE[job] = out
                return out
        frames = []
        for box in boxes:
            crop = ImageOps.autocontrast(grayscale.crop(box))
            frames.append(crop.resize((crop.width * 3, crop.height * 3), Image.Resampling.LANCZOS))
        # Batch three looks into one OCR invocation so startup is paid once.
        frames[0].save(blob, "TIFF", save_all=True, append_images=frames[1:])
    else:
        source_pixels = grayscale.size
        if mode == "contrast":
            grayscale = ImageOps.autocontrast(grayscale)
        grayscale.save(blob, "PNG")
    psm = {"table": "6", "focus": "7", "contrast": "11"}[mode]
    result = subprocess.run([os.environ.get("OCR_TESSERACT_BIN", "tesseract"), "stdin", "stdout", "--psm", psm],
                            input=blob.getvalue(), capture_output=True, check=True)
    text = result.stdout.decode()
    out = {"ocr": text, "image_px": list(source_pixels), "cache_hit": False, "ocr_invoked": True}
    if mode == "focus":
        out["verification"] = verify_measurement(text)
        if gate is not None:
            out["pixel_gate"] = gate
    out["job_ms"] = (perf_counter()-t)*1000
    OCR_CACHE[job] = out
    return out


class API(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        query = {k: v[0] for k,v in parse_qs(url.query).items()}
        try:
            if url.path == "/review":
                retained, excluded = review_page(query["doc"], int(query["page"]))
                out = {"review_source": "recorded_visual_review", "retained_graphics": len(retained),
                       "excluded_graphics": excluded}
            elif url.path == "/map":
                out, _ = svg_map(query["doc"], int(query["page"]))
            elif url.path == "/ocr":
                focus = (float(query["x"]), float(query["y"])) if "x" in query else None
                size = (int(query["w"]), int(query["h"])) if focus is not None else None
                out = read_image(query["doc"], int(query["page"]), int(query["region"]), query["mode"], focus, size)
            else:
                raise ValueError("Unknown route")
            payload = compress(dumps(out).encode(), compresslevel=3)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except Exception as exc:
            print(f"bridge failure: {exc!r}", flush=True)
            self.send_error(500, str(exc))


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), API) as server:
        Path(__file__).with_name("port").write_text(str(server.server_port))
        server.serve_forever()
```

### `assets/harness/project.godot`

```ini
config_version=5

[application]
config/name="Document Camera Test"
run/main_scene="res://scene.tscn"

[rendering]
renderer/rendering_method="gl_compatibility"
```

### `assets/harness/run.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
rm -f -- port
"${OCR_PYTHON_BIN:-python3}" -B -u bridge.py &
bridge_pid=$!
trap 'kill "$bridge_pid" 2>/dev/null || true; wait "$bridge_pid" 2>/dev/null || true' EXIT
for i in {1..100}; do
  if [ -s port ]; then
    break
  fi
  if ! kill -0 "$bridge_pid" 2>/dev/null; then
    wait "$bridge_pid"
    exit 1
  fi
  sleep 0.05
done
test -s port || { echo "The OCR bridge did not start" >&2; exit 1; }
"${OCR_GODOT_BIN:-godot}" --headless --path . --max-fps 120 -- "$(cat port)"
```

### `assets/harness/scene.tscn`

```ini
[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://bench.gd" id="1"]

[node name="DocumentCameraTest" type="Node2D"]
script = ExtResource("1")
```

### `scripts/check-logic.py`

```python
"""Check the verification rules independently of Godot and the reference PDFs."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets" / "harness"))

from PIL import Image, ImageOps
from bridge import pixel_tile_index, tile_look_has_signal, verify_measurement


def require(condition, message):
    if not condition:
        raise SystemExit(message)


boxes = [(32, 32, 64, 64), (32, 33, 64, 65), (32, 31, 64, 63)]
image = Image.new("RGB", (96, 96), (128, 128, 128))
tiles = pixel_tile_index(ImageOps.grayscale(image))
require(not tile_look_has_signal(image, tiles, boxes), "Uniform look should skip OCR")
for color in [(123, 123, 123), (129, 128, 128)]:
    image.putpixel((48, 48), color)
    tiles = pixel_tile_index(ImageOps.grayscale(image))
    require(not tiles.any(), "Control pixel should remain below the tile contrast threshold")
    require(tile_look_has_signal(image, tiles, boxes), "Weak signal should still reach OCR")

agree = verify_measurement("15,0 mm\f15.0 mm\f15.00 mm")
disagree = verify_measurement("6.6 mm\f6.0 mm\f6.6 mm")
missing = verify_measurement("6.6 mm\f\f6.6 mm")
require(agree["status"] == "accepted" and agree["value"] == "15.0 mm", "Equal measurements should agree")
require(disagree["reason"] == "disagreement" and disagree["value"] is None, "Disagreement must remain uncertain")
require(missing["reason"] == "unreadable_sample" and missing["value"] is None, "Incomplete evidence must remain uncertain")
print("PASS uniform, weak signal, color signal, decimal normalization, disagreement, and unreadable samples")
```

### `scripts/compare-logs.py`

```python
"""Validate equivalent OCR results and summarize the tile A/B benchmark."""
from pathlib import Path
import re
from statistics import median
import sys

METRICS = re.compile(r"server_ms=([0-9.]+) roundtrip_ms=([0-9.]+)")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def records(log, prefix):
    return [line for line in log if line.startswith(prefix)]


def compare(results, runs):
    measurements = {0: [], 1: []}
    for run in range(1, runs + 1):
        logs = [(results / f"tile-{mode}-{run}.log").read_text().splitlines() for mode in (0, 1)]
        for mode, log in enumerate(logs):
            require("TEST_DONE failures=0" in log, f"Godot checks failed for mode {mode}, run {run}")
            looks = records(log, "OCR focus ")
            require(len(looks) == 3, f"Expected three focus looks in mode {mode}, run {run}")
            require(looks[-1].endswith(f"invoked={str(mode == 0).lower()}"), f"Unexpected blank OCR route in run {run}")
            timings = []
            for line in looks:
                match = METRICS.search(line)
                require(match, f"Focus timing missing: {line}")
                timings.append(tuple(map(float, match.groups())))
            measurements[mode].append(timings)
        for prefix, count in (("OCR_TEXT ", 6), ("MEASUREMENT ", 3)):
            baseline, enabled = (records(log, prefix) for log in logs)
            require(len(baseline) == count and len(enabled) == count, f"Missing {prefix.strip()} records in run {run}")
            require(baseline[:-1] == enabled[:-1], f"Nonblank {prefix.strip()} changed in run {run}")
    print(f"PASS {runs} A/B pairs preserved nonblank OCR and measurement results")
    for look, name in enumerate(("faint", "clear", "blank")):
        times = [tuple(median(run[look][index] for run in measurements[mode]) for index in (0, 1)) for mode in (0, 1)]
        before, after = times
        print(f"{name}: server {before[0]:.2f} -> {after[0]:.2f} ms, Godot {before[1]:.2f} -> {after[1]:.2f} ms")
    print(f"Full logs: {results}")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), int(sys.argv[2]))
```

### `scripts/run-ab.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

skill_root="$(cd -- "$(dirname -- "$0")/.." && pwd)"
ocr_python="${OCR_PYTHON_BIN:-python3}"
ocr_godot="${OCR_GODOT_BIN:-godot}"
ocr_tesseract="${OCR_TESSERACT_BIN:-tesseract}"
results="${1:?Usage: run-ab.sh /absolute/path/to/new-results [repeat-count]}"
runs="${2:-3}"
if [[ "$results" != /* || ! "$runs" =~ ^[1-9][0-9]*$ ]]; then
  echo "Provide an absolute results path and a positive repeat count." >&2
  exit 2
fi
for binary in "$ocr_python" "$ocr_godot" "$ocr_tesseract" timeout; do
  command -v "$binary" >/dev/null || { echo "Missing dependency: $binary" >&2; exit 2; }
done
PYTHONPATH="$skill_root/assets/harness${PYTHONPATH:+:$PYTHONPATH}" "$ocr_python" -B - <<'PY'
from pathlib import Path
from bridge import PATHS

missing = [f"{key}: {path}" for key, path in PATHS.items()
           if not Path(path).is_absolute() or not Path(path).is_file()]
if missing:
    raise SystemExit("Reference PDFs require existing absolute paths:\n" + "\n".join(missing))
PY
mkdir -p -- "$results"
if compgen -G "$results/tile-*.log" >/dev/null; then
  echo "The results path already contains benchmark logs. Use a fresh directory." >&2
  exit 2
fi
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
cp -R -- "$skill_root/assets/harness/." "$scratch/"
for mode in 0 1; do
  for ((run = 1; run <= runs; run++)); do
    printf '\nTILE_GATE=%s RUN=%s\n' "$mode" "$run"
    DOCUMENT_OCR_TILE_GATE="$mode" timeout 25 bash "$scratch/run.sh" 2>&1 \
      | tee "$results/tile-$mode-$run.log"
  done
done
"$ocr_python" -B "$skill_root/scripts/compare-logs.py" "$results" "$runs"
```
