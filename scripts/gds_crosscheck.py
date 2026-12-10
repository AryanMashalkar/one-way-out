"""Third opinion on the chokepoint roads, from Neo4j Graph Data Science.

Every single-route stretch hangs off an outlet road, the one road whose loss
strands it. An outlet is an edge whose loss disconnects the graph, so every
outlet must be a bridge. (The other roads inside the stretch need not be: a
loop of streets behind the outlet has no bridges of its own.) Run after `onewayout push-neo4j`:
    NEO4J_URI=bolt://localhost:7687 NEO4J_PASSWORD=... python scripts/gds_crosscheck.py
"""
import os
import sys

from neo4j import GraphDatabase

d = GraphDatabase.driver(os.environ["NEO4J_URI"],
                         auth=(os.environ.get("NEO4J_USERNAME", "neo4j"), os.environ["NEO4J_PASSWORD"]))
with d.session() as s:
    s.run("CALL gds.graph.drop('roads', false)").consume()
    s.run("CALL gds.graph.project('roads','Junction',{ROAD:{orientation:'UNDIRECTED'}})").consume()
    bridges = {frozenset(r) for r in s.run(
        "CALL gds.bridges.stream('roads') YIELD from,to "
        "RETURN gds.util.asNode(from).id, gds.util.asNode(to).id").values()}
    single = {frozenset(r) for r in s.run(
        "MATCH (a:Junction)-[r:ROAD]-(b:Junction) WHERE r.id IN "
        "[(:Junction)-[x:ROAD {single_route:true}]-(:Junction) | x.outlet] RETURN DISTINCT a.id, b.id").values()}
    s.run("CALL gds.graph.drop('roads')").consume()
missing = single - bridges
print(f"GDS gds.bridges: {len(bridges)} bridge edges in the road graph")
print(f"One Way Out outlet road edges: {len(single)}")
print(f"outlet edges that are not GDS bridges: {len(missing)}")
sys.exit(1 if missing else 0)
