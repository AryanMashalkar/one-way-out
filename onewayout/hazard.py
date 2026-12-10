"""Hazard join: how many single-route homes sit in each CAL FIRE Fire Hazard Severity Zone?

Zones: CAL FIRE LRA Fire Hazard Severity Zones (2025), data/raw/fhsz_<region>.geojson.
A road gets the zone that contains its midpoint (mean of its two junctions).
Homes are the OSM address/building counts already on each road.
"""
from __future__ import annotations

import json
from collections import Counter

ORDER = ["Very High", "Relatively High", "High", "Relatively Moderate", "Moderate", "Relatively Low", "Very Low", "NonWildland", "No Rating"]


def _inside(pt, ring):
    x, y = pt
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def _contains(geom, pt):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return any(_inside(pt, p[0]) and not any(_inside(pt, h) for h in p[1:]) for p in polys)


def load(path):
    feats = json.load(open(path, encoding="utf-8"))["features"]
    return [(f["properties"]["FHSZ_Description"], f["geometry"]) for f in feats if f.get("geometry")]


def zone_of(zones, lat, lon):
    for name, g in zones:
        if _contains(g, (lon, lat)):
            return name
    return "Outside mapped zones"


ROADS = """
MATCH (a:Junction)-[r:ROAD]->(b:Junction)
WHERE r.in_city AND r.homes > 0
RETURN r.id AS id, r.single_route AS single, r.homes AS homes,
       (a.location.latitude + b.location.latitude) / 2 AS lat,
       (a.location.longitude + b.location.longitude) / 2 AS lon"""


def tally(db, zones):
    allh, single = Counter(), Counter()
    for r in db.execute(ROADS):
        z = zone_of(zones, r["lat"], r["lon"])
        allh[z] += r["homes"]
        if r["single"]:
            single[z] += r["homes"]
    return allh, single
