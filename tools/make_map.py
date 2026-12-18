#!/usr/bin/env python3
"""Build a hoverable SVG map: metropolitan departments + overseas insets.

Metropolitan France is projected in Lambert-93 (EPSG:2154) so its shape is true.
The overseas departments are far outside that projection's domain; each one is
re-normalised into its own small inset box instead.

Output: site/assets/map-france.svg
"""
import json
import math

import os

# Sources are the natural-earth-style department GeoJSON files described in
# the README; override the directory with REKTO_CACHE and the target with
# REKTO_MAP_OUT if your layout differs.
CACHE = os.environ.get("REKTO_CACHE", "./cache")
DEP = os.path.join(CACHE, "dep_all.geojson")
DEP_OM = os.path.join(CACHE, "dep_om.geojson")
REG = os.path.join(CACHE, "reg.geojson")
OUT = os.environ.get("REKTO_MAP_OUT", "site/assets/map-france.svg")

E = 0.08248325676
N = 0.7256077650532670
C = 11754255.426096
XS, YS = 700000.0, 12655612.0499
LON0 = math.radians(3.0)

OM_CODES = ["971", "972", "973", "974", "976"]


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


def point_in_ring(pt, ring):
    x, y = pt
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def simplify(poly, tol=0.9):
    def d2(p, a, b):
        ax, ay = a; bx, by = b; px, py = p
        dx, dy = bx - ax, by - ay
        if dx == 0 and dy == 0:
            return (px - ax) ** 2 + (py - ay) ** 2
        t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        return (px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2

    if len(poly) < 3:
        return poly
    keep = [False] * len(poly)
    keep[0] = keep[-1] = True
    stack = [(0, len(poly) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        best, idx = 0.0, a
        for i in range(a + 1, b):
            dd = d2(poly[i], poly[a], poly[b])
            if dd > best:
                best, idx = dd, i
        if best > tol * tol:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [p for p, k in zip(poly, keep) if k]


def path_of(points, nd=1, tol=0.2):
    """points are already in final pixel space"""
    out, last = [], None
    for x, y in simplify(points, tol):
        px, py = round(x, nd), round(y, nd)
        if last == (px, py):
            continue
        out.append(("M" if not out else "L") + f"{px} {py}")
        last = (px, py)
    return "".join(out) + "Z"


dep = json.load(open(DEP, encoding="utf-8"))
dep_om = json.load(open(DEP_OM, encoding="utf-8"))
reg = json.load(open(REG, encoding="utf-8"))

reg_polys = [(f["properties"]["nom"], [project(c[0], c[1]) for c in ring])
             for f in reg["features"] for ring in rings(f["geometry"])]


def region_of_xy(pt):
    for name, poly in reg_polys:
        if point_in_ring(pt, poly):
            return name
    return ""


feats = []
for f in dep["features"]:
    code, nom = f["properties"]["code"], f["properties"]["nom"]
    polys, cx, cy, cn = [], 0.0, 0.0, 0
    for ring in rings(f["geometry"]):
        pts = [project(lon, lat) for lon, lat in ring]
        for x, y in pts:
            cx += x; cy += y; cn += 1
        polys.append(pts)
    feats.append({"code": code, "nom": nom, "polys": polys,
                  "region": region_of_xy((cx / cn, cy / cn)) if cn else ""})

xs = [x for f in feats for poly in f["polys"] for x, _ in poly]
ys = [y for f in feats for poly in f["polys"] for _, y in poly]
minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)

W_FRANCE = 1000.0
scale = W_FRANCE / (maxx - minx)
H_FRANCE = (maxy - miny) * scale

INSET_W, INSET_H, INSET_GAP, INSET_TOP = 176.0, 118.0, 14.0, 16.0
W_TOTAL = W_FRANCE + 26 + INSET_W


def tx(x, y):
    return ((x - minx) * scale, (maxy - y) * scale)


dep_paths = []
for f in feats:
    d = "".join(path_of([tx(*p) for p in poly]) for poly in f["polys"] if len(poly) > 3)
    dep_paths.append(
        f'<path class="dep" data-code="{f["code"]}" data-nom="{f["nom"]}" '
        f'data-region="{f["region"]}" d="{d}"/>'
    )

reg_paths = [f'<path class="reg" d="{path_of([tx(*p) for p in ring])}"/>'
             for r in reg["features"] for ring in rings(r["geometry"]) if len(ring) > 3]

# ---------------------------------------------------------------- overseas
om_geoms = {f["properties"]["code"]: f for f in dep_om["features"]
            if f["properties"]["code"] in OM_CODES}
om_boxes, om_paths = [], []
for i, code in enumerate([c for c in OM_CODES if c in om_geoms]):
    f = om_geoms[code]
    polys = [[project(lon, lat) for lon, lat in ring] for ring in rings(f["geometry"])]
    ox = [x for poly in polys for x, _ in poly]
    oy = [y for poly in polys for _, y in poly]
    bw, bh = max(ox) - min(ox), max(oy) - min(oy)
    s = min((INSET_W - 26) / bw, (INSET_H - 22) / bh)
    left = W_FRANCE + 26
    top = INSET_TOP + i * (INSET_H + INSET_GAP)

    def om_tx(x, y):
        return (left + (INSET_W - bw * s) / 2 + (x - min(ox)) * s,
                top + (INSET_H - bh * s) / 2 + (max(oy) - y) * s)

    om_boxes.append(
        f'<rect class="om-box" x="{left}" y="{top}" width="{INSET_W}" '
        f'height="{INSET_H}" rx="12"/>'
    )
    for poly in polys:
        if len(poly) > 3:
            om_paths.append(
                f'<path class="dep om" data-code="{code}" data-nom="{f["properties"]["nom"]}" '
                f'data-region="{f["properties"]["nom"]}" data-om="1" '
                f'd="{path_of([om_tx(*p) for p in poly], tol=0.5)}"/>'
            )

H_TOTAL = max(H_FRANCE, INSET_TOP + 5 * (INSET_H + INSET_GAP))

svg = (
    f'<svg id="rekto-map" viewBox="0 0 {W_TOTAL:.0f} {H_TOTAL:.0f}" role="img" '
    f'aria-label="Carte des départements français">'
    f'<g class="deps">{"".join(dep_paths)}</g>'
    f'<g class="regs">{"".join(reg_paths)}</g>'
    f'<g class="oms">{"".join(om_boxes)}{"".join(om_paths)}</g>'
    f"</svg>"
)
open(OUT, "w", encoding="utf-8").write(svg)
print(f"{len(feats)} metropolitan depts, {len(om_paths)} overseas shapes, "
      f"{len(svg)/1024:.0f} KB, viewBox {W_TOTAL:.0f}x{H_TOTAL:.0f}")
