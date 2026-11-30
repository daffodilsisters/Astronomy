"""
Safety net: removes all hidden metadata (GPS location, phone model, time) from every
picture in the repo, rewriting only the files that actually carry any.

    python pipeline/strip_metadata.py          # clean in place, list what changed
    python pipeline/strip_metadata.py --check  # only report; exit 1 if anything has GPS/EXIF

publish.py already cleans every photo and drawing before it reaches the repo. This script
is for pictures that arrive another way (for example uploaded straight on github.com) and
runs automatically in the GitHub build. Note that a picture uploaded on github.com is in the
repo's history from the moment of upload, even after this cleans it, so phone photos should
go through publish.py.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pillow_heif = None

ROOT = Path(__file__).resolve().parent.parent
EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
SKIP = {".git", ".venv", "raw", "samples"}
KEEP_INFO = {"dpi", "jfif", "jfif_version", "jfif_unit", "jfif_density", "progressive", "progression",
             "adobe", "adobe_transform", "transparency", "gamma", "icc_profile"}


def dirty(im, data):
    """True if the picture carries EXIF, XMP, comments or any GPS tag."""
    if len(im.getexif()) or im.format in ("HEIF", "MPO"):
        return True
    if set(im.info) - KEEP_INFO:   # XMP, comments, text chunks
        return True
    return b"GPSLatitude" in data or b"exif:GPS" in data


def clean(path):
    im = Image.open(path)
    fmt = im.format
    out = ImageOps.exif_transpose(im)                 # keep it the right way up
    fresh = Image.new(out.mode, out.size)
    fresh.paste(out)
    save_fmt = "JPEG" if fmt in ("HEIF", "MPO") else fmt
    kw = {"quality": 92, "optimize": True} if save_fmt == "JPEG" else {}
    if save_fmt == "JPEG" and fresh.mode not in ("RGB", "L"):
        fresh = fresh.convert("RGB")
    fresh.save(path, save_fmt, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    found = []
    for p in sorted(ROOT.rglob("*")):
        if p.suffix.lower() not in EXT or SKIP & set(p.relative_to(ROOT).parts):
            continue
        if p.suffix.lower() in {".heic", ".heif"} and pillow_heif is None:
            print(f"  can't read {p.relative_to(ROOT)}: pip install pillow-heif")
            found.append(p)
            continue
        data = p.read_bytes()
        with Image.open(p) as im:
            if not dirty(im, data):
                continue
        found.append(p)
        print(f"  {'has metadata' if a.check else 'cleaned'}: {p.relative_to(ROOT)}")
        if not a.check:
            clean(p)

    if not found:
        print("All pictures are clean.")
    if a.check and found:
        sys.exit(1)


if __name__ == "__main__":
    main()
