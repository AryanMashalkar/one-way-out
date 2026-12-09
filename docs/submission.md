# Submission kit

## Video script (1 min 55 s)

Record the live page (https://aryanmashalkar.github.io/one-way-out/) at 1440 x 900, browser zoom 100%, then a terminal at a large font. Voice-over in quotes; on-screen action beside it.

| Time | Voice-over | On screen |
| --- | --- | --- |
| 0:00 | "In a wildfire, every home asks one question: how many roads out do I have?" | Front page, page 1. Let the pink drive-out line draw itself. |
| 0:07 | "Panoramic Hill in Berkeley. 218 homes, and every one of them leaves through the same 14 metres of road." | Hold on the red mark at the bottom of the hill. |
| 0:15 | "This is a Relate graph of every road in the city, running inside this browser tab. Close it." | Press **Close this road**. Red spreads up the hill. Open **The query behind the button** for two seconds. |
| 0:26 | "Click any road and the graph tells you its own way out." | Click two or three roads on the map; drag a little. Type a street in the street index and press **Look up**. |
| 0:38 | "California's SB 99 makes every city find these streets. Relate closed all 5,152 local roads one by one and asked who could still get out. 2,858 homes have one road." | Scroll to page 2, the whole city in red. |
| 0:50 | "Fires don't close one road. They close everything in a circle." | Scroll to **What if a fire starts?** The circle appears; red homes outside it. Click **Start a fire somewhere else** and click the map. |
| 1:02 | "The point index finds every junction inside the fire, closes all their roads at once, and finds the homes outside it that are cut off anyway." | Change the fire size; let the numbers update. |
| 1:10 | "Then I checked it against the city's own list: 128 of 141 entries, 96 percent of parcels, from open map data alone. Plus 48 streets the list leaves out." | Scroll to the comparison and the index page. |
| 1:18 | "I ran the same code on Paradise, before the 2018 Camp Fire. Sixty-three percent of its streets have one way out. In Berkeley it's ten." | Terminal: `onewayout --region paradise exits`. |
| 1:22 | "The same graph file is an MCP server, so an AI agent can ask it, with every number coming from a query." | Terminal: `onewayout ask "A fire starts just below Panoramic Hill. Who is cut off, and which single road matters most?"` Let the tool calls scroll. |
| 1:34 | "Ask it in the browser, too." | Live page, *Ask the graph*: press Ask; the tool calls list, the map flies to the road. |
| 1:37 | "And one command copies it into Neo4j, and checks that both engines give the same answers." | Terminal: `onewayout push-neo4j --wipe` ending in four "same" lines, then Neo4j Browser on the Panoramic Way graph. |
| 1:48 | "One Way Out. Find the road your street can't lose." | Back to page 1. End card: the live link and the repo. |

Tips: run `push-neo4j` once before recording so the second run is quick, and cut any wait in `ask`. Keep the cursor slow.

## Devpost text

**Tagline:** Find the homes that have only one road to safety, with a Relate graph of every street in Berkeley.

### Inspiration
In a wildfire, a street with one way out is a trap. California's SB 99 now asks every city to find these neighbourhoods, and Berkeley paid engineers for a 2024 study. I wanted to know whether a graph of open map data could find the same streets, and explain each one in a sentence anyone can read.

### What it does
- Answers "does my street have more than one way out?" for any Berkeley street, or any road you click.
- Shows the one stretch of road everyone behind it depends on, how many homes that is, and the route out.
- Lets you close any road and see which homes lose their way out.
- Drops a fire anywhere on the map: every road within the circle closes at once (found through the point index), and the homes outside it that lose their only road turn red.
- Checks the city's own SB 99 table row by row: 128 of 141 rows and 96% of parcels found, plus 48 streets the table does not list.
- Runs as a browser map (Relate in WebAssembly), a command line, and an MCP server with six tools for AI agents.
- `onewayout ask "..."`: Claude answers plain-English questions through those MCP tools and shows every tool call it made.
- `onewayout push-neo4j`: copies the whole graph into Neo4j or AuraDB with a point index, then runs the same Cypher on both engines to prove the copy gives the same answers.

- `onewayout fetch "Any Town"` builds the same graph for any California city from OpenStreetMap in one command.
- Backtests the method on Paradise, where the 2018 Camp Fire trapped evacuees: from the map alone it finds the town's ways off the ridge (Skyway, Clark, Pentz, Neal, Honey Run, upper Skyway; NIST counts five egress arteries, all closed by fire that day) and shows 63% of Paradise's local road segments have one way out, against 10% in Berkeley.

### How I built it
OpenStreetMap roads and buildings for Berkeley go into a single-file Relate store: junctions with a point index, roads with their homes and shapes, one `:Safe` node joined to every junction on the main roads, and the city's table linked to street nodes. For each of 5,152 local road segments, Relate deletes it inside a transaction, asks with `SHORTEST` and `EXISTS` whether both ends can still reach `:Safe`, and rolls back. The 666 roads that fail are the only way out for someone; Relate then walks behind each one to count homes. Results are written back into the store and committed. The browser map loads an export of the same graph into `@relate/relate-wasm` and runs the same Cypher in the tab. A fire is a `point.distance` query on the junction point index, a batch delete of every road touching those junctions, one reachability query, and a rollback: about 100 to 250 ms in the browser. Every reader opens the store read-only, so what-ifs never change the committed file.

### Challenges
- Relationship filters inside quantified path patterns were too slow for 5,000 what-ifs, so each closure became a real delete inside a transaction that is rolled back.
- The city's table uses its own spellings ("Higard Ave", "Noth Valley St"), so eight aliases are kept in a small reviewed CSV.
- Buildings in OpenStreetMap are not all homes; shops, campus and industrial buildings had to be excluded by land use.

### Accomplishments
- 96% of the city's parcels found with no city data.
- Two independent implementations (Relate and NetworkX) agree on every road and every home count.
- The browser engine and the CLI give identical answers, enforced in CI.
- The same Cypher returns the same answers in Relate and in Neo4j after `push-neo4j`.

### What I learned
How far a property graph and a handful of path queries go on a real civic question, and how much easier a result is to trust when the query is shown next to the answer.

### What's next
Emergency-only exits from the city's data, one-way streets for traffic direction, and parcel counts from county data.

### Built with
relate, relate-wasm, neo4j, cypher, python, networkx, mcp, claude, javascript, openstreetmap, overpass-api, github-actions

## Checklist before you submit

- Repo is public, with topics `relate`, `relate-neo4j-hackathon` and `relatedb`.
- GitHub Pages is set to "GitHub Actions" (Settings, Pages) and the live link is in the README.
- Video is under 2 minutes and shows the closure query and the comparison.
- The Devpost form says the project uses the single-file mode, and discloses AI use and the reused code listed in the README.
