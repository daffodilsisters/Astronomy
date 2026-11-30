"""
Builds the Daffodil Sisters site into docs/ (GitHub Pages serves that folder).

    python build.py            # real entries only
    python build.py --samples  # include sample entries, for previewing the design

Each object is one file in objects/, e.g. objects/moon.md -> daffodilsisters.com/moon/
Its pictures live next to its page, in docs/<slug>/ (uploaded straight there; the build never deletes them).
The landing-page panorama is docs/milkyway.jpg (NASA/Goddard SVS Deep Star Maps 2020, galactic).
The text boxes under it come from home.md.
"""

import argparse
import hashlib
import html
import json
import re
import shutil
from urllib.parse import quote
from datetime import date
from pathlib import Path

import markdown
import yaml

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
DOMAIN = "daffodilsisters.com"


def load_objects(include_samples):
    objs = []
    for f in sorted((ROOT / "objects").glob("*.md")):
        text = f.read_text()
        _, front, body = text.split("---", 2)
        o = yaml.safe_load(front)
        if o.get("sample") and not include_samples:
            continue
        o["slug"] = f.stem
        o["intro_html"] = markdown.markdown(body.strip())
        o["nights"] = sorted(o.get("nights", []), key=lambda n: str(n["date"]), reverse=True)
        objs.append(o)
    return objs


def md(s):
    return markdown.markdown(s or "")


def fmt_date(d):
    d = d if isinstance(d, date) else date.fromisoformat(str(d))
    return d.strftime("%B %-d, %Y").replace(" 0", " ")


def media(o, name):
    return f"/{o['slug']}/{quote(name)}" if name else ""


def asset_version(name):
    """Short fingerprint of a site/ file, so browsers fetch the new copy as soon as it changes."""
    return hashlib.sha1((ROOT / "site" / name).read_bytes()).hexdigest()[:8]


def page(title, body, extra_head=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="/style.css?v={asset_version('style.css')}">
{extra_head}
</head>
<body>
<header class="site-header">
  <a class="brand" href="/"><span class="flower">✿</span> Daffodil Sisters</a>
</header>
<main>
{body}
</main>
<footer class="site-footer">Photographed under dark Vermont and Maine skies.</footer>
</body>
</html>"""


def about_html():
    """home.md -> one box per '## ' heading, shown under the panorama."""
    f = ROOT / "home.md"
    if not f.exists():
        return ""
    boxes = []
    for chunk in f.read_text().split("\n## ")[1:]:
        title, _, body = chunk.partition("\n")
        boxes.append(f'<div class="about-box"><h3>{html.escape(title.strip())}</h3>'
                     f'{markdown.markdown(body.strip())}</div>')
    if (ROOT / "basics.md").exists():
        boxes.append('<a class="about-box basics-link" href="/basics/"><h3>Astronomy Basics <span class="arrow">→</span></h3></a>')
    return f'<section class="about">{"".join(boxes)}</section>'


TYPES = {   # the tags basics.md can use, and the "type:" values an objects/ file can have
    "star", "planet",
    "emission-nebula", "reflection-nebula", "dark-nebula", "planetary-nebula", "supernova-remnant",
    "spiral-galaxy", "elliptical-galaxy", "lenticular-galaxy", "irregular-galaxy",
    "open-cluster", "globular-cluster", "embedded-cluster", "super-star-cluster",
}


def build_basics(objs):
    """basics.md -> /basics/. Each [[type]] tag becomes links to what we've published of that type."""
    f = ROOT / "basics.md"
    if not f.exists():
        return None
    text = re.sub(r"<!--.*?-->", "", f.read_text(), flags=re.S)

    def links(m):
        shot = [o for o in objs if str(o.get("type", "")).strip().lower() == m.group(1)]
        if not shot:
            return ""
        items = ", ".join(f'<a href="/{o["slug"]}/">{html.escape(o["name"])}</a>' for o in shot)
        return f'<span class="shot">We\'ve photographed: {items}</span>'

    body_html = markdown.markdown(extensions=["md_in_html"], text=re.sub(r"\s*\[\[([a-z-]+)\]\]", lambda m: " " + links(m), text))
    body = f"""
<article class="object basics">
  {body_html}
  <p class="back"><a href="/">← Back to the sky</a></p>
</article>"""
    return page("Astronomy Basics · Daffodil Sisters", body)


def build_home(objs):
    # the Moon and planets move around, so they get a page and a card but no daffodil
    sky = [o for o in objs if not o.get("solar_system")]

    def thumb(o):
        # newest telescope photo; before there is one, fall back to a drawing
        for n in o["nights"]:
            if n.get("photo"):
                return media(o, n["photo"])
        for n in o["nights"]:
            for side in ("left", "right"):
                if (n.get(side) or {}).get("drawing"):
                    return media(o, n[side]["drawing"])
        return ""

    data = {
        "deep": [
            {"name": o["name"], "slug": o["slug"], "ra": o["ra"], "dec": o["dec"],
             "kind": o.get("kind", ""), "img": thumb(o), "nights": len(o["nights"])}
            for o in sky
        ],
    }

    # newest entries first; the landing page shows the five most recent
    def latest(o):
        return max((str(n["date"]) for n in o["nights"]), default="")
    recent = sorted(objs, key=latest, reverse=True)[:5]

    cards = "\n".join(
        f"""<a class="card" href="/{o['slug']}/">
  <img src="{thumb(o)}" alt="{html.escape(o['name'])}" loading="lazy">
  <div class="card-text"><h3>{html.escape(o['name'])}</h3>
  <p>{html.escape(o.get('kind', ''))} · {len(o['nights'])} night{'s' if len(o['nights']) != 1 else ''}</p></div>
</a>""" for o in recent
    ) or '<p class="empty">Our first night under the stars is coming soon.</p>'

    body = f"""
<section class="sky-wrap">
  <svg id="sky" viewBox="0 0 2000 1000" role="img" aria-label="The Milky Way, with a daffodil on everything we've found"></svg>
  <div id="tip" class="tip" hidden></div>
</section>
<p class="credit">NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2: <a href="https://gea.esac.esa.int/archive/documentation/GDR2/Miscellaneous/sec_credit_and_citation_instructions/">ESA/Gaia/DPAC</a>. Constellation figures based on those developed for the IAU by Alan MacRobert of Sky and Telescope magazine (Roger Sinnott and Rick Fienberg).</p>
{about_html()}
<section>
  <h2 class="section-title">Most recent</h2>
  <div class="grid">{cards}</div>
</section>
<script>window.SKY_DATA = {json.dumps(data)};</script>
<script src="/sky.js?v={asset_version('sky.js')}"></script>
"""
    return page("Daffodil Sisters", body)


def photo_block(o, n):
    if n.get("photo"):
        return f'<figure><img src="{media(o, n["photo"])}" alt="{html.escape(o["name"])}"></figure>'
    loc = n.get("location") or n.get("sky")
    where = f'<span>{html.escape(loc)}</span>' if loc else ""
    return f'<div class="pending"><span class="flower">✿</span><strong>Photo pending</strong>{where}</div>'


BORTLE = {"Vermont": 3, "Maine": 2}   # our usual skies; a night can override with bortle:


def capture_block(n):
    """Short capture card under 'What we learned', only for nights with a telescope photo."""
    if not n.get("photo"):
        return ""
    loc = n.get("location") or n.get("sky") or ""
    bortle = n.get("bortle") or BORTLE.get(loc)
    time = n.get("total_time", "")
    if n.get("exposures"):
        time = f"{time} ({n['exposures']})" if time else n["exposures"]
    rows = [("Telescope", n.get("telescope")), ("Capture time", time), ("Location", loc),
            ("Sky", f"Bortle {bortle}" if bortle else ""), ("Captured", fmt_date(n["date"])),
            ("Photo", "Daffodil Sisters")]
    cells = "".join(f'<div><dt>{k}</dt><dd>{html.escape(str(v))}</dd></div>' for k, v in rows if v)
    return f'<dl class="capture">{cells}</dl>'


def build_object(o):
    nights = []
    for n in o["nights"]:
        left, right = n.get("left") or {}, n.get("right") or {}

        def side(s, cls):
            img = f'<img src="{media(o, s.get("drawing"))}" alt="Drawing">' if s.get("drawing") else ""
            return f'<div class="side {cls}">{img}<div class="story">{md(s.get("story"))}</div></div>'

        facts = n.get("location") or n.get("sky") or ""
        learned = (f'<div class="learned"><h3>What we learned</h3>{md(n["learned"])}</div>'
                   if n.get("learned") else "")
        nights.append(f"""
<section class="night">
  <p class="date">{fmt_date(n['date'])}{' · ' + html.escape(facts) if facts else ''}</p>
  {photo_block(o, n)}
  <div class="sides">{side(left, 'left')}{side(right, 'right')}</div>
  {learned}
  {capture_block(n)}
</section>""")

    body = f"""
<article class="object">
  <p class="kind">{html.escape(o.get('kind', ''))}</p>
  <h1>{html.escape(o['name'])}</h1>
  <div class="intro-text">{o['intro_html']}</div>
  {''.join(nights)}
  <p class="back"><a href="/">← Back to the sky</a></p>
</article>"""
    return page(f"{o['name']} · Daffodil Sisters", body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", action="store_true")
    args = ap.parse_args()

    objs = load_objects(args.samples)
    # pictures live inside docs/<slug>/, so only the generated pages are replaced
    OUT.mkdir(exist_ok=True)

    for f in (ROOT / "site").iterdir():
        shutil.copy(f, OUT / f.name)
    (OUT / "CNAME").write_text(DOMAIN + "\n")
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
    (OUT / ".nojekyll").write_text("")

    (OUT / "index.html").write_text(build_home(objs))
    basics = build_basics(objs)
    if basics:
        (OUT / "basics").mkdir(exist_ok=True)
        (OUT / "basics" / "index.html").write_text(basics)
    for o in objs:
        bad = o.get("type") and str(o["type"]).strip().lower() not in TYPES
        if bad:
            print(f"  note: objects/{o['slug']}.md has type '{o['type']}', which basics.md doesn't know")
        d = OUT / o["slug"]
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(build_object(o))

    print(f"Built {len(objs)} object page(s) into docs/")


if __name__ == "__main__":
    main()
