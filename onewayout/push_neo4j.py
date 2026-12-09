"""Copy the Relate store into a Neo4j database (AuraDB Free, Desktop or a server).

    export NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
    export NEO4J_USERNAME=neo4j NEO4J_PASSWORD=...
    onewayout push-neo4j            # add or update (safe to run twice)
    onewayout push-neo4j --wipe     # first remove what an earlier push wrote

Relate is the working store: it ships in the repo, opens with no server, and
runs in the browser. Neo4j is where a city GIS team would share it, explore it
in Bloom or Explore, and join it to their own data. This command moves the
graph across unchanged: every label, relationship type and property, points as
WGS-84 points with a point index, so the same Cypher works on both sides.

Every node and relationship it writes carries `rl_id` (its Relate element id)
and nodes also get the label `OneWayOut`, so re-running updates in place and
--wipe removes only what this command wrote.
"""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime

import relate

from .build import REGIONS

BATCH = 2000
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _value(v):
    """Relate value -> something the Neo4j driver can send."""
    from neo4j.spatial import WGS84Point

    if type(v).__name__ == "Point":
        return WGS84Point((v.x, v.y))
    if type(v).__name__ == "Temporal":
        text = v.text
        if getattr(v, "kind", "") == "datetime":
            # Python takes at most microseconds; Relate keeps nanoseconds.
            text = re.sub(r"(\.\d{6})\d+", r"\1", text).replace("Z", "+00:00")
            return datetime.fromisoformat(text)
        return text
    if isinstance(v, list):
        return [_value(x) for x in v]
    return v


def _props(p):
    return {k: _value(v) for k, v in p.items()}


def _label_clause(labels):
    for l in labels:
        if not NAME.match(l):
            raise ValueError(f"unexpected label {l!r}")
    return "".join(f":`{l}`" for l in labels)


def read_store(region="berkeley"):
    db = relate.connect(str(REGIONS[region]["store"]), read_only=True)
    nodes = [
        {"id": r["id"], "labels": list(r["labels"]), "p": _props(r["p"])}
        for r in db.execute("MATCH (n) RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS p")
    ]
    rels = [
        {"id": r["id"], "type": r["type"], "a": r["a"], "b": r["b"], "p": _props(r["p"])}
        for r in db.execute(
            "MATCH (a)-[r]->(b) RETURN elementId(r) AS id, type(r) AS type, "
            "elementId(a) AS a, elementId(b) AS b, properties(r) AS p"
        )
    ]
    db.close()
    return nodes, rels


# The same Cypher, run on both engines after the push. If Neo4j gives a
# different answer from Relate, the copy is wrong.
PARITY = [
    ("single-route roads and the homes on them",
     "MATCH ()-[r:ROAD]->() WHERE r.single_route RETURN count(r) AS roads, sum(r.homes) AS homes"),
    ("junctions within 400 m of the demo fire (point index)",
     "MATCH (j:Junction) WHERE point.distance(j.location, point({latitude: 37.867, longitude: -122.251})) < 400 "
     "RETURN count(j) AS junctions"),
    ("homes behind Panoramic Way road 8439",
     "MATCH ()-[r:ROAD {id: 8439}]->() RETURN r.name AS name, r.trapped_homes AS trapped"),
    ("city SB 99 rows that touch a single-route road",
     "MATCH (c:CityListing)-[:NAMES]->(:Street)-[:TOUCHES]->(:Junction)-[r:ROAD]-() WHERE r.single_route "
     "RETURN count(DISTINCT c) AS listings"),
]


def parity(region, run):
    db = relate.connect(str(REGIONS[region]["store"]), read_only=True)
    rows = []
    for label, q in PARITY:
        a = [dict(r) for r in db.execute(q)]
        b = [r.data() for r in run(q)[0]]
        rows.append((label, a, b, a == b))
    db.close()
    return rows


def _chunks(rows):
    for i in range(0, len(rows), BATCH):
        yield rows[i : i + BATCH]


def push(uri, user, password, database=None, region="berkeley", wipe=False, out=sys.stdout):
    from neo4j import GraphDatabase

    nodes, rels = read_store(region)
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        run = lambda q, **kw: driver.execute_query(q, database_=database, **kw)

        if wipe:
            with driver.session(database=database) as session:  # CALL IN TRANSACTIONS needs auto-commit
                session.run("MATCH (n:OneWayOut) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS").consume()
            print("Removed the previous push.", file=out)

        run("CREATE CONSTRAINT one_way_out_id IF NOT EXISTS FOR (n:OneWayOut) REQUIRE n.rl_id IS UNIQUE")

        by_labels = {}
        for n in nodes:
            by_labels.setdefault(tuple(n["labels"]), []).append({"id": n["id"], "p": n["p"]})
        for labels, rows in by_labels.items():
            q = (f"UNWIND $rows AS x MERGE (n:OneWayOut {{rl_id: x.id}}) "
                 f"SET n += x.p SET n{_label_clause(labels)}")
            for chunk in _chunks(rows):
                run(q, rows=chunk)
            print(f"  {len(rows):>6,} nodes  :{':'.join(labels)}", file=out, flush=True)

        by_type = {}
        for r in rels:
            by_type.setdefault(r["type"], []).append(r)
        for rtype, rows in by_type.items():
            q = ("UNWIND $rows AS x "
                 "MATCH (a:OneWayOut {rl_id: x.a}), (b:OneWayOut {rl_id: x.b}) "
                 f"MERGE (a)-[r{_label_clause([rtype])} {{rl_id: x.id}}]->(b) SET r += x.p")
            for chunk in _chunks(rows):
                run(q, rows=chunk)
            print(f"  {len(rows):>6,} relationships  [:{rtype}]", file=out, flush=True)

        run("CREATE POINT INDEX junction_location IF NOT EXISTS FOR (j:Junction) ON (j.location)")
        run("CREATE INDEX road_id IF NOT EXISTS FOR ()-[r:ROAD]-() ON (r.id)")

        got, _, _ = run(
            "MATCH (n:OneWayOut) WITH count(n) AS n "
            "MATCH (:OneWayOut)-[r]->(:OneWayOut) RETURN n, count(r) AS r"
        )
        n_db, r_db = got[0]["n"], got[0]["r"]
        checks = parity(region, run)
    print("\nSame Cypher on both engines:", file=out)
    for label, a, b, same in checks:
        print(f"  {'same' if same else 'DIFFERENT'}  {label}: {a[0] if a else a}"
              + ("" if same else f" vs Neo4j {b}"), file=out)
    print(f"\nNeo4j now holds {n_db:,} nodes and {r_db:,} relationships from One Way Out "
          f"(the Relate store has {len(nodes):,} and {len(rels):,}).", file=out)
    print("Try this in Neo4j Browser or Explore:\n"
          "  MATCH p = (s:Street {key: 'panoramic way'})-[:TOUCHES]->(:Junction)"
          "-[:ROAD {single_route: true}]-(:Junction) RETURN p", file=out)
    return {"nodes": len(nodes), "relationships": len(rels), "neo4j_nodes": n_db,
            "neo4j_relationships": r_db, "parity": all(c[3] for c in checks)}


def main(region="berkeley", wipe=False):
    try:
        import neo4j  # noqa: F401
    except ImportError:
        sys.exit("push-neo4j needs the Neo4j driver: pip install -e '.[neo4j]'")
    uri = os.environ.get("NEO4J_URI")
    user = os.environ.get("NEO4J_USERNAME") or os.environ.get("NEO4J_USER") or "neo4j"
    password = os.environ.get("NEO4J_PASSWORD")
    if not uri or not password:
        sys.exit("Set NEO4J_URI and NEO4J_PASSWORD (and NEO4J_USERNAME if not 'neo4j'). "
                 "See .env.example. A free AuraDB instance works: https://console.neo4j.io")
    print(f"Pushing the {region} store to {uri}:", flush=True)
    push(uri, user, password, os.environ.get("NEO4J_DATABASE") or None, region, wipe)
