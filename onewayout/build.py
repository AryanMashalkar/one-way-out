"""Write a road network into a Relate store, then let Relate find the roads
that are the only way out.

    python -m onewayout.build --region berkeley

Every analysis step here is Cypher run by Relate. Python only loads rows and
loops over roads; NetworkX is used in `verify.py` as an independent check.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import shutil
import time
from pathlib import Path

import relate

from .network import ARTERIAL, attach_homes, build_network, encode_polyline, load_extract, TIGHT_CURVE_M

ROOT = Path(__file__).resolve().parent.parent

REGIONS = {
    "berkeley": {
        "roads": ROOT / "data/raw/berkeley_roads.osm.json.gz",
        "buildings": ROOT / "data/raw/berkeley_buildings.osm.json.gz",
        "store": ROOT / "store/berkeley.rl",
        "listing": ROOT / "data/reference/berkeley_primary_ain.csv",
        "aliases": ROOT / "data/reference/street_aliases.csv",
        "boundary": ROOT / "data/raw/berkeley_boundary.json",
        "nonresidential": ROOT / "data/raw/berkeley_nonresidential_areas.osm.json.gz",
        "label": "Berkeley, California",
    },
    # Backtest: the Paradise ridge, where the 2018 Camp Fire trapped evacuees.
    # No city table here; see onewayout/ridge.py and results/paradise.md.
    "paradise": {
        "roads": ROOT / "data/raw/paradise_roads.osm.json.gz",
        "buildings": ROOT / "data/raw/paradise_buildings.osm.json.gz",
        "store": ROOT / "store/paradise.rl",
        "listing": None,
        "aliases": None,
        "boundary": ROOT / "data/raw/paradise_boundary.json",
        "nonresidential": ROOT / "data/raw/paradise_nonresidential_areas.osm.json.gz",
        "label": "Paradise, California (Camp Fire backtest)",
    },
}



def load_regions():
    """Cities added with `onewayout fetch`, recorded in data/regions.json."""
    path = ROOT / "data/regions.json"
    if not path.exists():
        return {}
    out = {}
    for key, r in json.loads(path.read_text(encoding="utf-8")).items():
        out[key] = {
            "roads": ROOT / f"data/raw/{key}_roads.osm.json.gz",
            "buildings": ROOT / f"data/raw/{key}_buildings.osm.json.gz",
            "store": ROOT / r["store"],
            "listing": None,
            "aliases": None,
            "boundary": ROOT / f"data/raw/{key}_boundary.json",
            "nonresidential": ROOT / f"data/raw/{key}_nonresidential_areas.osm.json.gz",
            "label": r["label"],
        }
    return out


REGIONS.update(load_regions())

SCHEMA = [
    "CREATE INDEX junction_id IF NOT EXISTS FOR (j:Junction) ON (j.id)",
    "CREATE POINT INDEX junction_location IF NOT EXISTS FOR (j:Junction) ON (j.location)",
    "CREATE INDEX street_name IF NOT EXISTS FOR (s:Street) ON (s.key)",
]


def street_key(name: str) -> str:
    """Normalise a street name so 'Mc Gee Ave' and 'McGee Avenue' meet."""
    n = name.lower().replace(".", "").replace("-", " ").strip()
    n = " ".join(n.split())
    words = n.split(" ")
    full = {"st": "street", "ave": "avenue", "av": "avenue", "rd": "road", "dr": "drive",
            "ct": "court", "pl": "place", "ln": "lane", "cir": "circle", "blvd": "boulevard",
            "wy": "way", "ter": "terrace", "hwy": "highway", "pkwy": "parkway"}
    words = [full.get(w, w) for w in words]
    n = " ".join(words)
    return n.replace("mc gee", "mcgee").replace("le roy", "leroy")


def inside(lat, lon, ring):
    """Even-odd point-in-polygon test on a (lat, lon) ring."""
    hit = False
    for (y1, x1), (y2, x2) in zip(ring, ring[1:]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def batched(rows, n=2000):
    for i in range(0, len(rows), n):
        yield rows[i:i + n]


def load_store(region: str, fresh: bool = True, log=print):
    cfg = REGIONS[region]
    store = cfg["store"]
    if fresh and store.exists():
        if store.is_dir():
            shutil.rmtree(store)
        else:
            store.unlink()
    store.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    extract = load_extract(cfg["roads"])
    net = build_network(extract)
    with gzip.open(cfg["buildings"], "rt", encoding="utf-8") as fh:
        b = json.load(fh)
    with gzip.open(cfg["nonresidential"], "rt", encoding="utf-8") as fh:
        areas = json.load(fh)["areas"]
    counted, far, skipped = attach_homes(net, b["B"], areas)
    log(f"network: {len(net.junctions):,} junctions, {len(net.roads):,} road segments, "
        f"{counted:,} homes placed ({far:,} too far from a street, {skipped:,} untyped buildings "
        f"in shops, industry or campuses left out) in {time.time()-t0:.1f}s")

    db = relate.connect(str(store))
    for q in SCHEMA:
        db.execute(q)

    ring = json.load(open(cfg["boundary"], encoding="utf-8"))["ring"]
    jrows = [{"id": j["id"], "lat": j["lat"], "lon": j["lon"], "safe": j["safe"],
              "arterial": j["arterial"], "edge": j["edge"], "in_city": inside(j["lat"], j["lon"], ring)}
             for j in net.junctions.values()]
    for chunk in batched(jrows):
        db.execute("""
            UNWIND $rows AS r
            CREATE (:Junction {id: r.id, safe: r.safe, arterial: r.arterial, edge: r.edge, in_city: r.in_city,
                               location: point({latitude: r.lat, longitude: r.lon})})""", {"rows": chunk})

    rrows = [{
        "id": r["id"], "a": r["a"], "b": r["b"], "name": r["name"], "highway": r["highway"],
        "arterial": r["highway"] in ARTERIAL, "length_m": r["length_m"], "homes": r["homes"],
        "oneway": r["oneway"], "min_radius_m": r["min_radius_m"],
        "tight_curve": bool(r["min_radius_m"] is not None and r["min_radius_m"] < TIGHT_CURVE_M),
        "osm_way": r["osm_way"], "geom": encode_polyline(r["coords"]),
    } for r in net.roads]
    for chunk in batched(rrows):
        db.execute("""
            UNWIND $rows AS r
            MATCH (a:Junction {id: r.a}), (b:Junction {id: r.b})
            CREATE (a)-[:ROAD {id: r.id, name: r.name, highway: r.highway, arterial: r.arterial,
                               length_m: r.length_m, homes: r.homes, oneway: r.oneway,
                               min_radius_m: r.min_radius_m, tight_curve: r.tight_curve,
                               osm_way: r.osm_way, geom: r.geom, bridge: false}]->(b)""", {"rows": chunk})

    # The safe side, as one node: every junction on an arterial (or at the edge
    # of the extract) leads to it. "Can this junction get out?" becomes
    # "is there a path to (:Safe)?"
    db.execute("MATCH (a:Junction)-[r:ROAD]->(b:Junction) SET r.in_city = (a.in_city OR b.in_city)")
    db.execute("CREATE (:Safe {name: 'evacuation network'})")
    db.execute("MATCH (s:Safe), (j:Junction {safe: true}) CREATE (j)-[:EXIT]->(s)")

    # Streets: one node per normalised name, linked to the junctions it touches.
    srows = [{"key": street_key(r["name"]), "name": r["name"], "a": r["a"], "b": r["b"]}
             for r in net.roads if r["name"]]
    for chunk in batched(srows):
        db.execute("""
            UNWIND $rows AS r
            MERGE (s:Street {key: r.key}) ON CREATE SET s.name = r.name
            WITH s, r
            MATCH (a:Junction {id: r.a}), (b:Junction {id: r.b})
            MERGE (s)-[:TOUCHES]->(a)
            MERGE (s)-[:TOUCHES]->(b)""", {"rows": chunk})

    db.execute("""CREATE (:Region {name: $label, snapshot: $snap, roads_source: 'OpenStreetMap (ODbL)',
                  built_at: datetime()})""",
               {"label": cfg["label"], "snap": extract.get("ts", "2026-12-08")})
    db.commit()
    log(f"loaded into {store.relative_to(ROOT)} in {time.time()-t0:.1f}s")
    return db, net


# -- the analysis, all in Relate -------------------------------------------------

# Close one road inside a transaction, then ask from both of its ends whether
# the evacuation network can still be reached. The caller rolls back.
CLOSE_AND_ASK = """
MATCH (a:Junction)-[r:ROAD {id: $rid}]->(b:Junction)
DELETE r
WITH a, b
RETURN a.id AS a, b.id AS b,
       EXISTS { MATCH SHORTEST 1 (a)-[:ROAD|EXIT]-+(:Safe) } AS a_out,
       EXISTS { MATCH SHORTEST 1 (b)-[:ROAD|EXIT]-+(:Safe) } AS b_out
"""

# With the road still closed: everything reachable from the cut-off side.
TRAPPED = """
MATCH (d:Junction {id: $dead})
MATCH SHORTEST 1 (d)-[:ROAD]-*(t:Junction)
WITH DISTINCT t
OPTIONAL MATCH (t)-[y:ROAD]-()
WITH collect(DISTINCT t.id) AS junctions, collect(DISTINCT y) AS roads
RETURN junctions, [r IN roads | r.id] AS road_ids,
       reduce(h = 0, r IN roads | h + r.homes) AS homes
"""


def find_only_ways(db, log=print):
    """Close every local road in turn, in a transaction that is rolled back,
    and record the roads whose closure cuts something off from safety."""
    t0 = time.time()
    db.autocommit = False
    roads = {r["id"]: r for r in db.execute(
        "MATCH ()-[r:ROAD]->() WHERE NOT r.arterial RETURN r.id AS id, r.homes AS homes ORDER BY id")}
    db.rollback()
    only, isolated = {}, set()
    for n, rid in enumerate(roads, 1):
        row = list(db.execute(CLOSE_AND_ASK, {"rid": rid}))[0]
        if row["a_out"] != row["b_out"]:
            dead = row["b"] if row["a_out"] else row["a"]
            t = list(db.execute(TRAPPED, {"dead": dead}))[0]
            only[rid] = {"dead": dead, "junctions": t["junctions"], "roads": t["road_ids"],
                         "homes": t["homes"] + roads[rid]["homes"]}
        elif not row["a_out"]:
            isolated.add(rid)
        db.rollback()
        if n % 2000 == 0:
            log(f"  closed and reopened {n:,}/{len(roads):,} roads ({time.time()-t0:.0f}s)")
    log(f"{len(only):,} of {len(roads):,} local road segments are the only way out for what lies "
        f"behind them; {len(isolated)} fragments never reach a through road ({time.time()-t0:.0f}s)")
    return only, isolated


def mark_trapped(db, only, isolated, log=print):
    """Write the answers back onto the roads, in one committed transaction."""
    outlet = {}
    for rid, o in only.items():
        for x in o["roads"] + [rid]:
            if x not in outlet or only[outlet[x]]["homes"] < o["homes"]:
                outlet[x] = rid
    rows = [{"id": rid, "homes": o["homes"], "junctions": len(o["junctions"]), "dead": o["dead"]}
            for rid, o in only.items()]
    for chunk in batched(rows):
        db.execute("""UNWIND $rows AS r MATCH ()-[x:ROAD {id: r.id}]->()
                      SET x.bridge = true, x.trapped_homes = r.homes,
                          x.trapped_junctions = r.junctions, x.dead_side = r.dead""", {"rows": chunk})
    orows = [{"id": x, "outlet": o, "oh": only[o]["homes"]} for x, o in outlet.items()]
    for chunk in batched(orows):
        db.execute("""UNWIND $rows AS r MATCH ()-[x:ROAD {id: r.id}]->()
                      SET x.single_route = true, x.outlet = r.outlet, x.outlet_homes = r.oh""", {"rows": chunk})
    db.execute("MATCH ()-[x:ROAD]->() WHERE x.id IN $ids SET x.isolated = true", {"ids": sorted(isolated)})
    db.commit()
    db.autocommit = True
    log(f"marked {len(only):,} only-way-out roads and {len(outlet):,} single-route roads")


def load_listing(db, region, log=print):
    path = REGIONS[region]["listing"]
    if path is None:
        log("no city table for this region")
        return
    with open(REGIONS[region]["aliases"], encoding="utf-8") as fh:
        alias = {r["city_spelling"]: r["osm_name"] for r in csv.DictReader(fh, delimiter=";")}
    rows = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            street = r["street"]
            private = street.lower().startswith("private")
            base = street.split(" Off of ")[-1] if private else alias.get(street, street)
            rows.append({"zone": r["zone"], "street": street, "matched_as": base,
                         "parcels": int(r["parcels"]), "exit": r["exit"] == "Yes", "private": private,
                         "keys": [street_key(x) for x in base.split("|")]})
    db.execute("""
        UNWIND $rows AS r
        CREATE (l:CityListing {zone: r.zone, street: r.street, matched_as: r.matched_as, parcels: r.parcels,
                               emergency_exit: r.exit, private_drive: r.private,
                               source: 'City of Berkeley SB 99 report, Table 1 (KLD TR-1380, Feb 2024)'})
        WITH l, r
        UNWIND r.keys AS k
        OPTIONAL MATCH (s:Street {key: k})
        FOREACH (_ IN CASE WHEN s IS NULL THEN [] ELSE [1] END | CREATE (l)-[:NAMES]->(s))""", {"rows": rows})
    db.commit()
    log(f"loaded {len(rows)} rows of the city's primary single-route table")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the One Way Out store for a region")
    ap.add_argument("--region", default="berkeley", choices=sorted(REGIONS))
    args = ap.parse_args(argv)
    db, _ = load_store(args.region)
    only, isolated = find_only_ways(db)
    mark_trapped(db, only, isolated)
    load_listing(db, args.region)
    if args.region == "paradise":
        from . import ridge
        ridge.run(db)
    db.close()


if __name__ == "__main__":
    main()
