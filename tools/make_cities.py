#!/usr/bin/env python3
"""Main cities of each department, placed on the SVG map.

Coordinates come from geo.api.gouv.fr (commune centres + population) and are
projected with the same Lambert-93 transform as tools/make_map.py, so a city
lands exactly where it belongs on map-france.svg.

Output: site/assets/cities.json
         { "33": [ {"n": "Bordeaux", "x": 231.4, "y": 612.0, "p": 260000}, ... ] }
"""
import json
import math
import os
import urllib.request

import os

ROOT = os.environ.get("REKTO_ROOT", ".")
CACHE_GEO = os.environ.get("REKTO_CACHE", "./cache")
DEP = os.path.join(CACHE_GEO, "dep_all.geojson")
CACHE = os.environ.get("REKTO_CITIES_CACHE", os.path.join(CACHE_GEO, "cities_raw"))
OUT = os.environ.get("REKTO_CITIES_OUT", os.path.join(ROOT, "site/assets/cities.json"))
TOP = 5
SPACING_M = 22000

E = 0.08248325676
N = 0.7256077650532670
C = 11754255.426096
XS, YS = 700000.0, 12655612.0499
LON0 = math.radians(3.0)


def project(lon, lat):
    phi = math.radians(lat)
    lam = math.radians(lon)
    L = math.log(math.tan(math.pi / 4 + phi / 2) *
                 ((1 - E * math.sin(phi)) / (1 + E * math.sin(phi))) ** (E / 2))
    R = C * math.exp(-N * L)
    gamma = N * (lam - LON0)
    return (XS + R * math.sin(gamma), YS - R * math.cos(gamma))


def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [poly[0] for poly in geom["coordinates"]]


dep = json.load(open(DEP))

# same framing as make_map.py
xs, ys = [], []
for f in dep["features"]:
    for ring in rings(f["geometry"]):
        for lon, lat in ring:
            x, y = project(lon, lat)
            xs.append(x)
            ys.append(y)
minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
scale = 1000.0 / (maxx - minx)


def tx(x, y):
    return ((x - minx) * scale, (maxy - y) * scale)


os.makedirs(CACHE, exist_ok=True)
out = {}
for f in dep["features"]:
    code = f["properties"]["code"]
    cache = os.path.join(CACHE, code + ".json")
    if os.path.exists(cache):
        communes = json.load(open(cache))
    else:
        url = (f"https://geo.api.gouv.fr/departements/{code}/communes"
               "?fields=nom,population,centre&format=json")
        with urllib.request.urlopen(url, timeout=30) as r:
            communes = json.load(r)
        json.dump(communes, open(cache, "w"))
    people = []
    for c in communes:
        centre = c.get("centre")
        pop = c.get("population") or 0
        if not centre or not pop:
            continue
        lon, lat = centre["coordinates"]
        px, py = project(lon, lat)
        people.append({"n": c["nom"], "x": round(tx(px, py)[0], 1), "y": round(tx(px, py)[1], 1),
                       "p": pop, "px": px, "py": py, "lat": lat, "lon": lon})
    people.sort(key=lambda r: -r["p"])

    # main towns = the biggest ones that are far enough apart to cover the
    # whole department, filled up from progressively smaller candidates
    rows, kept = [], []

    def far_enough(r, metres):
        return all(((r["px"] - k["px"]) ** 2 + (r["py"] - k["py"]) ** 2) ** 0.5 >= metres for k in kept)

    for min_pop, metres in ((15000, 24000), (8000, 18000), (3000, 14000), (0, 12000)):
        for r in people:
            if len(rows) == TOP:
                break
            if r["p"] < min_pop or not far_enough(r, metres):
                continue
            kept.append(r)
            rows.append({"n": r["n"], "x": r["x"], "y": r["y"], "p": r["p"],
                         "lat": round(r["lat"], 4), "lon": round(r["lon"], 4)})
    out[code] = rows

json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(out)} departments -> {OUT} "
      f"({os.path.getsize(OUT) / 1024:.1f} KB)")
print("sample 33:", [r["n"] for r in out["33"]])
