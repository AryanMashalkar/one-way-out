// The front page: a page of a street atlas. Every number on it is computed
// here, in the tab, by the same Relate queries the map and the command line use.
import init, { RelateDb } from "../vendor/relate.js";
import { Graph } from "./graph.js";
import { RoadMap } from "./map.js";

const $ = (s) => document.querySelector(s);
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const narrow = () => window.innerWidth <= 760;
const HILL = "panoramic way";

let map, graph, dump, landBox, ready = false, current = null;
const hill = {};               // Panoramic Hill: its roads, its one outlet, its route out
const fx = {};                 // facts, all from Relate
const nameToKey = new Map(), keyToName = new Map(), keyRoads = new Map();
let closedState = null;        // set while the reader has the road closed

main().catch((e) => {
  console.error(e);
  $("#close-result").textContent = `The road graph could not start in this browser (${e.message}). Try a recent Chrome, Firefox or Safari.`;
});

async function main() {
  const fontsReady = Promise.all([
    document.fonts.load("900 26px 'Sofia Sans Extra Condensed'"),
    document.fonts.load("700 13px 'Sofia Sans Condensed'"),
    document.fonts.load("800 15px 'Sofia Sans Condensed'"),
    document.fonts.load("500 15px 'Sofia Sans Condensed'"),
  ]).catch(() => {});
  const [res] = await Promise.all([fetch("data/berkeley.json"), init({ module_or_path: "vendor/relate_bg.wasm" })]);
  if (!res.ok) throw new Error(`the road data did not load (${res.status})`);
  dump = await res.json();
  await fontsReady;

  for (const [key, name] of dump.streets) { nameToKey.set(name.toLowerCase(), key); keyToName.set(key, name); }

  map = new RoadMap($("#map"), dump, { theme: "atlas" });
  map.margin = narrow() ? 14 : 26;
  map.showScale = true;
  for (const r of map.byId.values()) {
    const key = nameToKey.get((r.name || "").toLowerCase());
    if (!key) continue;
    if (!keyRoads.has(key)) keyRoads.set(key, []);
    keyRoads.get(key).push(r.id);
  }
  landBox = map.boxOf([...map.byId.values()].filter((r) => r.in_city).map((r) => r.id));
  map.setAtlasGrid([landBox[0] - 400, landBox[1] - 400, landBox[2] + 400, landBox[3] + 400]);

  // Panoramic Hill straight from the export, so page 1 is drawn before Relate is up.
  const pw = (keyRoads.get(HILL) || []).map((id) => map.byId.get(id)).find((r) => r.single_route);
  hill.outlet = pw.outlet;
  hill.roads = [...map.byId.values()].filter((r) => r.single_route && r.outlet === hill.outlet).map((r) => r.id);
  hill.names = [...new Set(hill.roads.map((id) => map.byId.get(id).name).filter(Boolean))];
  hill.choke = map.byId.get(hill.outlet);

  map.state.reveal = 1;
  loadBase();
  observePages();
  showHill(0);
  window.addEventListener("resize", () => { map.margin = narrow() ? 14 : 26; if (current) scenes[current](0); });

  graph = new Graph(RelateDb, dump);
  await graph.loadAsync((p) => { const b = $("#bar"); if (b) b.style.width = `${Math.round(p * 100)}%`; });
  computeFacts();
  ready = true;
  wireClose();
  wireLookup();
  buildIndex();
  if (current === "hill") { showHill(0); drawPen(); } else scenes[current]?.();
}

async function loadBase() {
  try {
    const meta = await (await fetch("data/terrain.json")).json();
    const img = new Image();
    img.src = "data/atlas.jpg";
    await img.decode();
    map.setTerrain(img, meta);
  } catch (e) { console.warn("contours skipped", e); }
}

/* ---------- Facts, all from Relate ---------- */

function computeFacts() {
  const one = (q, p) => graph.run(q, p).rows[0];
  const totals = one(`MATCH ()-[r:ROAD]->() WHERE r.in_city
    RETURN sum(CASE WHEN r.single_route THEN r.homes ELSE 0 END) AS single_homes`);
  const local = one(`MATCH ()-[r:ROAD {arterial: false}]->() RETURN count(r) AS n`);
  const bridges = one(`MATCH ()-[r:ROAD {bridge: true}]->() RETURN count(r) AS n`);

  const st = graph.street(HILL).stretches[0];
  hill.outlet = st.outlet;
  hill.homes = st.homes_behind_outlet;
  const ends = graph.run(`MATCH (:Street {key: $k})-[:TOUCHES]->(j:Junction)-[r:ROAD {single_route: true}]-()
      WHERE r.outlet = $o RETURN DISTINCT j.id AS j`, { k: HILL, o: hill.outlet }).rows.map((r) => r.j);
  hill.route = ends.map((j) => graph.routeOut(j)).filter(Boolean).sort((a, b) => b.metres - a.metres)[0];

  const { rows, ours } = graph.compare();
  const found = rows.filter((r) => r.road_ids.length);
  const parcels = rows.reduce((a, r) => a + r.parcels, 0);
  const foundParcels = found.reduce((a, r) => a + r.parcels, 0);
  const extra = ours.filter((o) => !o.in_city_table);
  const top = extra[0];
  const roadsOfKeys = (keys) => keys.flatMap((k) => keyRoads.get(k) || []);

  Object.assign(fx, {
    single_homes: fmt(totals.single_homes), local_roads: fmt(local.n), bridges: fmt(bridges.n),
    hill_streets: ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"][hill.names.length] || fmt(hill.names.length),
    hill_homes: fmt(hill.homes), choke_m: fmt(hill.choke.length_m), route_km: (hill.route.metres / 1000).toFixed(1),
    city_rows: fmt(rows.length), city_parcels: fmt(parcels), found_rows: fmt(found.length),
    found_parcels: fmt(foundParcels), found_pct: Math.round((100 * foundParcels) / parcels),
    extra_streets: fmt(extra.length), extra_name: top.street, extra_homes: fmt(top.homes), extra_ref: map.refOfRoads(top.road_ids),
  });
  document.querySelectorAll("[data-fact]").forEach((el) => { if (fx[el.dataset.fact] != null) el.textContent = fx[el.dataset.fact]; });

  scenes.data = {
    rows, roadsOfKeys,
    found: new Set(found.flatMap((r) => r.road_ids)),
    extra: new Set(extra.flatMap((o) => o.road_ids)),
    missed: new Set(rows.filter((r) => !r.road_ids.length).flatMap((r) => roadsOfKeys(r.keys))),
    top,
  };
}

/* ---------- Page 1: the hill, and the road the reader can close ---------- */

function hillCallout() {
  return closedState
    ? { id: hill.outlet, title: `${fmt(closedState.homes)} homes cut off`, sub: `${fmt(closedState.cut.length)} junctions with no road to safety`, tone: "cut" }
    : { id: hill.outlet, title: `${fx.choke_m || fmt(hill.choke.length_m)} m of Panoramic Way`, sub: `the only way out for ${fx.hill_homes || "all"} homes` };
}

function showHill(ms = 1100) {
  reset("street");
  Object.assign(map.state, {
    select: new Set(hill.roads), choke: hill.outlet, names: hill.names.map((n) => ({ text: n, ids: hill.roads.filter((id) => map.byId.get(id).name === n) })),
    callout: hillCallout(),
  });
  if (hill.route) map.state.pen = penFor(closedState ? 0 : 1);
  if (closedState) Object.assign(map.state, { closed: hill.outlet, cut: new Set(closedState.road_ids) });
  setView(map.boxOf([...hill.roads, ...(hill.route?.road_ids || [])]), ms, { side: "right" });
}

let penState = null;
function penFor(p) {
  if (!penState) penState = { ids: hill.route.road_ids, p };
  penState.p = p;
  return penState;
}

// The one authored motion: the highlighter draws the route out, once.
function drawPen() {
  map.state.pen = penFor(0);
  if (reduceMotion) { penState.p = 1; map.draw(); return; }
  const t0 = performance.now(), dur = 1600;
  const step = (now) => {
    const t = Math.min(1, (now - t0) / dur);
    penState.p = 1 - Math.pow(1 - t, 3);
    if (current === "hill" && !closedState) map.draw();
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function wireClose() {
  const btn = $("#close"), out = $("#close-result");
  btn.disabled = false;
  btn.setAttribute("aria-pressed", "false");
  out.textContent = "Relate is loaded. Every number on this page was just computed in your browser.";
  btn.addEventListener("click", () => {
    if (current !== "hill") document.getElementById("p1").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
    if (closedState) {
      closedState = null;
      $("#close-label").textContent = "Close this road";
      btn.setAttribute("aria-pressed", "false");
      out.className = "result";
      out.textContent = "The road is open again. The graph was never changed: the closure ran inside the query and was put back.";
    } else {
      const t0 = performance.now();
      closedState = graph.close([hill.outlet]);
      const ms = Math.max(1, Math.round(performance.now() - t0));
      $("#close-label").textContent = "Reopen the road";
      btn.setAttribute("aria-pressed", "true");
      out.className = "result cut";
      out.innerHTML = `<b>${fmt(closedState.homes)} homes</b> lost their last road to safety. ${fmt(closedState.cut.length)} junctions can no longer reach a main road. Relate answered in ${fmt(ms)} ms.`;
    }
    current = "hill";
    showHill(0);
    if (!closedState) drawPen();
  });
}

/* ---------- The street index in the header ---------- */

function wireLookup() {
  const form = $("#lookup"), q = $("#q"), box = $("#answer");
  $("#street-names").innerHTML = [...keyToName.entries()].filter(([k]) => keyRoads.has(k))
    .map(([, n]) => n).sort().map((n) => `<option value="${esc(n)}">`).join("");
  q.disabled = false; form.querySelector("button").disabled = false;
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = q.value.trim().toLowerCase();
    if (!text) { q.focus(); return; }
    let key = nameToKey.get(text);
    if (!key) {
      const hit = [...keyToName.entries()].find(([k, n]) => keyRoads.has(k) && n.toLowerCase().startsWith(text));
      key = hit?.[0];
    }
    if (!key || !keyRoads.has(key)) {
      box.innerHTML = `<button class="x" type="button" aria-label="Close"><svg width="14" height="14" viewBox="0 0 14 14"><path d="M2 2l10 10M12 2L2 12" stroke="#161616" stroke-width="2"/></svg></button>
        <h3>No street called “${esc(q.value.trim())}”</h3><p>The index lists Berkeley streets by their full name, such as Panoramic Way or Grizzly Peak Boulevard. Start typing and pick one from the list.</p>`;
      box.hidden = false; wireX(box); return;
    }
    lookUp(key);
  });
}

function lookUp(key) {
  const box = $("#answer"), name = keyToName.get(key), ids = keyRoads.get(key);
  const { stretches, city } = graph.street(key);
  const ref = map.refOfRoads(ids);
  const s = stretches[0];
  let verdict, detail;
  if (s) {
    const out = map.byId.get(s.outlet);
    verdict = `<p class="verdict one">One way out.</p>`;
    detail = `<p>${fmt(s.homes_behind_outlet)} homes leave through ${fmt(out.length_m)} m of ${esc(s.outlet_street || "road")}.${stretches.length > 1 ? ` Another ${stretches.length - 1} stretch${stretches.length > 2 ? "es" : ""} of the street ${stretches.length > 2 ? "have" : "has"} a single exit of its own.` : ""}</p>`;
  } else {
    verdict = `<p class="verdict">More than one way out.</p>`;
    detail = `<p>Close any single stretch of road and every home on ${esc(name)} can still reach a main road.</p>`;
  }
  const listed = city.length ? `<p>On the city's SB 99 list as ${city.map((c) => esc(c.zone)).join(", ")}.</p>` : "";
  box.innerHTML = `<button class="x" type="button" aria-label="Close"><svg width="14" height="14" viewBox="0 0 14 14"><path d="M2 2l10 10M12 2L2 12" stroke="#161616" stroke-width="2"/></svg></button>
    <h3>${esc(name)}<span class="ref">${ref}</span></h3>${verdict}${detail}${listed}
    <p><a href="map.html?street=${encodeURIComponent(key)}">See ${esc(name)} on the full map</a></p>`;
  box.hidden = false; wireX(box);

  current = "lookup";
  reset("street");
  Object.assign(map.state, {
    select: new Set(ids), names: [{ text: name, ids }],
    choke: s ? s.outlet : null,
    callout: s ? { id: s.outlet, title: `${fmt(s.homes_behind_outlet)} homes`, sub: `behind ${fmt(map.byId.get(s.outlet).length_m)} m of ${s.outlet_street || "road"}` } : null,
  });
  const b = map.boxOf(ids), pad = 300;
  setView([b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad], 900, { lookup: true });
}

function wireX(box) {
  box.querySelector(".x").addEventListener("click", () => {
    box.hidden = true;
    const p = visiblePage();
    current = null;
    if (p) go(p.dataset.scene);
  });
}

/* ---------- The index of the city's entries ---------- */

function buildIndex() {
  const d = scenes.data;
  const rows = [...d.rows].sort((a, b) => a.street.localeCompare(b.street));
  $("#index-list").innerHTML = rows.map((r) => {
    const ids = r.road_ids.length ? r.road_ids : d.roadsOfKeys(r.keys);
    const ref = ids.length ? map.refOfRoads(ids) : "";
    const ok = r.road_ids.length > 0;
    return `<li class="${ok ? "found" : "missed"}"><i class="mk" aria-label="${ok ? "found" : "missed"}"></i><span class="st">${esc(r.street)}${r.private_drive && !/^private/i.test(r.street) ? "<small>private drive</small>" : ""}</span><span class="zn">${esc(r.zone)}</span><span class="rf">${ref}</span></li>`;
  }).join("");
  const missed = d.rows.filter((r) => !r.road_ids.length);
  const priv = missed.filter((r) => r.private_drive || /^private/i.test(r.street)).length;
  $("#index-note").textContent = `${missed.length} entries are missed, struck through above. ${priv} of them are private drives that public maps don't show.`;
}

/* ---------- Scenes ---------- */

const scenes = {
  data: null,
  hill(ms) { showHill(ms); },
  city(ms) { reset("street"); setView(landBox, ms); },
  compare(ms) {
    reset("compare");
    const d = this.data;
    if (d) Object.assign(map.state, { cmpFound: d.found, cmpExtra: d.extra, cmpMissed: d.missed });
    setView(landBox, ms);
  },
  extra(ms) {
    const d = this.data;
    if (!d) return this.compare(ms);
    reset("compare");
    Object.assign(map.state, { cmpFound: d.found, cmpExtra: d.extra, cmpMissed: d.missed });
    const ids = d.top.road_ids;
    const big = ids.map((id) => map.byId.get(id)).sort((a, b) => b.homes - a.homes)[0];
    Object.assign(map.state, {
      select: new Set(ids), names: [{ text: d.top.street, ids }],
      callout: { id: big.id, title: `${fx.extra_homes} homes`, sub: `${d.top.street}, not on the city's list` },
    });
    const b = map.boxOf(ids), pad = 380;
    setView([b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad], ms);
  },
};

function reset(mode) {
  Object.assign(map.state, {
    mode, select: new Set(), route: new Set(), choke: null, closed: null, cut: new Set(),
    label: null, callout: null, names: null, pen: null,
  });
}

// Frame a box in the part of the page the inset doesn't cover.
function setView(box, ms = 1100, { lookup = false } = {}) {
  let left = 0, top = 0;
  const m = map.margin;
  if (!narrow()) {
    const inset = document.querySelector(".page .inset");
    left = inset ? inset.getBoundingClientRect().right + 10 : 0;
  }
  map.safeLeft = narrow() ? 0 : left;
  const w = map.w - left - m, h = map.h - top - m * 2, pad = narrow() ? 30 : 56;
  const s = Math.min((w - pad * 2) / Math.max(box[2] - box[0], 60), (h - pad * 2) / Math.max(box[3] - box[1], 60));
  const scale = Math.min(Math.max(s, 0.02), 1.6);
  const cx = (box[0] + box[2]) / 2 - (left - m) / 2 / scale;
  const cy = (box[1] + box[3]) / 2;
  map.flyTo({ cx, cy, scale }, reduceMotion ? 0 : ms);
}

function go(name) {
  if (name === current) return;
  if (current === "lookup" && !$("#answer").hidden) return;
  current = name;
  scenes[name].call(scenes, 1100);
}

function visiblePage() {
  const mid = window.innerHeight / 2;
  return [...document.querySelectorAll("[data-scene]")].find((el) => {
    const r = el.getBoundingClientRect();
    return r.top <= mid && r.bottom >= mid;
  });
}

function observePages() {
  const els = [...document.querySelectorAll("[data-scene]")];
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      $("#pageno").textContent = e.target.dataset.page;
      if (e.target.dataset.scene === "hill" && current === null) current = "hill";
      go(e.target.dataset.scene);
    }
  }, { rootMargin: "-45% 0px -45% 0px" });
  els.forEach((el) => io.observe(el));
  current = "hill";
}
