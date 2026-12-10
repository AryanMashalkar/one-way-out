import init, { RelateDb } from "../vendor/relate.js";
import { Graph, Q } from "./graph.js";
import { RoadMap, decodePolyline } from "./map.js";

const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

const CITIES = [["berkeley", "Berkeley"], ["tiburon", "Tiburon"], ["mill-valley", "Mill Valley"], ["los-gatos", "Los Gatos"],
  ["orinda", "Orinda"], ["piedmont", "Piedmont"], ["sausalito", "Sausalito"], ["lafayette", "Lafayette"], ["boulder", "Boulder, Colorado"]];
const asked_city = new URLSearchParams(location.search).get("city");
const CITY = CITIES.some(([k]) => k === asked_city) ? asked_city : "berkeley";
const CITY_NAME = CITIES.find(([k]) => k === CITY)[1];
let OPENING_STREET = "panoramic way";

let graph, map, dump;
let nameToKey = new Map(), keyToName = new Map(), keyRoads = new Map();
let current = null; // what the panel is showing
let comparison = null;

boot().catch((err) => {
  console.error(err);
  const b = $("boot");
  b.classList.add("failed");
  $("boot-text").textContent = `Relate could not start in this browser: ${err.message}. Try a recent Chrome, Firefox or Safari.`;
});

async function boot() {
  // The map needs only the JSON; start the 2.7 MB WASM now but do not wait for it to draw.
  const wasmReady = init({ module_or_path: "vendor/relate_bg.wasm" });
  wasmReady.catch(() => {});
  const res = await fetch(`data/${CITY}.json`);
  if (!res.ok) throw new Error(`could not fetch the road data (${res.status})`);
  dump = await res.json();

  if (CITY !== "berkeley") {
    // The street whose one road strands the most homes inside the city opens first.
    const k = dump.road_keys, i = (n) => k.indexOf(n), best = dump.roads.filter((r) => r[i("in_city")] && r[i("bridge")] && r[i("outlet")] === r[i("id")] && r[i("name")])
      .sort((a, b) => b[i("trapped_homes")] - a[i("trapped_homes")])[0];
    const hit = best && dump.streets.find(([, n]) => n === best[i("name")]);
    if (hit) OPENING_STREET = hit[0];
    document.title = `One Way Out: ${CITY_NAME} streets with a single route to safety`;
    document.querySelector(".brand p").textContent = `${CITY_NAME} streets where every route to safety runs through a single road.`;
    document.querySelector('.story [data-step="city"]')?.closest("li")?.remove();
    document.querySelector('input[value="compare"]')?.closest("label")?.remove();
    $("map").closest(".map")?.setAttribute("aria-label", `Map of ${CITY_NAME} roads`);
    document.querySelector('label[for="q"]').textContent = `Street in ${CITY_NAME}`;
    $("boot-text").textContent = `Loading ${CITY_NAME}'s roads into Relate`;
    const foot = document.querySelector("#snapshot").parentElement;
    foot.innerHTML = foot.innerHTML.replace(/Terrain from.*?Runs on/s, "Runs on");
    document.querySelector("#snapshot").closest("p").previousElementSibling.textContent = `A planning aid, not an evacuation order. In an emergency, follow alerts from ${CITY_NAME}.`;
  }
  const k = dump.road_keys, ix = (n) => k.indexOf(n);
  const save = (name, type, body) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body], { type })); a.download = name; a.click(); URL.revokeObjectURL(a.href);
  };
  const single = () => dump.roads.filter((r) => r[ix("in_city")] && r[ix("single_route")]);
  $("export-csv")?.addEventListener("click", () => {
    const byStreet = new Map();
    for (const r of single()) { const n = r[ix("name")] || "(unnamed)", s = byStreet.get(n) || { homes: 0, segments: 0 }; s.homes += r[ix("homes")]; s.segments++; byStreet.set(n, s); }
    const rows = [...byStreet].sort((a, b) => b[1].homes - a[1].homes).map(([n, s]) => `"${n.replace(/"/g, '""')}",${s.homes},${s.segments}`);
    save(`${CITY}-one-way-out.csv`, "text/csv", ["street,homes_on_single_route_segments,segments", ...rows].join("\n"));
  });
  $("export-geojson")?.addEventListener("click", () => save(`${CITY}-one-way-out.geojson`, "application/geo+json", JSON.stringify({
    type: "FeatureCollection",
    features: single().map((r) => ({ type: "Feature", properties: { name: r[ix("name")], homes: r[ix("homes")], outlet_road: r[ix("outlet")], homes_behind_outlet: r[ix("outlet_homes")] },
      geometry: { type: "LineString", coordinates: decodePolyline(r[ix("geom")]).map(([la, lo]) => [lo, la]) } })),
  })));
  $("copy-link")?.addEventListener("click", async (e) => { await navigator.clipboard?.writeText(location.href); e.target.textContent = "Link copied"; setTimeout(() => (e.target.textContent = "Copy link to this view"), 1800); });
  fetch("data/hazard.json").then((r) => r.json()).then((h) => {
    const z = h[CITY]; if (!z) return;
    const src = z._source || "CAL FIRE LRA zones (2025). A road takes the zone at its midpoint; unincorporated land is not in this layer.";
    const rows = Object.entries(z).filter(([n]) => n !== "_source").map(([n, [all, one]]) => `<tr><th scope="row">${n === "NonWildland" ? "Non-wildland" : n}</th><td>${fmt(all)}</td><td>${fmt(one)}</td></tr>`).join("");
    $("hazard").innerHTML = `<h2>Hazard zones</h2><table><caption class="visually-hidden">Homes by wildfire hazard zone</caption><thead><tr><th scope="col">${z._source ? "Wildfire risk" : "CAL FIRE zone"}</th><th scope="col">Homes</th><th scope="col">One way out</th></tr></thead><tbody>${rows}</tbody></table><p class="muted">${src}</p>`;
  }).catch(() => {});
  const sel = $("city-pick");
  if (sel) {
    sel.innerHTML = CITIES.map(([k, n]) => `<option value="${k}"${k === CITY ? " selected" : ""}>${n}</option>`).join("");
    sel.addEventListener("change", () => { location.search = `?city=${sel.value}`; });
  }
  for (const [key, name] of dump.streets) { nameToKey.set(name, key); keyToName.set(key, name); }
  for (const row of dump.roads) {
    const name = row[dump.road_keys.indexOf("name")], id = row[dump.road_keys.indexOf("id")];
    const key = nameToKey.get(name);
    if (!key) continue;
    if (!keyRoads.has(key)) keyRoads.set(key, []);
    keyRoads.get(key).push(id);
  }
  $("street-names").innerHTML = [...keyToName.values()].sort().map((n) => `<option value="${esc(n)}">`).join("");
  $("snapshot").textContent = new Date(dump.region.snapshot.length > 10 ? dump.region.snapshot : dump.region.snapshot + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

  // Draw the plain road map straight away; Relate loads behind it.
  map = new RoadMap($("map"), dump, { theme: "atlas" });
  map.margin = 18;
  { const land = map.boxOf([...map.byId.values()].filter((r) => r.in_city).map((r) => r.id)); map.setAtlasGrid([land[0] - 400, land[1] - 400, land[2] + 400, land[3] + 400]); }
  map.onDraw = drawScale;
  map.fitCity();
  wireMap();
  if (CITY === "berkeley") loadTerrain();

  await wasmReady;
  graph = new Graph(RelateDb, dump);
  const n = await graph.loadAsync((p) => { $("boot-bar").value = p; });
  $("boot-text").textContent = `${fmt(n)} roads loaded into Relate`;
  $("boot").classList.add("done");
  $("how-size").textContent = `${fmt(dump.junctions.length)} junctions and ${fmt(n)} roads`;

  // The one orchestrated moment: the city's single-route streets appear,
  // then the map flies to the worst one.
  wirePanel();
  revealOneWayStreets();
  // A street passed from the front page's index (map.html?street=<key>) opens first.
  const asked = new URLSearchParams(location.search).get("street");
  const first = asked && keyToName.has(asked) ? asked : OPENING_STREET;
  if (reduceMotion) selectStreet(first, { fly: false });
  else setTimeout(() => { if (!current) selectStreet(first, { fly: true, ms: 1400 }); }, 1100);
}

async function loadTerrain() {
  try {
    const meta = await (await fetch("data/terrain.json")).json();
    const img = new Image();
    img.decoding = "async";
    img.src = "data/atlas.jpg";
    await img.decode();
    map.setTerrain(img, meta);
  } catch (e) {
    console.warn("terrain layer skipped", e);
  }
}

function revealOneWayStreets() {
  if (reduceMotion) { map.state.reveal = 1; map.draw(); return; }
  const t0 = performance.now();
  const step = (now) => {
    map.state.reveal = Math.min(1, (now - t0) / 700);
    map.draw();
    if (map.state.reveal < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---------- Map interaction ---------- */

function wireMap() {
  const c = $("map"), tip = $("tip");
  let drag = null, moved = false;
  c.addEventListener("pointerdown", (e) => {
    drag = { x: e.clientX, y: e.clientY }; moved = false;
    c.setPointerCapture(e.pointerId);
  });
  c.addEventListener("pointermove", (e) => {
    const r = c.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
    if (drag) {
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (moved || Math.hypot(dx, dy) > 4) {
        moved = true; c.classList.add("dragging"); tip.hidden = true;
        map.pan(dx, dy); drag = { x: e.clientX, y: e.clientY };
      }
      return;
    }
    const road = map.hit(px, py);
    c.classList.toggle("over-road", !!road);
    if (road) {
      tip.hidden = false;
      tip.textContent = road.name || `Unnamed ${road.highway} road`;
      tip.style.left = px + "px"; tip.style.top = py + "px";
    } else tip.hidden = true;
  });
  c.addEventListener("pointerup", (e) => {
    c.classList.remove("dragging");
    const was = drag; drag = null;
    if (!was || moved || !graph) return;
    const r = c.getBoundingClientRect();
    clickAt(e.clientX - r.left, e.clientY - r.top);
  });
  c.addEventListener("pointerleave", () => { tip.hidden = true; });
  c.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = c.getBoundingClientRect();
    map.zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-e.deltaY * 0.0015));
  }, { passive: false });
  c.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
    if (k) { e.preventDefault(); map.pan(...k); }
    if (e.key === "+" || e.key === "=") map.zoomAt(map.w / 2, map.h / 2, 1.4);
    if (e.key === "-") map.zoomAt(map.w / 2, map.h / 2, 1 / 1.4);
  });
  document.querySelectorAll("[data-zoom]").forEach((b) => b.addEventListener("click", () => {
    const z = b.dataset.zoom;
    if (z === "city") map.flyTo(map.fit(map.cityBox, 24));
    else map.zoomAt(map.w / 2, map.h / 2, z === "in" ? 1.5 : 1 / 1.5);
  }));
}

function drawScale() {
  const s = map.scaleBar();
  $("scale-bar").style.width = s.px + "px";
  $("scale-label").textContent = s.label;
}

function clickAt(px, py) {
  const road = map.hit(px, py);
  if (!road) return;
  graph.log = [];
  // The point index finds the junction nearest the click; the route out starts there.
  const [lat, lon] = map.unproject(...map.toWorld(px, py));
  const near = graph.nearest(lat, lon, 400);
  if (current?.mode === "compare" || document.querySelector("input[name=mode]:checked").value === "compare") setMode("street");
  const key = nameToKey.get(road.name);
  selectStreet(key, { road, junction: near?.id, fly: false, keepLog: true });
}

/* ---------- Panel ---------- */

function setStep(step) {
  document.querySelectorAll(".story button").forEach((b) => {
    if (b.dataset.step === step) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
}

function wireStory() {
  document.querySelectorAll(".story button").forEach((b) => b.addEventListener("click", () => {
    const step = b.dataset.step;
    if (step === "hill" || step === "close") {
      setMode("street");
      if (current?.key !== OPENING_STREET || current?.road) selectStreet(OPENING_STREET);
      if (step === "close" && current.closed == null) toggleClose();
      if (step === "hill" && current.closed != null) toggleClose();
    } else if (step === "city") {
      setMode("compare");
    } else {
      setMode("street");
      const q = $("q");
      q.focus(); q.select();
    }
    setStep(step);
  }));
}

function wirePanel() {
  wireStory();
  $("find").addEventListener("submit", (e) => {
    e.preventDefault();
    const raw = $("q").value.trim();
    if (!raw) return;
    const key = nameToKey.get(raw) || findKey(raw);
    if (!key) {
      const hint = $("find-hint");
      hint.textContent = `No ${CITY_NAME} street called "${raw}" in the map data. Try the full name, like "Grizzly Peak Boulevard".`;
      hint.classList.add("bad");
      return;
    }
    selectStreet(key);
  });
  $("q").addEventListener("input", () => {
    const hint = $("find-hint");
    hint.classList.remove("bad");
    hint.textContent = "Or click any road on the map.";
    if (nameToKey.has($("q").value)) selectStreet(nameToKey.get($("q").value));
  });
  document.querySelectorAll("input[name=mode]").forEach((r) => r.addEventListener("change", () => setMode(r.value)));
}

function findKey(raw) {
  const s = raw.toLowerCase().replace(/\s+/g, " ")
    .replace(/\bave?\b\.?$/, "avenue").replace(/\bst\b\.?$/, "street").replace(/\brd\b\.?$/, "road")
    .replace(/\bblvd\b\.?$/, "boulevard").replace(/\bdr\b\.?$/, "drive").replace(/\bct\b\.?$/, "court")
    .replace(/\bln\b\.?$/, "lane").replace(/\bpl\b\.?$/, "place").replace(/\bwy\b\.?$/, "way");
  if (keyToName.has(s)) return s;
  const starts = [...keyToName.keys()].filter((k) => k.startsWith(s));
  return starts.length === 1 ? starts[0] : null;
}

function setMode(mode) {
  document.querySelector(`input[name=mode][value=${mode}]`).checked = true;
  $("view-street").hidden = mode !== "street";
  $("view-compare").hidden = mode !== "compare";
  $("key-normal").hidden = mode !== "street";
  $("key-compare").hidden = mode !== "compare";
  map.state.mode = mode;
  if (mode === "compare") setStep("city");
  if (mode === "compare") {
    graph.log = [];
    clearSelection();
    showComparison();
  } else if (current) {
    selectStreet(current.key, { road: current.road, junction: current.junction, fly: false });
  } else map.draw();
}

function clearSelection() {
  Object.assign(map.state, { select: new Set(), route: new Set(), choke: null, closed: null, cut: new Set(), label: null, callout: null, pen: null, names: null });
}

function selectStreet(key, { road = null, junction = null, fly = true, keepLog = false, ms = 420 } = {}) {
  if (!keepLog) graph.log = [];
  clearSelection();
  if (key) history.replaceState(null, "", `?city=${CITY}&street=${encodeURIComponent(key)}`);
  const name = key ? keyToName.get(key) : null;
  const ids = key ? keyRoads.get(key) || [] : road ? [road.id] : [];
  const { stretches, city } = key ? graph.street(key) : { stretches: [], city: [] };

  // Which stretch are we talking about? A clicked road picks its own; a search picks the worst.
  let stretch = null;
  if (road) stretch = road.single_route ? stretches.find((s) => s.outlet === road.outlet) || null : null;
  else stretch = stretches[0] || null;

  let start = junction;
  if (stretch && !road) start = farthestBehind(ids, stretch);
  else if (stretch && road) start = junction ?? road.a;
  else if (start == null && ids.length) start = map.byId.get(ids[0]).a;
  const route = start != null ? graph.routeOut(start) : null;

  setStep(key === OPENING_STREET && !road ? "hill" : "yours");
  current = { key, name: name || road?.name || "Unnamed road", road, junction, stretch, stretches, city, route, ids, closed: null };

  map.state.select = new Set(ids);
  map.state.route = new Set(route?.road_ids || []);
  map.state.pen = route ? { ids: route.road_ids, p: 1 } : null;
  map.state.choke = stretch ? stretch.outlet : null;
  map.state.callout = stretch ? {
    id: stretch.outlet, title: `${fmt(stretch.homes_behind_outlet)} homes`,
    sub: `behind ${fmt(map.byId.get(stretch.outlet).length_m)} m of ${stretch.outlet_street || "road"}`,
  } : null;
  map.state.label = { text: current.name, ids };
  map.state.names = [{ text: current.name, ids }];
  if (key) $("q").value = name;

  const box = map.boxOf([...ids, ...(route?.road_ids || [])]);
  if (box) {
    const target = map.fit(box, 70);
    target.scale = Math.min(target.scale, 1.1);
    if (fly || (road && map.view.scale < 0.35)) map.flyTo(target, ms);
    else if (!road) { map.view = target; map.draw(); } else map.draw();
  } else map.draw();

  renderAnswer();
}

// For a searched street, start the route at the end of the street farthest
// from its only way out, so the drawn route shows the whole trip.
function farthestBehind(ids, stretch) {
  const choke = map.byId.get(stretch.outlet);
  const [cx, cy] = choke.pts[0];
  let best = stretch.dead_side, bd = -1;
  for (const id of ids) {
    const r = map.byId.get(id);
    if (!r.single_route || r.outlet !== stretch.outlet) continue;
    for (const [j, p] of [[r.a, r.pts[0]], [r.b, r.pts[r.pts.length - 1]]]) {
      const d = Math.hypot(p[0] - cx, p[1] - cy);
      if (d > bd) { bd = d; best = j; }
    }
  }
  return best;
}

function renderAnswer() {
  const c = current, el = $("answer");
  const routeHtml = c.route ? renderRoute(c.route) : `<p class="muted">Relate found no road from here to the evacuation network.</p>`;
  const other = c.stretches.filter((s) => s !== c.stretch);
  let html = `<p class="sign${reduceMotion ? "" : " enter"}">${esc(c.name)}</p>`;

  if (c.stretch) {
    const s = c.stretch, choke = map.byId.get(s.outlet);
    const sameStreet = s.outlet_street === c.name;
    html += `<p class="verdict one">One way out.</p>
      <p class="lede">Every route from ${c.road ? "this stretch" : "the end of this street"} passes one
        ${fmt(choke.length_m)} m stretch of ${esc(s.outlet_street || "an unnamed road")}${sameStreet ? "" : ""}.
        <b>${fmt(s.homes_behind_outlet)} homes</b> depend on it.</p>
      <div class="block">
        <div class="acts" id="close-acts">
          <button class="act amber" id="close-btn" type="button">Close that road</button>
        </div>
        <div id="close-result"></div>
      </div>`;
  } else if (c.ids.length && c.ids.every((id) => map.byId.get(id).arterial)) {
    html += `<p class="verdict many">Part of the evacuation network.</p>
      <p class="lede">This is one of the main roads people drive out on. One Way Out checks the local streets that feed into it, so it treats this road as a way to safety.</p>`;
  } else {
    html += `<p class="verdict many">More than one way out.</p>
      <p class="lede">${c.road ? "From this stretch" : "From this street"}, closing any single road still leaves another route to the evacuation network.</p>`;
    if (c.road) html += `<div class="block"><div class="acts"><button class="act quiet" id="close-btn" type="button">Close this stretch and check again</button></div><div id="close-result"></div></div>`;
  }

  if (other.length) {
    html += `<div class="block"><h2>Elsewhere on ${esc(c.name)}</h2>
      <p>${other.length === 1 ? "Another stretch has" : `${other.length} other stretches have`} one way out:</p>
      <ul class="list">${other.map((s) => `<li><button type="button" data-outlet="${s.outlet}">
        <span>Through ${esc(s.outlet_street || "an unnamed road")}</span><span class="n">${fmt(s.homes_behind_outlet)} homes</span></button></li>`).join("")}</ul></div>`;
  }

  if (c.route?.road_ids?.length) html += `<div class="block"><h2>Route out</h2>${routeHtml}</div>`;
  else if (!c.route) html += `<div class="block"><h2>Route out</h2>${routeHtml}</div>`;
  html += renderCity(c);
  el.innerHTML = html;

  $("close-btn")?.addEventListener("click", toggleClose);
  el.querySelectorAll("[data-outlet]").forEach((b) => b.addEventListener("click", () => {
    const s = c.stretches.find((x) => String(x.outlet) === b.dataset.outlet);
    const r = map.byId.get(s.outlet);
    current.stretch = s;
    selectStreet(c.key, { road: { ...r, single_route: true, outlet: s.outlet }, fly: true });
  }));
  renderHow();
}

function renderRoute(route) {
  const legs = [];
  for (const id of route.road_ids) {
    const r = map.byId.get(id);
    const name = r.name || `unnamed ${r.highway}`;
    const last = legs[legs.length - 1], choke = id === current.stretch?.outlet;
    if (last && last.name === name && !choke && !last.choke) last.m += r.length_m;
    else legs.push({ name, m: r.length_m, choke });
  }
  return `<ol class="route">${legs.map((l) => `<li class="${l.choke ? "choke" : ""}">${esc(l.name)} <small>${fmt(l.m)} m${l.choke ? ", the only way out" : ""}</small></li>`).join("")}
    <li class="safe">Evacuation network <small>${fmt(route.metres)} m in all</small></li></ol>`;
}

function renderCity(c) {
  if (!c.key || CITY !== "berkeley") return "";
  if (!c.city.length) {
    return `<div class="block"><h2>Berkeley's own list</h2><p class="muted">${esc(c.name)} is not in the city's 2024 SB 99 table${c.stretches.length ? ", although Relate finds a stretch with one way out." : "."}</p></div>`;
  }
  const total = c.city.reduce((a, r) => a + r.parcels, 0);
  return `<div class="block"><h2>Berkeley's own list</h2>
    <p>The city's 2024 SB 99 study lists ${esc(c.name)} in ${c.city.length === 1 ? "one row" : `${c.city.length} rows`}, ${fmt(total)} parcels in all.</p>
    <ul class="city-rows">${c.city.map((r) => `<li>${esc(r.street)}: ${fmt(r.parcels)} parcels <span class="muted">zone ${esc(r.zone)}${r.emergency_exit ? ", has an emergency-only exit" : ""}</span></li>`).join("")}</ul></div>`;
}

function toggleClose() {
  const c = current;
  const result = $("close-result"), btn = $("close-btn");
  if (c.closed != null) {
    c.closed = null;
    map.state.closed = null; map.state.cut = new Set(); map.state.connector = null;
    if (c.route) map.state.pen = { ids: c.route.road_ids, p: 1 };
    if (c.stretch) map.state.callout = { id: c.stretch.outlet, title: `${fmt(c.stretch.homes_behind_outlet)} homes`, sub: `behind ${fmt(map.byId.get(c.stretch.outlet).length_m)} m of ${c.stretch.outlet_street || "road"}` };
    result.innerHTML = "";
    btn.textContent = c.stretch ? "Close that road" : "Close this stretch and check again";
    map.draw();
    return;
  }
  const target = c.stretch ? c.stretch.outlet : c.road?.id;
  if (target == null) return;
  const out = graph.close([target]);
  c.closed = target;
  map.state.closed = target;
  map.state.cut = new Set(out.road_ids);
  if (out.cut.length) map.state.pen = null;
  map.state.callout = out.cut.length
    ? { id: target, title: `${fmt(out.homes)} homes cut off`, sub: `${fmt(out.cut.length)} junctions with no road to safety`, tone: "cut" }
    : { id: target, title: "Nobody cut off", sub: "every junction still has another route" };
  map.draw();
  btn.textContent = "Reopen it";
  if (c.key === OPENING_STREET) setStep("close");
  result.innerHTML = out.cut.length
    ? `<div class="result"><p>Closed. Relate now finds <b>${fmt(out.cut.length)} junctions</b> with no road to safety, and <b>${fmt(out.homes)} homes</b> on the streets around them.</p><p class="muted">The road is back in the graph already; the closure only lasted for the query.</p></div>`
    : `<div class="result none"><p>Closed. Every junction can still reach the evacuation network another way.</p></div>`;
  if (out.cut.length) {
    result.insertAdjacentHTML("beforeend", `<button type="button" id="fix-btn" class="fixbtn">Fix it: where would one new road help?</button><p class="result fixout" id="fix-out" aria-live="polite" hidden></p>`);
    $("fix-btn").addEventListener("click", () => {
      const t0 = performance.now(), r = graph.fix(target), ms = Math.max(1, Math.round(performance.now() - t0)), o = $("fix-out");
      o.hidden = false;
      if (!r || r.none) { o.textContent = "No short link found nearby."; return; }
      map.state.connector = { a: r.a, b: r.b, metres: r.metres }; map.draw();
      o.innerHTML = `A <b>${fmt(r.metres)} m</b> link frees <b>${fmt(r.freed)} of ${fmt(r.homes)} homes</b>. Relate added it as a road, asked who can get out, and took it back: ${fmt(ms)} ms. A straight line between existing junctions: land, terrain and cost are not modelled.`;
    });
  }
  renderHow();
}

/* ---------- Compare with the city's list ---------- */

function showComparison() {
  if (!comparison) comparison = graph.compare();
  const { rows, ours } = comparison;
  const found = rows.filter((r) => r.road_ids.length);
  const missed = rows.filter((r) => !r.road_ids.length);
  const extra = ours.filter((o) => !o.in_city_table);
  const parcels = rows.reduce((a, r) => a + r.parcels, 0);
  const parcelsFound = found.reduce((a, r) => a + r.parcels, 0);

  map.state.cmpFound = new Set(found.flatMap((r) => r.road_ids));
  map.state.cmpExtra = new Set(extra.flatMap((o) => o.road_ids));
  map.state.cmpMissed = new Set(missed.flatMap((r) => r.keys.flatMap((k) => keyRoads.get(k) || [])));
  map.draw();

  const why = (r) => r.private_drive ? "Private drive, not a public street in OpenStreetMap"
    : r.keys.length ? "OpenStreetMap shows a second way out" : "Not among the public streets in the map data";
  const big = extra.filter((o) => o.homes >= 10);

  $("view-compare").innerHTML = `
    <p class="tally">From open map data alone, Relate finds <b>${found.length} of the ${rows.length}</b> street entries in Berkeley's own table.</p>
    <p class="lede">The city paid for a 2024 study (SB 99, KLD TR-1380) that lists ${fmt(rows.length)} street entries with one way out, ${fmt(parcels)} parcels in all. Relate finds ${fmt(parcelsFound)} of those parcels (${Math.round((100 * parcelsFound) / parcels)}%) with no city data at all.</p>
    <div class="block"><h2>Not found here (${missed.length})</h2>
      <ul class="list">${missed.map((r) => `<li><button type="button" data-key="${esc(r.keys[0] || "")}" ${r.keys.length ? "" : "disabled"}>
        <span>${esc(r.street)}<span class="why">${why(r)}</span></span><span class="n">${fmt(r.parcels)} parcels</span></button></li>`).join("")}</ul></div>
    <div class="block"><h2>Found here, not on the city's list (${extra.length})</h2>
      <p>${big.length} of these have 10 or more homes. Worth a second look by the city.</p>
      <ul class="list">${extra.slice(0, 12).map((o) => `<li><button type="button" data-key="${esc(o.key)}">
        <span>${esc(o.street)}</span><span class="n">${fmt(o.homes)} homes</span></button></li>`).join("")}</ul>
      ${extra.length > 12 ? `<p class="muted">And ${extra.length - 12} smaller ones. The full list is in results/berkeley_not_in_city_table.csv.</p>` : ""}</div>`;

  $("view-compare").querySelectorAll("button[data-key]").forEach((b) => b.addEventListener("click", () => {
    if (!b.dataset.key) return;
    setMode("street");
    selectStreet(b.dataset.key);
  }));
  map.flyTo(map.fit(map.cityBox, 24));
  renderHow();
}

/* ---------- How Relate answered ---------- */

const LABELS = new Map([
  [Q.street, "Which stretches of this street have one way out, and through which road"],
  [Q.cityRows, "What Berkeley's table says about this street"],
  [Q.routeOut, "Shortest route from here to the evacuation network"],
  [Q.near, "Nearest junction to the click, through the point index"],
  [Q.reachable, "Every junction that can reach safety"],
  [Q.closeRoad, "Close the road (inside the query, reopened straight after)"],
  [Q.reopenRoad, "Reopen the road"],
  [Q.homesOn, "Homes on the streets that lost their way out"],
  [Q.cityMatch, "Match each row of the city's table to single-route roads"],
  [Q.ourStreets, "Every street Relate flags, and whether the city lists it"],
]);

function renderHow() {
  const seen = new Map();
  for (const l of graph.log) {
    const k = l.query;
    if (!seen.has(k)) seen.set(k, { ...l, runs: 1 });
    else { const s = seen.get(k); s.runs++; s.ms += l.ms; }
  }
  $("how-list").innerHTML = [...seen.values()].map((l) => `<li>
    <span>${esc(LABELS.get(l.query) || "Query")}</span>
    <span class="ms muted"> ${l.ms < 1 ? "under 1" : fmt(l.ms)} ms${l.runs > 1 ? `, ${l.runs} runs` : ""}</span>
    <pre>${esc(dedent(l.query))}</pre></li>`).join("");
}

function dedent(q) {
  const lines = q.split("\n");
  const ind = Math.min(...lines.slice(1).filter((l) => l.trim()).map((l) => l.match(/^ */)[0].length));
  return [lines[0], ...lines.slice(1).map((l) => l.slice(Number.isFinite(ind) ? ind - 2 : 0))].join("\n");
}

if ("serviceWorker" in navigator && location.protocol !== "file:") addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
