#!/usr/bin/env python3
"""Crop one part out of a photo and save a web-sized image for the inventory.

Usage:
  python3 tools/crop.py SOURCE OUT [--box X0 Y0 X1 Y1] [--rotate DEG] [--size PX]

  --box     crop area as fractions of the raw image (0..1), e.g. 0.2 0.3 0.7 0.8
            Coordinates are in the file's raw pixel orientation (EXIF is ignored,
            because phone photos taken flat on a table often have a wrong EXIF tag).
  --rotate  counter-clockwise degrees applied after cropping (90, 180, 270 / -90)
  --size    longest edge of the output in pixels (default 900)
"""
import argparse
import sys
from pathlib import Path

from PIL import Image


def crop(source, out, box=None, rotate=0, size=900):
    im = Image.open(source)
    im.load()
    im = im.convert("RGB")
    if box:
        x0, y0, x1, y1 = box
        w, h = im.size
        im = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
    if rotate:
        im = im.rotate(rotate, expand=True)
    im.thumbnail((size, size))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=85, optimize=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source")
    p.add_argument("out")
    p.add_argument("--box", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--rotate", type=int, default=0)
    p.add_argument("--size", type=int, default=900)
    a = p.parse_args()
    if a.box and not all(0 <= v <= 1 for v in a.box):
        sys.exit("--box values must be fractions between 0 and 1")
    print(crop(a.source, a.out, a.box, a.rotate, a.size))
