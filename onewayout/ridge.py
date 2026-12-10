"""Camp Fire backtest: how many roads lead off the Paradise ridge?

    onewayout --region paradise build     # builds store/paradise.rl, then runs this
    onewayout --region paradise exits     # just this, on the committed store

On 8 November 2018 the Camp Fire reached Paradise, California. NIST's study of
the evacuation (Technical Note 2252) counts five egress arteries out of town,
and every one of them was closed by fire at least once that day. This module
asks the graph, with no fire data at all, the same question for the whole town
that One Way Out asks for one street: how many separate ways out are there?

In Relate, inside a transaction that is rolled back:
  1. add a (:Town) node joined to every junction inside the town boundary, and
     an (:Away) node joined to every junction outside the area fetched from
     OpenStreetMap (about 10 km around the town, off the ridge);
  2. find the shortest path Town -> Away, remove every road on it, and repeat
     until no path is left. Each path is a separate way out: no two share a road.

A greedy search like this can undercount, so NetworkX then computes the exact
maximum number of road-disjoint routes and the smallest set of roads whose loss
cuts the town off. Both numbers are written to results/paradise.md.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import relate

from .build import REGIONS, ROOT

SETUP = [
    "CREATE (:Town)",
    "CREATE (:Away)",
    "MATCH (t:Town), (j:Junction {in_city: true}) CREATE (t)-[:IN_TOWN]->(j)",
    "MATCH (w:Away), (j:Junction) WHERE j.id IN $away CREATE (j)-[:AWAY]->(w)",
]

# The area asked for from OpenStreetMap: roughly 10 km around the town. Roads
# that cross its edge come back whole, so a junction outside it is off the ridge.
BBOX = (39.68, -121.72, 39.88, -121.52)


def away_ids(db):
    s, w, n, e = BBOX
    out = []
    for r in db.execute("MATCH (j:Junction) WHERE NOT j.in_city RETURN j.id AS id, j.location AS p"):
        p = r["p"]
        if not (s <= p.y <= n and w <= p.x <= e):
            out.append(r["id"])
    return out

ONE_ROUTE = """
MATCH p = SHORTEST 1 (:Town)-[:IN_TOWN|ROAD|AWAY]-+(:Away)
RETURN [r IN relationships(p) WHERE type(r) = 'ROAD' |
        {id: r.id, name: r.name, highway: r.highway, in_city: r.in_city, length_m: r.length_m}] AS roads
"""

REMOVE = "MATCH ()-[r:ROAD]->() WHERE r.id IN $ids DELETE r"


def _describe(roads):
    """Name a route by the road it leaves town on and the main roads after it."""
    last_in = max((i for i, r in enumerate(roads) if r["in_city"]), default=0)
    leaves_on = roads[last_in]["name"] or roads[last_in]["highway"]
    after, seen = [], set()
    for r in roads[last_in:]:
        n = r["name"]
        if n and n not in seen:
            seen.add(n)
            after.append(n)
    km = sum(r["length_m"] for r in roads[last_in:]) / 1000
    return {"leaves_town_on": leaves_on, "then": after[:4], "km_to_edge": round(km, 1),
            "road_ids": [r["id"] for r in roads]}


def relate_routes(db, limit=30):
    db.autocommit = False
    try:
        away = away_ids(db)
        for q in SETUP:
            db.execute(q, {"away": away})
        routes = []
        while len(routes) < limit:
            rows = list(db.execute(ONE_ROUTE))
            if not rows:
                break
            roads = rows[0]["roads"]
            routes.append(_describe(roads))
            db.execute(REMOVE, {"ids": [r["id"] for r in roads]})
        return routes
    finally:
        db.rollback()
        db.autocommit = True


def networkx_check(db):
    import networkx as nx

    g = nx.Graph()
    names = {}
    for r in db.execute("MATCH (a:Junction)-[r:ROAD]->(b:Junction) "
                        "RETURN a.id AS a, b.id AS b, r.id AS id, r.name AS name, r.highway AS hw"):
        # parallel roads between the same two junctions each count once
        if g.has_edge(r["a"], r["b"]):
            g[r["a"]][r["b"]]["capacity"] += 1
        else:
            g.add_edge(r["a"], r["b"], capacity=1)
        names[frozenset((r["a"], r["b"]))] = r["name"] or r["hw"]
    for r in db.execute("MATCH (j:Junction {in_city: true}) RETURN j.id AS id"):
        g.add_edge("TOWN", r["id"], capacity=10**6)
    for j in away_ids(db):
        g.add_edge(j, "AWAY", capacity=10**6)
    value, (side, _) = nx.minimum_cut(g, "TOWN", "AWAY")
    cut = sorted({names[frozenset((u, v))] for u in side for v in g[u]
                  if v not in side and "AWAY" not in (u, v) and "TOWN" not in (u, v)})
    return int(value), cut


def single_route_summary(db):
    rows = list(db.execute("""
        MATCH ()-[r:ROAD]->() WHERE r.in_city AND r.single_route
        RETURN count(r) AS roads, count(DISTINCT r.name) AS streets,
               round(sum(r.length_m) / 1000.0, 1) AS km"""))
    local = list(db.execute("MATCH ()-[r:ROAD]->() WHERE r.in_city AND NOT r.arterial RETURN count(r) AS n"))
    top = [dict(r) for r in db.execute("""
        MATCH ()-[r:ROAD]->() WHERE r.in_city AND r.bridge
        RETURN r.name AS street, r.id AS road, r.trapped_junctions AS junctions_behind
        ORDER BY junctions_behind DESC LIMIT 8""")]
    return {**rows[0], "local_roads": local[0]["n"], "worst": top}


def run(db=None, log=print):
    own = db is None
    if own:
        db = relate.connect(str(REGIONS["paradise"]["store"]), read_only=True)
    t0 = time.time()
    routes = relate_routes(db)
    t_relate = time.time() - t0
    flow, cut = networkx_check(db)
    sr = single_route_summary(db)
    region = list(db.execute("MATCH (r:Region) RETURN r.snapshot AS snap"))[0]["snap"]
    if own:
        db.close()

    log(f"Relate found {len(routes)} road-disjoint routes off the ridge in {t_relate:.1f}s; "
        f"NetworkX max flow says {flow}.")
    for i, r in enumerate(routes, 1):
        log(f"  {i}. leaves town on {r['leaves_town_on']}, then {' -> '.join(r['then'])} ({r['km_to_edge']} km)")
    write_results(routes, flow, cut, sr, region)
    return {"routes": routes, "max_flow": flow, "min_cut_roads": cut, "single_route": sr}


def write_results(routes, flow, cut, sr, snapshot):
    named = list(dict.fromkeys(r["leaves_town_on"] for r in routes))
    lines = [
        "# Paradise, California: a Camp Fire backtest", "",
        "Generated by `onewayout --region paradise exits` from `store/paradise.rl`. "
        f"Roads: OpenStreetMap, snapshot {snapshot}. No fire data is used.", "",
        "## How many ways off the ridge?", "",
        f"Relate, removing one shortest route at a time inside a rolled-back transaction, finds "
        f"**{len(routes)} road-disjoint routes** from the town to the edge of the map. NetworkX's exact "
        f"maximum flow on the same graph gives **{flow}**. They leave town on "
        f"**{len(named)} named roads**: {', '.join(named)}. Some roads are counted twice because "
        "OpenStreetMap draws divided stretches as two one-way carriageways.", "",
        "| # | Leaves town on | Then | km to map edge |", "| --- | --- | --- | --- |",
    ]
    for i, r in enumerate(routes, 1):
        lines.append(f"| {i} | {r['leaves_town_on']} | {' → '.join(r['then'][1:]) or '—'} | {r['km_to_edge']} |")
    lines += ["", f"Smallest set of roads whose loss cuts the town off (NetworkX minimum cut): "
              f"{', '.join(cut)}.", "",
              "NIST Technical Note 2252 (the Camp Fire evacuation study) counts five egress arteries "
              "out of Paradise and reports that every one of them was closed by fire at least once on "
              "8 November 2018, with Pentz Road and upper Skyway overtaken first.", "",
              "## Streets with one way out, inside the town", "",
              f"{sr['roads']} of {sr['local_roads']} local road segments inside the town limits "
              f"({sr['km']} km, on {sr['streets']} named streets) depend on a single road to reach a "
              f"through road: {100*sr['roads']/sr['local_roads']:.0f}%. The same count inside Berkeley's city "
              "limits is 282 of 2,749 (10%). The longest dead-end chains:", "",
              "| Street | Road id | Junctions behind it |", "| --- | --- | --- |"]
    for w in sr["worst"]:
        lines.append(f"| {w['street']} | {w['road']} | {w['junctions_behind']} |")
    lines += ["", "Home counts are left out on purpose: most of Paradise burned, and OpenStreetMap "
              "today maps only a fraction of the buildings that stood in 2018.", ""]
    out = ROOT / "results/paradise.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "results/paradise.json").write_text(json.dumps(
        {"routes": routes, "max_flow": flow, "min_cut_roads": cut, "single_route": sr}, indent=1, default=str), encoding="utf-8")


def split_download(path):
    """Turn the one-file download (roads, buildings, boundary) into data/raw/."""
    import gzip

    d = json.load(gzip.open(path, "rt", encoding="utf-8"))
    raw = ROOT / "data/raw"
    with gzip.open(raw / "paradise_roads.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(d["roads"], fh, separators=(",", ":"))
    with gzip.open(raw / "paradise_buildings.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(d["buildings"], fh, separators=(",", ":"))
    with gzip.open(raw / "paradise_nonresidential_areas.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"source": "OpenStreetMap (ODbL)", "areas": []}, fh)
    b = d["boundary"]
    (raw / "paradise_boundary.json").write_text(json.dumps(
        {"name": b["name"], "osm_relation": b["osm_relation"], "source": "OpenStreetMap (ODbL)",
         "ring": b["ring"]}), encoding="utf-8")
    return d["source"], d["taken"]


def _decode(s, precision=5):
    coords, i, lat, lon, f = [], 0, 0, 0, 10 ** precision
    while i < len(s):
        vals = []
        for _ in range(2):
            shift = result = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(result >> 1) if result & 1 else result >> 1)
        lat += vals[0]
        lon += vals[1]
        coords.append((lat / f, lon / f))
    return coords


def svg(db=None, out=ROOT / "web/data/paradise.svg"):
    """Draw the ridge for the web page: every road, the single-route ones in
    red, the town limits, and the road-disjoint routes off the ridge in pink."""
    own = db is None
    if own:
        db = relate.connect(str(REGIONS["paradise"]["store"]), read_only=True)
    routes = relate_routes(db)
    on_route = {rid for r in routes for rid in r["road_ids"]}
    roads = list(db.execute("MATCH ()-[r:ROAD]->() RETURN r.id AS id, r.geom AS g, r.arterial AS art, "
                            "coalesce(r.single_route, false) AND r.in_city AS sr"))
    ring = json.load(open(REGIONS["paradise"]["boundary"], encoding="utf-8"))["ring"]
    if own:
        db.close()
    s, w, n, e = 39.70, -121.72, 39.86, -121.53  # the frame drawn
    W = 640
    k = W / (e - w)
    H = round((n - s) * k * 1.3)  # 1 / cos(39.8 deg): metres per degree, roughly

    def xy(lat, lon):
        return f"{(lon - w) * k:.0f},{(n - lat) * k * 1.3:.0f}"

    def path(cs):
        pts = [xy(*c) for c in cs]
        pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
        return "M" + "L".join(pts)

    grey, red, pink = [], [], []
    for r in roads:
        d = path(_decode(r["g"]))
        (pink if r["id"] in on_route else red if r["sr"] else grey).append((d, r["art"]))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {round(H)}" role="img" '
             'aria-label="The Paradise ridge: every road, the single-route roads in red, and the separate routes off the ridge highlighted">',
             f'<rect width="{W}" height="{H}" fill="#FAFBF9"/>',
             f'<path d="{path(ring)}Z" fill="#EEE9F6" stroke="#3D6FB6" stroke-width="1.4" stroke-dasharray="7 3 1.5 3"/>',
             '<g fill="none" stroke-linecap="round" stroke-linejoin="round">']
    parts.append('<g stroke="rgba(255,46,147,.42)" stroke-width="9" style="mix-blend-mode:multiply">'
                 + "".join(f'<path d="{d}"/>' for d, _ in pink) + "</g>")
    parts.append('<g stroke="#9a9a96">' + "".join(
        f'<path d="{d}" stroke-width="{1.6 if a else 0.7}"/>' for d, a in grey) + "</g>")
    parts.append('<g stroke="#D81E2C" stroke-width="1.1">' + "".join(f'<path d="{d}"/>' for d, _ in red) + "</g>")
    parts.append('<g stroke="#161616" stroke-width="1.6">' + "".join(f'<path d="{d}"/>' for d, _ in pink) + "</g>")
    parts.append("</g></svg>")
    out.write_text("".join(parts), encoding="utf-8")
    return out
