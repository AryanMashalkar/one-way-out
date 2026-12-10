# Neo4j's official MCP server, against AuraDB Free

`scripts/neo4j_official_mcp.py` starts `mcp-neo4j-cypher` 0.6.0 (Neo4j's own MCP server) with `--read-only`, connected to the AuraDB Free instance that `onewayout push-neo4j` filled. It exposes two tools, `get_neo4j_schema` and `read_neo4j_cypher`; a model writes the Cypher itself.

The model is Gemini (`gemini-3.5-flash-lite`). This is Gemini, not Claude.

```
$ python scripts/neo4j_official_mcp.py "How many homes lose their only way out if the one road out of Panoramic Way is closed?"
official server tools: get_neo4j_schema, read_neo4j_cypher
  -> get_neo4j_schema {}
  -> read_neo4j_cypher {"query": "CALL db.schema.visualization()"}
  -> read_neo4j_cypher {"query": "MATCH (s:Street {name: 'Panoramic Way'})-[:TOUCHES]->(j:Junction)-[r:ROAD]-(j2:Junction) RETURN s.name AS street, r.outlet_homes AS outlet_homes, r.homes AS homes"}
  -> read_neo4j_cypher {"query": "MATCH (s:Street {name: 'Panoramic Way'})-[:TOUCHES]->(j:Junction)-[r:ROAD]-(j2:Junction) WHERE r.outlet_homes IS NOT NULL RETURN DISTINCT r.outlet_homes AS outlet_homes"}
If the one road out of Panoramic Way is closed, 218 homes lose their only way out. [...]
```

218 matches the Relate answer and the Cypher parity check (`neo4j-parity.md`).

What to know:
- A first run with a vaguer question and no hint about the property names answered **93**. That is the City of Berkeley's own parcel count (`CityListing.parcels`), a different number for a different question. The script's system prompt now says which property holds which number. A model reading a graph through Cypher can pick the wrong one.
- Gemini's free-tier quota ran out once during testing (HTTP 429), so `gemini-3.5-flash` itself was not used for this run.
- The same read-only server also answered a hand-written query directly: `roads 20, outlet_homes 218`.
- The official server returns rows only. Fix it, closures and the point index run in Relate, not through this server.
