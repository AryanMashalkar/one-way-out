"""Turn an OpenStreetMap road extract into a junction-level road network.

Pure Python: no Relate here. This module only prepares rows; `build.py`
writes them into the Relate store, and every answer is read back from Relate.
"""
from __future__ import annotations

import gzip
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field

# Roads that form the evacuation network: once a car reaches one of these,
# it is on a through route with more than one direction to go.
ARTERIAL = {
    "motorway", "trunk", "primary", "secondary", "tertiary",
    "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
}
# Local streets that homes sit on. `service` (driveways, parking aisles) is left
# out: every driveway is a dead end, and the city's own method counts streets.
LOCAL = {"residential", "unclassified", "living_street", "road"}
DRIVABLE = ARTERIAL | LOCAL

# Buildings that are homes, or may be. OSM tags most Berkeley buildings "yes".
HOME_TAGS = {"yes", "house", "detached", "apartments", "residential",
             "semidetached_house", "terrace", "bungalow", "duplex", "dormitory"}

EARTH_R = 6_371_008.8  # metres

# The city's AB 747 / SB 99 method flags curves tighter than 81 ft.
TIGHT_CURVE_M = 81 * 0.3048


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(a))


def _xy(lat, lon, lat0):
    return (math.radians(lon) * EARTH_R * math.cos(math.radians(lat0)),
            math.radians(lat) * EARTH_R)


def min_curve_radius(coords):
    """Smallest circumscribed-circle radius over consecutive vertex triples
    (the city report's Equation 1). Straight segments return None."""
    if len(coords) < 3:
        return None
    lat0 = coords[0][0]
    pts = [_xy(a, b, lat0) for a, b in coords]
    best = None
    for (x1, y1), (x2, y2), (x3, y3) in zip(pts, pts[1:], pts[2:]):
        a = math.dist((x1, y1), (x2, y2))
        b = math.dist((x2, y2), (x3, y3))
        c = math.dist((x1, y1), (x3, y3))
        area2 = abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1))
        if area2 < 1e-6 or min(a, b) < 3:  # collinear, or vertices too close to mean anything
            continue
        r = a * b * c / (2 * area2)
        best = r if best is None else min(best, r)
    return best


def encode_polyline(coords, precision=5):
    """Google polyline encoding: compact geometry stored as a ROAD property."""
    out, plat, plon, f = [], 0, 0, 10 ** precision
    for lat, lon in coords:
        ilat, ilon = round(lat * f), round(lon * f)
        for d in (ilat - plat, ilon - plon):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        plat, plon = ilat, ilon
    return "".join(out)


@dataclass
class Network:
    junctions: dict = field(default_factory=dict)  # osm node id -> {lat, lon, arterial, edge}
    roads: list = field(default_factory=list)       # dicts, one per segment between junctions
    bbox: tuple = ()
    snapshot: str = ""


def load_extract(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def build_network(extract, edge_margin_m=250.0):
    """Split OSM ways at every junction and return a Network.

    A junction is "safe" when it touches an arterial road, or when it sits
    within `edge_margin_m` of the extract's edge (roads there continue beyond
    the area we downloaded, so they must not look like dead ends).
    """
    N, W = extract["N"], extract["W"]
    lats = [n[1] for n in N]
    lons = [n[2] for n in N]
    bbox = (min(lats), min(lons), max(lats), max(lons))

    ways = [w for w in W if w[1] in DRIVABLE]
    use = defaultdict(int)
    arterial_nodes = set()
    for w in ways:
        idx = w[9]
        for i, n in enumerate(idx):
            use[n] += 1 if 0 < i < len(idx) - 1 else 2  # endpoints always split
        if w[1] in ARTERIAL:
            arterial_nodes.update(idx)

    def near_edge(i):
        lat, lon = N[i][1], N[i][2]
        return min(
            haversine(lat, lon, bbox[0], lon), haversine(lat, lon, bbox[2], lon),
            haversine(lat, lon, lat, bbox[1]), haversine(lat, lon, lat, bbox[3]),
        ) < edge_margin_m

    net = Network(bbox=bbox)
    seg_id = 0
    for w in ways:
        wid, hw, name, oneway, lanes, _svc, access, width, _jn, idx = w
        start = 0
        for i in range(1, len(idx)):
            if use[idx[i]] >= 2 or i == len(idx) - 1:
                part = idx[start:i + 1]
                if len(part) >= 2 and part[0] != part[-1]:
                    coords = [(N[k][1], N[k][2]) for k in part]
                    length = sum(haversine(*a, *b) for a, b in zip(coords, coords[1:]))
                    seg_id += 1
                    net.roads.append({
                        "id": seg_id, "osm_way": wid, "a": N[part[0]][0], "b": N[part[-1]][0],
                        "name": name, "highway": hw, "oneway": oneway, "lanes": lanes,
                        "access": access, "width": width, "length_m": round(length, 1),
                        "min_radius_m": (round(r, 1) if (r := min_curve_radius(coords)) else None),
                        "coords": coords, "node_idx": part,
                    })
                    for k in (part[0], part[-1]):
                        if N[k][0] not in net.junctions:
                            net.junctions[N[k][0]] = {
                                "id": N[k][0], "lat": N[k][1], "lon": N[k][2],
                                "arterial": k in arterial_nodes, "edge": near_edge(k),
                            }
                start = i
    for j in net.junctions.values():
        j["safe"] = j["arterial"] or j["edge"]
    return net


GENERIC = {"yes"}  # untyped buildings: homes unless they sit in a non-residential area


class AreaIndex:
    """Point-in-polygon lookup over OSM non-residential areas (retail,
    industrial, campus, schools...). Bounding boxes first, ray casting second."""

    def __init__(self, areas):
        self.items = []
        for kind, ring in areas:
            if len(ring) < 4:
                continue
            ys, xs = [p[0] for p in ring], [p[1] for p in ring]
            self.items.append((min(ys), max(ys), min(xs), max(xs), ring, kind))

    def kind_at(self, lat, lon):
        for y0, y1, x0, x1, ring, kind in self.items:
            if y0 <= lat <= y1 and x0 <= lon <= x1:
                hit = False
                for (ya, xa), (yb, xb) in zip(ring, ring[1:]):
                    if (ya > lat) != (yb > lat) and lon < (xb - xa) * (lat - ya) / (yb - ya) + xa:
                        hit = not hit
                if hit:
                    return kind
        return None


def attach_homes(net, buildings, areas=None, max_dist_m=120.0, placed=None):
    """Count each home-like building against the nearest local road vertex.

    A building tagged as a home type always counts. An untyped building
    ("yes", most of Berkeley) counts unless it stands inside a retail,
    industrial, campus or school area. Uses a coarse grid so 50k buildings
    snap in seconds. Returns (counted, too_far, skipped_non_residential).
    Pass a list as `placed` to also get (lat, lon, road id) for every home.
    """
    index = AreaIndex(areas or [])
    cell = 0.002
    grid = defaultdict(list)
    for r in net.roads:
        if r["highway"] not in LOCAL:
            continue
        for lat, lon in r["coords"]:
            grid[(int(lat / cell), int(lon / cell))].append((lat, lon, r))
        r["homes"] = 0
    for r in net.roads:
        r.setdefault("homes", 0)
    counted = far = skipped = 0
    for lat, lon, tag, *_ in buildings:
        if tag not in HOME_TAGS:
            continue
        if tag in GENERIC and index.kind_at(lat, lon):
            skipped += 1
            continue
        gi, gj = int(lat / cell), int(lon / cell)
        best = None
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for plat, plon, r in grid.get((gi + di, gj + dj), ()):
                    d = (plat - lat) ** 2 + ((plon - lon) * 0.79) ** 2
                    if best is None or d < best[0]:
                        best = (d, plat, plon, r)
        if best is None or haversine(lat, lon, best[1], best[2]) > max_dist_m:
            far += 1
            continue
        best[3]["homes"] += 1
        counted += 1
        if placed is not None:
            placed.append((lat, lon, best[3]["id"]))
    return counted, far, skipped
