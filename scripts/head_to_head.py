"""Naive method vs Relate's closure test, same city, same homes.

Naive: a home is "one way out" if its road touches a dead end (a junction with one road), the
usual cul-de-sac count. Relate: a home is one-way-out if closing some single road cuts it off
from the evacuation network (bridge test, transactional delete + reachability).

    python scripts/head_to_head.py berkeley boulder   -> results/head-to-head.md
"""
import sys
from pathlib import Path

import relate

from onewayout.build import REGIONS, ROOT

DEAD = """
MATCH (j:Junction)-[r:ROAD]-()
WITH j, count(DISTINCT r) AS d WHERE d = 1 AND NOT j.safe
MATCH (j)-[x:ROAD]-()
WITH DISTINCT x WHERE x.in_city AND x.homes > 0
RETURN collect(x.id) AS ids"""
ONE = """
MATCH ()-[r:ROAD]->() WHERE r.in_city AND r.single_route AND r.homes > 0
RETURN collect(r.id) AS ids"""
HOMES = "MATCH ()-[r:ROAD]->() WHERE r.in_city AND r.homes > 0 RETURN r.id AS id, r.homes AS h"

rows = []
for region in sys.argv[1:]:
    db = relate.connect(str(ROOT / REGIONS[region]["store"]), read_only=True)
    homes = {r["id"]: r["h"] for r in db.execute(HOMES)}
    naive = set(list(db.execute(DEAD))[0]["ids"])
    truth = set(list(db.execute(ONE))[0]["ids"])
    h = lambda s: sum(homes.get(i, 0) for i in s)
    both = naive & truth
    rows.append((region, h(truth), h(naive), h(both), h(naive - truth), h(truth - naive)))

out = ["# Naive dead-end count vs Relate's closure test", "",
       "Same stores, same home counts, inside city limits. \"Naive\" = homes on a road that touches a dead end. \"Relate\" = homes on a road that is the only way out for what lies behind it (`single_route`).", "",
       "| city | Relate: homes with one way out | naive: homes on dead-end roads | naive finds | naive wrongly flags | naive misses | naive misses (share) |",
       "|---|---:|---:|---:|---:|---:|---:|"]
for region, t, n, b, fp, fn in rows:
    out.append(f"| {region} | {t:,} | {n:,} | {b:,} | {fp:,} | {fn:,} | {fn / t:.0%} |")
out += ["", "A dead-end count only sees the last stretch of a cul-de-sac. It misses the trunk road everyone behind it shares, and the longer chains of streets that funnel into one road. The closure test is a graph question, so it finds them.", "",
        "The definition of \"naive\" is mine and deliberately simple. A city planner may use a better rule of thumb; this is the baseline the closure test replaces, not a claim about any specific agency's method.", ""]
(ROOT / "results" / "head-to-head.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out[5:]))
