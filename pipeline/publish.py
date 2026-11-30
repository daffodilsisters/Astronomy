"""
Publish one night to the Daffodil Sisters site with a single command.

    python pipeline/publish.py "~/Astro/inbox/2026-12-14 Orion Nebula"
    python pipeline/publish.py <night folder> --push               # also commit and push
    python pipeline/publish.py <night folder> --archive /Volumes/AstroRaw   # then move the raws there
    python pipeline/publish.py <night folder> --dry-run            # show what would happen

A night folder holds whatever you have from that night:

    2026-12-14 Orion Nebula/
        Stacked_....fit          the Seestar stack (processed with pipeline/process.py)
                                 or photo.jpg / final.jpg if you already processed it
        left.jpg  (or .heic)     older sister's drawing, any name starting with "left"
        right.jpg (or .heic)     younger sister's drawing, any name starting with "right"
        notes.txt                optional, see below

notes.txt (every part optional):

    Object: The Orion Nebula      # else the folder name after the date, else the FITS OBJECT
    Kind: Nebula
    Type: emission nebula         # links it from the Astronomy Basics page (see basics.md for the list)
    Location: Vermont             # default Vermont
    RA: 5.59                      # only if it can't be found automatically
    Dec: -5.39

    Left:
    In her words...

    Right:
    In her words...

    Learned:
    What we learned together...

What it does:
  1. Works out the object, date and sky position (FITS header, then an online name lookup,
     then RA/Dec in notes.txt).
  2. Processes the stack (or cleans the finished photo) into docs/<object>/<date>.jpg.
  3. Re-saves the drawings as <date>-left.jpg / <date>-right.jpg, upright, web-sized and with
     all phone metadata (GPS included) removed.
  4. Adds the night to objects/<object>.md, creating the file for a new object.
     Re-running for the same date replaces that night instead of adding a duplicate.
  5. Runs build.py. With --push it commits and pushes; with --archive it moves the folder's
     raw files to your archive drive afterwards.
"""

import argparse
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml
from PIL import Image, ImageOps

try:  # iPhone photos are HEIC; pip install pillow-heif to read them
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pillow_heif = None

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

RAW_EXT = {".fit", ".fits", ".fts"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff"}
SOLAR_SYSTEM = {"moon", "the moon", "sun", "the sun", "mercury", "venus", "mars",
                "jupiter", "saturn", "uranus", "neptune"}
DEFAULT_TELESCOPE = "ZWO Seestar S50"   # GUESS: matches the README example; override with Telescope: in notes
DRAWING_MAX = 1400                       # same width as the existing Moon drawings


# ---------- reading the night folder ----------
def parse_notes(path):
    """Header lines 'Key: value', then free-text sections under Left: / Right: / Learned:."""
    meta, sections, current = {}, {}, None
    if not path.exists():
        return meta, sections
    for line in path.read_text().splitlines():
        m = re.match(r"^\s*(left|right|learned)\s*:\s*(.*)$", line, re.I)
        if m:
            current = m.group(1).lower()
            sections[current] = [m.group(2)] if m.group(2).strip() else []
            continue
        if current:
            sections[current].append(line)
            continue
        m = re.match(r"^\s*([A-Za-z_ ]+?)\s*:\s*(.+?)\s*(#.*)?$", line)
        if m:
            meta[m.group(1).strip().lower()] = m.group(2).strip()
    sections = {k: "\n".join(v).strip() + "\n" for k, v in sections.items() if "\n".join(v).strip()}
    return meta, sections


def folder_date_and_name(folder):
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[\s_-]*(.*)$", folder.name)
    if m:
        return m.group(1), m.group(2).strip() or None
    return None, folder.name


def read_fits_header(path):
    """GUESS: Seestar stacks carry OBJECT, DATE-OBS, RA/DEC (degrees), EXPTIME and STACKCNT.
    Check against a real stack; anything missing just falls through to the next source."""
    from astropy.io import fits
    h = fits.getheader(path)
    out = {}
    if h.get("OBJECT"):
        out["object"] = str(h["OBJECT"]).strip()
    if h.get("DATE-OBS"):
        out["date"] = str(h["DATE-OBS"])[:10]
    ra, dec = h.get("RA", h.get("OBJCTRA")), h.get("DEC", h.get("OBJCTDEC"))
    if ra is not None and dec is not None:
        try:
            if isinstance(ra, str):        # sexagesimal strings
                from astropy.coordinates import SkyCoord
                import astropy.units as u
                c = SkyCoord(ra, dec, unit=(u.hourangle, u.deg))
                out["ra"], out["dec"] = c.ra.hour, c.dec.deg
            else:                           # degrees
                out["ra"], out["dec"] = float(ra) / 15, float(dec)
        except Exception:
            pass
    n, t = h.get("STACKCNT"), h.get("EXPTIME")
    if n and t:
        sub = float(t) / float(n) if float(t) > 60 else float(t)   # EXPTIME may be total or per-sub
        out["exposures"] = f"{int(n)} × {sub:g} sec"
        out["total_time"] = f"{int(n) * sub / 3600:.1f} hours"
    return out


def lookup_position(name):
    """Online name lookup (CDS Sesame). Needs internet; returns (ra_hours, dec_deg) or None."""
    try:
        from astropy.coordinates import SkyCoord
        c = SkyCoord.from_name(name)
        return round(c.ra.hour, 3), round(c.dec.deg, 2)
    except Exception:
        return None


def slugify(s):
    s = re.sub(r"^the\s+", "", s.strip(), flags=re.I)
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ---------- objects/<slug>.md ----------
class Literal(str):
    pass


class Dumper(yaml.SafeDumper):
    """Indents list items under their key, matching the hand-written object files."""
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


Dumper.add_representer(Literal, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|"))


def literalize(x):
    if isinstance(x, dict):
        return {k: literalize(v) for k, v in x.items()}
    if isinstance(x, list):
        return [literalize(v) for v in x]
    if isinstance(x, str) and "\n" in x:
        return Literal(x)
    return x


def find_object_file(name, slug):
    for f in (ROOT / "objects").glob("*.md"):
        front = yaml.safe_load(f.read_text().split("---", 2)[1]) or {}
        if f.stem == slug or str(front.get("name", "")).lower() in {name.lower(), f"the {name.lower()}"}:
            return f
    return ROOT / "objects" / f"{slug}.md"


def write_object(path, header, night):
    if path.exists():
        _, front, body = path.read_text().split("---", 2)
        obj = yaml.safe_load(front) or {}
    else:
        obj, body = dict(header), "\n"
    for k, v in header.items():          # fill in anything new, never overwrite what's there
        obj.setdefault(k, v)
    nights = [n for n in obj.get("nights", []) if str(n.get("date")) != night["date"]]
    nights.append(night)
    obj["nights"] = sorted(nights, key=lambda n: str(n["date"]))
    text = yaml.dump(literalize(obj), Dumper=Dumper, sort_keys=False,
                     allow_unicode=True, width=1000)
    path.write_text(f"---\n{text}---{body}")


# ---------- images ----------
def clean_image(src, dst, max_width):
    """Upright, resized, saved as a brand-new JPEG with no metadata at all (no GPS)."""
    if src.suffix.lower() in {".heic", ".heif"} and pillow_heif is None:
        sys.exit(f"{src.name} is HEIC. Run: pip install pillow-heif")
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if im.width > max_width:
        im = im.resize((max_width, round(im.height * max_width / im.width)), Image.LANCZOS)
    clean = Image.new("RGB", im.size)
    clean.paste(im)
    dst.parent.mkdir(parents=True, exist_ok=True)
    clean.save(dst, "JPEG", quality=88, optimize=True)


def run(cmd, dry):
    print("  $", " ".join(str(c) for c in cmd))
    if not dry:
        subprocess.run(cmd, check=True, cwd=ROOT)


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser(description="Publish one night to daffodilsisters.com")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--push", action="store_true", help="git commit and push when done")
    ap.add_argument("--archive", type=Path, help="move the night folder here afterwards (raws included)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    folder = a.folder.expanduser().resolve()
    files = [f for f in folder.iterdir() if f.is_file() and not f.name.startswith(".")]
    raws = sorted(f for f in files if f.suffix.lower() in RAW_EXT)
    imgs = [f for f in files if f.suffix.lower() in IMG_EXT]
    left = next((f for f in imgs if f.stem.lower().startswith("left")), None)
    right = next((f for f in imgs if f.stem.lower().startswith("right")), None)
    photo = next((f for f in imgs if f not in (left, right)
                  and re.match(r"^(photo|final)", f.stem, re.I)), None)
    stack = next((f for f in raws if "stack" in f.name.lower()), raws[0] if raws else None)

    meta, text = parse_notes(folder / "notes.txt")
    fdate, fname = folder_date_and_name(folder)
    fits_info = read_fits_header(stack) if stack else {}

    name = meta.get("object") or fname or fits_info.get("object")
    night_date = meta.get("date") or fdate or fits_info.get("date") or date.today().isoformat()
    if not name:
        sys.exit("Couldn't tell what object this is. Add 'Object: ...' to notes.txt.")
    solar = name.lower() in SOLAR_SYSTEM
    slug = meta.get("slug") or slugify(name)
    obj_file = find_object_file(name, slug)
    slug = obj_file.stem
    out_dir = ROOT / "docs" / slug

    header = {"name": name, "kind": meta.get("kind", "Our Moon" if name.lower() in {"moon", "the moon"} else "")}
    if solar:
        header["solar_system"] = True
    elif not obj_file.exists():
        if "ra" in meta and "dec" in meta:
            pos = float(meta["ra"]), float(meta["dec"])
        elif "ra" in fits_info:
            pos = round(fits_info["ra"], 3), round(fits_info["dec"], 2)
        else:
            pos = lookup_position(name)
        if not pos:
            sys.exit(f"Couldn't find where {name} is in the sky. Add 'RA:' (hours) and 'Dec:' (degrees) to notes.txt.")
        header["ra"], header["dec"] = pos
    if meta.get("type"):   # links the object from the Astronomy Basics page, e.g. "Type: emission nebula"
        header["type"] = re.sub(r"[\s_]+", "-", meta["type"].strip().lower())
        if not header["kind"]:
            header["kind"] = header["type"].replace("-", " ").capitalize()
    if not header["kind"]:
        header.pop("kind")

    night = {"date": night_date}
    print(f"Publishing {name} · {night_date} -> daffodilsisters.com/{slug}/")

    if stack or photo:
        night["photo"] = f"{night_date}.jpg"
        dst = out_dir / night["photo"]
        if photo:
            print(f"  photo  {photo.name} -> {dst.relative_to(ROOT)}")
            if not a.dry_run:
                clean_image(photo, dst, 2400)
        else:
            run([PY, "pipeline/process.py", stack, dst], a.dry_run)
        night["telescope"] = meta.get("telescope", DEFAULT_TELESCOPE)
        for k in ("total_time", "exposures"):
            if meta.get(k.replace("_", " ")) or fits_info.get(k):
                night[k] = meta.get(k.replace("_", " ")) or fits_info[k]
    night["location"] = meta.get("location", "Vermont")
    if meta.get("bortle"):
        night["bortle"] = int(meta["bortle"])

    for side, src in (("left", left), ("right", right)):
        entry = {}
        if src:
            entry["drawing"] = f"{night_date}-{side}.jpg"
            print(f"  {side:6} {src.name} -> docs/{slug}/{entry['drawing']}")
            if not a.dry_run:
                clean_image(src, out_dir / entry["drawing"], DRAWING_MAX)
        if text.get(side):
            entry["story"] = text[side]
        if entry:
            night[side] = entry
    if text.get("learned"):
        night["learned"] = text["learned"]

    print(f"  entry  {obj_file.relative_to(ROOT)} ({'new object' if not obj_file.exists() else 'adding night'})")
    if a.dry_run:
        print(yaml.dump(literalize(night), Dumper=Dumper, sort_keys=False, allow_unicode=True))
        return
    write_object(obj_file, header, night)
    run([PY, "build.py"], False)

    # last check before anything leaves the computer: no picture in the repo may carry GPS/EXIF
    if subprocess.run([PY, "pipeline/strip_metadata.py", "--check"], cwd=ROOT).returncode:
        sys.exit("A picture above still has hidden metadata. Run: python pipeline/strip_metadata.py")

    if a.push:
        run(["git", "add", "objects", "docs"], False)
        run(["git", "commit", "-m", f"{name}: {night_date}"], False)
        run(["git", "push"], False)
    else:
        print("\nPreview with:  python -m http.server -d docs   then open http://localhost:8000")
        print("Publish with:  git add objects docs && git commit -m 'new night' && git push")

    if a.archive:
        dest = a.archive.expanduser() / folder.name
        print(f"  archive {folder} -> {dest}")
        shutil.move(str(folder), str(dest))


if __name__ == "__main__":
    main()
