"""Build One Way Out for any California city, from OpenStreetMap.

    onewayout fetch "Mill Valley"          # fetch, build the store, print the worst roads
    onewayout --region mill-valley top     # then every other command works on it

Two Overpass queries: the city's boundary (admin_level 8 inside California),
then every drivable road, building and non-residential area in its bounding
box plus a 2 km margin. The files land in data/raw/<slug>_*, the region is
recorded in data/regions.json, and `onewayout build` runs on it. There is no
city SB 99 table for a fetched city, so `compare` is skipped.

`--from-file` builds from a saved Overpass response instead (handy when the
public Overpass servers are busy); it must hold the roads, buildings and the
boundary relation, as returned by the same query.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import time
import urllib.parse
import urllib.request

from .build import ROOT

SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
HIGHWAYS = ("motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link|primary_link|"
            "secondary_link|tertiary_link|residential|unclassified|living_street|road")
NONRES = {"retail", "commercial", "industrial"}
NONRES_AMENITY = {"school", "university", "college", "hospital"}
MARGIN = 0.02  # degrees, about 2 km


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def overpass(query, log=print):
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for attempt in range(3):
        for url in SERVERS:
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "one-way-out/0.1"})
                with urllib.request.urlopen(req, timeout=240) as r:
                    return json.load(r)
            except Exception as e:  # busy server, rate limit, timeout: try the next one
                last = e
                log(f"  {urllib.parse.urlparse(url).netloc}: {e}")
        time.sleep(5 * (attempt + 1))
    sys.exit(f"Overpass did not answer ({last}). Try again later, or save the response and use --from-file.")


def boundary_query(city, state="California"):
    return (f'[out:json][timeout:120];area["name"="{state}"]["admin_level"="4"]->.ca;'
            f'rel(area.ca)["boundary"="administrative"]["admin_level"="8"]["name"="{city}"];out geom;')


def data_query(bbox, city):
    bb = "({:.5f},{:.5f},{:.5f},{:.5f})".format(*bbox)
    return (f'[out:json][timeout:240];way["highway"~"^({HIGHWAYS})$"]{bb}->.r;(.r;.r>;);out qt;'
            f'(way["building"]{bb};node["building"]{bb};);out center tags qt;'
            f'(way["landuse"~"^(retail|commercial|industrial)$"]{bb};'
            f'way["amenity"~"^(school|university|college|hospital)$"]{bb};);out geom tags qt;'
            f'rel["boundary"="administrative"]["admin_level"="8"]["name"="{city}"]{bb};out geom;')


def _ring(rel):
    segs = [[(round(p["lat"], 6), round(p["lon"], 6)) for p in m["geometry"]]
            for m in rel["members"] if m["type"] == "way" and m.get("role") in ("outer", "")]
    ring = segs.pop(0)
    while segs:
        end = ring[-1]
        for k, s in enumerate(segs):
            if s[0] == end:
                ring += s[1:]
                break
            if s[-1] == end:
                ring += s[::-1][1:]
                break
        else:
            break
        segs.pop(k)
    return [list(p) for p in ring]


def write_raw(d, key, city):
    """Overpass response -> the compact files `onewayout build` reads."""
    E = d["elements"]
    ts = d.get("osm3s", {}).get("timestamp_osm_base", "")
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in E
             if e["type"] == "node" and "building" not in e.get("tags", {})}
    ways = [e for e in E if e["type"] == "way" and "highway" in e.get("tags", {})]
    blds = [e for e in E if "building" in e.get("tags", {})]
    areas = [e for e in E if e["type"] == "way" and "geometry" in e and
             (e["tags"].get("landuse") in NONRES or e["tags"].get("amenity") in NONRES_AMENITY)]
    rels = [e for e in E if e["type"] == "relation" and e.get("tags", {}).get("name") == city]
    if not ways or not rels:
        sys.exit(f"No roads or no boundary for {city!r} in the response.")
    used = sorted({n for w in ways for n in w["nodes"] if n in nodes})
    ix = {n: i for i, n in enumerate(used)}
    N = [[n, round(nodes[n][0], 6), round(nodes[n][1], 6)] for n in used]
    W = []
    for w in ways:
        t = w["tags"]
        idx = [ix[n] for n in w["nodes"] if n in ix]
        if len(idx) >= 2:
            W.append([w["id"], t.get("highway", ""), t.get("name") or t.get("ref", ""), t.get("oneway", ""),
                      t.get("lanes", ""), t.get("service", ""), t.get("access", ""), t.get("width", ""),
                      t.get("junction", ""), idx])
    B = [[round((e.get("center") or e)["lat"], 6), round((e.get("center") or e)["lon"], 6),
          e["tags"]["building"], e["tags"].get("building:levels", ""), e["tags"].get("building:flats", "")]
         for e in blds if (e.get("center") or "lat" in e)]
    A = [[e["tags"].get("landuse") or e["tags"].get("amenity"),
          [[round(p["lat"], 6), round(p["lon"], 6)] for p in e["geometry"]]] for e in areas]
    raw = ROOT / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw / f"{key}_roads.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"N": N, "W": W, "ts": ts}, fh, separators=(",", ":"))
    with gzip.open(raw / f"{key}_buildings.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"ts": ts, "B": B}, fh, separators=(",", ":"))
    with gzip.open(raw / f"{key}_nonresidential_areas.osm.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"source": "OpenStreetMap (ODbL)", "areas": A}, fh, separators=(",", ":"))
    (raw / f"{key}_boundary.json").write_text(json.dumps(
        {"name": city, "osm_relation": rels[0]["id"], "source": "OpenStreetMap (ODbL)", "ring": _ring(rels[0])}), encoding="utf-8")
    return len(W), len(B), len(A)


def register(key, city, state="California"):
    path = ROOT / "data/regions.json"
    regions = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    regions[key] = {"label": f"{city}, {state}", "store": f"store/{key}.rl"}
    path.write_text(json.dumps(regions, indent=1) + "\n", encoding="utf-8")


def main(city, from_file=None, log=print, state="California"):
    key = slug(city)
    from .build import REGIONS
    if key in REGIONS and REGIONS[key].get("listing") is not None or key == "paradise":
        key = f"{key}-ca"  # keep the committed Berkeley and Paradise stores untouched
    if from_file:
        d = json.load(open(from_file, encoding="utf-8"))
    else:
        log(f"Finding {city}, {state} in OpenStreetMap...")
        b = overpass(boundary_query(city, state), log)
        rel = next((e for e in b["elements"] if e["type"] == "relation"), None)
        if rel is None:
            sys.exit(f"No city called {city!r} (admin_level 8) in {state}. Check the spelling.")
        lats = [p["lat"] for m in rel["members"] for p in m.get("geometry", [])]
        lons = [p["lon"] for m in rel["members"] for p in m.get("geometry", [])]
        bbox = (min(lats) - MARGIN, min(lons) - MARGIN, max(lats) + MARGIN, max(lons) + MARGIN)
        log("Fetching roads, buildings and land use (this can take a minute)...")
        d = overpass(data_query(bbox, city), log)
    w, b, a = write_raw(d, key, city)
    log(f"{w:,} roads, {b:,} buildings, {a:,} non-residential areas -> data/raw/{key}_*")
    register(key, city, state)

    from . import build, queries as Q
    build.REGIONS.update(build.load_regions())
    build.main(["--region", key])
    import relate
    db = relate.connect(str(build.REGIONS[key]["store"]), read_only=True)
    log(f"\nThe roads in {city} that strand the most homes:")
    for r in Q.top(db, 8):
        log(f"  road {r['road']:>6}  {r['street'][:32]:<32} {r['homes_behind_it']:>5} homes")
    log(f"\nNext: onewayout --region {key} street \"<name>\"   or   --region {key} fire <lat> <lon>")
