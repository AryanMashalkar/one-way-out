# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Primary (inferred from the hackathon brief, not yet confirmed): judges of the Relate by Neo4j Hackathon, Neo4j engineers and developer advocates who open the live link, give it a minute or two, and score Relate use, working functionality, usefulness, docs and creativity.
Secondary: a Berkeley resident, city planner or fire official asking "does my street have more than one way out?"

## Product Purpose
Find every home in Berkeley, California whose every route to safety runs through one stretch of road (California SB 99 "single access" areas), from OpenStreetMap alone, and check the result against the city's own SB 99 table. Success: a visitor sees the danger on a real street, closes the road themselves, and trusts the number.

## Positioning
The analysis is a graph query in a Relate store that ships in the repo and runs in the browser through Relate's WebAssembly build. Every figure on screen is computed live in the visitor's tab. It is checked against ground truth: 128 of the city's 141 table entries and 1,406 of 1,461 parcels found, plus 48 streets the table misses.

## Operating Context
Opened from a Devpost gallery or a GitHub README on a laptop, sometimes a phone. No sign-in, no server. Loading the graph in the tab takes about two seconds.

## Capabilities and Constraints
- Static site on GitHub Pages; vendored relate-wasm 1.5.0; self-hosted fonts; data export about 2.4 MB plus a terrain image.
- What-if closure of any road: delete inside the graph, rerun reachability, restore.
- Street lookup, city-table comparison, every home drawn as a dot.
- The interactive tool lives at map.html; the front page is index.html.

## Brand Commitments
Name: One Way Out. Plain, factual voice; no hype. Owner asked repeatedly that the frontend must not look AI-generated.

## Evidence on Hand
- Store: store/berkeley.rl. Export: web/data/berkeley.json. Terrain: web/data/terrain.jpg.
- Key facts (computed): 2,858 homes on single-route roads in the city; Panoramic Hill, 218 homes behind road 8439 (a 14 m stretch at the bottom of Panoramic Way); 128/141 city rows, 1,406/1,461 parcels; 48 extra streets, top one Acton Crescent (44 homes).
- No testimonials, users, press or endorsements exist. Do not invent any.

## Product Principles
- Every number is computed by the graph, never typed in.
- Show the mechanism before explaining it.
- Name real streets; plain words over jargon.
- Honest about misses: show the 13 rows not found.
