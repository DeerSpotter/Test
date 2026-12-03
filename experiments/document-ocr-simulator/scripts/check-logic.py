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
