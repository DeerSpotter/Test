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
