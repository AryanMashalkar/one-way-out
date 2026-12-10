"""Export a region's Relate store as the compact JSON the browser map loads.

The browser runs the same Relate engine (compiled to WebAssembly) but cannot
open a .rl file, so it rebuilds the graph in-tab from this dump. Everything in
here is read back out of the committed store, not recomputed.
"""
from __future__ import annotations

import json
from pathlib import Path

import relate

from .build import REGIONS, ROOT

ROAD_KEYS = ["id", "name", "highway", "arterial", "length_m", "homes", "oneway",
             "tight_curve", "osm_way", "geom", "in_city", "bridge", "trapped_homes",
             "trapped_junctions", "dead_side", "single_route", "outlet", "outlet_homes"]


def export(region="berkeley", out=None, log=print):
    cfg = REGIONS[region]
    db = relate.connect(str(ROOT / cfg["store"]), read_only=True)
    junctions = [[r["id"], round(r["lat"], 6), round(r["lon"], 6), int(r["safe"]),
                  int(r["arterial"]), int(r["edge"]), int(r["in_city"])]
                 for r in db.execute("""MATCH (j:Junction)
                    RETURN j.id AS id, j.location.latitude AS lat, j.location.longitude AS lon,
                           j.safe AS safe, j.arterial AS arterial, j.edge AS edge, j.in_city AS in_city
                    ORDER BY id""")]
    roads = []
    for r in db.execute("MATCH (a:Junction)-[r:ROAD]->(b:Junction) RETURN a.id AS a, b.id AS b, properties(r) AS p ORDER BY p.id"):
        p = r["p"]
        roads.append([r["a"], r["b"]] + [p.get(k) for k in ROAD_KEYS])
    streets = [[r["key"], r["name"], r["js"]] for r in db.execute(
        "MATCH (s:Street)-[:TOUCHES]->(j:Junction) RETURN s.key AS key, s.name AS name, collect(j.id) AS js ORDER BY key")]
    listing = [[r["zone"], r["street"], r["matched_as"], r["parcels"], r["exit"], r["priv"], r["key"]]
               for r in db.execute("""MATCH (l:CityListing) OPTIONAL MATCH (l)-[:NAMES]->(s:Street)
                    RETURN l.zone AS zone, l.street AS street, l.matched_as AS matched_as, l.parcels AS parcels,
                           l.emergency_exit AS exit, l.private_drive AS priv, collect(s.key) AS key ORDER BY zone, street""")]
    region_row = list(db.execute("MATCH (g:Region) RETURN g.name AS name, g.snapshot AS snapshot, g.roads_source AS src"))[0]
    boundary = json.loads((ROOT / cfg["boundary"]).read_text(encoding="utf-8"))["ring"]
    homes = export_homes(region, {r[2]: r[2 + ROAD_KEYS.index("homes")] for r in roads})
    doc = {
        "region": dict(region_row),
        "road_keys": ["a", "b"] + ROAD_KEYS,
        "junctions": junctions,
        "roads": roads,
        "streets": streets,
        "listing": listing,
        "homes": homes,
        "boundary": [[round(a, 5), round(b, 5)] for a, b in boundary],
    }
    out = Path(out or ROOT / "web" / "data" / f"{region}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    log(f"wrote {out} ({out.stat().st_size/1e6:.1f} MB): {len(junctions)} junctions, {len(roads)} roads, "
        f"{len(streets)} streets, {len(listing)} city rows, {len(homes) // 3} home dots")
    return out


def export_homes(region, stored_counts):
    """Every counted home as a dot on the map, tied to the road it was counted
    on. Re-run from the raw extract with the build's own code, then checked
    against the per-road counts in the store so the dots and numbers agree."""
    import gzip
    from .network import attach_homes, build_network, load_extract
    cfg = REGIONS[region]
    net = build_network(load_extract(cfg["roads"]))
    with gzip.open(cfg["buildings"], "rt", encoding="utf-8") as fh:
        buildings = json.load(fh)["B"]
    with gzip.open(cfg["nonresidential"], "rt", encoding="utf-8") as fh:
        areas = json.load(fh)["areas"]
    placed = []
    attach_homes(net, buildings, areas, placed=placed)
    per_road = {}
    for _, _, rid in placed:
        per_road[rid] = per_road.get(rid, 0) + 1
    bad = [rid for rid, n in stored_counts.items() if (n or 0) != per_road.get(rid, 0)]
    if bad:
        raise SystemExit(f"home dots disagree with the store on {len(bad)} roads, e.g. {bad[:5]}")
    placed.sort(key=lambda h: h[2])
    # Flat, delta-encoded integers keep 30k dots small: [dlat*1e5, dlon*1e5, road id] ...
    flat, plat, plon = [], 0, 0
    for lat, lon, rid in placed:
        ilat, ilon = round(lat * 1e5), round(lon * 1e5)
        flat += [ilat - plat, ilon - plon, rid]
        plat, plon = ilat, ilon
    return flat


if __name__ == "__main__":
    export()
