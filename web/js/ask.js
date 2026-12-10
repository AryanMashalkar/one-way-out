// "Ask the graph": Claude (or Gemini) answers plain-English questions by calling the same
// Relate queries that run in this tab. The key you paste stays in this tab
// (sessionStorage) and is sent only to api.anthropic.com.

import { tour } from "./tour.js";

const MODEL = "claude-opus-5-5";
const API = "https://api.anthropic.com/v1/messages";

const SYSTEM = `You answer questions about evacuation routes in Berkeley, California, using only the tools,
which run Cypher against a Relate graph of every road in the city (built from OpenStreetMap) with the
City of Berkeley's SB 99 single-route table loaded beside it. A road marked single-route is one whose
closure cuts homes off from every through road. Call tools to get facts and never estimate numbers.
Name streets and give the home counts the tools return. Answer in two or three short paragraphs of
plain prose, no tables, no markdown headings. End with one short line saying this is a planning aid,
not an evacuation order.
Prefer the specific tools over cypher, and answer after at most four tool calls. For a fire, call
simulate_fire once. Useful points: the foot of Panoramic Hill is 37.867, -122.251; Grizzly Peak
Boulevard runs along the ridge near 37.880, -122.240; downtown Berkeley is 37.870, -122.268.`;

const TOOLS = [
  { name: "check_street", description: "Is any stretch of this Berkeley street single-route? Returns each only-way-out road, the homes behind it, and the city's SB 99 rows for the street.",
    input_schema: { type: "object", properties: { name: { type: "string", description: "Street name, e.g. Panoramic Way" } }, required: ["name"] } },
  { name: "check_location", description: "Nearest road junction to a latitude/longitude (point index) and its shortest route out to the evacuation network.",
    input_schema: { type: "object", properties: { latitude: { type: "number" }, longitude: { type: "number" } }, required: ["latitude", "longitude"] } },
  { name: "simulate_closure", description: "What if these roads were closed? Give road ids, or a street name to close every segment of it. Returns homes and streets cut off. The roads are put back afterwards.",
    input_schema: { type: "object", properties: { road_ids: { type: "array", items: { type: "integer" } }, street: { type: "string" } } } },
  { name: "simulate_fire", description: "What if a wildfire closed every road within radius_m metres of a point? Returns homes inside the fire and homes outside it that lose every route to safety. Rolled back.",
    input_schema: { type: "object", properties: { latitude: { type: "number" }, longitude: { type: "number" }, radius_m: { type: "number", default: 400 } }, required: ["latitude", "longitude"] } },
  { name: "worst_chokepoints", description: "The road segments whose single closure strands the most homes.",
    input_schema: { type: "object", properties: { limit: { type: "integer", default: 8 } } } },
  { name: "cypher", description: "Read-only Cypher. Labels: Junction(id, location point, safe), ROAD(id, name, homes, bridge, trapped_homes, single_route, outlet, length_m), Street(key, name), CityListing(zone, street, parcels)-[:NAMES]->Street, Safe. Street-[:TOUCHES]->Junction. Junction-[:EXIT]->Safe.",
    input_schema: { type: "object", properties: { query: { type: "string" } }, required: ["query"] } },
];

// Gemini keys (AIza...) work too: same tools, same in-tab queries.
const GEMINI_MODELS = ["gemini-3.6-flash", "gemini-flash-latest"];
const GEMINI = (m, key) => `https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent?key=${encodeURIComponent(key)}`;

function geminiSchema(x) {
  if (Array.isArray(x)) return x.map(geminiSchema);
  if (!x || typeof x !== "object") return x;
  const o = {};
  for (const [k, v] of Object.entries(x)) if (k !== "default") o[k] = geminiSchema(v);
  return o;
}

async function askGemini(key, question, runTool) {
  const tools = [{ functionDeclarations: TOOLS.map((t) => ({ name: t.name, description: t.description, parameters: geminiSchema(t.input_schema) })) }];
  const contents = [{ role: "user", parts: [{ text: question }] }];
  let model = GEMINI_MODELS[0];
  for (let turn = 0; turn < 10; turn++) {
    let res = await fetch(GEMINI(model, key), { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ systemInstruction: { parts: [{ text: SYSTEM }] }, contents, tools }) });
    if (res.status === 404 && model !== GEMINI_MODELS[1]) { model = GEMINI_MODELS[1]; turn--; continue; }
    const msg = await res.json();
    if (!res.ok) throw new Error(msg.error?.message || `HTTP ${res.status}`);
    const content = msg.candidates?.[0]?.content;
    if (!content) throw new Error(msg.promptFeedback?.blockReason || "empty answer");
    contents.push(content);
    const calls = (content.parts || []).filter((p) => p.functionCall);
    if (!calls.length) return (content.parts || []).map((p) => p.text || "").join("").trim();
    contents.push({ role: "user", parts: calls.map((p) => ({ functionResponse: { name: p.functionCall.name,
      response: { result: runTool(p.functionCall.name, p.functionCall.args || {}) } } })) });
  }
  return "Stopped after 10 rounds.";
}

const WRITES = /\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD|CALL)\b/i;

function tools(graph) {
  const run = (q, p = {}) => graph.run(q, p).rows;
  const keyOf = (name) => run(`MATCH (s:Street) WHERE toLower(s.name) = toLower($n) OR s.key = toLower($n)
    RETURN s.key AS k LIMIT 1`, { n: name.trim() })[0]?.k;
  const streetsOf = (roadIds) => run(`MATCH ()-[r:ROAD]->() WHERE r.id IN $ids AND r.name <> ''
    RETURN r.name AS street, sum(r.homes) AS homes ORDER BY homes DESC LIMIT 12`, { ids: roadIds });
  return {
    check_street({ name }) {
      const k = keyOf(name);
      if (!k) return { error: `No street called "${name}" in Berkeley's map.` };
      const s = graph.street(k);
      return { street: name, single_route_stretches: s.stretches, city_sb99_rows: s.city };
    },
    check_location({ latitude, longitude }) {
      const j = graph.nearest(latitude, longitude, 400);
      if (!j) return { error: "No junction within 400 m of that point." };
      return { junction: j.id, metres_away: Math.round(j.d), route_out: graph.routeOut(j.id) };
    },
    simulate_closure({ road_ids = [], street }) {
      let ids = road_ids;
      if (street) ids = run(`MATCH ()-[r:ROAD]->() WHERE toLower(r.name) = toLower($n) RETURN collect(r.id) AS ids`, { n: street })[0].ids;
      if (!ids.length) return { error: "No roads matched." };
      const c = graph.close(ids);
      return { roads_closed: ids.length, junctions_cut_off: c.cut.length, homes_cut_off: c.homes,
               streets_cut_off: streetsOf(c.road_ids), rolled_back: true };
    },
    simulate_fire({ latitude, longitude, radius_m = 400 }) {
      const f = graph.fire(latitude, longitude, radius_m);
      return { radius_m, roads_burned: f.burned.length, homes_in_fire: f.homesInFire,
               homes_stranded_outside: f.homesStranded, streets_stranded: streetsOf(f.stranded), rolled_back: true };
    },
    worst_chokepoints({ limit = 8 }) {
      return run(`MATCH ()-[r:ROAD {bridge: true}]->() RETURN r.id AS road, r.name AS street,
        r.trapped_homes AS homes_behind ORDER BY homes_behind DESC LIMIT $n`, { n: Math.min(limit, 25) });
    },
    cypher({ query }) {
      if (WRITES.test(query)) return { error: "Read-only: this tool does not run writes." };
      return run(query).slice(0, 100);
    },
  };
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

export function wireAsk(graph, { show } = {}) {
  const form = document.querySelector("#ask");
  if (!form) return;
  const keyIn = form.querySelector("#ask-key"), qIn = form.querySelector("#ask-q");
  const log = document.querySelector("#ask-log"), out = document.querySelector("#ask-answer");
  const btn = form.querySelector("button[type=submit]");
  keyIn.value = sessionStorage.getItem("owo-key") || "";
  const impl = tools(graph);

  document.querySelectorAll("[data-ask]").forEach((b) => b.addEventListener("click", () => {
    qIn.value = b.dataset.ask; qIn.focus();
  }));

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const key = keyIn.value.trim(), question = qIn.value.trim();
    if (key && question) tour.done("ask");
    if (!key) { out.textContent = "Paste an Anthropic or Gemini API key first. It stays in this tab."; return; }
    if (!question) return;
    sessionStorage.setItem("owo-key", key);
    log.replaceChildren(); out.textContent = ""; btn.disabled = true; btn.textContent = "Asking…";
    const runTool = (name, input) => {
      const t0 = performance.now();
      let r;
      try { r = impl[name] ? impl[name](input) : { error: `unknown tool ${name}` }; }
      catch (e) { r = { error: String(e.message || e) }; }
      const ms = Math.round(performance.now() - t0);
      const li = el("li");
      li.append(el("code", null, name), el("span", null, ` ${JSON.stringify(input)} (${ms} ms in Relate)`));
      log.append(li);
      const road = r?.single_route_stretches?.[0]?.outlet ?? (Array.isArray(r) ? r[0]?.road : null);
      if (road && show) { try { show(road); } catch { /* the map is optional */ } }
      return r;
    };
    const messages = [{ role: "user", content: question }];
    try {
      if (!key.startsWith("sk-ant")) { out.textContent = await askGemini(key, question, runTool); return; }
      for (let turn = 0; turn < 10; turn++) {
        const res = await fetch(API, {
          method: "POST",
          headers: { "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01",
                     "anthropic-dangerous-direct-browser-access": "true" },
          body: JSON.stringify({ model: MODEL, max_tokens: 8000, system: SYSTEM, tools: TOOLS, messages }),
        });
        const msg = await res.json();
        if (!res.ok) throw new Error(msg.error?.message || `HTTP ${res.status}`);
        messages.push({ role: "assistant", content: msg.content });
        const calls = msg.content.filter((b) => b.type === "tool_use");
        if (msg.stop_reason !== "tool_use" || !calls.length) {
          out.textContent = msg.content.filter((b) => b.type === "text").map((b) => b.text).join("\n\n").trim()
            || `Stopped: ${msg.stop_reason}.`;
          break;
        }
        const results = [];
        for (const c of calls) {
          const r = runTool(c.name, c.input || {});
          results.push({ type: "tool_result", tool_use_id: c.id, content: JSON.stringify(r).slice(0, 12000) });
        }
        messages.push({ role: "user", content: results });
      }
    } catch (e) {
      out.textContent = `The request failed: ${e.message}. Check the key and try again.`;
    } finally {
      btn.disabled = false; btn.textContent = "Ask";
    }
  });
}
