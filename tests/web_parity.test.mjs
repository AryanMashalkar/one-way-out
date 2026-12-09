// The browser map runs Relate compiled to WebAssembly. This runs the same page
// code under Node and checks it gives the same answers as the Python CLI.
//   node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import init, { RelateDb } from "../web/vendor/relate.js";
import { Graph } from "../web/js/graph.js";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
await init({ module_or_path: fs.readFileSync(path.join(root, "web/vendor/relate_bg.wasm")) });
const dump = JSON.parse(fs.readFileSync(path.join(root, "web/data/berkeley.json")));
const g = new Graph(RelateDb, dump);
const roads = await g.loadAsync(() => {}, async () => {});

test("the whole graph loads in the browser engine", () => {
  assert.equal(roads, 8955);
});

test("closing the Panoramic Way choke point cuts off 218 homes, as in the CLI", () => {
  const out = g.close([8439]);
  assert.equal(out.cut.length, 23);
  assert.equal(out.homes, 218);
  assert.equal(g.run("MATCH ()-[r:ROAD]->() RETURN count(r) AS n").rows[0].n, 8955);
  assert.equal(g.close([8439]).homes, 218, "reopening restored the road");
});

test("Panoramic Way's only way out", () => {
  const { stretches, city } = g.street("panoramic way");
  assert.equal(stretches[0].outlet, 8439);
  assert.equal(stretches[0].homes_behind_outlet, 218);
  assert.equal(city.reduce((a, r) => a + r.parcels, 0), 93);
  const route = g.routeOut(stretches[0].dead_side);
  assert.ok(route.road_ids.includes(8439));
});

test("comparison with the city's table matches results/berkeley.md", () => {
  const { rows, ours } = g.compare();
  const found = rows.filter((r) => r.road_ids.length);
  assert.equal(rows.length, 141);
  assert.equal(found.length, 128);
  assert.equal(found.reduce((a, r) => a + r.parcels, 0), 1406);
  assert.equal(ours.length, 157);
  assert.equal(ours.filter((o) => !o.in_city_table).length, 48);
});

test("point index finds the nearest junction", () => {
  const near = g.nearest(37.86653, -122.24276);
  assert.ok(near && near.d < 20);
});

test("a fire below Panoramic Hill strands the same homes as the CLI", () => {
  const f = g.fire(37.867, -122.251, 400);
  assert.equal(f.burned.length, 99);
  assert.equal(f.homesInFire, 461);
  assert.equal(f.homesStranded, 121);
  assert.equal(g.run("MATCH ()-[r:ROAD]->() RETURN count(r) AS n").rows[0].n, 8955);
});
