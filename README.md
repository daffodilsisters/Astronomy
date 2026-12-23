# Daffodil Sisters

A night sky journal by two sisters, published at [daffodilsisters.com](https://daffodilsisters.com).
Named for their great-grandma's favorite flower. Family and friends only: search engines are told not to index it.

## How it's organized

- `objects/` — one file per thing in the sky. `objects/moon.md` becomes `daffodilsisters.com/moon/`.
  Every night spent on that object is added to the same file, newest shown first.
- `docs/<object>/` — that object's page plus its photos and drawings. Upload pictures straight into it on GitHub.
- `home.md` — the text boxes under the Milky Way on the landing page.
- `basics.md` — the Astronomy Basics page. A tag like `[[emission-nebula]]` lists links to every object
  whose file says `type: emission-nebula` (in `notes.txt`: `Type: emission nebula`). The tags are listed in `basics.md`.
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

## Adding a night (the easy way)

Make one folder for the night, named with the date and the object:

```
2026-12-14 Orion Nebula/
    Stacked_....fit     the Seestar stack (or photo.jpg if it's already processed)
    left.heic           older sister's drawing: a phone photo is fine, any name starting with "left"
    right.heic          younger sister's drawing, any name starting with "right"
    notes.txt           optional: "Kind: Nebula", then sections "Left:", "Right:", "Learned:"
```

Then run:

```
python pipeline/publish.py "/path/to/2026-12-14 Orion Nebula" --push --archive /path/to/raw-drive
```

It finds where the object is in the sky, processes the stack, cleans the drawings, writes the
entry in `objects/`, builds the site and pushes it. `--archive` moves the folder (raws included)
off the computer afterwards. Run it again on the same folder to add drawings or stories later.
Add `--dry-run` to see what it would do first.

**Every picture loses its hidden metadata (GPS location included) before it reaches the repo.**
As a safety net, the GitHub build also runs `pipeline/strip_metadata.py` on every picture.
But a picture uploaded straight on github.com is in the history from the moment of upload, so
phone photos should always go through `publish.py`.

GitHub rebuilds the site by itself on every push (`.github/workflows/build.yml`), so after
editing an entry on github.com there is nothing else to run.

## Adding a night by hand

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
    location: Vermont          # state only; Vermont = Bortle 4 (measured), Maine = Bortle 2 (override with bortle:; add sky_mag: for a measured mag/arcsec²)
    telescope: ZWO Seestar S50 Pro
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

If the picture combines several nights, list them all and use the last one as `date:`:
`captured: [2026-12-10, 2026-12-17]`, and end `total_time:` with `over 2 nights`. The night counts on the
cards and the sky map come from this list, and the build stops if the two don't agree.

4. Run `python build.py`, then commit and push. The site updates in about a minute.

Upload shortcut (pictures from a computer that are already clean; phone photos go through `publish.py`):
`github.com/daffodilsisters/Astronomy/upload/main/docs/<object>`

## Setup

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Optional: install [StarNet2](https://www.starnetastro.com/) to turn on the star/starless split.
