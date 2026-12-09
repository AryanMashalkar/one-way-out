"""The questions One Way Out answers, as Cypher over a Relate store.

Shared by the CLI, the MCP server and the tests. Every function takes an open
`relate` connection and returns plain dicts, ready to print or send as JSON.
"""
from __future__ import annotations

from .build import street_key

# The route out from a junction: the shortest walk along roads to any junction
# on the evacuation network. Returns the street names in order.
ROUTE_OUT = """
MATCH (j:Junction {id: $jid})
MATCH p = SHORTEST 1 (j)-[:ROAD|EXIT]-+(:Safe)
WITH [r IN relationships(p) WHERE type(r) = 'ROAD'] AS roads
RETURN [r IN roads | r.id] AS road_ids,
       [r IN roads | coalesce(nullif(r.name, ''), '(unnamed ' + r.highway + ')')] AS streets,
       round(reduce(m = 0.0, r IN roads | m + r.length_m)) AS metres
"""


def _dedupe(seq):
    out = []
    for s in seq:
        if not out or out[-1] != s:
            out.append(s)
    return out


def route_out(db, junction_id):
    rows = list(db.execute(ROUTE_OUT, {"jid": junction_id}))
    if not rows:
        return None
    r = rows[0]
    return {"road_ids": r["road_ids"], "streets": _dedupe(r["streets"]), "metres": r["metres"]}


def _longest_route(db, key, outlet):
    """The route out from the end of the street farthest from its only way out,
    so the answer shows the whole trip a resident would make."""
    ends = [r["j"] for r in db.execute("""
        MATCH (:Street {key: $k})-[:TOUCHES]->(j:Junction)-[r:ROAD {single_route: true}]-()
        WHERE r.outlet = $o RETURN DISTINCT j.id AS j LIMIT 40""", {"k": key, "o": outlet})]
    routes = [x for x in (route_out(db, j) for j in ends) if x]
    return max(routes, key=lambda x: x["metres"]) if routes else None


def street(db, name):
    """Is any stretch of this street single-route? Which road is its only way
    out, how many homes depend on it, and what does the city's table say?"""
    key = street_key(name)
    found = list(db.execute("MATCH (s:Street {key: $k}) RETURN s.name AS name", {"k": key}))
    if not found:
        like = [r["name"] for r in db.execute(
            "MATCH (s:Street) WHERE s.key CONTAINS $k RETURN s.name AS name ORDER BY name LIMIT 8",
            {"k": key.split(" ")[0]})]
        return {"street": name, "found": False, "did_you_mean": like}
    stretches = list(db.execute("""
        MATCH (s:Street {key: $k})-[:TOUCHES]->(a:Junction)-[r:ROAD {single_route: true}]->(b:Junction)<-[:TOUCHES]-(s)
        WITH DISTINCT r.outlet AS outlet, sum(r.homes) AS homes_on_street, count(r) AS segments
        MATCH (x:Junction)-[o:ROAD {id: outlet}]->(y:Junction)
        RETURN outlet, o.name AS outlet_street, o.trapped_homes AS homes_behind_outlet,
               o.length_m AS outlet_length_m, homes_on_street, segments, o.dead_side AS dead_side
        ORDER BY homes_behind_outlet DESC""", {"k": key}))
    for s in stretches:
        s.pop("dead_side")
        s["route_out"] = _longest_route(db, key, s["outlet"])
    listing = list(db.execute("""
        MATCH (l:CityListing)-[:NAMES]->(:Street {key: $k})
        RETURN l.zone AS zone, l.street AS street, l.parcels AS parcels, l.emergency_exit AS emergency_exit
        ORDER BY zone""", {"k": key}))
    return {"street": found[0]["name"], "found": True, "single_route": bool(stretches),
            "stretches": stretches, "city_table": listing}


NEAR = """
MATCH (j:Junction)
WHERE point.distance(j.location, point({latitude: $lat, longitude: $lon})) < $radius
WITH j, point.distance(j.location, point({latitude: $lat, longitude: $lon})) AS d
ORDER BY d LIMIT 1
OPTIONAL MATCH (j)-[r:ROAD]-()
WITH j, d, collect(r) AS roads
WITH j, d, roads, [r IN roads WHERE r.single_route] AS single
RETURN j.id AS junction, round(d) AS metres_away, j.safe AS on_evacuation_network,
       [r IN roads | coalesce(nullif(r.name, ''), '(unnamed)')] AS streets,
       size(single) > 0 AS single_route,
       CASE WHEN size(single) > 0 THEN single[0].outlet END AS outlet
"""


def near(db, lat, lon, radius=300):
    """Uses the point index: the junction nearest a map click or an address."""
    rows = list(db.execute(NEAR, {"lat": lat, "lon": lon, "radius": radius}))
    if not rows:
        return {"found": False, "lat": lat, "lon": lon}
    r = dict(rows[0])
    r["streets"] = sorted(set(r["streets"]))
    if r["outlet"] is not None:
        o = list(db.execute("""MATCH ()-[o:ROAD {id: $id}]->() RETURN o.name AS name,
                               o.trapped_homes AS homes""", {"id": r["outlet"]}))[0]
        r["only_way_out"] = {"road": r["outlet"], "street": o["name"], "homes_behind_it": o["homes"]}
    r["route_out"] = route_out(db, r["junction"])
    r["found"] = True
    return r


REACHABLE = """
MATCH (s:Safe)
MATCH SHORTEST 1 (s)-[:ROAD|EXIT]-*(t:Junction)
RETURN collect(DISTINCT t.id) AS ids
"""


def close(db, road_ids=None, street_name=None):
    """What if these roads were closed? Deletes them inside a transaction,
    asks Relate which junctions can no longer reach safety, then rolls back:
    the store is never changed."""
    prev = db.autocommit
    db.autocommit = False
    try:
        if street_name:
            road_ids = [r["id"] for r in db.execute(
                """MATCH (:Street {key: $k})-[:TOUCHES]->(:Junction)-[r:ROAD]-(:Junction)<-[:TOUCHES]-(:Street {key: $k})
                   RETURN DISTINCT r.id AS id""", {"k": street_key(street_name)})]
        if not road_ids:
            return {"closed": [], "error": "no such road"}
        before = set(list(db.execute(REACHABLE))[0]["ids"])
        db.execute("MATCH ()-[r:ROAD]->() WHERE r.id IN $ids DELETE r", {"ids": road_ids})
        after = set(list(db.execute(REACHABLE))[0]["ids"])
        cut = sorted(before - after)
        db.rollback()  # reopen the roads before counting homes, so closed roads into the cut area count too
        hit = [h for h in db.execute("""
            MATCH (j:Junction)-[r:ROAD]-()
            WHERE j.id IN $cut
            WITH DISTINCT r
            RETURN coalesce(nullif(r.name, ''), '(unnamed)') AS street, sum(r.homes) AS homes
            ORDER BY homes DESC""", {"cut": cut}) if h["homes"] > 0] if cut else []
        homes = sum(h["homes"] for h in hit)
        return {"closed": road_ids, "junctions_cut_off": len(cut), "homes_cut_off": homes,
                "streets_cut_off": hit, "store_changed": False}
    finally:
        db.rollback()
        db.autocommit = prev


IN_FIRE = """
MATCH (j:Junction)
WHERE point.distance(j.location, point({latitude: $lat, longitude: $lon})) < $radius
MATCH (j)-[r:ROAD]-()
RETURN collect(DISTINCT j.id) AS junctions, collect(DISTINCT r.id) AS roads
"""


def fire(db, lat, lon, radius_m=400):
    """A fire closes every road in its path, not one. Finds the junctions inside
    the circle through the point index, closes every road touching them in one
    transaction, and asks which junctions outside the fire lose every route to
    safety. Rolled back: the store is never changed."""
    f = list(db.execute(IN_FIRE, {"lat": lat, "lon": lon, "radius": radius_m}))[0]
    burned, inside = f["roads"], set(f["junctions"])
    if not burned:
        return {"roads_burned": 0, "homes_in_fire": 0, "homes_stranded_outside": 0, "streets_stranded": []}
    prev = db.autocommit
    db.autocommit = False
    try:
        before = set(list(db.execute(REACHABLE))[0]["ids"])
        db.execute("MATCH ()-[r:ROAD]->() WHERE r.id IN $ids DELETE r", {"ids": burned})
        after = set(list(db.execute(REACHABLE))[0]["ids"])
        cut = sorted(before - after - inside)
    finally:
        db.rollback()
        db.autocommit = prev
    in_fire = list(db.execute("MATCH ()-[r:ROAD]->() WHERE r.id IN $ids RETURN sum(r.homes) AS h", {"ids": burned}))[0]["h"] or 0
    stranded = [h for h in db.execute("""
        MATCH (j:Junction)-[r:ROAD]-()
        WHERE j.id IN $cut AND NOT r.id IN $burned
        WITH DISTINCT r
        RETURN coalesce(nullif(r.name, ''), '(unnamed)') AS street, sum(r.homes) AS homes
        ORDER BY homes DESC""", {"cut": cut, "burned": burned}) if h["homes"] > 0] if cut else []
    return {"centre": {"latitude": lat, "longitude": lon}, "radius_m": radius_m,
            "roads_burned": len(burned), "homes_in_fire": in_fire,
            "junctions_stranded_outside": len(cut),
            "homes_stranded_outside": sum(h["homes"] for h in stranded),
            "streets_stranded": stranded, "store_changed": False}


def top(db, limit=10, in_city=True):
    """The single road segments whose closure strands the most homes."""
    return list(db.execute("""
        MATCH ()-[r:ROAD {bridge: true}]->()
        WHERE (NOT $in_city OR r.in_city) AND r.outlet = r.id
        RETURN r.id AS road, coalesce(nullif(r.name, ''), '(unnamed)') AS street,
               r.trapped_homes AS homes_behind_it, round(r.length_m) AS length_m
        ORDER BY homes_behind_it DESC LIMIT $limit""", {"limit": limit, "in_city": in_city}))


def summary(db):
    return list(db.execute("""
        MATCH ()-[r:ROAD]->() WHERE r.in_city
        WITH sum(r.homes) AS homes, sum(CASE WHEN r.single_route THEN r.homes ELSE 0 END) AS single
        MATCH (g:Region)
        RETURN g.name AS region, g.snapshot AS osm_snapshot, homes, single AS single_route_homes"""))[0]
