"""Makes site/constellations.js: which constellation is at each spot of the sky map.

Only needed again if the map's shape changes. Needs numpy and astropy; the borders are the
official IAU ones that come with astropy. Run: python3 tools/make_constellations.py
"""
import json
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord, get_constellation

W, H = 1000, 500        # half the size of the map drawing in sky.js (2000 x 1000)

MEANING = {
    "Andromeda": "the Princess", "Antlia": "the Air Pump", "Apus": "the Bird of Paradise",
    "Aquarius": "the Water Carrier", "Aquila": "the Eagle", "Ara": "the Altar", "Aries": "the Ram",
    "Auriga": "the Charioteer", "Boötes": "the Herdsman", "Caelum": "the Chisel",
    "Camelopardalis": "the Giraffe", "Cancer": "the Crab", "Canes Venatici": "the Hunting Dogs",
    "Canis Major": "the Big Dog", "Canis Minor": "the Little Dog", "Capricornus": "the Sea Goat",
    "Carina": "the Ship's Keel", "Cassiopeia": "the Queen", "Centaurus": "the Centaur",
    "Cepheus": "the King", "Cetus": "the Sea Monster", "Chamaeleon": "the Chameleon",
    "Circinus": "the Drawing Compass", "Columba": "the Dove", "Coma Berenices": "Berenice's Hair",
    "Corona Australis": "the Southern Crown", "Corona Borealis": "the Northern Crown",
    "Corvus": "the Crow", "Crater": "the Cup", "Crux": "the Southern Cross", "Cygnus": "the Swan",
    "Delphinus": "the Dolphin", "Dorado": "the Dolphinfish", "Draco": "the Dragon",
    "Equuleus": "the Little Horse", "Eridanus": "the River", "Fornax": "the Furnace",
    "Gemini": "the Twins", "Grus": "the Crane", "Hercules": "the Hero", "Horologium": "the Clock",
    "Hydra": "the Water Snake", "Hydrus": "the Little Water Snake", "Indus": "the Indian",
    "Lacerta": "the Lizard", "Leo": "the Lion", "Leo Minor": "the Little Lion", "Lepus": "the Hare",
    "Libra": "the Scales", "Lupus": "the Wolf", "Lynx": "the Lynx", "Lyra": "the Harp",
    "Mensa": "Table Mountain", "Microscopium": "the Microscope", "Monoceros": "the Unicorn",
    "Musca": "the Fly", "Norma": "the Carpenter's Square", "Octans": "the Octant",
    "Ophiuchus": "the Snake Holder", "Orion": "the Hunter", "Pavo": "the Peacock",
    "Pegasus": "the Winged Horse", "Perseus": "the Hero", "Phoenix": "the Firebird",
    "Pictor": "the Painter's Easel", "Pisces": "the Fishes", "Piscis Austrinus": "the Southern Fish",
    "Puppis": "the Ship's Stern", "Pyxis": "the Ship's Compass", "Reticulum": "the Reticle",
    "Sagitta": "the Arrow", "Sagittarius": "the Archer", "Scorpius": "the Scorpion",
    "Sculptor": "the Sculptor", "Scutum": "the Shield", "Serpens": "the Snake",
    "Sextans": "the Sextant", "Taurus": "the Bull", "Telescopium": "the Telescope",
    "Triangulum": "the Triangle", "Triangulum Australe": "the Southern Triangle",
    "Tucana": "the Toucan", "Ursa Major": "the Great Bear", "Ursa Minor": "the Little Bear",
    "Vela": "the Ship's Sails", "Virgo": "the Maiden", "Volans": "the Flying Fish",
    "Vulpecula": "the Little Fox",
}

# Same layout as proj() in site/sky.js: galactic, centred on longitude 0, longitude increasing left
x, y = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
lon, lat = ((W / 2 - x) * 360 / W) % 360, (H / 2 - y) * 180 / H
grid = get_constellation(SkyCoord(lon.ravel(), lat.ravel(), unit="deg", frame="galactic")).reshape(H, W)
# astropy misspells a few names
FIX = {"Ophiucus": "Ophiuchus", "Chamaleon": "Chamaeleon", "Pisces Austrinus": "Piscis Austrinus"}
grid = np.vectorize(lambda n: FIX.get(n.strip(), n.strip()), otypes=[object])(grid)
names = sorted(set(grid.ravel()))
assert set(names) == set(MEANING), set(names) ^ set(MEANING)
number = {n: i for i, n in enumerate(names)}

# Each row is a list of runs: constellation number, how many squares wide, and so on
rows = []
for row in grid:
    edges = [0, *(np.flatnonzero(row[1:] != row[:-1]) + 1), W]
    rows.append([int(v) for a, b in zip(edges, edges[1:]) for v in (number[row[a]], b - a)])

data = {"w": W, "h": H, "names": [[n, MEANING[n]] for n in names], "rows": rows}
out = Path(__file__).resolve().parent.parent / "site" / "constellations.js"
out.write_text("// Made by tools/make_constellations.py. Don't edit by hand.\nwindow.CONSTELLATIONS = "
               + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(out, out.stat().st_size, "bytes")
