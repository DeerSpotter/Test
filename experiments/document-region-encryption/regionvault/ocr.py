"""Trusted local OCR. Crop coordinates are zero-based PDF page points."""
import numpy as np
from PIL import Image, ImageOps


def focus(crop, scale):
    # Trim only pure white margins. Never pull pixels from neighboring fields.
    box = ImageOps.invert(crop).getbbox()
    if box is None:
        return None
    ink = crop.crop(box)
    enlarged = ink.resize((ink.width*scale, ink.height*scale), Image.Resampling.LANCZOS)
    return ImageOps.expand(enlarged, 8, fill=255)


def local_reader(api):
    # Identical crops within this document share recognition, never permissions.
    cache = {}

    def recognize(crops, scale=2):
        lines = []
        for crop in crops:
            image = focus(crop, scale)
            if image is None:
                lines.append("")
                continue
            key = (image.size, image.tobytes())
            if key not in cache:
                api.SetImage(image)
                cache[key] = api.GetUTF8Text().strip()
            lines.append(cache[key])
        return lines
    return recognize


def rapid_read(engine, image):
    result, _ = engine(np.asarray(image.convert("RGB")), use_det=False, use_cls=False)
    return result[0][0].strip() if result else ""


def verified_crop(page, bounds, api, engine):
    import fitz
    rect = fitz.Rect(bounds)
    if page.rotation or rect.is_empty or not page.rect.contains(rect):
        raise ValueError("Expected an unrotated, in-page crop")
    pixels = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=rect, colorspace=fitz.csGRAY)
    crop = Image.frombytes("L", (pixels.width, pixels.height), pixels.samples)
    first = local_reader(api)([crop], scale=1)[0]
    second = rapid_read(engine, crop)
    if not first or first != second:
        raise ValueError("Crop requires review because OCR engines did not agree")
    return first
