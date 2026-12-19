/* Bleakrock flight planner: route on the UK charts, PLOG, profile and brief.
   Pre-flight planning only: there is no moving map or position display. */
"use strict";

const NM_M = 1852;
const SNAP_PX = 14;
const CORRIDOR_NM = 5;
// UK VFR safety altitude: terrain within 5 NM + 300 ft for unmarked
// obstacles + 1000 ft, or the highest MEF crossed + 1000 ft (the MEF already
// includes the 300 ft), whichever is higher.
const OBSTACLE_ALLOWANCE_FT = 300;
const CLEARANCE_FT = 1000;
const STORE = "bleakrock-uk-planner";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const pad3 = n => String(Math.round(((n % 360) + 360) % 360) % 360).padStart(3, "0");
const round100Up = ft => Math.ceil(ft / 100) * 100;

let nav, map, layers = {}, current = "vfr", terrain = null;
let route = [];
let features = [];
let routeLayer;
const settings = {};

/* ---------- geometry ---------- */

function world(p) {
  const [w, s, e, n] = nav.world_bounds_m;
  return [w + p.x * (e - w), n - p.y * (n - s)];
}
function vector(a, b) {
  const [ax, az] = world(a), [bx, bz] = world(b);
  return [(bx - ax) / NM_M, (bz - az) / NM_M];
}
function distanceNM(a, b) {
  const [dx, dz] = vector(a, b);
  return Math.hypot(dx, dz);
}
function trackDeg(a, b) {
  const [dx, dz] = vector(a, b);
  return (Math.atan2(dx, dz) * 180 / Math.PI + 360) % 360;
}
function gridRef(p) {
  const [x, z] = world(p);
  return (z >= 0 ? "N" : "S") + Math.abs(z / 1000).toFixed(2) + " " + (x >= 0 ? "E" : "W") + Math.abs(x / 1000).toFixed(2);
}
function segmentDistanceM(px, pz, ax, az, bx, bz) {
  const dx = bx - ax, dz = bz - az;
  const len = dx * dx + dz * dz;
  const t = len ? Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / len)) : 0;
  return [Math.hypot(px - (ax + t * dx), pz - (az + t * dz)), t];
}
function segmentsDistanceM(a1, a2, b1, b2) {
  return Math.min(
    segmentDistanceM(...a1, ...b1, ...b2)[0], segmentDistanceM(...a2, ...b1, ...b2)[0],
    segmentDistanceM(...b1, ...a1, ...a2)[0], segmentDistanceM(...b2, ...a1, ...a2)[0],
  );
}
function toLatLng(x, y) {
  const L0 = nav.layers.vfr;
  return map.unproject([x * L0.width, y * L0.height], L0.max_zoom);
}
function fromLatLng(ll) {
  const L0 = nav.layers.vfr;
  const p = map.project(ll, L0.max_zoom);
  return {x: p.x / L0.width, y: p.y / L0.height};
}
function level(ft) {
  return ft > nav.transition_altitude_ft ? "FL" + String(Math.round(ft / 100)).padStart(3, "0") : String(Math.round(ft));
}

/* ---------- terrain ---------- */

async function loadTerrain() {
  try {
    const response = await fetch("terrain.bin");
    const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer());
    const nl = bytes.indexOf(10);
    const meta = JSON.parse(new TextDecoder().decode(bytes.subarray(0, nl)));
    const raw = new DataView(bytes.buffer, bytes.byteOffset + nl + 1);
    const cells = new Uint16Array(meta.width * meta.height);
    for (let r = 0; r < meta.height; r++) {
      let acc = 0;
      for (let c = 0; c < meta.width; c++) {
        const i = r * meta.width + c;
        acc = (acc + raw.getUint16(i * 2, true)) & 0xffff;
        cells[i] = acc & 0x7fff;
      }
    }
    terrain = {meta, cells};
    refresh();
  } catch (err) {
    console.warn("Terrain unavailable", err);
  }
}
function elevationAt(wx, wz) {
  if (!terrain) return 0;
  const {meta, cells} = terrain;
  const c = Math.floor((wx - meta.west) / meta.step), r = Math.floor((wz - meta.south) / meta.step);
  if (c < 0 || r < 0 || c >= meta.width || r >= meta.height) return 0;
  return cells[r * meta.width + c];
}
function corridorMax(a, b, nm = CORRIDOR_NM) {
  if (!terrain) return null;
  const {meta, cells} = terrain;
  const [ax, az] = world(a), [bx, bz] = world(b);
  const half = nm * NM_M;
  const c0 = Math.max(0, Math.floor((Math.min(ax, bx) - half - meta.west) / meta.step));
  const c1 = Math.min(meta.width - 1, Math.ceil((Math.max(ax, bx) + half - meta.west) / meta.step));
  const r0 = Math.max(0, Math.floor((Math.min(az, bz) - half - meta.south) / meta.step));
  const r1 = Math.min(meta.height - 1, Math.ceil((Math.max(az, bz) + half - meta.south) / meta.step));
  let best = 0;
  for (let r = r0; r <= r1; r++) {
    const z = meta.south + (r + .5) * meta.step;
    for (let c = c0; c <= c1; c++) {
      const v = cells[r * meta.width + c];
      if (v <= best) continue;
      const x = meta.west + (c + .5) * meta.step;
      if (segmentDistanceM(x, z, ax, az, bx, bz)[0] <= half) best = v;
    }
  }
  return best;
}

function segmentCrossesRect(ax, az, bx, bz, x0, z0, x1, z1) {
  // Liang–Barsky clip of the segment against the rectangle.
  let t0 = 0, t1 = 1;
  const dx = bx - ax, dz = bz - az;
  for (const [p, q] of [[-dx, ax - x0], [dx, x1 - ax], [-dz, az - z0], [dz, z1 - az]]) {
    if (p === 0) { if (q < 0) return false; continue; }
    const r = q / p;
    if (p < 0) { if (r > t1) return false; if (r > t0) t0 = r; }
    else { if (r < t0) return false; if (r < t1) t1 = r; }
  }
  return true;
}
function mefMax(a, b) {
  // Highest Maximum Elevation Figure of the quadrangles the track crosses.
  const cells = nav.mef || [];
  if (!cells.length) return null;
  const [ax, az] = world(a), [bx, bz] = world(b);
  let best = null;
  for (const m of cells) {
    const [x0, z0, x1, z1] = m.bounds_m;
    if (segmentCrossesRect(ax, az, bx, bz, x0, z0, x1, z1) && (best == null || m.ft > best)) best = m.ft;
  }
  return best;
}
function safetyAltitude(a, b) {
  const terrainMax = corridorMax(a, b);
  const mef = mefMax(a, b);
  const byTerrain = terrainMax == null ? null : round100Up(terrainMax + OBSTACLE_ALLOWANCE_FT + CLEARANCE_FT);
  const byMef = mef == null ? null : round100Up(mef + CLEARANCE_FT);
  const safety = byTerrain == null && byMef == null ? null : Math.max(byTerrain ?? 0, byMef ?? 0);
  const basis = safety == null ? "" : byMef != null && byMef >= (byTerrain ?? 0) ? "MEF" : "terrain";
  return {terrainMax, mef, byTerrain, byMef, safety, basis};
}

/* ---------- features and search ---------- */

function buildFeatures() {
  for (const a of nav.aerodromes) features.push({k: "APT", id: a.ident, name: a.name, x: a.x, y: a.y, ref: a});
  for (const v of nav.vrps) if (v.kind !== "Airport") features.push({k: "VRP", id: v.ident, name: v.name, x: v.x, y: v.y, ref: v});
  for (const n of nav.navaids) features.push({k: "NAV", id: n.ident + (n.type === "NDB" ? ":NDB" : ""), name: `${n.name} ${n.type}`, x: n.x, y: n.y, ref: n, offset: n.type === "NDB" ? 1 : 0});
  for (const f of nav.fixes) features.push({k: "FIX", id: f.ident, name: f.name, x: f.x, y: f.y, ref: f});
}
function findFeature(token) {
  const [k, ...rest] = token.split(":");
  const id = rest.join(":");
  return features.find(f => f.k === k && f.id.toUpperCase() === id.toUpperCase());
}
function search(text) {
  const q = text.trim().toUpperCase();
  if (!q) return [];
  return features
    .map(f => {
      const id = f.id.toUpperCase(), name = f.name.toUpperCase();
      const score = id === q ? 0 : id.startsWith(q) ? 1 : name.startsWith(q) ? 2 : name.includes(q) ? 3 : 9;
      return [score, f];
    })
    .filter(([s]) => s < 9)
    .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name))
    .slice(0, 12)
    .map(([, f]) => f);
}
function setupSearch() {
  const input = $("search"), list = $("suggest");
  let items = [], on = 0;
  const draw = () => {
    list.innerHTML = items.map((f, i) => `<li role="option" class="${i === on ? "on" : ""}" data-i="${i}"><span class="kind ${f.k}">${f.k}</span>${f.k === "VRP" ? `<b>${esc(f.name.toUpperCase())}</b>` : `<b>${esc(f.id.split(":")[0])}</b> ${esc(f.name)}`}</li>`).join("");
    list.hidden = !items.length;
  };
  input.addEventListener("input", () => { items = search(input.value); on = 0; draw(); });
  input.addEventListener("keydown", e => {
    if (e.key === "ArrowDown") { on = Math.min(on + 1, items.length - 1); draw(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { on = Math.max(on - 1, 0); draw(); e.preventDefault(); }
    else if (e.key === "Enter" && items[on]) { choose(items[on]); }
    else if (e.key === "Escape") { list.hidden = true; }
  });
  list.addEventListener("mousedown", e => {
    const li = e.target.closest("li");
    if (li) choose(items[+li.dataset.i]);
  });
  input.addEventListener("blur", () => setTimeout(() => { list.hidden = true; }, 150));
  function choose(f) {
    addWaypoint(f);
    input.value = ""; items = []; draw();
    map.panTo(toLatLng(f.x, f.y));
  }
}

/* ---------- map ---------- */

function setupMap() {
  const L0 = nav.layers.vfr;
  map = L.map("map", {crs: L.CRS.Simple, minZoom: -3, maxZoom: L0.max_zoom + 2, zoomSnap: .25, zoomControl: true, attributionControl: false});
  const bounds = L.latLngBounds(map.unproject([0, L0.height], L0.max_zoom), map.unproject([L0.width, 0], L0.max_zoom));
  for (const name of ["vfr", "ifr"]) {
    const info = nav.layers[name];
    layers[name] = L.tileLayer(`tiles/${name}/{z}/{x}/{y}.webp`, {
      bounds, tileSize: 256, minZoom: -3, maxZoom: info.max_zoom + 2,
      minNativeZoom: 0, maxNativeZoom: info.max_zoom, noWrap: true, keepBuffer: 2,
    });
  }
  layers.vfr.addTo(map);
  map.fitBounds(bounds);
  map.setMaxBounds(bounds.pad(.15));
  routeLayer = L.layerGroup().addTo(map);

  const pick = L.layerGroup().addTo(map);
  for (const f of features) {
    const m = L.circleMarker(toLatLng(f.x, f.y), {radius: f.k === "APT" ? 10 : 8, stroke: true, weight: 2, color: "#c0187a", opacity: 0, fillOpacity: 0, bubblingMouseEvents: false});
    m.on("mouseover", () => m.setStyle({opacity: .9}));
    m.on("mouseout", () => m.setStyle({opacity: 0}));
    m.bindPopup(() => popup(f), {maxWidth: 300});
    m.feature = f;
    pick.addLayer(m);
  }
  map.on("popupopen", e => {
    const button = e.popup.getElement().querySelector("[data-add]");
    if (button) button.addEventListener("click", () => {
      addWaypoint(findFeature(button.dataset.add));
      map.closePopup();
    });
    const info = e.popup.getElement().querySelector("[data-info]");
    if (info) info.addEventListener("click", () => {
      openAerodrome(info.dataset.info);
      map.closePopup();
    });
  });
  map.on("click", e => {
    if (!$("click-add").checked) return;
    addWaypoint(snap(e.latlng));
  });
  document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll(".seg button").forEach(x => x.classList.toggle("on", x === b));
    map.removeLayer(layers[current]);
    current = b.dataset.layer;
    layers[current].addTo(map).bringToBack();
  }));
}

function popup(f) {
  const r = f.ref;
  let body = "";
  if (f.k === "APT") {
    const rw = r.runways.map(w => `${esc(w.ends)} ${w.length_m}×${w.width_m} m ${esc(w.surface.toLowerCase())}`).join("<br>");
    const navs = nav.navaids.filter(n => n.aerodrome === r.ident).map(n => `${esc(n.type)} ${esc(n.freq)}${n.channel ? " " + esc(n.channel) : ""}`).join(", ");
    body = `<p>ELEV ${r.elev_ft} ft · ${esc(r.name.toUpperCase())} RADIO A/G ${esc(r.ag)}</p><p>${rw}</p>${navs ? `<p>${navs}</p>` : ""}<p>${r.fuel ? "AVGAS" : "No fuel"}${r.plates.length ? " · Instrument procedures" : ""}</p>`
      + `<div class="row-buttons"><button class="button small" data-add="APT:${esc(r.ident)}">Add to route</button><button class="button small ghost" data-info="${esc(r.ident)}">Info &amp; charts</button></div>`;
    return `<div class="feature-pop"><h4>${esc(r.name.toUpperCase())} (${esc(r.ident)})</h4>${body}</div>`;
  }
  if (f.k === "VRP") {
    body = `<p>Visual reference point (VRP)</p><p>${r.airports.map(a => `${esc(a.ident)} ${pad3(a.bearing)}°G ${a.nm.toFixed(1)} NM`).join("<br>")}</p>`;
  } else if (f.k === "NAV") {
    body = `<p>${esc(r.type)} ${esc(r.freq)} ${r.type === "NDB" ? "kHz" : "MHz"} ${esc(r.channel)}</p>`;
  } else {
    body = `<p>${r.radials.map(x => `${esc(x.ident)} R${pad3(x.radial)} D${x.nm.toFixed(1)}`).join("<br>")}</p>`;
  }
  return `<div class="feature-pop"><h4>${esc(f.name.toUpperCase())}</h4>${body}<p>${gridRef(f)}</p><div class="row-buttons"><button class="button small" data-add="${esc(f.k)}:${esc(f.id)}">Add to route</button></div></div>`;
}

function snap(latlng) {
  const here = map.latLngToContainerPoint(latlng);
  let best = null, bestD = SNAP_PX;
  for (const f of features) {
    const d = here.distanceTo(map.latLngToContainerPoint(toLatLng(f.x, f.y)));
    if (d < bestD) { best = f; bestD = d; }
  }
  if (best) return best;
  const p = fromLatLng(latlng);
  return {k: "USR", id: "", name: "", x: p.x, y: p.y};
}

/* ---------- route ---------- */

function waypointFrom(f) {
  return {k: f.k, id: f.id, name: f.name, x: f.x, y: f.y, alt: null};
}
function addWaypoint(f, index = route.length) {
  if (!f) return;
  const wp = waypointFrom(f);
  route.splice(index, 0, wp);
  refresh();
}
function label(wp, i) {
  if (wp.k === "USR") return {code: `WP${i + 1}`, sub: gridRef(wp)};
  if (wp.k === "APT") return {code: wp.id, sub: wp.name.toUpperCase()};
  if (wp.k === "VRP") return {code: wp.name.toUpperCase(), sub: "VRP"};
  return {code: wp.id.split(":")[0], sub: wp.name};
}
function legAlt(i) {
  return route[i].alt ?? +settings.defAlt;
}

function drawRoute() {
  routeLayer.clearLayers();
  if (!route.length) return;
  const pts = route.map(w => toLatLng(w.x, w.y));
  L.polyline(pts, {color: "#fff", weight: 7, opacity: .9, interactive: false}).addTo(routeLayer);
  L.polyline(pts, {color: "#c0187a", weight: 3.5, interactive: false}).addTo(routeLayer);
  route.forEach((wp, i) => {
    const m = L.marker(pts[i], {draggable: true, icon: L.divIcon({className: "wp-marker", iconSize: [14, 14]}), title: label(wp, i).code});
    m.on("dragend", () => {
      const f = snap(m.getLatLng());
      const keep = route[i].alt;
      route[i] = waypointFrom(f);
      route[i].alt = keep;
      refresh();
    });
    m.on("click", () => removeAt(i));
    m.addTo(routeLayer);
  });
  for (let i = 0; i + 1 < route.length; i++) {
    const a = route[i], b = route[i + 1];
    const mid = toLatLng((a.x + b.x) / 2, (a.y + b.y) / 2);
    L.marker(mid, {interactive: false, icon: L.divIcon({className: "", iconSize: null, html: `<span class="leg-label" style="transform:translate(-50%,-140%);display:inline-block">${pad3(trackDeg(a, b))}° ${distanceNM(a, b).toFixed(1)}</span>`})}).addTo(routeLayer);
    const handle = L.marker(mid, {draggable: true, opacity: .75, icon: L.divIcon({className: "wp-marker", iconSize: [9, 9]}), title: "Drag to insert a waypoint"});
    handle.on("dragend", () => {
      const f = snap(handle.getLatLng());
      addWaypoint(f, i + 1);
    });
    handle.addTo(routeLayer);
  }
}
function removeAt(i) {
  route.splice(i, 1);
  refresh();
}

function drawList() {
  const list = $("waypoints");
  $("empty").hidden = route.length > 0;
  list.innerHTML = route.map((wp, i) => {
    const {code, sub} = label(wp, i);
    const leg = i + 1 < route.length
      ? `<div class="leg">→ ${pad3(trackDeg(wp, route[i + 1]))}°G ${distanceNM(wp, route[i + 1]).toFixed(1)} NM <label>Alt <input type="number" step="100" min="0" data-alt="${i}" value="${legAlt(i)}"></label> ${legAlt(i) > nav.transition_altitude_ft ? `<b>${level(legAlt(i))}</b>` : ""}</div>`
      : "";
    return `<li><div class="wp-name"><b>${esc(code)}</b><small>${esc(sub)}</small></div><div class="wp-actions">${wp.k === "APT" ? `<button data-info="${esc(wp.id)}" title="Aerodrome info and charts">ⓘ</button>` : ""}<button data-up="${i}" title="Move up">↑</button><button data-down="${i}" title="Move down">↓</button><button data-del="${i}" title="Remove">✕</button></div>${leg}</li>`;
  }).join("");
}

function setupList() {
  $("waypoints").addEventListener("click", e => {
    const t = e.target;
    if (t.dataset.info) openAerodrome(t.dataset.info);
    else if (t.dataset.del) removeAt(+t.dataset.del);
    else if (t.dataset.up && +t.dataset.up > 0) { const i = +t.dataset.up; [route[i - 1], route[i]] = [route[i], route[i - 1]]; refresh(); }
    else if (t.dataset.down && +t.dataset.down < route.length - 1) { const i = +t.dataset.down; [route[i + 1], route[i]] = [route[i], route[i + 1]]; refresh(); }
  });
  $("waypoints").addEventListener("change", e => {
    const t = e.target;
    if (t.dataset.alt) { route[+t.dataset.alt].alt = Math.max(0, +t.value); refresh(); }
  });
  $("reverse").addEventListener("click", () => { route.reverse(); refresh(); });
  $("clear").addEventListener("click", () => { if (!route.length || confirm("Clear the route?")) { route = []; $("route-name").value = ""; refresh(); } });
  $("share").addEventListener("click", async () => {
    const url = location.href.split("#")[0] + "#" + encodeRoute();
    try { await navigator.clipboard.writeText(url); toast("Route link copied"); }
    catch { prompt("Copy this link", url); }
  });
  $("save").addEventListener("click", () => {
    const name = $("route-name").value.trim() || defaultName();
    const saved = load("routes", {});
    saved[name] = encodeRoute();
    store("routes", saved);
    drawSaved();
    toast("Saved " + name);
  });
  $("saved-list").addEventListener("click", e => {
    const t = e.target, saved = load("routes", {});
    if (t.dataset.open) { decodeRoute(saved[t.dataset.open]); $("route-name").value = t.dataset.open; refresh(); }
    if (t.dataset.drop) { delete saved[t.dataset.drop]; store("routes", saved); drawSaved(); }
  });
  $("route-name").addEventListener("change", persist);
}
function drawSaved() {
  const saved = load("routes", {});
  $("saved-list").innerHTML = Object.keys(saved).sort().map(n => `<li><a href="#" data-open="${esc(n)}">${esc(n)}</a><button class="button small ghost" data-drop="${esc(n)}">Delete</button></li>`).join("") || "<li class='empty'>None yet</li>";
}
function defaultName() {
  if (route.length < 2) return "Route";
  return `${label(route[0], 0).code} – ${label(route.at(-1), route.length - 1).code}`;
}

/* ---------- calculations ---------- */

function legs() {
  const tas = +settings.tas, wd = +settings.windDir, ws = +settings.windKt, burn = +settings.burn;
  const out = [];
  for (let i = 0; i + 1 < route.length; i++) {
    const a = route[i], b = route[i + 1];
    const dist = distanceNM(a, b), trk = trackDeg(a, b);
    const rel = (wd - trk) * Math.PI / 180;
    const sinWca = ws * Math.sin(rel) / tas;
    const possible = Math.abs(sinWca) < 1;
    const wca = possible ? Math.asin(sinWca) : 0;
    const gs = possible ? tas * Math.cos(wca) - ws * Math.cos(rel) : 0;
    const hdg = (trk + wca * 180 / Math.PI + 360) % 360;
    const hours = gs > 0 ? dist / gs : Infinity;
    const sa = safetyAltitude(a, b);
    out.push({i, a, b, dist, trk, hdg, gs, hours, fuel: hours * burn, alt: legAlt(i), ...sa, possible,
      freq: frequencyFor(b), vor: vorCheck(b), airspace: airspaceFor(a, b, legAlt(i))});
  }
  return out;
}
function frequencyFor(p) {
  let best = null, bestD = 10;
  for (const a of nav.aerodromes) {
    const d = distanceNM(p, a);
    if (d < bestD) { best = a; bestD = d; }
  }
  return best ? `${best.ident} A/G ${best.ag}` : "";
}
function vorCheck(p) {
  let best = null, bestD = Infinity;
  for (const n of nav.navaids) {
    if (n.type !== "VOR/DME") continue;
    const d = distanceNM(n, p);
    if (d < bestD) { best = n; bestD = d; }
  }
  if (!best || bestD > 60) return "";
  if (bestD < .3) return `${best.ident} ${best.freq} O/H`;
  return `${best.ident} R${pad3(trackDeg(best, p))} D${bestD.toFixed(1)}`;
}
function airspaceFor(a, b, alt) {
  const A = world(a), B = world(b);
  const found = [];
  for (const z of nav.airspace) {
    const C = world({x: z.centre[0], y: z.centre[1]});
    const [d] = segmentDistanceM(C[0], C[1], A[0], A[1], B[0], B[1]);
    if (d <= z.radius_nm * NM_M) found.push({...z, kind: z.type});
  }
  const seen = new Set();
  for (const r of nav.routes) {
    if (seen.has(r.id)) continue;
    for (let i = 0; i + 1 < r.points.length; i++) {
      const p = world({x: r.points[i][0], y: r.points[i][1]}), q = world({x: r.points[i + 1][0], y: r.points[i + 1][1]});
      if (segmentsDistanceM(A, B, p, q) <= nav.airway_half_width_nm * NM_M) {
        seen.add(r.id);
        found.push({name: r.id, kind: "airway", class: "E", lower: nav.airway_floor, upper: "FL195"});
        break;
      }
    }
  }
  if (alt > nav.transition_altitude_ft) found.push({name: "Above transition altitude", kind: "note", class: "", lower: "", upper: "Set 1013 hPa, use flight levels"});
  if (alt >= 19500) found.push({name: "Class C", kind: "note", class: "C", lower: "FL195", upper: ""});
  return found;
}
function hhmm(hours) {
  if (!isFinite(hours)) return "—";
  const m = Math.round(hours * 60);
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
}
function clock(start, hours) {
  if (!isFinite(hours)) return "—";
  const [h, m] = start.split(":").map(Number);
  const t = Math.round(h * 60 + m + hours * 60) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, "0")}${String(t % 60).padStart(2, "0")}`;
}
function fuelPlan(ls) {
  const trip = ls.reduce((s, l) => s + l.fuel, 0);
  const taxi = +settings.taxi;
  const cont = trip * (+settings.cont / 100);
  const reserve = +settings.burn * (+settings.res / 60);
  const required = trip + taxi + cont + reserve;
  return {trip, taxi, cont, reserve, required, usable: +settings.fuel, extra: +settings.fuel - required};
}

/* ---------- output ---------- */

function plogTable(ls, printing = false) {
  if (!ls.length) return "<p class='empty'>Add at least two waypoints for a PLOG.</p>";
  let elapsed = 0, remaining = +settings.fuel - +settings.taxi;
  const wv = `${pad3(+settings.windDir)}/${Math.round(+settings.windKt)}`;
  const rows = ls.map(l => {
    elapsed += l.hours; remaining -= l.fuel;
    const low = l.safety != null && l.alt < l.safety;
    return `<tr><td class="wp">${esc(label(l.a, l.i).code)} → ${esc(label(l.b, l.i + 1).code)}</td>
      <td class="${low ? "warn" : ""}">${level(l.alt)}</td><td>${l.safety ?? "—"}</td><td>${pad3(l.trk)}</td><td>${wv}</td>
      <td>${l.possible ? pad3(l.hdg) : "<span class='warn'>—</span>"}</td><td>${Math.round(+settings.tas)}</td><td>${l.gs > 0 ? Math.round(l.gs) : "—"}</td>
      <td>${l.dist.toFixed(1)}</td><td>${hhmm(l.hours)}</td><td>${clock(settings.depTime, elapsed)}</td><td></td>
      <td>${isFinite(l.fuel) ? l.fuel.toFixed(1) : "—"}</td><td class="${remaining < 0 ? "warn" : ""}">${isFinite(remaining) ? remaining.toFixed(0) : "—"}</td>
      <td>${esc(l.freq)}</td><td>${esc(l.vor)}</td>${printing ? "<td></td>" : ""}</tr>`;
  }).join("");
  const dist = ls.reduce((s, l) => s + l.dist, 0), time = ls.reduce((s, l) => s + l.hours, 0), fuel = ls.reduce((s, l) => s + l.fuel, 0);
  const head = ["Leg", "Alt", "Safety alt", "Trk °G", "W/V", "Hdg °G", "TAS", "GS", "Dist", "Time", "ETA", "ATA", "Fuel L", "Rem L", "Freq", "VOR check"].concat(printing ? ["Notes"] : []);
  return `<table class="plog"><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows}
    <tr class="total"><td class="wp">Total</td><td colspan="7"></td><td>${dist.toFixed(1)}</td><td>${hhmm(time)}</td><td colspan="2"></td><td>${fuel.toFixed(1)}</td><td colspan="${printing ? 4 : 3}"></td></tr></tbody></table>`;
}
function fuelTable(f) {
  const row = (k, v, cls = "") => `<tr class="${cls}"><td>${k}</td><td>${v.toFixed(1)} L</td></tr>`;
  return `<table class="fuel-table">${row("Trip", f.trip)}${row("Taxi", f.taxi)}${row(`Contingency ${settings.cont}%`, f.cont)}${row(`Reserve ${settings.res} min`, f.reserve)}${row("Required", f.required, "sum")}${row("Usable on board", f.usable)}<tr><td>${f.extra >= 0 ? "Extra" : "<span class='warn'>Shortfall</span>"}</td><td class="${f.extra < 0 ? "warn" : ""}">${f.extra.toFixed(1)} L</td></tr></table>`;
}
function drawPlog(ls) {
  const f = fuelPlan(ls);
  $("plog").innerHTML = plogTable(ls) + (ls.length ? fuelTable(f) + `<p class="hint">Safety alt (UK method): the higher of (a) the highest terrain within ${CORRIDOR_NM} NM of track + ${OBSTACLE_ALLOWANCE_FT} ft for unmarked obstacles + ${CLEARANCE_FT} ft, and (b) the highest Maximum Elevation Figure of the 1:250 000 quadrangles the track crosses + ${CLEARANCE_FT} ft (the MEF already includes the obstacle allowance). Rounded up to the next 100 ft. Red altitudes are below it; the Brief tab shows both figures for each leg. Climb and descent are not timed separately.</p>` : "");
  const dist = ls.reduce((s, l) => s + l.dist, 0), time = ls.reduce((s, l) => s + l.hours, 0);
  $("totals").innerHTML = ls.length ? `<div>Distance<b>${dist.toFixed(1)} NM</b></div><div>Time<b>${hhmm(time)}</b></div><div>Fuel req<b class="${f.extra < 0 ? "warn" : ""}">${f.required.toFixed(0)} L</b></div>` : "";
}
function drawBrief(ls) {
  if (!route.length) { $("brief").innerHTML = "<p class='empty'>No route.</p>"; return; }
  const parts = [];
  const end = (wp, role) => {
    if (wp.k !== "APT") return "";
    const a = nav.aerodromes.find(x => x.ident === wp.id);
    const zone = nav.airspace.find(z => z.aerodrome === a.ident && (z.type === "CTR" || z.type === "ATZ"));
    const msa = a.msas.map(m => `MSA ${esc(m.facility)} ${m.radius_nm} NM: ` + m.sectors.map(s => `${pad3(s.start_deg)}–${pad3(s.end_deg)} ${s.altitude_ft}`).join(", ")).join("<br>");
    return `<h3>${role}: ${esc(a.name.toUpperCase())} (${esc(a.ident)})</h3>
      <div class="brief-item ${zone ? zone.type : ""}"><b>ELEV ${a.elev_ft} ft</b> · ${esc(a.name.toUpperCase())} RADIO A/G ${esc(a.ag)}<br>
      ${a.runways.map(r => `RWY ${esc(r.ends)} ${r.length_m} × ${r.width_m} m ${esc(r.surface.toLowerCase())}`).join("<br>")}<br>
      ${zone ? `${esc(zone.name)} ${esc(zone.lower)}–${esc(zone.upper)}, radius ${zone.radius_nm.toFixed(1)} NM` : "No ATZ (Class G)"}
      ${msa ? "<br>" + msa : ""}${a.remarks.length ? "<br>" + a.remarks.map(esc).join(" ") : ""}<br><a href="#" data-info="${esc(a.ident)}">Info &amp; charts</a> · <a href="../aip/ad-2-${esc(a.ident.toLowerCase())}.html">AIP AD 2.${esc(a.ident)}</a></div>`;
  };
  parts.push(end(route[0], "Departure"));
  if (ls.length) {
    parts.push("<h3>Airspace along the route</h3>");
    for (const l of ls) {
      const items = l.airspace.map(z => `<div class="brief-item ${esc(z.kind)}"><b>${esc(z.name)}</b> ${z.class ? "Class " + esc(z.class) : ""} ${esc(z.lower)}${z.upper ? "–" + esc(z.upper) : ""}${z.aerodrome ? ` · ${esc(nav.aerodromes.find(a => a.ident === z.aerodrome)?.name.toUpperCase() ?? "")} RADIO A/G ${esc(nav.aerodromes.find(a => a.ident === z.aerodrome)?.ag ?? "")}` : ""}</div>`).join("");
      parts.push(`<p><b>${esc(label(l.a, l.i).code)} → ${esc(label(l.b, l.i + 1).code)}</b> at ${level(l.alt)} ft${l.safety && l.alt < l.safety ? ` <span class="warn">below safety alt ${l.safety}</span>` : ""}<br><small class="hint">Safety alt ${l.safety ?? "—"} ft: terrain ${l.terrainMax ?? "—"} ft + ${OBSTACLE_ALLOWANCE_FT} + ${CLEARANCE_FT} = ${l.byTerrain ?? "—"}; MEF ${l.mef ?? "—"} + ${CLEARANCE_FT} = ${l.byMef ?? "—"}</small></p>${items || "<div class='brief-item'>Class G only</div>"}`);
    }
  }
  if (route.length > 1) parts.push(end(route.at(-1), "Destination"));
  parts.push(`<p class="hint">Regional QNH ${esc(settings.qnh)} hPa. Transition altitude ${nav.transition_altitude_ft} ft. Check the AIP for full aerodrome details. Simulation use only.</p>`);
  $("brief").innerHTML = parts.join("");
}

function drawProfile(ls) {
  const canvas = $("profile");
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const g = canvas.getContext("2d");
  g.scale(dpr, dpr);
  g.clearRect(0, 0, w, h);
  if (!ls.length) { $("profile-note").textContent = "add a route to see terrain and planned altitude"; return; }
  const total = ls.reduce((s, l) => s + l.dist, 0);
  const samples = [];
  let along = 0;
  for (const l of ls) {
    const n = Math.max(2, Math.ceil(l.dist / .2));
    const [ax, az] = world(l.a), [bx, bz] = world(l.b);
    for (let k = 0; k <= n; k++) samples.push([along + l.dist * k / n, elevationAt(ax + (bx - ax) * k / n, az + (bz - az) * k / n)]);
    along += l.dist;
  }
  const top = Math.max(...samples.map(s => s[1]), ...ls.map(l => Math.max(l.alt, l.safety ?? 0))) + 1500;
  const left = 44, right = 8, base = h - 18, plot = base - 6;
  const X = d => left + (w - left - right) * d / total, Y = ft => base - plot * ft / top;
  g.font = "11px system-ui, sans-serif"; g.fillStyle = "#5b6375"; g.strokeStyle = "#d6dae3"; g.lineWidth = 1;
  const step = top > 12000 ? 4000 : top > 6000 ? 2000 : 1000;
  for (let ft = 0; ft <= top; ft += step) {
    g.beginPath(); g.moveTo(left, Y(ft)); g.lineTo(w - right, Y(ft)); g.stroke();
    g.fillText(String(ft), 2, Y(ft) + 4);
  }
  along = 0;
  for (const l of ls) {
    for (const z of l.airspace) {
      if (!["CTR", "ATZ", "CTA"].includes(z.kind)) continue;
      const C = world({x: z.centre[0], y: z.centre[1]}), A = world(l.a), B = world(l.b);
      const [, t] = segmentDistanceM(C[0], C[1], A[0], A[1], B[0], B[1]);
      const dx = B[0] - A[0], dz = B[1] - A[1], len = Math.hypot(dx, dz);
      const cx = A[0] + dx * t - C[0], cz = A[1] + dz * t - C[1];
      const half = Math.sqrt(Math.max(0, (z.radius_nm * NM_M) ** 2 - cx * cx - cz * cz));
      const t0 = Math.max(0, t - half / len), t1 = Math.min(1, t + half / len);
      const aerodrome = nav.aerodromes.find(a => a.ident === z.aerodrome);
      const ceiling = z.kind === "ATZ" ? (aerodrome?.elev_ft ?? 0) + 2000 : top;
      const floor = z.kind === "CTA" ? (aerodrome?.elev_ft ?? 0) + 700 : 0;
      g.fillStyle = z.kind === "CTA" ? "rgba(93,134,201,.14)" : "rgba(192,24,122,.12)";
      g.fillRect(X(along + l.dist * t0), Y(ceiling), X(along + l.dist * t1) - X(along + l.dist * t0), Y(floor) - Y(ceiling));
    }
    along += l.dist;
  }
  g.beginPath(); g.moveTo(X(0), base);
  for (const [d, ft] of samples) g.lineTo(X(d), Y(ft));
  g.lineTo(X(total), base); g.closePath();
  g.fillStyle = "#c9b48a"; g.fill(); g.strokeStyle = "#7a6440"; g.stroke();
  along = 0;
  g.setLineDash([4, 3]); g.strokeStyle = "#b00020";
  for (const l of ls) {
    if (l.safety != null) { g.beginPath(); g.moveTo(X(along), Y(l.safety)); g.lineTo(X(along + l.dist), Y(l.safety)); g.stroke(); }
    along += l.dist;
  }
  g.setLineDash([]);
  const climb = +settings.climb || 500;
  const startElev = samples[0][1], endElev = samples.at(-1)[1];
  g.beginPath(); g.strokeStyle = "#c0187a"; g.lineWidth = 2.5;
  let alt = route[0].k === "APT" ? startElev : ls[0].alt;
  g.moveTo(X(0), Y(alt));
  along = 0;
  for (const l of ls) {
    const perNM = climb * 60 / Math.max(l.gs, 30);
    if (alt < l.alt) {
      const need = (l.alt - alt) / perNM;
      const d = Math.min(need, l.dist);
      alt = Math.min(l.alt, alt + d * perNM);
      g.lineTo(X(along + d), Y(alt));
    } else alt = l.alt;
    g.lineTo(X(along + l.dist), Y(alt));
    along += l.dist;
  }
  if (route.at(-1).k === "APT") {
    const perNM = 500 * 60 / Math.max(ls.at(-1).gs, 30);
    const back = Math.min(total, (alt - endElev) / perNM);
    g.lineTo(X(total), Y(endElev));
    $("profile-note").textContent = `descent from ${Math.max(0, back).toFixed(1)} NM out at 500 ft/min · dashed red: safety altitude · shaded: CTR/ATZ (pink), CTA (blue)`;
  } else $("profile-note").textContent = "dashed red: safety altitude · shaded: CTR/ATZ (pink), CTA (blue)";
  g.stroke();
  along = 0;
  g.fillStyle = "#1d2d6e"; g.font = "600 11px system-ui, sans-serif";
  route.forEach((wp, i) => {
    const x = X(along);
    g.fillRect(x - .5, base, 1, 5);
    const text = label(wp, i).code;
    g.fillText(text, Math.min(Math.max(x - g.measureText(text).width / 2, left), w - right - g.measureText(text).width), h - 3);
    if (i < ls.length) along += ls[i].dist;
  });
}

function printSheet(ls) {
  const f = fuelPlan(ls);
  const freqs = [...new Set(ls.map(l => l.freq).filter(Boolean))].join(" · ");
  $("print-sheet").innerHTML = `<h1>PLOG – ${esc($("route-name").value || defaultName())}</h1>
    <div class="print-head">
      <div class="box"><b>Aircraft</b>${esc(settings.acName)} · ${esc(settings.acType)} · TAS ${esc(settings.tas)} kt · ${esc(settings.burn)} L/h</div>
      <div class="box"><b>W/V · QNH</b>${pad3(+settings.windDir)}/${esc(settings.windKt)} kt · ${esc(settings.qnh)} hPa · TA ${nav.transition_altitude_ft}</div>
      <div class="box"><b>Departure (game time)</b>${esc(settings.depTime)} &nbsp; Off-blocks ____ &nbsp; Airborne ____</div>
    </div>
    ${plogTable(ls, true)}
    <div class="print-head" style="margin-top:6px"><div class="box"><b>Frequencies</b>${esc(freqs) || "—"}</div><div class="box"><b>Fuel</b>${fuelTable(f)}</div><div class="box"><b>Notes</b><br><br><br></div></div>
    <p>Bleakrock FIR · bearings °G (variation 0°) · simulation use only · generated ${new Date().toLocaleDateString("en-GB")}</p>`;
}

/* ---------- aerodrome information and charts ---------- */

let aeroIdent = null, aeroTab = "info";
const aeroData = ident => nav.aerodromes.find(a => a.ident === ident);
const chartsFor = ident => (nav.charts || {})[ident] || [];
const kv = rows => `<table class="kv">${rows.filter(Boolean).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>`;

function chartGroup(title) {
  const m = /AD 2-[A-Z0-9]+-(\d+)-/.exec(title);
  const n = m ? +m[1] : 0;
  return n === 2 ? "Aerodrome" : n === 6 ? "Departure (SID)" : n === 8 ? "Instrument approach" : "Other";
}
function chartName(c) {
  const m = /^(AD 2-\S+)\s+(.*)$/.exec(c.title);
  return m ? {name: m[2], ref: m[1]} : {name: c.title, ref: ""};
}

function openDirectory() {
  aeroIdent = null;
  $("aero-title").textContent = "Aerodromes";
  $("aero-sub").textContent = `${nav.aerodromes.length} in the Bleakrock FIR`;
  $("aero-actions").innerHTML = "";
  document.querySelector(".aero-tabs").hidden = true;
  const sorted = [...nav.aerodromes].sort((a, b) => a.name.localeCompare(b.name));
  $("aero-body").innerHTML = `<ul class="chart-list dir-list">${sorted.map(a => `<li><button data-open="${esc(a.ident)}"><b>${esc(a.ident)}</b>${esc(a.name.toUpperCase())}<small>ELEV ${a.elev_ft} ft · ${a.runways.map(r => esc(r.ends)).join(", ")} · ${a.fuel ? "AVGAS" : "no fuel"}${chartsFor(a.ident).length ? ` · ${chartsFor(a.ident).length} charts` : a.plates.length ? " · IFR" : ""}</small></button></li>`).join("")}</ul>`;
  $("aero").hidden = false;
}

function openAerodrome(ident, tab) {
  const a = aeroData(ident);
  if (!a) return;
  aeroIdent = ident;
  if (tab) aeroTab = tab;
  $("aero-title").textContent = `${a.name.toUpperCase()} (${a.ident})`;
  $("aero-sub").textContent = ` ELEV ${a.elev_ft} ft · ${gridRef(a)}`;
  $("aero-actions").innerHTML = `<button class="button small" data-aero-add>Add to route</button><button class="button small ghost" data-aero-centre>Centre map</button><a class="button small ghost" href="../aip/ad-2-${esc(a.ident.toLowerCase())}.html" target="_blank" rel="noopener">AIP AD 2</a><button class="button small ghost" data-aero-dir>All aerodromes</button>`;
  document.querySelector(".aero-tabs").hidden = false;
  document.querySelectorAll(".aero-tabs button").forEach(b => b.classList.toggle("on", b.dataset.aero === aeroTab));
  $("aero-body").innerHTML = aeroPane(a, aeroTab);
  $("aero").hidden = false;
}

function aeroPane(a, tab) {
  const navs = nav.navaids.filter(n => n.aerodrome === a.ident);
  const zones = nav.airspace.filter(z => z.aerodrome === a.ident);
  const vrps = nav.vrps.filter(v => v.kind !== "Airport" && v.airports.some(x => x.ident === a.ident));
  const ifr = a.plates.length > 0;
  if (tab === "info") {
    const prev = route.length && !(route.at(-1).k === "APT" && route.at(-1).id === a.ident) ? route.at(-1) : null;
    return kv([
      ["Elevation", `${a.elev_ft} ft AMSL`],
      ["ARP (grid)", esc(gridRef(a))],
      ["Traffic", ifr ? "VFR / IFR" : "VFR"],
      ["A/G radio", `<span class="freq">${esc(a.ag)}</span> ${esc(a.name.toUpperCase())} RADIO`],
      ["Fuel", a.fuel ? "AVGAS" : "NIL"],
      ["Landing fee", a.fee != null ? esc(a.fee) : "—"],
      ["Lighting", a.lighting ? "Runway edge lights" : "NIL (day only)"],
      prev && ["From last route point", `${pad3(trackDeg(prev, a))}°G ${distanceNM(prev, a).toFixed(1)} NM`],
    ]) + "<h4>Airspace</h4>" + (zones.length
      ? zones.map(z => `<div class="brief-item ${esc(z.type)}"><b>${esc(z.name)}</b> Class ${esc(z.class)} ${esc(z.lower)}–${esc(z.upper)}, radius ${z.radius_nm.toFixed(1)} NM</div>`).join("")
      : "<p>Class G. No ATZ.</p>")
      + "<h4>Minimum sector altitudes</h4>" + (a.msas.length
      ? a.msas.map(m => `<p>${esc(m.facility)} ${m.radius_nm} NM: ${m.sectors.map(x => `${pad3(x.start_deg)}–${pad3(x.end_deg)} <b>${x.altitude_ft}</b>`).join(", ")}</p>`).join("")
      : "<p>NIL</p>");
  }
  if (tab === "runways") {
    const rows = a.runways.flatMap(r => r.ends.split("/").map((end, i) => `<tr><td><b>${esc(end)}</b></td><td>${pad3((Math.round(r.course) + 180 * i) % 360)}°G</td><td>${r.length_m} × ${r.width_m}</td><td>${esc(r.surface === "Paved" ? "Hard" : r.surface)}</td><td>${r.length_m}</td></tr>`)).join("");
    return `<table><thead><tr><th>RWY</th><th>QDM</th><th>Size (m)</th><th>Surface</th><th>TORA/LDA</th></tr></thead><tbody>${rows}</tbody></table>`
      + `<p class="hint">Declared distances are the full runway length. Bearings are grid (variation 0°).</p>`;
  }
  if (tab === "radio") {
    const rows = [[`${a.name.toUpperCase()} RADIO`, "A/G", a.ag]]
      .concat(navs.map(n => [`${n.name.toUpperCase()} ${n.ident}`, n.type, `${n.freq} ${n.type === "NDB" ? "kHz" : "MHz"}${n.channel ? " CH " + n.channel : ""}`]));
    return `<table><thead><tr><th>Callsign / station</th><th>Service</th><th>Frequency</th></tr></thead><tbody>${rows.map(([c, s, f]) => `<tr><td>${esc(c)}</td><td>${esc(s)}</td><td class="freq">${esc(f)}</td></tr>`).join("")}</tbody></table>`;
  }
  if (tab === "charts") {
    const charts = chartsFor(a.ident);
    let html = "";
    if (charts.length) {
      const groups = {};
      charts.forEach((c, i) => (groups[chartGroup(c.title)] ??= []).push([c, i]));
      for (const [g, list] of Object.entries(groups)) {
        html += `<h4>${esc(g)}</h4><ul class="chart-list">${list.map(([c, i]) => {
          const {name, ref} = chartName(c);
          return `<li><button data-chart="${i}">${esc(name)}<small>${esc(ref)}${c.images.length > 1 ? ` · ${c.images.length} pages` : ""}</small></button><a class="button small ghost" href="../aip/charts/${esc(c.file)}" target="_blank" rel="noopener">PDF</a></li>`;
        }).join("")}</ul>`;
      }
    } else {
      html = `<p class="empty">${ifr ? "Instrument and aerodrome charts appear here when the site is published from a release that includes the terminal book." : "No aerodrome or procedure charts are published for this aerodrome."}</p>`;
    }
    return html + `<h4>En-route</h4><ul class="chart-list"><li><button data-layer-switch="vfr">ICAO 1:250 000 (VFR)<small>Show on the map</small></button><a class="button small ghost" href="../aip/charts/Bleakrock-VFR-Sectional.pdf" target="_blank" rel="noopener">PDF</a></li><li><button data-layer-switch="ifr">ENR 6 Lower ATS routes<small>Show on the map</small></button><a class="button small ghost" href="../aip/charts/Bleakrock-IFR-Enroute.pdf" target="_blank" rel="noopener">PDF</a></li></ul>`;
  }
  // notes
  return "<h4>Local regulations and remarks</h4>" + (a.remarks.length ? `<ul>${a.remarks.map(r => `<li>${esc(r)}</li>`).join("")}</ul>` : "<p>NIL</p>")
    + "<h4>Visual reference points</h4>" + (vrps.length
      ? `<table><tbody>${vrps.map(v => { const x = v.airports.find(q => q.ident === a.ident); return `<tr><td><b>VRP ${esc(v.name.toUpperCase())}</b></td><td>${pad3(x.bearing)}°G ${x.nm.toFixed(1)} NM</td><td><button class="button small ghost" data-add="VRP:${esc(v.ident)}">Add</button></td></tr>`; }).join("")}</tbody></table>`
      : "<p>NIL</p>");
}

function setupAerodromes() {
  $("aero-close").addEventListener("click", () => { $("aero").hidden = true; });
  $("aero-dir").addEventListener("click", openDirectory);
  document.querySelector(".aero-tabs").addEventListener("click", e => {
    const b = e.target.closest("[data-aero]");
    if (b && aeroIdent) openAerodrome(aeroIdent, b.dataset.aero);
  });
  $("aero").addEventListener("click", e => {
    const t = e.target.closest("button, a");
    if (!t) return;
    const a = aeroIdent && aeroData(aeroIdent);
    if (t.dataset.open) openAerodrome(t.dataset.open);
    else if (t.hasAttribute("data-aero-dir")) openDirectory();
    else if (t.hasAttribute("data-aero-add") && a) { addWaypoint(findFeature("APT:" + a.ident)); toast(`${a.ident} added`); }
    else if (t.hasAttribute("data-aero-centre") && a) map.setView(toLatLng(a.x, a.y), nav.layers.vfr.max_zoom - 1);
    else if (t.dataset.chart != null && a) openViewer(a.ident, +t.dataset.chart);
    else if (t.dataset.layerSwitch) document.querySelector(`.seg button[data-layer="${t.dataset.layerSwitch}"]`).click();
    else if (t.dataset.add) { addWaypoint(findFeature(t.dataset.add)); toast("VRP added"); }
  });
  $("brief").addEventListener("click", e => {
    const t = e.target.closest("[data-info]");
    if (t) { e.preventDefault(); openAerodrome(t.dataset.info, "info"); }
  });
  setupViewer();
}

let viewer = {ident: null, i: 0, zoom: 0};
function openViewer(ident, i) {
  const charts = chartsFor(ident);
  if (!charts.length) return;
  viewer = {ident, i: (i + charts.length) % charts.length, zoom: viewer.ident === ident ? viewer.zoom : 0};
  const c = charts[viewer.i];
  $("v-list").innerHTML = charts.map((x, n) => `<option value="${n}"${n === viewer.i ? " selected" : ""}>${esc(ident)} · ${esc(chartName(x).name)}</option>`).join("");
  $("v-pdf").href = `../aip/charts/${c.file}`;
  $("v-page").innerHTML = c.images.map((src, n) => `<img src="../aip/charts/${esc(src)}" alt="${esc(c.title)} page ${n + 1}">`).join("");
  $("v-page").scrollTop = 0;
  $("viewer").hidden = false;
  sizeViewer();
}
function sizeViewer() {
  const page = $("v-page");
  // Zoom 0 fits the whole page in the window; each step is 25 % larger.
  const fit = Math.min(page.clientWidth - 24, (page.clientHeight - 24) * 396 / 612);
  const width = Math.round(Math.max(200, fit) * 1.25 ** viewer.zoom);
  page.querySelectorAll("img").forEach(img => { img.style.width = width + "px"; });
}
function setupViewer() {
  const close = () => { $("viewer").hidden = true; };
  const zoom = d => { viewer.zoom = d === 0 ? 0 : Math.max(-2, Math.min(8, viewer.zoom + d)); sizeViewer(); };
  $("v-close").addEventListener("click", close);
  $("v-prev").addEventListener("click", () => openViewer(viewer.ident, viewer.i - 1));
  $("v-next").addEventListener("click", () => openViewer(viewer.ident, viewer.i + 1));
  $("v-list").addEventListener("change", e => openViewer(viewer.ident, +e.target.value));
  $("v-in").addEventListener("click", () => zoom(1));
  $("v-out").addEventListener("click", () => zoom(-1));
  $("v-fit").addEventListener("click", () => zoom(0));
  window.addEventListener("resize", () => { if (!$("viewer").hidden) sizeViewer(); });
  document.addEventListener("keydown", e => {
    if ($("viewer").hidden || e.target.tagName === "SELECT") return;
    if (e.key === "Escape") close();
    else if (e.key === "ArrowLeft") openViewer(viewer.ident, viewer.i - 1);
    else if (e.key === "ArrowRight") openViewer(viewer.ident, viewer.i + 1);
    else if (e.key === "+" || e.key === "=") zoom(1);
    else if (e.key === "-") zoom(-1);
    else if (e.key === "0") zoom(0);
  });
}

/* ---------- state ---------- */

function encodeRoute() {
  const r = route.map(w => w.k === "USR" ? `U@${w.x.toFixed(5)},${w.y.toFixed(5)}` : `${w.k}:${w.id}`).join(";");
  const alts = route.map(w => w.alt ?? "").join(",");
  return `r=${encodeURIComponent(r)}&a=${alts}&n=${encodeURIComponent($("route-name").value)}`;
}
function decodeRoute(text) {
  const params = new URLSearchParams(text);
  const r = params.get("r"), a = (params.get("a") || "").split(",");
  route = [];
  if (r) for (const token of r.split(";")) {
    if (token.startsWith("U@")) {
      const [x, y] = token.slice(2).split(",").map(Number);
      if (isFinite(x) && isFinite(y)) route.push({k: "USR", id: "", name: "", x, y, alt: null});
    } else {
      const f = findFeature(token);
      if (f) route.push(waypointFrom(f));
    }
  }
  route.forEach((w, i) => { if (a[i]) w.alt = +a[i]; });
  if (params.get("n") != null) $("route-name").value = params.get("n");
}
function load(key, fallback) {
  try { return JSON.parse(localStorage.getItem(STORE + ":" + key)) ?? fallback; } catch { return fallback; }
}
function store(key, value) {
  try { localStorage.setItem(STORE + ":" + key, JSON.stringify(value)); } catch { /* private mode */ }
}
const SETTINGS = {acName: "ac-name", acType: "ac-type", tas: "ac-tas", burn: "ac-burn", climb: "ac-climb", fuel: "ac-fuel",
  windDir: "wind-dir", windKt: "wind-kt", qnh: "qnh", defAlt: "def-alt", taxi: "fuel-taxi", cont: "fuel-cont", res: "fuel-res", depTime: "dep-time"};
function setupSettings() {
  const saved = load("settings", {});
  for (const [key, id] of Object.entries(SETTINGS)) {
    if (saved[key] != null) $(id).value = saved[key];
    settings[key] = $(id).value;
    $(id).addEventListener("input", () => { settings[key] = $(id).value; store("settings", settings); refresh(); });
  }
}
function persist() {
  store("current", encodeRoute());
}
function toast(text) {
  const t = document.createElement("div");
  t.className = "toast";
  t.textContent = text;
  Object.assign(t.style, {position: "fixed", bottom: "180px", left: "50%", transform: "translateX(-50%)", background: "#1d2d6e", color: "#fff", padding: ".4rem .9rem", borderRadius: "6px", zIndex: 2000});
  document.body.append(t);
  setTimeout(() => t.remove(), 1800);
}

function refresh() {
  const ls = legs();
  drawRoute();
  drawList();
  drawPlog(ls);
  drawBrief(ls);
  drawProfile(ls);
  printSheet(ls);
  persist();
}

function setupTabs() {
  document.querySelectorAll(".panel .tabs button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll(".panel .tabs button").forEach(x => x.classList.toggle("on", x === b));
    document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.dataset.pane === b.dataset.tab));
    document.body.dataset.tab = b.dataset.tab;
    map.invalidateSize();
  }));
  $("print").addEventListener("click", () => { printSheet(legs()); window.print(); });
  window.addEventListener("resize", () => drawProfile(legs()));
}

async function start() {
  nav = await (await fetch("navdata.json")).json();
  $("preview-banner").hidden = !nav.preview;
  buildFeatures();
  setupSettings();
  setupMap();
  setupSearch();
  setupList();
  setupTabs();
  setupAerodromes();
  drawSaved();
  applyHash();
  window.addEventListener("hashchange", () => { applyHash(); fitRoute(); });
  fitRoute();
  loadTerrain();
}

function applyHash() {
  const hash = location.hash.slice(1);
  const params = new URLSearchParams(hash);
  if (params.get("r")) decodeRoute(hash);
  else {
    // #add=APT:BS (from the AIP) appends to the route in progress.
    decodeRoute(load("current", ""));
    const f = params.get("add") && findFeature(params.get("add"));
    if (f && !(route.length && route.at(-1).k === f.k && route.at(-1).id === f.id)) route.push(waypointFrom(f));
  }
  if (hash) history.replaceState(null, "", location.pathname);
  refresh();
}

function fitRoute() {
  if (route.length > 1) map.fitBounds(L.latLngBounds(route.map(w => toLatLng(w.x, w.y))).pad(.2));
  else if (route.length === 1) map.setView(toLatLng(route[0].x, route[0].y), nav.layers.vfr.max_zoom - 2);
}

start();
