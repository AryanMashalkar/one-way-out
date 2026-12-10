// Loads the exported Berkeley dump into an in-tab Relate database and asks it
// the same questions the CLI asks. Shared by the page and by the Node parity test.

export const LOAD = [
  "CREATE INDEX junction_id IF NOT EXISTS FOR (j:Junction) ON (j.id)",
  "CREATE INDEX road_id IF NOT EXISTS FOR ()-[r:ROAD]-() ON (r.id)",
  "CREATE INDEX street_key IF NOT EXISTS FOR (s:Street) ON (s.key)",
  "CREATE POINT INDEX junction_location IF NOT EXISTS FOR (j:Junction) ON (j.location)",
];

export const Q = {
  junctions: `UNWIND $rows AS r
    CREATE (:Junction {id: r[0], location: point({latitude: r[1], longitude: r[2]}),
                       safe: r[3] = 1, arterial: r[4] = 1, edge: r[5] = 1, in_city: r[6] = 1})`,
  roads: `UNWIND $rows AS r
    MATCH (a:Junction {id: r.a}), (b:Junction {id: r.b})
    CREATE (a)-[x:ROAD]->(b) SET x = r.p`,
  safe: `CREATE (s:Safe) WITH s MATCH (j:Junction {safe: true}) CREATE (j)-[:EXIT]->(s)`,
  streets: `UNWIND $rows AS r
    CREATE (s:Street {key: r[0], name: r[1]})
    WITH s, r UNWIND r[2] AS jid
    MATCH (j:Junction {id: jid}) CREATE (s)-[:TOUCHES]->(j)`,
  listing: `UNWIND $rows AS r
    CREATE (l:CityListing {zone: r[0], street: r[1], matched_as: r[2], parcels: r[3],
                           emergency_exit: r[4], private_drive: r[5]})
    WITH l, r UNWIND r[6] AS k
    MATCH (s:Street {key: k}) CREATE (l)-[:NAMES]->(s)`,

  // The route out from a junction: the shortest walk along roads to the evacuation network.
  routeOut: `MATCH (j:Junction {id: $jid})
    MATCH p = SHORTEST 1 (j)-[:ROAD|EXIT]-+(:Safe)
    WITH [r IN relationships(p) WHERE type(r) = 'ROAD'] AS roads
    RETURN [r IN roads | r.id] AS road_ids,
           round(reduce(m = 0.0, r IN roads | m + r.length_m)) AS metres`,

  // Nearest junction to a click, through the point index.
  near: `MATCH (j:Junction)
    WHERE point.distance(j.location, point({latitude: $lat, longitude: $lon})) < $radius
    RETURN j.id AS id, point.distance(j.location, point({latitude: $lat, longitude: $lon})) AS d
    ORDER BY d LIMIT 1`,

  // Every junction that can still reach safety.
  // Every road with an end inside a fire circle, found through the junctions' point index.
  inFire: `MATCH (j:Junction)
    WHERE point.distance(j.location, point({latitude: $lat, longitude: $lon})) < $radius
    MATCH (j)-[r:ROAD]-()
    RETURN collect(DISTINCT j.id) AS junctions, collect(DISTINCT r.id) AS roads`,

  reachable: `MATCH (s:Safe)
    MATCH SHORTEST 1 (s)-[:ROAD|EXIT]-*(t:Junction)
    RETURN collect(DISTINCT t.id) AS ids`,

  closeRoad: `MATCH ()-[r:ROAD {id: $id}]->() DELETE r`,
  positions: `MATCH (j:Junction) RETURN j.id AS id, j.location.latitude AS lat, j.location.longitude AS lon`,
  addLink: `MATCH (a:Junction {id: $a}), (b:Junction {id: $b})
    CREATE (a)-[:ROAD {id: -1, name: '(new connector)', highway: 'residential', length_m: $d, homes: 0}]->(b)`,
  dropLink: `MATCH ()-[r:ROAD {id: -1}]->() DELETE r`,
  closeRoads: `MATCH ()-[r:ROAD]->() WHERE r.id IN $ids DELETE r`,
  reopenRoads: `UNWIND $rows AS x
    MATCH (a:Junction {id: x.a}), (b:Junction {id: x.b})
    CREATE (a)-[r:ROAD]->(b) SET r = x.p`,
  reopenRoad: `MATCH (a:Junction {id: $a}), (b:Junction {id: $b}) CREATE (a)-[x:ROAD]->(b) SET x = $p`,

  street: `MATCH (s:Street {key: $k})-[:TOUCHES]->(a:Junction)-[r:ROAD {single_route: true}]->(:Junction)<-[:TOUCHES]-(s)
    WITH DISTINCT r.outlet AS outlet, sum(r.homes) AS homes_on_street
    MATCH ()-[o:ROAD {id: outlet}]->()
    RETURN outlet, o.name AS outlet_street, o.trapped_homes AS homes_behind_outlet,
           o.dead_side AS dead_side, homes_on_street
    ORDER BY homes_behind_outlet DESC`,

  cityRows: `MATCH (l:CityListing)-[:NAMES]->(:Street {key: $k})
    RETURN l.zone AS zone, l.street AS street, l.parcels AS parcels, l.emergency_exit AS emergency_exit
    ORDER BY zone`,

  // The same comparison the CLI writes to results/berkeley.md.
  cityMatch: `MATCH (l:CityListing)
    OPTIONAL MATCH (l)-[:NAMES]->(s:Street)
    OPTIONAL MATCH (s)-[:TOUCHES]->(:Junction)-[r:ROAD {single_route: true}]-(:Junction)<-[:TOUCHES]-(s)
    WITH l, collect(DISTINCT s.key) AS keys, collect(DISTINCT r) AS roads
    RETURN l.zone AS zone, l.street AS street, l.parcels AS parcels, l.private_drive AS private_drive,
           keys, [x IN roads | x.id] AS road_ids
    ORDER BY zone, street`,

  ourStreets: `MATCH (s:Street)-[:TOUCHES]->(:Junction)-[r:ROAD {single_route: true}]-(:Junction)<-[:TOUCHES]-(s)
    WHERE r.in_city
    WITH s, collect(DISTINCT r) AS roads
    RETURN s.key AS key, s.name AS street, reduce(h = 0, x IN roads | h + x.homes) AS homes,
           [x IN roads | x.id] AS road_ids,
           EXISTS { (:CityListing)-[:NAMES]->(s) } AS in_city_table
    ORDER BY homes DESC`,

  homesOn: `MATCH (j:Junction)-[r:ROAD]-() WHERE j.id IN $ids
    WITH DISTINCT r RETURN sum(r.homes) AS homes, collect(r.id) AS road_ids`,
};

export function rowsOf(envelope) {
  const e = typeof envelope === "string" ? JSON.parse(envelope) : envelope;
  if (e.error) throw new Error(e.error.message || JSON.stringify(e.error));
  return e;
}

export class Graph {
  constructor(RelateDb, dump) {
    this.db = new RelateDb();
    this.dump = dump;
    this.keys = dump.road_keys;
    this.roads = new Map();
    for (const r of dump.roads) {
      const o = {};
      this.keys.forEach((k, i) => (o[k] = r[i]));
      this.roads.set(o.id, o);
    }
    this.log = [];
  }

  run(query, params = {}) {
    const t = performance.now();
    const env = rowsOf(this.db.execute(query, JSON.stringify(params)));
    const ms = performance.now() - t;
    const cols = env.columns || [];
    const rows = (env.rows || []).map((row) =>
      Object.fromEntries(cols.map((c, i) => [c, unwrap(Array.isArray(row) ? row[i] : row[c])])));
    this.log.push({ query, params, ms, rows: rows.length });
    return { rows, ms };
  }

  // Rebuild the graph in this tab. Yields between batches so the page can paint.
  async loadAsync(progress = () => {}, yieldFn = () => new Promise((r) => setTimeout(r, 0))) {
    for (const q of LOAD) this.run(q);
    const chunk = (arr, n) => Array.from({ length: Math.ceil(arr.length / n) }, (_, i) => arr.slice(i * n, i * n + n));
    const d = this.dump;
    for (const c of chunk(d.junctions, 2000)) this.run(Q.junctions, { rows: c });
    progress(0.2);
    await yieldFn();
    const roadRows = [...this.roads.values()].map(({ a, b, ...p }) => ({ a, b, p: clean(p) }));
    let done = 0;
    for (const c of chunk(roadRows, 1000)) {
      this.run(Q.roads, { rows: c });
      done += c.length;
      progress(0.2 + 0.65 * (done / roadRows.length));
      await yieldFn();
    }
    this.run(Q.safe);
    this.run(Q.streets, { rows: d.streets });
    this.run(Q.listing, { rows: d.listing });
    progress(1);
    const n = this.run("MATCH ()-[r:ROAD]->() RETURN count(r) AS n").rows[0].n;
    this.log = [];
    return n;
  }

  routeOut(jid) {
    const r = this.run(Q.routeOut, { jid }).rows[0];
    return r || null;
  }

  nearest(lat, lon, radius = 250) {
    return this.run(Q.near, { lat, lon, radius }).rows[0] || null;
  }

  // Close one or more roads, ask Relate what can still reach safety, reopen them.
  close(ids) {
    // What reaches safety with every road open never changes, so ask once.
    const before = this._before || (this._before = new Set(this.run(Q.reachable).rows[0].ids));
    const removed = ids.map((id) => this.roads.get(id)).filter(Boolean);
    let after;
    try {
      // One road is the common case and the query the page shows; a fire closes many at once.
      if (removed.length === 1) this.run(Q.closeRoad, { id: removed[0].id });
      else this.run(Q.closeRoads, { ids: removed.map((r) => r.id) });
      after = new Set(this.run(Q.reachable).rows[0].ids);
    } finally {
      if (removed.length === 1) {
        const { a, b, ...p } = removed[0];
        this.run(Q.reopenRoad, { a, b, p: clean(p) });
      } else if (removed.length) {
        this.run(Q.reopenRoads, { rows: removed.map(({ a, b, ...p }) => ({ a, b, p: clean(p) })) });
      }
    }
    const cut = [...before].filter((x) => !after.has(x));
    if (!cut.length) return { cut, homes: 0, road_ids: [] };
    const h = this.run(Q.homesOn, { ids: cut }).rows[0];
    return { cut, homes: h.homes || 0, road_ids: h.road_ids };
  }

  // A fire: close every road that touches a junction inside the circle, then ask
  // which junctions outside it can no longer reach the evacuation network.
  /** Fix it: the shortest new link from the cut-off pocket to the rest, tried and taken back. */
  fix(roadId, maxM = 1500) {
    const base = this.close([roadId]);
    if (!base.cut.length) return null;
    const road = this.roads.get(roadId), ends = new Set([road.a, road.b]), cut = new Set(base.cut);
    const pos = this._pos || (this._pos = new Map(this.run(Q.positions).rows.map((r) => [r.id, [r.lat, r.lon]])));
    const metres = ([la, lo], [lb, lp]) => Math.hypot((lp - lo) * 111320 * Math.cos(((la + lb) / 2) * Math.PI / 180), (lb - la) * 111320);
    let best = null;
    for (const c of base.cut) {
      if (ends.has(c) || !pos.has(c)) continue;
      for (const o of this._before) {
        if (cut.has(o) || ends.has(o) || !pos.has(o)) continue;
        const d = metres(pos.get(c), pos.get(o));
        if (d <= maxM && (!best || d < best.d)) best = { d, c, o };
      }
    }
    if (!best) return { homes: base.homes, none: true };
    let after;
    try {
      this.run(Q.addLink, { a: best.c, b: best.o, d: best.d });
      after = this.close([roadId]);
    } finally {
      this.run(Q.dropLink);
    }
    return { homes: base.homes, freed: base.homes - after.homes, metres: Math.round(best.d), a: pos.get(best.c), b: pos.get(best.o) };
  }

  fire(lat, lon, radius) {
    const f = this.run(Q.inFire, { lat, lon, radius }).rows[0] || { junctions: [], roads: [] };
    const burnedJ = new Set(f.junctions), burned = new Set(f.roads);
    const out = this.close([...burned]);
    const cut = out.cut.filter((j) => !burnedJ.has(j));
    const stranded = out.road_ids.filter((id) => !burned.has(id));
    const homesOf = (ids) => ids.reduce((a, id) => a + (this.roads.get(id)?.homes || 0), 0);
    return {
      burned: [...burned], burnedJunctions: f.junctions, cut, stranded,
      homesInFire: homesOf([...burned]), homesStranded: homesOf(stranded),
    };
  }

  compare() {
    const rows = this.run(Q.cityMatch).rows;
    const ours = this.run(Q.ourStreets).rows;
    return { rows, ours };
  }

  street(key) {
    const stretches = this.run(Q.street, { k: key }).rows;
    const city = this.run(Q.cityRows, { k: key }).rows;
    return { stretches, city };
  }
}

function clean(p) {
  const o = {};
  for (const [k, v] of Object.entries(p)) if (v !== null && v !== undefined) o[k] = v;
  return o;
}

function unwrap(v) {
  if (Array.isArray(v)) return v.map(unwrap);
  return v;
}
