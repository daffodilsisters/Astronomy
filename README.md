# Daffodil Sisters

A night sky journal by two sisters, published at [daffodilsisters.com](https://daffodilsisters.com).
Named for their great-grandma's favorite flower. Family and friends only: search engines are told not to index it.

## How it's organized

- `objects/` — one file per thing in the sky. `objects/moon.md` becomes `daffodilsisters.com/moon/`.
  Every night spent on that object is added to the same file, newest shown first.
- `docs/<object>/` — that object's page plus its photos and drawings. Upload pictures straight into it on GitHub.
- `home.md` — the text boxes under the Milky Way on the landing page.
- `site/` — the look of the site and the sky chart (`style.css`, `sky.js`).
- `build.py` — turns the above into the finished website in `docs/`, which GitHub Pages serves.
- `pipeline/` — turns a Seestar stack into a finished photo.

Raw telescope files never go in this repo. They stay on a local or cloud drive.

## Page layout rules

- The older sister is always `left`, the younger always `right`.
- No names anywhere on the site.
- Location says "Vermont" or "Maine," never anything more specific.
- Sky pictures and drawings only, no photos of people.
- The Moon and planets use `solar_system: true`: they get a page and a card, but no daffodil on the sky.
  Everything else needs `ra` (hours) and `dec` (degrees) so it lands in the right spot.

## Adding a night

1. Process the stack:
   `python pipeline/process.py /path/to/Stacked.fit docs/m42-orion-nebula/2026-12-14.jpg`
2. Put the drawings in the same folder (`2026-12-14-left.jpg`, `2026-12-14-right.jpg`).
3. Add the night to the object's file (or create the file for a new object):

```yaml
---
name: The Orion Nebula
kind: Nebula
ra: 5.59
dec: -5.39
nights:
  - date: 2026-12-14
    photo: 2026-12-14.jpg
    location: Vermont          # state only; Vermont = Bortle 3, Maine = Bortle 2 (override with bortle:)
    telescope: ZWO Seestar S50
    total_time: 1.8 hours
    exposures: 332 × 20 sec
    left:
      drawing: 2026-12-14-left.jpg
      story: |
        In her words.
    right:
      drawing: 2026-12-14-right.jpg
      story: |
        In her words.
    learned: |
      What we learned together.
---
```

4. Run `python build.py`, then commit and push. The site updates in about a minute.

Upload shortcut: `github.com/daffodilsisters/Astronomy/upload/main/docs/<object>`

## Setup

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Optional: install [StarNet2](https://www.starnetastro.com/) to turn on the star/starless split.
