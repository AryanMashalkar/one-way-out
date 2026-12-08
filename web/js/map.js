// Draws every ROAD in the graph from its stored polyline. No tile server:
// the map is the graph.

const M_PER_DEG = 111320;

export function decodePolyline(str, precision = 5) {
  const f = 10 ** precision, out = [];
  let i = 0, lat = 0, lon = 0;
  while (i < str.length) {
    for (const which of [0, 1]) {
      let shift = 0, result = 0, b;
      do { b = str.charCodeAt(i++) - 63; result |= (b & 0x1f) << shift; shift += 5; } while (b >= 0x20);
      const d = result & 1 ? ~(result >> 1) : result >> 1;
      if (which === 0) lat += d; else lon += d;
    }
    out.push([lat / f, lon / f]);
  }
  return out;
}

const COLORS = {
  ground: "#E5E8E6", ink: "#23292D", kerb: "#AAB2B5", kerbFar: "#C6CCCE",
  arterial: "#7FA595", green: "#006A4E", red: "#C22F57", amber: "#E5A110",
  city: "#EDF0EE", paper: "#F3F5F4",
};

export class RoadMap {
  constructor(canvas, dump) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    const js = dump.junctions;
    this.lat0 = js.reduce((a, j) => a + j[1], 0) / js.length;
    this.lon0 = js.reduce((a, j) => a + j[2], 0) / js.length;
    this.kx = Math.cos((this.lat0 * Math.PI) / 180) * M_PER_DEG;
    this.roads = [];
    this.byId = new Map();
    const keys = dump.road_keys;
    for (const row of dump.roads) {
      const r = {};
      keys.forEach((k, i) => (r[k] = row[i]));
      r.pts = decodePolyline(r.geom).map(([la, lo]) => this.project(la, lo));
      r.bbox = bboxOf(r.pts);
      this.roads.push(r);
      this.byId.set(r.id, r);
    }
    this.boundary = dump.boundary.map(([la, lo]) => this.project(la, lo));
    // Homes: delta-encoded [dlat, dlon, road id] triples, one per counted building.
    const h = dump.homes || [], nh = h.length / 3;
    this.homeX = new Float32Array(nh); this.homeY = new Float32Array(nh); this.homeRoad = new Int32Array(nh);
    let la = 0, lo = 0;
    for (let i = 0; i < nh; i++) {
      la += h[3 * i]; lo += h[3 * i + 1];
      const [x, y] = this.project(la / 1e5, lo / 1e5);
      this.homeX[i] = x; this.homeY[i] = y; this.homeRoad[i] = h[3 * i + 2];
    }
    this.homeOne = new Uint8Array(nh);
    for (let i = 0; i < nh; i++) this.homeOne[i] = this.byId.get(this.homeRoad[i])?.single_route ? 1 : 0;
    this.terrain = null;
    this.cityBox = bboxOf(this.boundary);
    this.buildGrid();
    this.state = { mode: "street", select: new Set(), route: new Set(), choke: null, closed: null, cut: new Set(),
                   reveal: 0, cmpFound: new Set(), cmpExtra: new Set(), cmpMissed: new Set() };
    this.view = { cx: 0, cy: 0, scale: 0.1 };
    this.dpr = 1;
    this.resize();
    new ResizeObserver(() => { this.resize(); this.draw(); }).observe(canvas);
  }

  setTerrain(img, meta) {
    const [x0, y0] = this.project(meta.north, meta.west), [x1, y1] = this.project(meta.south, meta.east);
    this.terrain = { img, x0, y0, x1, y1 };
    this.draw();
  }

  project(lat, lon) { return [(lon - this.lon0) * this.kx, -(lat - this.lat0) * M_PER_DEG]; }
  unproject(x, y) { return [this.lat0 - y / M_PER_DEG, this.lon0 + x / this.kx]; }

  buildGrid() {
    this.cell = 120;
    this.grid = new Map();
    for (const r of this.roads) {
      for (let i = 1; i < r.pts.length; i++) {
        const [x1, y1] = r.pts[i - 1], [x2, y2] = r.pts[i];
        const gx0 = Math.floor(Math.min(x1, x2) / this.cell), gx1 = Math.floor(Math.max(x1, x2) / this.cell);
        const gy0 = Math.floor(Math.min(y1, y2) / this.cell), gy1 = Math.floor(Math.max(y1, y2) / this.cell);
        for (let gx = gx0; gx <= gx1; gx++) for (let gy = gy0; gy <= gy1; gy++) {
          const k = gx + "," + gy;
          let s = this.grid.get(k);
          if (!s) this.grid.set(k, (s = new Set()));
          s.add(r);
        }
      }
    }
  }

  resize() {
    const rect = this.canvas.getBoundingClientRect();
    this.dpr = window.devicePixelRatio || 1;
    this.w = rect.width; this.h = rect.height;
    this.canvas.width = Math.round(rect.width * this.dpr);
    this.canvas.height = Math.round(rect.height * this.dpr);
  }

  toScreen([x, y]) { const v = this.view; return [(x - v.cx) * v.scale + this.w / 2, (y - v.cy) * v.scale + this.h / 2]; }
  toWorld(px, py) { const v = this.view; return [(px - this.w / 2) / v.scale + v.cx, (py - this.h / 2) / v.scale + v.cy]; }

  fit(box, pad = 60) {
    const [x0, y0, x1, y1] = box;
    const s = Math.min((this.w - pad * 2) / Math.max(x1 - x0, 50), (this.h - pad * 2) / Math.max(y1 - y0, 50));
    return { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, scale: Math.min(Math.max(s, 0.02), 4) };
  }

  fitCity() { this.view = this.fit(this.cityBox, 24); this.draw(); }

  flyTo(target, ms = 420) {
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || ms === 0) { this.view = target; this.draw(); return; }
    const from = { ...this.view }, t0 = performance.now();
    const ease = (t) => 1 - Math.pow(1 - t, 3);
    const step = (now) => {
      const t = Math.min(1, (now - t0) / ms), e = ease(t);
      const ls = Math.log(from.scale) + (Math.log(target.scale) - Math.log(from.scale)) * e;
      this.view = { cx: from.cx + (target.cx - from.cx) * e, cy: from.cy + (target.cy - from.cy) * e, scale: Math.exp(ls) };
      this.draw();
      if (t < 1) this._fly = requestAnimationFrame(step);
    };
    cancelAnimationFrame(this._fly);
    this._fly = requestAnimationFrame(step);
  }

  zoomAt(px, py, factor) {
    const [wx, wy] = this.toWorld(px, py);
    const scale = Math.min(Math.max(this.view.scale * factor, 0.02), 6);
    this.view = { scale, cx: wx - (px - this.w / 2) / scale, cy: wy - (py - this.h / 2) / scale };
    this.draw();
  }

  pan(dx, dy) { this.view.cx -= dx / this.view.scale; this.view.cy -= dy / this.view.scale; this.draw(); }

  boxOf(ids) {
    let b = null;
    for (const id of ids) {
      const r = this.byId.get(id);
      if (!r) continue;
      b = b ? [Math.min(b[0], r.bbox[0]), Math.min(b[1], r.bbox[1]), Math.max(b[2], r.bbox[2]), Math.max(b[3], r.bbox[3])] : [...r.bbox];
    }
    return b;
  }

  hit(px, py, tol = 7) {
    const [wx, wy] = this.toWorld(px, py);
    const wt = tol / this.view.scale;
    const g0x = Math.floor((wx - wt) / this.cell), g1x = Math.floor((wx + wt) / this.cell);
    const g0y = Math.floor((wy - wt) / this.cell), g1y = Math.floor((wy + wt) / this.cell);
    let best = null, bd = wt;
    for (let gx = g0x; gx <= g1x; gx++) for (let gy = g0y; gy <= g1y; gy++) {
      const s = this.grid.get(gx + "," + gy);
      if (!s) continue;
      for (const r of s) {
        for (let i = 1; i < r.pts.length; i++) {
          const d = segDist(wx, wy, r.pts[i - 1], r.pts[i]);
          // Prefer local streets over the arterial they meet: they are what people ask about.
          const dd = r.arterial ? d * 1.35 : d;
          if (dd < bd) { bd = dd; best = r; }
        }
      }
    }
    return best;
  }

  path(r) {
    const ctx = this.ctx;
    const v = this.view, ox = this.w / 2 - v.cx * v.scale, oy = this.h / 2 - v.cy * v.scale;
    ctx.moveTo(r.pts[0][0] * v.scale + ox, r.pts[0][1] * v.scale + oy);
    for (let i = 1; i < r.pts.length; i++) ctx.lineTo(r.pts[i][0] * v.scale + ox, r.pts[i][1] * v.scale + oy);
  }

  stroke(list, color, width, { alpha = 1, dash = null, cap = "round" } = {}) {
    if (!list.length) return;
    const ctx = this.ctx;
    ctx.beginPath();
    for (const r of list) this.path(r);
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.lineCap = cap;
    ctx.lineJoin = "round";
    ctx.setLineDash(dash || []);
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
  }

  visible(r) {
    const [x0, y0] = this.toWorld(0, 0), [x1, y1] = this.toWorld(this.w, this.h);
    return !(r.bbox[2] < x0 || r.bbox[0] > x1 || r.bbox[3] < y0 || r.bbox[1] > y1);
  }

  draw() {
    const ctx = this.ctx, s = this.state, z = this.view.scale;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.fillStyle = COLORS.ground;
    ctx.fillRect(0, 0, this.w, this.h);

    // Terrain: hill shading and 50 m contours, drawn from real elevation data.
    if (this.terrain) {
      const t = this.terrain, [ax, ay] = this.toScreen([t.x0, t.y0]), [bx, by] = this.toScreen([t.x1, t.y1]);
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(t.img, ax, ay, bx - ax, by - ay);
    }
    // Veil everything outside city limits so Berkeley reads first.
    ctx.beginPath();
    ctx.rect(0, 0, this.w, this.h);
    this.boundary.forEach((p, i) => { const [x, y] = this.toScreen(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.closePath();
    ctx.fillStyle = "rgba(229, 232, 230, 0.55)"; ctx.fill("evenodd");
    ctx.beginPath();
    this.boundary.forEach((p, i) => { const [x, y] = this.toScreen(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.closePath();
    ctx.strokeStyle = COLORS.ink; ctx.globalAlpha = 0.35; ctx.lineWidth = 1; ctx.setLineDash([5, 4]); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;

    const vis = this.roads.filter((r) => this.visible(r));
    const lw = (base) => Math.max(base * 0.6, Math.min(base * 2.2, base * Math.sqrt(z / 0.25)));
    const local = [], localFar = [], art = [], one = [], oneFar = [];
    for (const r of vis) {
      if (r.arterial) art.push(r);
      else if (s.mode === "street" && r.single_route) (r.in_city ? one : oneFar).push(r);
      else (r.in_city ? local : localFar).push(r);
    }
    this.stroke(localFar, COLORS.kerbFar, lw(0.9));
    this.stroke(local, COLORS.kerb, lw(1));
    this.stroke(art, COLORS.arterial, lw(1.8));

    if (s.mode === "street") {
      const a = s.reveal;
      this.stroke(oneFar, COLORS.red, lw(1.5), { alpha: 0.45 * a });
      this.stroke(one, COLORS.red, lw(1.8), { alpha: a });
    } else {
      const pick = (set) => vis.filter((r) => set.has(r.id));
      this.stroke(pick(s.cmpMissed), COLORS.ink, lw(2.4), { dash: [2, 4] });
      this.stroke(pick(s.cmpExtra), COLORS.red, lw(2), { dash: [6, 4], cap: "butt" });
      this.stroke(pick(s.cmpFound), COLORS.red, lw(2));
    }

    this.drawHomes();

    const ids = (set) => [...set].map((id) => this.byId.get(id)).filter(Boolean);
    if (s.cut.size) this.stroke(ids(s.cut), COLORS.red, lw(4.2));
    if (s.select.size) {
      const sel = ids(s.select);
      this.stroke(sel, COLORS.ink, lw(5.2));
      this.stroke(sel.filter((r) => r.single_route), COLORS.red, lw(2.8));
      this.stroke(sel.filter((r) => !r.single_route), COLORS.paper, lw(2.4));
    }
    if (s.route.size) {
      const rt = ids(s.route);
      this.stroke(rt, COLORS.paper, lw(6.5));
      this.stroke(rt, COLORS.green, lw(4));
    }
    const chokeId = s.closed ?? s.choke;
    if (chokeId != null) {
      const c = this.byId.get(chokeId);
      if (c) {
        this.stroke([c], COLORS.ink, lw(9));
        this.stroke([c], COLORS.amber, lw(6.5), { dash: s.closed != null ? [lw(3), lw(3)] : null, cap: "butt" });
        this.marker(c, s.closed != null);
      }
    }
    this.drawLabel();
    this.drawCallout();
    this.onDraw?.();
  }

  // One dot per home. Red when its road has one way out; filled with a ring
  // when a closure has just cut it off.
  drawHomes() {
    const ctx = this.ctx, s = this.state, v = this.view, z = v.scale;
    const ox = this.w / 2 - v.cx * z, oy = this.h / 2 - v.cy * z;
    const r = z < 0.25 ? 0.7 : Math.min(3.2, 0.7 + z * 1.6);
    const n = this.homeX.length, w = this.w, h = this.h;
    const red = s.mode === "street" ? s.reveal : 0;
    const plain = new Path2D(), one = new Path2D(), cut = new Path2D();
    const rc = Math.max(2.6, r * 1.7);
    let nCut = 0;
    for (let i = 0; i < n; i++) {
      const x = this.homeX[i] * z + ox, y = this.homeY[i] * z + oy;
      if (x < -6 || y < -6 || x > w + 6 || y > h + 6) continue;
      if (s.cut.has(this.homeRoad[i])) { nCut++; cut.moveTo(x + rc, y); cut.arc(x, y, rc, 0, Math.PI * 2); }
      else (this.homeOne[i] && red > 0 ? one : plain).rect(x - r, y - r, r * 2, r * 2);
    }
    const dim = s.cut.size ? 0.45 : 1;
    ctx.fillStyle = COLORS.ink; ctx.globalAlpha = (z < 0.25 ? 0.22 : 0.3) * dim; ctx.fill(plain);
    ctx.fillStyle = COLORS.red; ctx.globalAlpha = (z < 0.25 ? 0.85 : 0.6) * red * dim; ctx.fill(one);
    ctx.globalAlpha = 1;
    if (nCut) {
      ctx.lineWidth = 2; ctx.strokeStyle = "#fff"; ctx.stroke(cut);
      ctx.fillStyle = COLORS.red; ctx.fill(cut);
    }
  }

  // A ring at the middle of the choke road, so a 14 m stretch is findable at city zoom.
  marker(r, closed) {
    const mid = r.pts[Math.floor(r.pts.length / 2)];
    const [x, y] = this.toScreen(mid);
    const ctx = this.ctx;
    ctx.beginPath(); ctx.arc(x, y, 11, 0, Math.PI * 2);
    ctx.lineWidth = 3; ctx.strokeStyle = COLORS.ink; ctx.stroke();
    ctx.beginPath(); ctx.arc(x, y, 8.5, 0, Math.PI * 2);
    ctx.lineWidth = 2; ctx.strokeStyle = COLORS.amber; ctx.stroke();
    if (closed) {
      ctx.beginPath(); ctx.moveTo(x - 5, y - 5); ctx.lineTo(x + 5, y + 5); ctx.moveTo(x + 5, y - 5); ctx.lineTo(x - 5, y + 5);
      ctx.lineWidth = 2.5; ctx.strokeStyle = COLORS.ink; ctx.stroke();
    }
  }

  // A cartographer's annotation: a leader line from the choke road to two lines of text.
  drawCallout() {
    const c = this.state.callout;
    if (!c) return;
    const r = this.byId.get(c.id);
    if (!r) return;
    const [px, py] = this.toScreen(r.pts[Math.floor(r.pts.length / 2)]);
    if (px < -40 || py < -40 || px > this.w + 40 || py > this.h + 40) return;
    const ctx = this.ctx;
    ctx.font = "800 22px Overpass, sans-serif";
    const tw = ctx.measureText(c.title).width;
    ctx.font = "600 13px Overpass, sans-serif";
    const sw = ctx.measureText(c.sub).width;
    const bw = Math.max(tw, sw) + 26, bh = 58;
    // Put the box on the side with more room, never over the panel edge.
    const right = px < this.w * 0.6;
    let bx = right ? px + 70 : px - 70 - bw, by = py - 110;
    bx = Math.min(Math.max(bx, 12), this.w - bw - 12);
    by = Math.min(Math.max(by, 90), this.h - bh - 130);
    const ax = right ? bx : bx + bw, ay = by + bh / 2;
    ctx.beginPath();
    ctx.moveTo(px + (right ? 12 : -12), py - 4);
    ctx.lineTo(ax + (right ? -18 : 18), ay);
    ctx.lineTo(ax, ay);
    ctx.strokeStyle = COLORS.ink; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.fillStyle = COLORS.paper;
    ctx.fillRect(bx, by, bw, bh);
    ctx.fillStyle = c.tone === "cut" ? COLORS.red : COLORS.ink;
    ctx.fillRect(right ? bx : bx + bw - 4, by, 4, bh);
    ctx.strokeStyle = COLORS.ink; ctx.lineWidth = 1.5; ctx.strokeRect(bx + 0.75, by + 0.75, bw - 1.5, bh - 1.5);
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = c.tone === "cut" ? COLORS.red : COLORS.ink;
    ctx.font = "800 22px Overpass, sans-serif";
    ctx.fillText(c.title, bx + 14, by + 28);
    ctx.fillStyle = COLORS.ink;
    ctx.font = "600 13px Overpass, sans-serif";
    ctx.fillText(c.sub, bx + 14, by + 47);
  }

  drawLabel() {
    const l = this.state.label;
    if (!l || !l.ids.length) return;
    const longest = l.ids.map((id) => this.byId.get(id)).filter(Boolean).sort((a, b) => b.length_m - a.length_m)[0];
    if (!longest) return;
    const [x, y] = this.toScreen(longest.pts[Math.floor(longest.pts.length / 2)]);
    const ctx = this.ctx;
    ctx.font = "800 14px Overpass, sans-serif";
    const w = ctx.measureText(l.text).width;
    const bx = Math.min(Math.max(x + 14, 8), this.w - w - 24), by = Math.min(Math.max(y - 30, 8), this.h - 30);
    ctx.fillStyle = COLORS.green;
    roundRect(ctx, bx, by, w + 16, 24, 4); ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.2;
    roundRect(ctx, bx + 2, by + 2, w + 12, 20, 3); ctx.stroke();
    ctx.fillStyle = "#fff"; ctx.textBaseline = "middle";
    ctx.fillText(l.text, bx + 8, by + 13.5);
  }

  scaleBar() {
    const target = 110 / this.view.scale;
    const nice = [50, 100, 200, 250, 500, 1000, 2000, 5000].find((n) => n >= target * 0.6) || 5000;
    return { px: nice * this.view.scale, label: nice >= 1000 ? `${nice / 1000} km` : `${nice} m` };
  }
}

function bboxOf(pts) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  return [x0, y0, x1, y1];
}

function segDist(px, py, [x1, y1], [x2, y2]) {
  const dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy;
  let t = l ? ((px - x1) * dx + (py - y1) * dy) / l : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
