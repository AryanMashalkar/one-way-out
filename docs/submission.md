# Submission kit

## Video script (1 min 45 s)

Record at 1440 x 900, browser zoom 100%. Voice-over in brackets; on-screen action after the arrow.

| Time | Voice-over | On screen |
| --- | --- | --- |
| 0:00 | "When a wildfire comes, the question for every home is simple: how many ways out do I have?" | The map, opening on Panoramic Way. Hold still. |
| 0:08 | "California now makes every city find the streets with only one. Berkeley paid for a study. I asked a graph." | Zoom out with **Whole city**: red streets across the hills. |
| 0:18 | "This is every road in Berkeley as a Relate graph, running in the browser. Red means every route out passes one road." | Click **Whole city**, then hover a few red streets so the names show. |
| 0:28 | "Panoramic Hill. 218 homes, and every one of them leaves through the same 14 metres of road." | Search "Panoramic Way". Point at the green route and the amber ring. |
| 0:40 | "Close it." | Press **Close that road**. Red spreads over the hill. |
| 0:44 | "Relate deletes the road, asks which junctions can still reach safety, and puts it back. 23 junctions, 218 homes cut off, in milliseconds." | Open **How Relate answered this**. Scroll the Cypher slowly. |
| 0:58 | "Then I checked it against the city's own list." | Click **Compare with the city's list**. |
| 1:03 | "128 of the 141 street entries in the city's table, 96 percent of its parcels, from open map data alone. And 48 streets the city didn't list." | Hold on the tally, then click one of the extra streets. |
| 1:15 | "The same graph file drives a command line, and an MCP server so an AI agent can ask it too." | Terminal: `onewayout close --road 8439`, then `onewayout verify` ending in AGREE. |
| 1:30 | "Every answer is checked against an independent NetworkX run, and the browser engine is tested against the CLI." | Terminal: `pytest -q` (13 passed). |
| 1:38 | "One Way Out. Find the road your street can't lose." | Back to the map on Panoramic Way. End card with the repo URL. |

Tips: run `onewayout verify` before recording so you can cut its minute of runtime. Keep the cursor slow.

## Devpost text

**Tagline:** Find the homes that have only one road to safety, with a Relate graph of every street in Berkeley.

### Inspiration
In a wildfire, a street with one way out is a trap. California's SB 99 now asks every city to find these neighbourhoods, and Berkeley paid engineers for a 2024 study. I wanted to know whether a graph of open map data could find the same streets, and explain each one in a sentence anyone can read.

### What it does
- Answers "does my street have more than one way out?" for any Berkeley street, or any road you click.
- Shows the one stretch of road everyone behind it depends on, how many homes that is, and the route out.
- Lets you close any road and see which homes lose their way out.
- Checks the city's own SB 99 table row by row: 128 of 141 rows and 96% of parcels found, plus 48 streets the table does not list.
- Runs as a browser map (Relate in WebAssembly), a command line, and an MCP server for AI agents.

### How I built it
OpenStreetMap roads and buildings for Berkeley go into a single-file Relate store: junctions with a point index, roads with their homes and shapes, one `:Safe` node joined to every junction on the main roads, and the city's table linked to street nodes. For each of 5,152 local road segments, Relate deletes it inside a transaction, asks with `SHORTEST` and `EXISTS` whether both ends can still reach `:Safe`, and rolls back. The 666 roads that fail are the only way out for someone; Relate then walks behind each one to count homes. Results are written back into the store and committed. The browser map loads an export of the same graph into `@relate/relate-wasm` and runs the same Cypher in the tab.

### Challenges
- Relationship filters inside quantified path patterns were too slow for 5,000 what-ifs, so each closure became a real delete inside a transaction that is rolled back.
- The city's table uses its own spellings ("Higard Ave", "Noth Valley St"), so eight aliases are kept in a small reviewed CSV.
- Buildings in OpenStreetMap are not all homes; shops, campus and industrial buildings had to be excluded by land use.

### Accomplishments
- 96% of the city's parcels found with no city data.
- Two independent implementations (Relate and NetworkX) agree on every road and every home count.
- The browser engine and the CLI give identical answers, enforced in CI.

### What I learned
How far a property graph and a handful of path queries go on a real civic question, and how much easier a result is to trust when the query is shown next to the answer.

### What's next
`onewayout fetch` for any city through Overpass, emergency-only exits from the city's data, one-way streets for traffic direction, and parcel counts from county data.

### Built with
relate, relate-wasm, cypher, python, networkx, mcp, javascript, openstreetmap, overpass-api, github-actions

## Checklist before you submit

- Repo is public, with topics `relate`, `relate-neo4j-hackathon` and `relatedb`.
- GitHub Pages is set to "GitHub Actions" (Settings, Pages) and the live link is in the README.
- Video is under 2 minutes and shows the closure query and the comparison.
- The Devpost form says the project uses the single-file mode, and discloses AI use and the reused code listed in the README.
