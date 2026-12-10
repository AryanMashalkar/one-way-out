# Submission kit

## Video script (1 min 55 s)

Record at 1440 x 900, browser zoom 100%. **Load the live page once before recording** (a cold first visit downloads about 4.5 MB) and run `onewayout push-neo4j` once so the second run is quick. Record the terminal clips separately at a large font and cut the waits. Judges score on proof, so every claim below has its number on screen.

| Time | Voice-over | On screen |
| --- | --- | --- |
| 0:00 | "In a wildfire, every home asks: how many roads out do I have?" | Live page 1; the pink drive-out line draws itself. |
| 0:06 | "Panoramic Hill, Berkeley. 218 homes, and all of them leave through the same 14 metres of road." | Hold on the red mark. |
| 0:14 | "This is a Relate graph of the whole city, running in this tab. Close the road." | Press **Close this road**; hold on "Relate answered in" (about 100 ms). Open **The query behind the button** for two seconds. |
| 0:24 | "Fires don't close one road. They close everything in a circle." | **What if a fire starts?**; drop a fire; the numbers update. Say: "a point-index query, one batch delete, one reachability query, rolled back." |
| 0:38 | "California's SB 99 makes cities find these streets. Relate closed all 5,152 local roads one at a time. 2,858 homes have one way out." | Page 2, the whole city in red. |
| 0:48 | "Against the city's own consultant table: 128 of 141 rows, 96 percent of parcels, from open data. And 48 streets the table leaves out." | Comparison page. |
| 0:58 | "I don't ask you to trust it. A second implementation in NetworkX checks every road and every home count." | Terminal: `onewayout verify` ending in `AGREE: every road and every home count matches`. |
| 1:08 | "Same code on Paradise before the Camp Fire: 63 percent of its streets have one way out. Berkeley: 10." | Terminal: `onewayout --region paradise exits`; end on the 8 routes. |
| 1:20 | "The graph is an MCP server. Claude answers from tool calls, and every number is a query." | Terminal: `onewayout ask "..."`, cut to the tool calls and the answer (10 s). |
| 1:32 | "One command copies it into Neo4j and proves both engines give the same answers." | `onewayout push-neo4j --wipe` ending in the four "same" lines, then Neo4j Browser on Panoramic Way (8 s). |
| 1:42 | "Closures take 30 milliseconds. The tests run on Linux and Windows in CI." | `results/bench.md` table, then the green CI run (6 s). |
| 1:50 | "One Way Out. Find the road your street can't lose." | End card: the live link and the repo. |

## v6 video

`one-way-out-demo-v6.mp4` adds the Fix it and hazard-zone scenes (about 2:10). `one-way-out-demo-v6-nomusic.mp4` is the same cut without background music (narration and sound effects only): use it if the music license is in doubt. `one-way-out-demo-30s.mp4` is a 30 s cut of v5. `one-way-out-demo-v6-90s.mp4` (1:36) and `one-way-out-demo-v6-90s-nomusic.mp4` are the short cuts: they drop the SB 99, Paradise intro and leaderboard-bar scenes. Devpost asks for 1 to 2 minutes, so use a 90s cut.

## v8 video (use this)

`one-way-out-demo-v8-90s.mp4` (1:58, with music) and `one-way-out-demo-v8-90s-nomusic.mp4` are the Devpost cuts. v8 is v7 plus one added line in the last scene (Tiburon and Mill Valley from the same fetch command). The v7 notes below still apply.

## v7 video

`one-way-out-demo-v7-90s.mp4` (1:51, with music) and `one-way-out-demo-v7-90s-nomusic.mp4` are the Devpost cuts, under the 2-minute limit. They add a Boulder / naive-count / 15-of-20 scene to the v6 scenes. The full-length v7 files are 2:28. The Dwight Way line is still heard by speech-to-text as "white way"; listen to it once.

## Fix before recording again

Three on-screen numbers disagree. Settled from the code:

- **0:53, "121" vs "29".** Both are right for different fires. `onewayout fire 37.867 -122.251` (400 m radius) gives 99 roads, 461 homes, 121 stranded; `tests/web_parity.test.mjs` proves the page gives the same at that point. The panel in the video (44 roads, 256 homes, 29 stranded) is a fire the clicker dropped elsewhere. Click the page's default spot (below Panoramic Hill) so both show 121, or say "a fire" in the CLI and "another fire" on the page.
- **1:24, "In Berkeley, it's 10."** It is 10 percent: 282 of 2,749 local road segments inside city limits. Say "in Berkeley, 10 percent."
- **Final terminal, 4,643 homes vs "2,858 homes have one road".** Both are queries on the same store. 2,858 is the 282 single-route roads inside Berkeley's city limits; 4,643 is all 731 single-route roads in the extract, which includes the margin around the city. Narrate "2,858 homes in Berkeley", or make the terminal line say "inside city limits" (add `r.in_city` to the query shown).
- Add 10 seconds: `onewayout ask` answering with its tool calls (transcript in `results/ask-transcript.md`; it was run with Gemini, so say "asks an AI agent", not "asks Claude", unless you re-run with a Claude key).

## Devpost text

**Tagline:** Find the homes that have only one road to safety, with a Relate graph of every street in Berkeley.

**Try it in 10 seconds:** open the live map, https://aryanmashalkar.github.io/one-way-out/ , and press **Close this road** on Panoramic Way. Relate removes the road inside a transaction, asks again who can still get out, and rolls it back: 218 homes are cut off, all in your browser tab with nothing to install.

**Live map:** https://aryanmashalkar.github.io/one-way-out/
**Code:** https://github.com/AryanMashalkar/one-way-out

*Note for judges:* the "Ask the graph" box on the live page takes your own Anthropic or Gemini key, and `onewayout ask` uses your own Anthropic key. No key is bundled or needed for anything else.

**Pitch:** One Way Out finds the homes with only one road to safety. One `.rl` Relate store, queried in the browser through relate-wasm, with the same Cypher on Neo4j and a parity check. It finds 128 of the 141 streets in Berkeley's own SB 99 table (96% of parcels) plus 48 the table omits. A naive dead-end count misses 19% of Berkeley's one-way-out homes, 31% in Boulder and 30% in Tiburon. In the 2018 Camp Fire backtest, Paradise had only 8 road-disjoint routes off the ridge, and 63% of its road segments depend on a single road, against 10% in Berkeley. The same fetch command also built Tiburon, Mill Valley and Boulder, Colorado (with a FEMA National Risk Index wildfire layer). Precision on the hardest group is 15 of 20; the misses are streets whose far end touches footpaths or stairs, which the car-only graph ignores.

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

- **Fix it**: for any chokepoint, Relate adds the shortest possible new link as a road inside a transaction, asks again who can get out, and rolls it back. Panoramic Way: a 56 m link frees all 218 homes. A straight line between existing junctions, not a design.
- Eight cities in one explorer (`map.html?city=...`), including Boulder, Colorado, each loaded into Relate in the browser; share a link to any street or download a city's single-route streets as CSV or GeoJSON.
- Joins each California city to CAL FIRE hazard zones: in Berkeley, 358 homes in Very High or High zones have one way out.
- Neo4j's official MCP server (read-only) reads the AuraDB copy; the model there is Gemini.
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
- The same Cypher returns the same answers in Relate and in Neo4j after `push-neo4j` (run on Neo4j 5; output in `results/neo4j-parity.md`). Neo4j Graph Data Science's `gds.bridges` then confirms all 491 outlet roads are graph bridges, a third opinion with no shared code.
- A second city, Mill Valley, came out of `onewayout fetch` with no per-city code, and NetworkX agrees on all 870 only-way-out roads.
- Honest limits are in the README: it counts homes that lose every road, not evacuation time or traffic.

### What I learned
How far a property graph and a handful of path queries go on a real civic question, and how much easier a result is to trust when the query is shown next to the answer.

### What's next
Emergency-only exits from the city's data, one-way streets for traffic direction, and parcel counts from county data.

### Built with
relate, relate-wasm, neo4j, cypher, python, networkx, mcp, claude, javascript, openstreetmap, overpass-api, github-actions

### AI and reuse disclosure
Built with help from Claude (Anthropic) through Claude Code; every number comes from a command in the repo and is cross-checked with NetworkX. Reused: @relate/relate-wasm 1.5.0 (Apache-2.0), Sofia Sans and Overpass Mono (OFL), Mapzen Terrarium tiles, OpenStreetMap (ODbL), FEMA NRI, and the City of Berkeley SB 99 report (KLD Engineering, 2024). Started 8 Dec 2026. Full list in the README.

## Checklist before you submit

- Repo is public, with topics `relate`, `relate-neo4j-hackathon` and `relatedb`.
- GitHub Pages is set to "GitHub Actions" (Settings, Pages) and the live link is in the README.
- Video is under 2 minutes and shows the closure query and the comparison.
- The Devpost form says the project uses the single-file mode, and discloses AI use and the reused code listed in the README.
