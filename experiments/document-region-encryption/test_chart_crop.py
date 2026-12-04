"""Run locally with Python, Pillow, DejaVu Sans and Tesseract English on PATH."""
import io
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageChops


def read(image):
    data = io.BytesIO()
    image.save(data, format="PNG")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "7"],
        input=data.getvalue(), capture_output=True, timeout=20,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode())
    return result.stdout.decode().strip()


def trial(size, gap, font_path="DejaVuSans.ttf"):
    font = ImageFont.truetype(font_path, size)
    chart = Image.new("L", (720, 210), 255)
    draw = ImageDraw.Draw(chart)
    draw.text((12, 8), "Pressure drop at 2.0 m/s", font=font, fill=0)
    draw.text((12, 54), "Connector A", font=font, fill=0)
    draw.rectangle((12, 130, 190, 157), fill=90)
    x, y = 200, 120
    target = "42.7 Pa"
    draw.text((x, y), target, font=font, fill=0)
    end = draw.textbbox((x, y), target, font=font)[2]
    protected_x = end + gap
    clean = chart.copy()
    draw.text((protected_x, y), "98765", font=font, fill=0)
    mask = ImageChops.difference(chart, clean)
    for mode, right in (("tight", end), ("padded", end + 12), ("wide", 720)):
        box = (x - 4, y - 4, right, y + size + 12)
        exposed = mask.crop(box).getbbox() is not None
        output = read(chart.crop(box))
        print(size, gap, mode, exposed, repr(output), flush=True)
        if mode == "tight" and (exposed or output != target):
            raise AssertionError("Tight crop failed privacy or transcription")
        if mode == "wide" and (not exposed or "98765" not in re.sub(r"\s", "", output)):
            raise AssertionError("Full-row control did not recover protected digits")


if __name__ == "__main__":
    for size in (24, 36):
        for gap in (2, 8, 16):
            trial(size, gap)
