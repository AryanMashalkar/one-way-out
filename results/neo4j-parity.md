# Neo4j parity run

Part 1: local Neo4j 5 (5.26.35) with Graph Data Science 2.13.16, run 2026-12-10. Reproduce: `docker compose up -d`, then the commands below.

## `onewayout push-neo4j --wipe`
```
   6,542 nodes  :Junction
       1 nodes  :Safe
   1,000 nodes  :Street
       1 nodes  :Region
     141 nodes  :CityListing
   8,955 relationships  [:ROAD]
   3,376 relationships  [:EXIT]
   9,672 relationships  [:TOUCHES]
     137 relationships  [:NAMES]

Same Cypher on both engines:
  same  single-route roads and the homes on them: {'roads': 731, 'homes': 4643}
  same  junctions within 400 m of the demo fire (point index): {'junctions': 65}
  same  homes behind Panoramic Way road 8439: {'name': 'Panoramic Way', 'trapped': 218}
  same  city SB 99 rows that touch a single-route road: {'listings': 134}

Neo4j now holds 7,685 nodes and 22,140 relationships from One Way Out (the Relate store has 7,685 and 22,140).
Try this in Neo4j Browser or Explore:
  MATCH p = (s:Street {key: 'panoramic way'})-[:TOUCHES]->(:Junction)-[:ROAD {single_route: true}]-(:Junction) RETURN p
```

## `python scripts/gds_crosscheck.py`
```
GDS gds.bridges: 793 bridge edges in the road graph
One Way Out outlet road edges: 491
outlet edges that are not GDS bridges: 0
```

## AuraDB Free, same push

Run 2026-12-10 against an AuraDB Free instance (Neo4j 5, `neo4j+s://`). `onewayout push-neo4j --wipe`:

```
   6,542 nodes  :Junction
       1 nodes  :Safe
   1,000 nodes  :Street
       1 nodes  :Region
     141 nodes  :CityListing
   8,955 relationships  [:ROAD]
   3,376 relationships  [:EXIT]
   9,672 relationships  [:TOUCHES]
     137 relationships  [:NAMES]
  same  single-route roads and the homes on them: {'roads': 731, 'homes': 4643}
  same  junctions within 400 m of the demo fire (point index): {'junctions': 65}
  same  homes behind Panoramic Way road 8439: {'name': 'Panoramic Way', 'trapped': 218}
  same  city SB 99 rows that touch a single-route road: {'listings': 134}
Neo4j now holds 7,685 nodes and 22,140 relationships from One Way Out (the Relate store has 7,685 and 22,140).
```

Aura Free has no in-database Graph Data Science (`gds.*` needs an Aura Graph Analytics session), so the GDS bridge check above is the local run only.
