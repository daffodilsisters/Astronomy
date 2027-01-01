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
        check_nights(o)
        objs.append(o)
    return objs


def md(s):
    return markdown.markdown(s or "")


def fmt_date(d):
    d = d if isinstance(d, date) else date.fromisoformat(str(d))
    return d.strftime("%B %-d, %Y").replace(" 0", " ")


def capture_dates(n):
    """The nights that went into this entry's picture: its captured: list, or just its date."""
    dates = n.get("captured") or [n["date"]]
    return sorted({str(d) for d in (dates if isinstance(dates, list) else [dates])})


def fmt_dates(n):
    """'December 10 and December 17, 2026' for a picture that combines nights."""
    ds = [fmt_date(d) for d in capture_dates(n)]
    if len({d[-4:] for d in ds}) == 1:
        ds = [d[:-6] for d in ds[:-1]] + ds[-1:]
    return ds[0] if len(ds) == 1 else ", ".join(ds[:-1]) + " and " + ds[-1]


def night_count(o):
    return len({d for n in o["nights"] for d in capture_dates(n)})


def check_nights(o):
    """Stop the build when a page says 'over N nights' but doesn't list those N nights."""
    for n in o["nights"]:
        said = re.search(r"(\d+) nights", str(n.get("total_time", "")))
        dates = capture_dates(n)
        for d in dates:
            date.fromisoformat(d)
        if (int(said[1]) if said else 1) != len(dates) or str(n["date"]) != dates[-1]:
            raise SystemExit(f"{o['slug']}: list every night in the picture under captured:, set date: to the "
                             f"last one, and write 'over N nights' in total_time (listed: {', '.join(dates)})")


def media(o, name):
    return f"/{o['slug']}/{quote(name)}" if name else ""


def asset_version(name):
    """Short fingerprint of a site/ file, so browsers fetch the new copy as soon as it changes."""
    return hashlib.sha1((ROOT / "site" / name).read_bytes()).hexdigest()[:8]


# Daffodil icon: exactly the sky-map marker from site/sky.js daffodil() (keep the two in step).
DAFFODIL = ('<svg class="daffodil-icon" viewBox="-14.5 -14.5 29 29" width="1em" height="1em" aria-hidden="true">'
            + "".join(f'<ellipse cx="0" cy="-7" rx="3.6" ry="7" fill="#fbe9a0" stroke="#e9c94f" '
                      f'stroke-width="0.6" transform="rotate({i * 60})"/>' for i in range(6))
            + '<circle r="4.6" fill="#f2a91d" stroke="#c9780c" stroke-width="0.9" stroke-dasharray="1.6 1"/>'
            '<circle r="1.8" fill="#d9840f"/></svg>')


def page(title, body, extra_head=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400..700;1,400..700&display=swap">
<link rel="stylesheet" href="/style.css?v={asset_version('style.css')}">
{extra_head}
</head>
<body>
<header class="site-header">
  <a class="brand" href="/"><span class="flower">{DAFFODIL}</span> Daffodil Sisters</a>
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


PLURAL = {"nebula": "Nebulae", "galaxy": "Galaxies", "star cluster": "Star clusters"}


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def basics_text():
    f = ROOT / "basics.md"
    return re.sub(r"<!--.*?-->", "", f.read_text(), flags=re.S) if f.exists() else ""


def categories():
    """The big boxes on basics.md (Star, Planet, Nebula, Galaxy, Star cluster), in page order.
    Each becomes a legend line on the sky map and its own page at /basics/<slug>/."""
    cats = []
    for box in re.findall(r'<div class="b-box"[^>]*>(.*?)</div>', basics_text(), flags=re.S):
        m = re.search(r"\*\*(.+?):\*\*\s*(.*?)(?:\n\s*\n|$)", box.strip(), flags=re.S)
        if not m:
            continue
        title, intro = m.group(1).strip(), m.group(2).strip()
        tag = re.search(r"\[\[([a-z-]+)\]\]", intro)
        subs = []
        for name, desc in re.findall(r"^\s*- \*(.+?):\*\s*(.+)$", box, flags=re.M):
            t = re.search(r"\[\[([a-z-]+)\]\]", desc)
            subs.append({"name": name.strip(), "tag": t.group(1) if t else "",
                         "desc": re.sub(r"\s*\[\[[a-z-]+\]\]", "", desc).strip()})
        cats.append({"title": title, "slug": slugify(title),
                     "plural": PLURAL.get(title.lower(), title + "s"),
                     "tag": tag.group(1) if tag else "",
                     "intro": re.sub(r"\s*\[\[[a-z-]+\]\]", "", intro),
                     "subs": subs})
    return cats


def obj_type(o):
    return str(o.get("type", "")).strip().lower()


def category_of(o, cats):
    """Which big box an object belongs to: by its type:, or else by its kind: (e.g. "Nebula")."""
    t, kind = obj_type(o), str(o.get("kind", "")).strip().lower()
    for c in cats:
        if t and (t == c["tag"] or t in {s["tag"] for s in c["subs"]}):
            return c["slug"]
    for c in cats:
        if kind in (c["title"].lower(), c["plural"].lower()):
            return c["slug"]
    return ""


def build_basics(objs):
    """basics.md -> /basics/. Each [[type]] tag becomes links to what we've published of that type,
    and each big box links to its category page."""
    text = basics_text()
    if not text:
        return None

    def links(m):
        shot = [o for o in objs if obj_type(o) == m.group(1)]
        if not shot:
            return ""
        items = ", ".join(f'<a href="/{o["slug"]}/">{html.escape(o["name"])}</a>' for o in shot)
        return f'<span class="shot">We\'ve photographed: {items}</span>'

    def box(m):
        inner = re.sub(r"\*\*(.+?):\*\*",
                       lambda t: f'<strong><a class="box-link" href="/basics/{slugify(t.group(1))}/">{t.group(1)}</a>:</strong>',
                       m.group(2), count=1)
        return f'<div class="b-box linked"{m.group(1)}>{inner}</div>'

    text = re.sub(r'<div class="b-box"([^>]*)>(.*?)</div>', box, text, flags=re.S)
    body_html = markdown.markdown(extensions=["md_in_html"], text=re.sub(r"\s*\[\[([a-z-]+)\]\]", lambda m: " " + links(m), text))
    bg = BASICS_BACKGROUND
    body_html = body_html.replace("<h2>Measuring the Sky", bg_window(bg) + "\n<h2>Measuring the Sky", 1)
    body = f"""
<article class="object basics">
  {body_html}
  <p class="back"><a href="/">← Back to the sky</a></p>
</article>"""
    return bg_page("Astronomy Basics · Daffodil Sisters", body, bg)


def card(o):
    return f"""<a class="card" href="/{o['slug']}/">
  <img src="{thumb(o)}" alt="{html.escape(o['name'])}" loading="lazy">
  <div class="card-text"><h3>{html.escape(o['name'])}</h3>
  <p>{html.escape(o.get('kind', ''))} · {night_count(o)} night{'s' if night_count(o) != 1 else ''}</p></div>
</a>"""


def cards_or_soon(shot):
    if not shot:
        return '<p class="empty">Nothing yet, coming soon.</p>'
    return f'<div class="grid">{"".join(card(o) for o in shot)}</div>'


def build_category(c, objs, cats):
    """/basics/<slug>/: the box from Astronomy Basics, then everything we've shot, grouped by kind."""
    mine = [o for o in objs if category_of(o, cats) == c["slug"]]
    bg = CATEGORY_BACKGROUNDS.get(c["slug"])   # its own Alyssa picture; the gap sits at the end of the page
    sections = []
    if c["subs"]:
        for s in c["subs"]:
            shot = [o for o in mine if s["tag"] and obj_type(o) == s["tag"]]
            sections.append(f"""<section class="sub">
  <h2>{html.escape(s['name'])}</h2>
  <div class="sub-desc">{markdown.markdown(s['desc'][:1].upper() + s['desc'][1:])}</div>
  {cards_or_soon(shot)}
</section>""")
        known = {s["tag"] for s in c["subs"]}
        other = [o for o in mine if obj_type(o) not in known]
        if other:
            sections.append(f'<section class="sub"><h2>Other</h2>{cards_or_soon(other)}</section>')
    else:
        sections.append(f'<section class="sub"><h2>What we\'ve photographed</h2>{cards_or_soon(mine)}</section>')

    body = f"""
<article class="object basics category">
  <p class="kind"><a href="/basics/">Astronomy Basics</a></p>
  <h1>{html.escape(c['plural'])}</h1>
  <div class="b-box">{markdown.markdown(f"**{c['title']}:** {c['intro']}")}</div>
  {''.join(sections)}
  {bg_window(bg) if bg else ''}
  <p class="back"><a href="/basics/">← Astronomy Basics</a> &nbsp; <a href="/">← Back to the sky</a></p>
</article>"""
    return bg_page(f"{c['plural']} · Daffodil Sisters", body, bg)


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


def constellations_html():
    """A second copy of the sky map, with NASA's constellation figures laid over the Milky Way.
    Shows up once docs/constellations.png exists (white lines on black, galactic, same map set)."""
    if not (OUT / "constellations.png").exists():
        return ""
    return """<section class="const-wrap">
  <h2 class="section-title">Our sky with the constellations</h2>
  <div class="sky-wrap">
    <svg id="sky-const" class="skymap" data-overlay="/constellations.png" viewBox="0 0 2000 1000" role="img"
         aria-label="The Milky Way with the constellation figures, and a daffodil on everything we've found"></svg>
  </div>
</section>"""


def universe_link():
    if not (ROOT / "universe.yaml").exists():
        return ""
    return ('<a class="ou-link" href="/our-universe/"><h3>🦄 Our Universe <span class="arrow">→</span></h3>'
            '<p>Swipe through the coolest things in the sky and pick our next target.</p></a>')


def build_home(objs):
    cats = categories()
    # the Moon and planets move around, so they get a page and a card but no daffodil
    sky = [o for o in objs if not o.get("solar_system")]

    data = {
        "deep": [
            {"name": o["name"], "slug": o["slug"], "ra": o["ra"], "dec": o["dec"],
             "kind": o.get("kind", ""), "img": thumb(o), "nights": night_count(o),
             "cat": category_of(o, cats)}
            for o in sky
        ],
    }

    # newest entries first; the landing page shows the five most recent
    def latest(o):
        return max((str(n["date"]) for n in o["nights"]), default="")
    recent = sorted(objs, key=latest, reverse=True)[:5]

    cards = "\n".join(card(o) for o in recent) or '<p class="empty">Our first night under the stars is coming soon.</p>'

    # legend under the map: hover a line to light up those daffodils, tap it for that category's page
    legend = "".join(
        f'<a class="leg" href="/basics/{c["slug"]}/" data-cat="{c["slug"]}">'
        f'<span class="leg-flower">{DAFFODIL}</span><span class="leg-name">{html.escape(c["title"])}</span>'
        f'<span class="leg-count">{sum(1 for o in objs if category_of(o, cats) == c["slug"])}</span></a>'
        for c in cats)
    legend_html = (f'<section class="legend"><p class="legend-title">Legend</p>'
                   f'{legend}</section>') if legend else ""

    body = f"""
<section class="sky-wrap">
  <svg id="sky" class="skymap" viewBox="0 0 2000 1000" role="img" aria-label="The Milky Way, with a daffodil on everything we've found"></svg>
</section>
{legend_html}
<p class="credit">NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2: <a href="https://gea.esac.esa.int/archive/documentation/GDR2/Miscellaneous/sec_credit_and_citation_instructions/">ESA/Gaia/DPAC</a>. Constellation figures based on those developed for the IAU by Alan MacRobert of Sky and Telescope magazine (Roger Sinnott and Rick Fienberg).</p>
{about_html()}
{constellations_html()}
{universe_link()}
<section>
  <h2 class="section-title">Most recent</h2>
  <div class="grid">{cards}</div>
</section>
<script>window.SKY_DATA = {json.dumps(data)};</script>
<script src="/constellations.js?v={asset_version('constellations.js')}"></script>
<script src="/sky.js?v={asset_version('sky.js')}"></script>
<div class="astro-bg" aria-hidden="true"><img src="/astronaut.png" alt=""></div>
<script src="/astronaut.js?v={asset_version('astronaut.js')}"></script>
"""
    # Henry 2026-12-18: the rainbow astronaut is the home page background (not on Our Universe)
    return page("Daffodil Sisters", body).replace("<body>", '<body class="astro">', 1)


def universe_match(o, t):
    """Does object page o belong to Our Universe target t (universe: slug, or one of its ids in the name)?"""
    return o.get("universe") == t["slug"] or any(
        re.search(r"(?<![\w])" + re.escape(i) + r"(?![\w])", o["name"]) for i in t["ids"])


def universe_blurb(o):
    """The Our Universe card text for this object (text + more, with 'Look for' last), or None.
    Henry 2026-12-13: object pages use this as their 'What we learned' text."""
    f = ROOT / "universe.yaml"
    if not f.exists():
        return None
    for t in yaml.safe_load(f.read_text()):
        if universe_match(o, t):
            text, more = t.get("text", "").strip(), (t.get("more") or "").strip()
            if more:
                k = text.find("Look for")
                text = text + " " + more if k < 0 else text[:k] + more + " " + text[k:]
            return text
    return None


def universe_targets(objs):
    """universe.yaml + picture credits, with the gold star and our own photo where we have a page."""
    f = ROOT / "universe.yaml"
    if not f.exists():
        return []
    credits = json.loads((ROOT / "universe_credits.json").read_text()) if (ROOT / "universe_credits.json").exists() else {}
    out = []
    for t in yaml.safe_load(f.read_text()):
        t = dict(t)
        mine = [o for o in objs if not o.get("sample") and universe_match(o, t)]
        mine = [o for o in mine if thumb(o)]
        c = credits.get(t["slug"], {})
        t["got"] = bool(mine)
        t["img"] = thumb(mine[0]) if mine else f"/our-universe/{t['slug']}.jpg"
        t["link"] = f"/{mine[0]['slug']}/" if mine else ""
        t["credit"] = (f'{html.escape(c.get("by", ""))}, {html.escape(c.get("license", ""))}, '
                       f'via <a href="{html.escape(c.get("page", ""))}">Wikimedia Commons</a>') if c else ""
        out.append(t)
    return out


def build_universe(objs):
    targets = universe_targets(objs)
    if not targets:
        return None
    body = f"""
<div class="ou-wrap">
  <div class="ou-top">
    <a class="home" href="/"><span class="flower">{DAFFODIL}</span> Home</a>
    <h1>Our Universe</h1>
    <div id="moon"></div>
    <div class="ou-filter"><button class="on" data-m="all">All</button><button data-m="good">🦄 Good now</button><button data-m="picks">♥ Our picks</button></div>
  </div>
  <div id="deck"></div>
  <p id="empty" hidden>Nothing here yet. Tap the ♥ on a card to add it to your picks!</p>
  <div class="ou-nav"><button id="prev" aria-label="Back">‹</button><div id="jump"></div><button id="next" aria-label="Next">›</button></div>
</div>
<script>window.UNIVERSE = {json.dumps({"targets": targets})};</script>
<script src="/universe.js?v={asset_version('universe.js')}"></script>"""
    return page("Our Universe · Daffodil Sisters", body).replace("<body>", '<body class="ou">', 1)


def photo_block(o, n):
    if n.get("photo"):
        fly = ""
        if o.get("flight") and n is o["nights"][0]:       # rocket-ship flight into this photo (site/viewer.js, tools/split_stars.py)
            d = f"/{o['slug']}/flight/"
            fly = f' data-flight="{d}"' + (f' data-full="{d}photo.jpg"' if (OUT / o["slug"] / "flight" / "photo.jpg").exists() else "")
        return f'<figure><img src="{media(o, n["photo"])}" alt="{html.escape(o["name"])}"{fly}></figure>'
    loc = n.get("location") or n.get("sky")
    where = f'<span>{html.escape(loc)}</span>' if loc else ""
    return f'<div class="pending"><span class="flower">{DAFFODIL}</span><strong>Photo pending</strong>{where}</div>'


BORTLE = {"Vermont": 4, "Maine": 2}   # our usual skies (Vermont measured 2026-12-10); a night can override with bortle:


def sky_text(bortle, mag):
    """'Bortle 4', plus our measured sky brightness when the night has sky_mag: (mag/arcsec²)."""
    s = f"Bortle {bortle}" if bortle else ""
    if mag:
        s = f"{s} (measured {mag} mag/arcsec²)".strip()
    return s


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
            ("Sky", sky_text(bortle, n.get("sky_mag"))), ("Captured", fmt_dates(n)),
            ("Photo", "Daffodil Sisters")]
    cells = "".join(f'<div><dt>{k}</dt><dd>{html.escape(str(v))}</dd></div>' for k, v in rows if v)
    return f'<dl class="capture">{cells}</dl>'


# Henry 2026-12-23: one Alyssa background per kind of object page (docs/backgrounds/), keyed by
# the Astronomy Basics category, e.g. {"galaxy": "galaxy.jpg"}. A page can also pick one itself with
# `background: galaxy.jpg` in its front matter. Pages with neither keep the orchid background.
PAGE_BACKGROUNDS = {"galaxy": "galaxy.jpg", "star": "star.jpg", "planet": "planet.jpg",
                    "nebula": "nebula.jpg", "star-cluster": "star-cluster.jpg"}
# The Astronomy Basics kind pages (/basics/<kind>/) each get their own picture too (Henry 2026-12-23).
CATEGORY_BACKGROUNDS = {"star": "sun-sunspots.jpg", "planet": "planet.jpg", "nebula": "eagle-pillars.jpg",
                        "galaxy": "whirlpool-dj.jpg", "star-cluster": "star-cluster.jpg"}
BASICS_BACKGROUND = "basics-planetarium.jpg"   # Astronomy Basics page, gap just before "Measuring the Sky"
# For each picture: where the middle of Alyssa's scene is (fraction of the picture's height, top = 0),
# and how tall the clear gap under "What we learned" must be to show all of it (same units).
BACKGROUND_FIT = {"galaxy.jpg": (0.31, 0.42), "star.jpg": (0.365, 0.70), "planet.jpg": (0.355, 0.60),
                  "nebula.jpg": (0.38, 0.56), "star-cluster.jpg": (0.36, 0.74), "basics.jpg": (0.40, 0.50),
                  # second batch (2026-12-23): one picture per page, set with `background:` in objects/*.md
                  "galaxies-edge.jpg": (0.42, 0.56), "galaxies-pair.jpg": (0.31, 0.48),
                  "clusters-lantern.jpg": (0.36, 0.50), "clusters-pleiades.jpg": (0.385, 0.58),
                  "nebulae-bubbles.jpg": (0.36, 0.66), "nebulae-butterfly.jpg": (0.32, 0.62),
                  "planets-mars.jpg": (0.37, 0.56), "planets-rings.jpg": (0.37, 0.44),
                  "stars-binary.jpg": (0.40, 0.51), "stars-cradle.jpg": (0.32, 0.46),
                  "basics-compass.jpg": (0.29, 0.49), "basics-measure.jpg": (0.36, 0.54),
                  # third batch (2026-12-23): drawn loosely around real targets
                  "m31-surf.jpg": (0.34, 0.50), "m101-portal.jpg": (0.30, 0.48), "m45-net.jpg": (0.34, 0.63),
                  "globular-snowglobe.jpg": (0.44, 0.58), "open-balloons.jpg": (0.42, 0.66),
                  "basics-planetarium.jpg": (0.40, 0.62), "basics-sextant.jpg": (0.40, 0.72), "sun-sunspots.jpg": (0.39, 0.54),
                  "eagle-pillars.jpg": (0.36, 0.62), "whirlpool-dj.jpg": (0.42, 0.62),
                  # fourth batch (2026-12-23): storybook scenes; spares wait in project files until their pages exist
                  "triangulum.jpg": (0.385, 0.66), "christmas-tree.jpg": (0.41, 0.62), "vega.jpg": (0.375, 0.64),
                  "orion-nebula.jpg": (0.36, 0.52), "heart-nebula.jpg": (0.42, 0.54), "pacman-nebula.jpg": (0.41, 0.64), "rosette-nebula.jpg": (0.42, 0.6),
                  "crab-nebula.jpg": (0.31, 0.62), "jellyfish-nebula.jpg": (0.36, 0.56), "california-nebula.jpg": (0.36, 0.58), "flaming-star-nebula.jpg": (0.345, 0.58),
                  "bode-and-cigar.jpg": (0.415, 0.54), "beehive-cluster.jpg": (0.375, 0.72), "jupiter.jpg": (0.425, 0.58)}


def build_object(o):
    nights = []
    blurb = universe_blurb(o)
    bg = o.get("background") or PAGE_BACKGROUNDS.get(category_of(o, categories()))
    for i, n in enumerate(o["nights"]):
        left, right = n.get("left") or {}, n.get("right") or {}

        def side(s, cls):
            img = f'<img src="{media(o, s.get("drawing"))}" alt="Drawing">' if s.get("drawing") else ""
            return f'<div class="side {cls}">{img}<div class="story">{md(s.get("story"))}</div></div>'

        facts = n.get("location") or n.get("sky") or ""
        # "What we learned" = the Our Universe card text, shown once (first night); objects that
        # aren't in Our Universe fall back to the night's own learned: text.
        text = (blurb if i == 0 else None) if blurb else n.get("learned")
        learned = f'<div class="learned"><h3>What we learned</h3>{md(text)}</div>' if text else ""
        nights.append(f"""
<section class="night">
  <p class="date">{fmt_dates(n)}{' · ' + html.escape(facts) if facts else ''}</p>
  {photo_block(o, n)}
  <div class="sides">{side(left, 'left')}{side(right, 'right')}</div>
  {learned}
  {bg_window(bg) if bg and i == 0 else ''}
  {capture_block(n)}
</section>""")

    body = f"""
<article class="object"{f' data-flight-js="/flight.js?v={asset_version("flight.js")}"' if o.get("flight") else ""}>
  <p class="kind">{html.escape(o.get('kind', ''))}</p>
  <h1>{html.escape(o['name'])}{'<span class="star-mark">*</span>' if o.get('title_note') else ''}</h1>
  {f'<p class="title-note">*{html.escape(o["title_note"])}</p>' if o.get('title_note') else ''}
  <div class="intro-text">{o['intro_html']}</div>
  {''.join(nights)}
  <p class="back"><a href="/">← Back to the sky</a></p>
</article>
<script src="/viewer.js?v={asset_version('viewer.js')}"></script>"""
    return bg_page(f"{o['name']} · Daffodil Sisters", body, bg)


def bg_window(bg):
    """The clear gap where all of Alyssa's scene shows as you scroll past it."""
    return f'<div class="bg-window" style="--win: {BACKGROUND_FIT.get(bg, (0.5, 0.5))[1]}" aria-hidden="true"></div>'


def bg_page(title, body, bg):
    """page(), with one of Henry's Alyssa pictures behind it when bg is set."""
    if not bg:
        return page(title, body)
    # Square picture: covers the screen and drifts up slowly. No extra space at the top (Henry);
    # instead a clear gap (.bg-window), timed so all of her shows in it as you scroll past.
    focus = BACKGROUND_FIT.get(bg, (0.5, 0.5))[0]
    body += f"""
<div class="astro-bg" aria-hidden="true"><img class="cover" data-slow="1" data-focus="{focus}" src="/backgrounds/{bg}" alt=""></div>
<script src="/astronaut.js?v={asset_version('astronaut.js')}"></script>"""
    return page(title, body).replace("<body>", '<body class="astro bg-page">', 1)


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
        cats = categories()
        for c in cats:
            (OUT / "basics" / c["slug"]).mkdir(exist_ok=True)
            (OUT / "basics" / c["slug"] / "index.html").write_text(build_category(c, objs, cats))
    for o in objs:
        bad = o.get("type") and str(o["type"]).strip().lower() not in TYPES
        if bad:
            print(f"  note: objects/{o['slug']}.md has type '{o['type']}', which basics.md doesn't know")
        d = OUT / o["slug"]
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(build_object(o))

    universe = build_universe(objs)
    if universe:
        (OUT / "our-universe").mkdir(exist_ok=True)
        (OUT / "our-universe" / "index.html").write_text(universe)

    print(f"Built {len(objs)} object page(s) into docs/")


if __name__ == "__main__":
    main()
