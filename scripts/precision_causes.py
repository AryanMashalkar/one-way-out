"""Why did the flagged streets that a person marked `not_real` look like dead ends in our data?

For each `not_real` row of results/precision_check.csv, find the street's dead-end junctions in the
extract and ask Overpass which OpenStreetMap ways within 30 m were left out of the graph
(service roads, footways, paths, steps, tracks). Prints one line per street.
"""
import csv, gzip, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = {"service", "footway", "path", "track", "steps", "pedestrian", "cycleway", "bridleway"}
HOSTS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

d = json.load(gzip.open(ROOT / "data/raw/berkeley_roads.osm.json.gz", "rt", encoding="utf-8"))
N, W = d["N"], d["W"]
cnt = {}
for w in W:
    for n in set(w[-1]):
        cnt[n] = cnt.get(n, 0) + 1


def overpass(q):
    for attempt in range(6):
        host = HOSTS[attempt % 2]
        try:
            req = urllib.request.Request(host + "?data=" + urllib.parse.quote(q), headers={"User-Agent": "onewayout-precision-causes"})
            return json.load(urllib.request.urlopen(req, timeout=90))
        except Exception:
            time.sleep(8)
    return None


rows = [r for r in csv.DictReader(open(ROOT / "results/precision_check.csv", encoding="utf-8")) if r["verdict"].strip() == "not_real"]
for r in rows:
    ws = [w for w in W if w[2] == r["street"]]
    ends = {n for w in ws for n in (w[-1][0], w[-1][-1]) if cnt[n] == 1}
    if not ends:  # no true dead end: look at every way end, the pocket's edge is somewhere on the street
        ends = {n for w in ws for n in (w[-1][0], w[-1][-1])}
    parts = "".join(f'way(around:30,{N[e][1]},{N[e][2]})["highway"];' for e in ends)
    res = overpass(f"[out:json][timeout:60];({parts});out tags;")
    if res is None:
        print(r["street"], "| overpass unreachable")
        continue
    in_graph = {w[0] for w in W}
    left_out = sorted({(e["tags"].get("highway"), e["tags"].get("name") or "", e["tags"].get("access") or "") for e in res["elements"] if e["tags"].get("highway") in EX})
    missing = sorted({(e["id"], e["tags"].get("highway"), e["tags"].get("name") or "") for e in res["elements"] if e["tags"].get("highway") not in EX and e["id"] not in in_graph})
    if missing:
        print("   ways of a normal road type within 30 m that are NOT in the graph:", missing[:5])
    print(r["street"], "| way ends checked:", len(ends), "| left-out ways within 30 m:", left_out[:5] or "none")
    time.sleep(3)
