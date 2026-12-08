// The scrolling story. Every number on the page is computed here, in the tab,
// by the same Relate queries the map and the command line use.
import init, { RelateDb } from "../vendor/relate.js";
import { Graph } from "./graph.js";
import { RoadMap } from "./map.js";

const $ = (s) => document.querySelector(s);
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const HILL = "panoramic way";

let landBox, map, graph, facts = {}, ready = false, pending = "city", currentScene = null;

main().catch((e) => {
  console.error(e);
  $("#loading").textContent = `The road graph could not load in this browser (${e.message}). The map page has the same content.`;
});

async function main() {
  const [res] = await Promise.all([fetch("data/berkeley.json"), init({ module_or_path: "vendor/relate_bg.wasm" })]);
  const dump = await res.json();
  map = new RoadMap($("#map"), dump);
  map.state.reveal = 0;
  // Frame the built-up city, not the city limits (which run far out into the bay).
  landBox = map.boxOf([...map.byId.values()].filter((r) => r.in_city).map((r) => r.id));
  setView(landBox, 0);
  loadTerrain();

  observeScenes();

  graph = new Graph(RelateDb, dump);
  await graph.loadAsync((p) => { $("#bar").style.width = `${Math.round(p * 100)}%`; });
  $("#loading").classList.add("done");
  computeFacts(dump);
  ready = true;
  reveal();
  go(pending, true);
}

async function loadTerrain() {
  try {
    const meta = await (await fetch("data/terrain.json")).json();
    const img = new Image();
    img.src = "data/terrain.jpg";
    await img.decode();
    map.setTerrain(img, meta);
  } catch (e) { console.warn("terrain skipped", e); }
}

function reveal() {
  if (reduceMotion) { map.state.reveal = 1; map.draw(); return; }
  const t0 = performance.now();
  const step = (now) => {
    map.state.reveal = Math.min(1, (now - t0) / 900);
    map.draw();
    if (map.state.reveal < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---------- Facts, all from Relate ---------- */

function computeFacts(dump) {
  const one = (q, p) => graph.run(q, p).rows[0];
  const streetKeys = new Map(dump.streets.map(([k, n]) => [n, k]));
  const roadsOf = (key) => [...map.byId.values()].filter((r) => streetKeys.get(r.name) === key).map((r) => r.id);

  const totals = one(`MATCH ()-[r:ROAD]->() WHERE r.in_city
    RETURN sum(CASE WHEN r.single_route THEN r.homes ELSE 0 END) AS single_homes`);
  const local = one(`MATCH ()-[r:ROAD {arterial: false}]->() RETURN count(r) AS n`);
  const bridges = one(`MATCH ()-[r:ROAD {bridge: true}]->() RETURN count(r) AS n`);

  const hill = graph.street(HILL).stretches[0];
  const choke = map.byId.get(hill.outlet);
  const ends = graph.run(`MATCH (:Street {key: $k})-[:TOUCHES]->(j:Junction)-[r:ROAD {single_route: true}]-()
      WHERE r.outlet = $o RETURN DISTINCT j.id AS j`, { k: HILL, o: hill.outlet }).rows.map((r) => r.j);
  const route = ends.map((j) => graph.routeOut(j)).filter(Boolean).sort((a, b) => b.metres - a.metres)[0];
  const closed = graph.close([hill.outlet]);

  const { rows, ours } = graph.compare();
  const found = rows.filter((r) => r.road_ids.length);
  const parcels = rows.reduce((a, r) => a + r.parcels, 0);
  const foundParcels = found.reduce((a, r) => a + r.parcels, 0);
  const extra = ours.filter((o) => !o.in_city_table);
  const top = extra[0];

  facts = {
    single_homes: fmt(totals.single_homes),
    local_roads: fmt(local.n),
    bridges: fmt(bridges.n),
    hill_homes: fmt(hill.homes_behind_outlet),
    choke_m: fmt(choke.length_m),
    route_km: (route.metres / 1000).toFixed(1),
    city_rows: fmt(rows.length),
    city_parcels: fmt(parcels),
    found_rows: fmt(found.length),
    found_parcels: fmt(foundParcels),
    found_pct: Math.round((100 * foundParcels) / parcels),
    extra_streets: fmt(extra.length),
    extra_name: top.street,
    extra_homes: fmt(top.homes),
  };
  document.querySelectorAll("[data-fact]").forEach((el) => { if (facts[el.dataset.fact] != null) el.textContent = facts[el.dataset.fact]; });
  $("#close-result").textContent = `${fmt(closed.cut.length)} junctions lose their last road to safety. ${fmt(closed.homes)} homes are cut off.`;

  scenes.data = {
    hill, choke, route, closed,
    hillRoads: roadsOf(HILL),
    found: new Set(found.flatMap((r) => r.road_ids)),
    extraRoads: new Set(extra.flatMap((o) => o.road_ids)),
    missed: new Set(rows.filter((r) => !r.road_ids.length).flatMap((r) => r.keys.flatMap(roadsOf))),
    top, topRoads: top.road_ids,
  };
}

/* ---------- Scenes ---------- */

const scenes = {
  data: null,
  city() {
    reset("street");
    setView(landBox);
  },
  hill() {
    const d = this.data;
    reset("street");
    Object.assign(map.state, {
      select: new Set(d.hillRoads), choke: d.hill.outlet,
      callout: { id: d.hill.outlet, title: `${facts.hill_homes} homes`, sub: `behind ${facts.choke_m} m of Panoramic Way` },
    });
    setView(map.boxOf([...d.hillRoads, ...d.route.road_ids]));
  },
  route() {
    this.hill();
    map.state.route = new Set(this.data.route.road_ids);
    map.state.callout = { id: this.data.hill.outlet, title: `${facts.route_km} km`, sub: "and all of it ends at these 14 metres" };
    map.draw();
  },
  close() {
    this.route();
    const d = this.data;
    Object.assign(map.state, {
      closed: d.hill.outlet, cut: new Set(d.closed.road_ids),
      callout: { id: d.hill.outlet, title: `${fmt(d.closed.homes)} homes cut off`, sub: `${fmt(d.closed.cut.length)} junctions with no road to safety`, tone: "cut" },
    });
    map.draw();
  },
  compare() {
    const d = this.data;
    reset("compare");
    Object.assign(map.state, { cmpFound: d.found, cmpExtra: d.extraRoads, cmpMissed: d.missed });
    setView(landBox);
  },
  extra() {
    const d = this.data;
    this.compare();
    const ids = d.topRoads;
    const big = ids.map((id) => map.byId.get(id)).sort((a, b) => b.homes - a.homes)[0];
    Object.assign(map.state, {
      select: new Set(ids),
      callout: { id: big.id, title: `${facts.extra_homes} homes`, sub: `${facts.extra_name}, not on the city's list` },
    });
    const box = map.boxOf(ids);
    const pad = 350;
    setView([box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad]);
  },
};

function reset(mode) {
  Object.assign(map.state, {
    mode, select: new Set(), route: new Set(), choke: null, closed: null, cut: new Set(), label: null, callout: null,
  });
}

// Fit a box into the part of the screen the text column doesn't cover.
function setView(box, ms = 1100) {
  // Desktop: the text column covers the left, so frame the subject on the right.
  // Phone: the text sits at the bottom, so frame the subject in the top half.
  const wide = window.innerWidth > 700;
  const col = wide ? Math.min(560, window.innerWidth * 0.45) + 60 : 0;
  const below = 0; // on a phone the canvas itself is the top half
  const w = map.w - col, h = map.h - below, pad = wide ? 60 : 24;
  const s = Math.min((w - pad * 2) / Math.max(box[2] - box[0], 60), (h - pad * 2) / Math.max(box[3] - box[1], 60));
  const scale = Math.min(Math.max(s, 0.02), 1.4);
  const cx = (box[0] + box[2]) / 2 - col / 2 / scale;
  const cy = (box[1] + box[3]) / 2 + below / 2 / scale;
  map.flyTo({ cx, cy, scale }, reduceMotion ? 0 : ms);
}

function go(name, force = false) {
  if (!ready) { pending = name; return; }
  if (name === currentScene && !force) return;
  currentScene = name;
  scenes[name].call(scenes);
}

function observeScenes() {
  const els = [...document.querySelectorAll("[data-scene]")];
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) go(e.target.dataset.scene);
  }, { rootMargin: "-45% 0px -45% 0px" });
  els.forEach((el) => io.observe(el));
}
