# One Way Out

**Which homes have only one road to safety?** One Way Out turns OpenStreetMap
roads into a Relate graph and finds every street in Berkeley, California where
all routes out run through a single stretch of road. Close that stretch (a fire,
a fallen tree, a crash) and everyone behind it is stuck.

California's SB 99 makes every city find these "single access" neighbourhoods.
Berkeley paid consultants for a study in 2024. From open map data alone, One Way
Out finds **128 of the 141 street entries in the city's own table**, covering **1,406 of
its 1,461 parcels (96%)**, and points to 48 more streets the table does not list.

**Checked by hand:** 15 of 20 sampled flagged streets (the hardest group, the ones the city's table omits) really have one road out; the five misses and their likely causes (all excluded paths, steps or service roads) are in [`results/precision.md`](results/precision.md).

**Against a naive count:** counting only homes on dead-end roads misses 19% of Berkeley's one-way-out homes (533 of 2,858), 31% in Boulder, 30% in Tiburon. The closure test finds them all; NetworkX agrees. See [`results/head-to-head.md`](results/head-to-head.md).

**Backtest, Paradise 2018:** only 8 road-disjoint routes lead off the ridge, and 63% of the town's road segments depend on a single road, against 10% inside Berkeley ([`results/paradise.md`](results/paradise.md)).

**How it is built:** one `.rl` Relate store file, queried in your browser through relate-wasm, with the same Cypher running on Neo4j and a parity check ([`results/neo4j-parity.md`](results/neo4j-parity.md)).

**Live map:** https://aryanmashalkar.github.io/one-way-out/ (runs Relate in your
browser tab; nothing to install).

**What it gets wrong:** precision is 15 of 20 on the hardest group. The 5 misses are streets whose far end touches a footpath, cycleway or stairs, which the car-only graph does not count as an exit. Next step: add walkable exits. See [`results/precision.md`](results/precision.md).

### For judges: try it in 60 seconds

| Do this | It shows |
| --- | --- |
| Open the [live page](https://aryanmashalkar.github.io/one-way-out/) and press **Close this road** | Relate deletes a road in a transaction, re-asks reachability with `SHORTEST`, rolls back. 218 homes cut off, in your tab. |
| Scroll to **What if a fire starts?**, then **Start a fire somewhere else** and click the map | A `point.distance` query on the point index closes every road in the circle at once. |
| Scroll to **Ask the graph** and paste your own Anthropic or Gemini key | Claude or Gemini answers by calling the same in-tab Relate queries, listing each with its run time. |
| Open the live page: a **Try it: 4 things** guide sits bottom-right | Tick off close a road, drop a fire, click a road, ask a question. After each, a four-step strip says what Relate just did, in plain English, with the measured milliseconds. |
| `onewayout --region mill-valley build && onewayout --region tiburon top` | Seven California cities from one command each, ranked by their worst chokepoint ([results/cities.md](results/cities.md)); NetworkX agrees in every one. |
| `pip install -e . && onewayout demo` | A 30-second tour of the committed store: street, closure, fire, top roads, each rolled back. |
| `pip install -e . && onewayout street "Panoramic Way"` | The committed single-file store (`store/berkeley.rl`) answers from a terminal, no server. |
| `onewayout --region paradise exits` | The Camp Fire backtest: 8 road-disjoint routes off the ridge, NetworkX agrees. |
| `onewayout --region mill-valley build && onewayout --region mill-valley verify` | A second city, built from OpenStreetMap with no per-city code; NetworkX agrees on all 870 only-way-out roads ([results](results/mill-valley.md)). |
| `docker compose up -d`, then `onewayout push-neo4j --wipe` and `python scripts/gds_crosscheck.py` | The store copied into real Neo4j 5; four Cypher queries return the same answers, and every outlet road is a Neo4j GDS bridge ([results](results/neo4j-parity.md), [queries.cypher](queries.cypher)). |
| Close Panoramic Way, then press **Fix it** | Relate adds a 56 m link as a road in a transaction, asks again, and takes it back: all 218 homes can get out. Also `onewayout fix`. |
| Open [`map.html?city=tiburon`](https://aryanmashalkar.github.io/one-way-out/map.html?city=tiburon) and use the **City** menu | Eight cities in the same explorer, one of them outside California (Boulder, Colorado: `onewayout fetch Boulder --state Colorado`, NetworkX agrees on all 1,627 only-way-out roads), each loaded into Relate in your browser. Copy a link to any street, or download the city's single-route streets as CSV or GeoJSON. |
| `onewayout hazard` | Single-route homes per CAL FIRE hazard zone: 358 homes in Very High or High zones have one way out. See `results/hazard.md`. |
| `python scripts/neo4j_official_mcp.py "..."` | Neo4j's official MCP server (read-only) against AuraDB: Gemini writes the Cypher and gets 218. See `results/neo4j-official-mcp.md`. |
| `pytest -q` | 25 tests, including Relate vs NetworkX on every road and the browser engine vs the CLI. |

![Dropping a fire on the map, then asking the graph in plain English](docs/img/demo.gif)

![Panoramic Way: one way out, 218 homes behind a 14 m stretch](docs/img/panoramic-way.png)

![Close Panoramic Way, press Fix it: a 56 m link frees all 218 homes](docs/img/thumbnail.png)

## How the pieces fit

```mermaid
flowchart LR
  OSM[OpenStreetMap extract] --> B[onewayout build]
  CITY[City SB 99 table] --> B
  B --> S[(Relate store, one .rl file)]
  S --> Q[Cypher: closure, fire, fix, hazard]
  S --> W[web export JSON]
  W --> WASM[Relate in the browser, WASM]
  Q --> CLI[CLI and tests]
  Q --> MCP[MCP server, custom]
  S --> PUSH[push-neo4j]
  PUSH --> N4[(Neo4j 5 / AuraDB)]
  N4 --> GDS[GDS bridges check, local]
  N4 --> OMCP[Official Neo4j MCP, read-only]
  MCP --> LLM[Claude or Gemini]
  OMCP --> LLM
```

## Neo4j at a glance

| Check | Local Neo4j 5.26 + GDS 2.13 | AuraDB Free |
|---|---|---|
| nodes / relationships pushed | 7,685 / 22,140 | 7,685 / 22,140 |
| single-route roads, homes | 731 / 4,643 | 731 / 4,643 |
| junctions in the demo fire (point index) | 65 | 65 |
| homes behind Panoramic Way | 218 | 218 |
| city SB 99 rows on a single-route road | 134 | 134 |
| `gds.bridges` vs outlet roads | 793 bridges; 491 of 491 outlet roads are bridges | not run: Aura Free has no in-database GDS |

Same Cypher, same answers on both. Details and the raw output: [`results/neo4j-parity.md`](results/neo4j-parity.md).

## Use case

For a city planner, a fire department or a resident on a hill street:

- Type a street and get a plain answer: one way out, or more than one.
- See the exact road segment everyone depends on and how many homes sit behind it.
- Close any road in a what-if and see which homes lose their way out.
- Check the city's official list against the map, row by row.

The worst place in Berkeley is the bottom of Panoramic Way. All 218 homes on
Panoramic Hill (Panoramic Way, Dwight Place, Mosswood Road, Arden Road and more)
leave through one 14 m piece of road. The city's table lists the same
neighbourhood (zones BER-E013 and BER-E058).

## How it uses Relate

**Mode: single file.** The whole analysis lives in one Relate store,
[`store/berkeley.rl`](store/berkeley.rl) (10 MB), committed to this repo.

**Why this mode.** A judge, a city analyst or a CI runner gets the finished graph
with `git clone`, with no server and no rebuild. The same file feeds every way in:
the command line, the MCP server for AI agents, the test suite, and the browser
map's data export. Because a what-if closure runs inside a transaction that is
rolled back, the file is never changed by a question. The browser map uses
Relate's other mode: the WebAssembly build runs an in-memory database in your tab,
loaded from an export of the same file.

**What the graph models.**

```
(:Junction {id, location: point, safe, arterial, in_city})
   -[:ROAD {id, name, highway, length_m, homes, geom,
            bridge, trapped_homes, single_route, outlet}]->(:Junction)
(:Junction {safe: true})-[:EXIT]->(:Safe)          one sink for "reached safety"
(:Street {key, name})-[:TOUCHES]->(:Junction)
(:CityListing {zone, street, parcels, emergency_exit})-[:NAMES]->(:Street)
(:Region {name, snapshot})
```

- A **Junction** is a road intersection or dead end, with a `POINT INDEX` on its location.
- A **ROAD** is the stretch between two junctions, with the homes along it and its
  shape as an encoded polyline.
- The evacuation network is the main roads (motorway to tertiary). Their junctions
  link to a single `:Safe` node, so "can this place reach safety?" is one path query.
- **CityListing** rows are the city's SB 99 table, linked to the streets they name.

Relate answers the questions in Cypher:

| Question | Relate feature |
| --- | --- |
| Is this road the only way out? Delete it in a transaction, then ask whether both ends still have `EXISTS { SHORTEST 1 (j)-[:ROAD\|EXIT]-+(:Safe) }`, then roll back. | quantified path patterns, `SHORTEST`, `EXISTS` subqueries, transactions |
| Who is behind it? Reach every junction from the dead end with `MATCH SHORTEST 1 (s)-[:ROAD]-*(t)`. | path search as reachability |
| What is the route out from here? `SHORTEST 1 (j)-[:ROAD\|EXIT]-+(:Safe)` | shortest path |
| Which junction did you click? `point.distance(j.location, point({...}))` | point index |
| Does the city agree? Join `CityListing` to `Street` to single-route `ROAD`s. | pattern matching, aggregation |

The analysis loop closes each of the 5,152 local road segments in turn (666 turn
out to be the only way out for someone). Everything it finds is written back onto
the `ROAD` relationships, so the answers are in the file.

**Checked twice.** [`onewayout/verify.py`](onewayout/verify.py) rebuilds the
network from the raw extract in NetworkX, finds bridges with a different
algorithm, counts homes again, and fails if a single road or home count differs
from what Relate stored. Today: 666 roads, 6,848 home-closures, full agreement.
The browser map runs the same Cypher in WebAssembly, and
[`tests/web_parity.test.mjs`](tests/web_parity.test.mjs) checks that it returns
the same numbers as the Python CLI.

## Setup and run

**One minute, in a browser.** Open the live map at
https://aryanmashalkar.github.io/one-way-out/. Or locally:

```sh
git clone <this repo> && cd one-way-out
python3 -m http.server 8000 --directory web
# open http://localhost:8000
```

The front page is a short scrolling story: the city, Panoramic Hill, its one
road out, what happens when that road closes (computed live by Relate as you
scroll), and how the result compares with the city's own list. Every number on
it is a query run in your tab. **Open the map** at the end (or `map.html`) for
the full tool: click any road, close any road, and open **How Relate answered
this** to see every query with its run time.

**Five minutes, in a terminal.** Python 3.10 or newer.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

onewayout street "Panoramic Way"
onewayout close --road 8439          # what-if, rolled back
onewayout top                         # the roads that strand the most homes
onewayout near 37.8665 -122.2440      # nearest junction to a point
onewayout fire 37.867 -122.251        # what-if wildfire, 400 m radius, rolled back
onewayout compare                     # rewrites results/berkeley.md
onewayout verify                      # NetworkX cross-check, about a minute
onewayout bench                       # median and p95 ms of the what-ifs, rewrites results/bench.md
onewayout query "MATCH ()-[r:ROAD {bridge: true}]->() RETURN count(r)"
pytest -q                             # 25 tests (1 needs a scratch Neo4j; 1 more skips without `.[agent]`), about a minute
node --test tests/web_parity.test.mjs # browser engine parity, Node 22
```

```text
$ onewayout street "Panoramic Way"
ONE WAY OUT  Panoramic Way  (14 segments, 137 homes on this street)
  only way out: road 8439 on Panoramic Way, 14 m long
  closing it cuts off 218 homes
  route out: Panoramic Way -> Dwight Way -> Panoramic Way -> evacuation network (2138 m)
City of Berkeley SB 99 table:
  BER-E013  Panoramic Way  5 parcels, possible emergency exit
  BER-E013  Panoramic Way  21 parcels
  BER-E058  Private Drive Off of Panoramic Way  4 parcels
  BER-E058  Panoramic Way  63 parcels

$ onewayout close --road 8439
Closed 1 road segment(s) in a transaction.
Cut off from the evacuation network: 23 junctions, 218 homes
  Panoramic Way                      137 homes
  Dwight Way                          32 homes
  Mosswood Road                       16 homes
  Arden Road                          15 homes
  Dwight Place                        12 homes
  Panoramic Place                      6 homes
Rolled back: the store is unchanged.
```

**For AI agents.** `onewayout serve-mcp` starts an MCP server over stdio with
six tools: `check_street`, `check_location`, `simulate_closure`, `simulate_fire`,
`worst_chokepoints` and a read-only `cypher`. Writes never stick: the what-if
tools and `cypher` run in a transaction that is always rolled back, and the store
is opened read-only. Add it to Claude Desktop, Claude Code or any MCP client:

```json
{ "mcpServers": { "one-way-out": { "command": "onewayout", "args": ["serve-mcp"] } } }
```

**Ask in plain English, in the browser.** The live page ends with an *Ask the
graph* box: paste your own Anthropic API key (it stays in the tab and goes only
to api.anthropic.com) and Claude answers by calling the same Relate queries that
run in the tab, listing each one with its run time. The map flies to the road
it found.

**Ask in plain English, in a terminal** (optional, needs an Anthropic credential). `onewayout
ask` is a small agent: it starts that same MCP server, gives its tools to Claude
(`claude-opus-5-5`), and prints every tool call so you can see which query each
number came from.

```sh
pip install -e ".[agent]"
ant auth login            # or put ANTHROPIC_API_KEY in .env (see .env.example)
onewayout ask "A fire starts just below Panoramic Hill. Who is cut off, and which single road matters most?"
```

`tests/test_agent.py` runs the whole loop against a stand-in for the API, so the
test suite needs no key.

**Push to Neo4j** (optional). The Relate file is the working store; to share it
with a GIS team, explore it in Bloom, or join it to other data, copy it into
Neo4j or a free AuraDB instance in one command:

```sh
pip install -e ".[neo4j]"
export NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io NEO4J_PASSWORD=...
onewayout push-neo4j --wipe
```

Every label, relationship and property goes across (7,685 nodes, 22,140
relationships, points as WGS-84 with a point index). It then runs the same four
Cypher queries on both engines and prints whether the answers match; they do.

![The roads behind Panoramic Way's one way out, in Neo4j Browser after push-neo4j](docs/img/neo4j-browser-panoramic.png)

The same query on AuraDB Free, in the Aura Query tool (22 nodes, 35 relationships, 30 ms):

![Panoramic Way's chokepoint graph on AuraDB Free](docs/img/aura-explore-panoramic.jpg)

Apart from `ask` and `push-neo4j`, nothing in this repo needs a key or a server.

**Any California city.** `onewayout fetch "Mill Valley"` finds the city's
boundary in OpenStreetMap, fetches its roads, buildings and land use through
Overpass, builds `store/mill-valley.rl` and prints the roads that strand the
most homes. Every other command then takes `--region mill-valley`. (There is
no city SB 99 table to compare against, so `compare` only runs for Berkeley.)
If the public Overpass servers are busy, save the response and pass
`--from-file`.

**Rebuild from raw data** (about a minute): `onewayout build` reads `data/raw/`,
writes `store/berkeley.rl`, rewrites `results/` and the browser export.

## Where the data lives

| Path | What it is |
| --- | --- |
| `store/berkeley.rl` | The Relate store: 6,542 junctions, 8,955 roads, 1,000 streets, 141 city rows, all analysis results. |
| `data/raw/` | OpenStreetMap extract for Berkeley (roads, 53,248 buildings, city boundary, non-residential areas), taken 8 Dec 2026 through the Overpass API. |
| `data/reference/berkeley_primary_ain.csv` | The city's SB 99 table: 141 rows, 1,461 parcels, typed in from the report. |
| `data/reference/street_aliases.csv` | Eight spellings in the city table that differ from OpenStreetMap (for example "Higard Ave" is Hilgard Avenue). |
| `results/berkeley.md` | The comparison with the city, generated by `onewayout compare`. Row-by-row CSVs sit beside it. |
| `web/` | The static browser map. `web/data/berkeley.json` is exported from the store (plus one dot per counted home, checked against the store's per-road counts); `web/data/atlas.jpg` is the atlas base (water, city tint, 20 m contours); `web/vendor/` is `@relate/relate-wasm` 1.5.0. |

## Results

From [`results/berkeley.md`](results/berkeley.md):

- **128 of 141** rows of the city's table found, **1,406 of 1,461** parcels (96%).
- Of the 13 rows not found, 4 are private drives, which are not public streets in
  OpenStreetMap; the rest are streets where OpenStreetMap shows a second way out
  or a name the map does not use. (The table has 6 private-drive rows in all; 2 are
  found through the public street they branch off.)
- 157 named streets inside the city have a single-route stretch. 109 are in the
  city's table and **48 are not**, 7 of them with 10 or more homes.
- 2,858 of 33,571 homes in Berkeley (8.5%) are on a stretch of road with one way out.

![The city's list against the map](docs/img/compare.png)

## Measured

`onewayout bench` (20 runs after a warm-up, CLI engine, read-only store, Windows, Python 3.13;
full table in [`results/bench.md`](results/bench.md)):

| Query | median ms | p95 ms |
| --- | --- | --- |
| close Panoramic Way's only road, count the homes cut off | 30 | 33 |
| street lookup, Panoramic Way | 39 | 41 |
| 400 m fire below Panoramic Hill | 41 | 76 |
| 800 m fire below Panoramic Hill | 72 | 82 |

CI re-runs `onewayout compare` and `onewayout --region paradise exits` and fails if `results/`
differs from what is committed, on Linux; the test suite also runs on Windows.

## Backtest: Paradise and the 2018 Camp Fire

The same pipeline, pointed at the ridge where the Camp Fire killed 85 people
(`onewayout --region paradise build`, store in `store/paradise.rl`, full results
in [`results/paradise.md`](results/paradise.md)). No fire data goes in.

- **Ways off the ridge.** Relate removes one shortest route at a time inside a
  rolled-back transaction and finds 8 road-disjoint routes; NetworkX's exact max
  flow agrees. They leave town on Skyway, Clark Road, Pentz Road, Neal Road,
  Honey Run Road and upper Skyway. NIST's study of the evacuation (Technical Note
  2252) counts five egress arteries, and every one of them was closed by fire at
  least once that morning.
- **One way out, street by street.** 1,111 of Paradise's 1,773 local road
  segments (63%) have a single road to a through road. Inside Berkeley's city
  limits the same count is 10%.

Run `onewayout --region paradise exits` to recompute it in under a second. The
live page draws the ridge with its 8 routes (`web/data/paradise.svg`, made by
`onewayout.ridge.svg()`).
Home counts are left out: OpenStreetMap today maps only a fraction of the
buildings that stood in 2018.

## Limits

- **Precision, measured on a sample: 15 of 20 (75%).** The 20 are evenly spaced picks from the 48 streets the graph flags and the city table omits, checked in Street View by one person. All five misses have excluded footways, cycleways, steps or service roads near them (three clear, two probable). See `results/precision.md`.
- Boulder's hazard column is the FEMA National Risk Index wildfire rating by census tract, much coarser than CAL FIRE zones; its worst-road numbers are upper bounds like the other cities.
- Hazard zones come from a county mirror of CAL FIRE's 2025 LRA map, for Berkeley only. A road takes the zone at its midpoint.
- **Fix it** draws a straight line between existing junctions. It shows where a link would help, not that one can be built.
- Accessibility was checked with axe-core (WCAG 2.2 AA, 0 violations on both pages), not with a screen reader or full keyboard test.
- GitHub Pages serves gzip, not brotli, so the first load of the 2.7 MB engine is bandwidth-bound; a service worker makes repeat visits instant.

This is a planning aid, not an evacuation order. In an emergency, follow official
alerts.

- Homes are OpenStreetMap buildings tagged as homes, plus untagged buildings
  outside commercial, industrial, school and campus areas. A garage or a shop can
  still be counted.
- Service roads and private drives are left out, so a private drive that serves
  as a second exit is not seen, and homes on private drives are not counted.
- One-way streets are treated as two-way, as in an evacuation where police
  direct traffic.
- Emergency-only exits (gated fire roads, footpaths) are not modelled. The city's
  table marks some of these; the map shows the mark.
- The live page downloads about 4.5 MB on a first visit (the Relate WASM is 2.7 MB compressed);
  the map draws as soon as the road data is in, and Relate finishes loading behind it. Measured
  with headless Chrome, cache off, on a slow link (about 0.3 MB/s): map drawn at about 6 s,
  clicks live at 17 to 23 s. On a normal connection both are a few seconds.
- Counting is not routing. It says which homes lose every road, not how long an evacuation
  takes, how many cars a road holds, or what traffic does. Treat it as a planning aid.
- OpenStreetMap is volunteer data. A missing road or a mis-tagged one-way changes the counts; the
  96% parcel match against the city's table is the check on that, and it is not 100%.
- `results/neo4j-parity.md` has the same push on AuraDB Free and on a local Neo4j 5 container; the Graph Data Science bridge check ran on the local container only, because Aura Free has no in-database GDS.
- The `ask` transcript in `results/ask-transcript.md` is from Gemini; the Claude path is the same
  tools and is covered by a test with a stand-in for the API.
- The city counts parcels and One Way Out counts buildings, so the numbers are
  close but never equal.

## Disclosures

- **Started** on 8 Dec 2026, inside the hackathon window. No code was written
  before that.
- **AI use.** Built with help from Claude (Anthropic) through Claude Code: data
  pipeline, Cypher, tests, the browser map and this README. Every number in this
  README comes from a command in this repo, and the analysis is cross-checked
  against an independent NetworkX implementation.
- **Reused code and data.** `@relate/relate-wasm` 1.5.0 (Apache-2.0) is vendored
  in `web/vendor/`. The Sofia Sans and Overpass Mono typefaces (SIL OFL 1.1) are in `web/fonts/`. The
  contour layer is rendered from Mapzen Terrarium elevation tiles on the AWS Open
  Data Registry. Road
  and building data are © OpenStreetMap contributors under the ODbL. The street
  table is from the City of Berkeley's *Access Impaired Neighborhood Analysis,
  SB 99 Report* (KLD Engineering, TR-1380, Feb 2024).
- Design notes for the map are in [`docs/design.md`](docs/design.md).

## Licence

Code: MIT. Data derived from OpenStreetMap: ODbL 1.0. See [LICENSE](LICENSE).
