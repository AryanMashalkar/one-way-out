# `onewayout ask`: a real run

Provider: **Gemini** (`gemini-3.5-flash`) through the same MCP server and tools the Claude path uses. Run 2026-12-10. The answer's numbers (56 homes, 10 junctions, 39 / 12 / 5) match `onewayout close --street "Dwight Way"`, which reads the same store.

```
$ onewayout ask "If Dwight Way closes, which streets lose their only way out?"
Asking gemini-3.5-flash, with the One Way Out MCP tools:

  → simulate_closure {"street": "Dwight Way"}
  → cypher {"query": "MATCH (s:Street) WHERE s.name IN [\"Dwight Way\", \"Dwight Place\", \"North Street\"] RETURN s.name, s.homes"}
  → check_street {"name": "Dwight Way"}
  → check_street {"name": "Dwight Place"}
  → check_street {"name": "North Street"}

If Dwight Way is closed, a total of 56 homes across three streets lose their only route to safety, cutting off access at 10 road junctions. 

The streets directly impacted by a full closure of Dwight Way include Dwight Way itself, where 39 homes become stranded. Additionally, Dwight Place relies on Dwight Way for egress, leaving 12 homes trapped. A stretch of North Street also connects through Dwight Way, leaving 5 homes without an open exit.

This is a planning aid, not an evacuation order.
```
