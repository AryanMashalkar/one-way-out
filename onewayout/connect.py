"""Fix it: where would one new connector road free the most homes?

For a chokepoint road, Relate closes it in a transaction to find the junctions
that lose every route to safety (the cut-off pocket). The nearest junction
outside that pocket is the cheapest place to link it. Relate then adds that
link as a virtual road in the same transaction, asks again, counts the homes
that can get out, and rolls everything back: the store is never changed.

The link is a straight line between two existing junctions. It says where a
connector would help, not that one can be built (terrain, land and cost are
not modelled).
"""
from __future__ import annotations

import math

from .queries import REACHABLE, top

JUNCTIONS = "MATCH (j:Junction) WHERE j.id IN $ids RETURN j.id AS id, j.location.latitude AS lat, j.location.longitude AS lon"
HOMES = """
MATCH (j:Junction)-[r:ROAD]-()
WHERE j.id IN $cut
WITH DISTINCT r
RETURN coalesce(sum(r.homes), 0) AS homes
"""


def _metres(a, b):
    p = math.pi / 180
    dy = (b[0] - a[0]) * p * 6371000
    dx = (b[1] - a[1]) * p * 6371000 * math.cos((a[0] + b[0]) / 2 * p)
    return math.hypot(dx, dy)


def _reach(db):
    return set(list(db.execute(REACHABLE))[0]["ids"])


def _homes(db, cut):
    return int(list(db.execute(HOMES, {"cut": list(cut)}))[0]["homes"]) if cut else 0


def connector(db, road_id, max_m=1500):
    """The best single link for the pocket behind `road_id`, or why there is none."""
    prev = db.autocommit
    db.autocommit = False
    try:
        before = _reach(db)
        db.execute("MATCH ()-[r:ROAD]->() WHERE r.id = $id DELETE r", {"id": road_id})
        after = _reach(db)
        cut = before - after
        if not cut:
            return {"road": road_id, "pocket_homes": 0, "note": "closing it strands nobody"}
        # homes are counted on roads, so count them with the closed road back in place
        db.rollback()
        db.autocommit = False
        pocket_homes = _homes(db, cut)
        ends = {e for r in db.execute("MATCH (a)-[r:ROAD {id: $id}]->(b) RETURN a.id AS a, b.id AS b", {"id": road_id})
                for e in (r["a"], r["b"])}
        db.execute("MATCH ()-[r:ROAD]->() WHERE r.id = $id DELETE r", {"id": road_id})
        pos = {r["id"]: (r["lat"], r["lon"]) for r in db.execute(JUNCTIONS, {"ids": list(before)})}
        best = None
        for c in cut - ends:  # a link between the closed road's own ends is just that road again
            for o in after - ends:
                d = _metres(pos[c], pos[o])
                if d <= max_m and (best is None or d < best[0]):
                    best = (d, c, o)
        if not best:
            return {"road": road_id, "pocket_homes": pocket_homes, "note": f"no junction within {max_m} m"}
        d, c, o = best
        db.execute(
            "MATCH (a:Junction {id: $a}), (b:Junction {id: $b}) "
            "CREATE (a)-[:ROAD {id: -1, name: '(new connector)', highway: 'residential', length_m: $d, homes: 0}]->(b)",
            {"a": c, "b": o, "d": d},
        )
        still = before - _reach(db)
        db.rollback()
        db.autocommit = False
        freed = pocket_homes - _homes(db, still)
        return {
            "road": road_id,
            "pocket_homes": pocket_homes,
            "connector_m": round(d),
            "from_junction": c,
            "to_junction": o,
            "from_latlon": pos[c],
            "to_latlon": pos[o],
            "homes_freed": freed,
            "store_changed": False,
        }
    finally:
        db.rollback()
        db.autocommit = prev


def best_connectors(db, limit=10):
    """The chokepoints where the shortest new link frees the most homes."""
    out = []
    for r in top(db, limit=limit):
        c = connector(db, r["road"])
        if c.get("connector_m") is not None:
            c["street"] = r["street"]
            out.append(c)
    return sorted(out, key=lambda c: -c["homes_freed"] / max(c["connector_m"], 1))
