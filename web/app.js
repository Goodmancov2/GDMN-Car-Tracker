"use strict";
const $ = id => document.getElementById(id);
const LINK = { "4g": ["4G", "#74c7ff"], lorawan: ["LoRaWAN", "#ffc24d"], wifi: ["WiFi", "#c3a6ff"] };
const MODE = { driving: ["Driving", "#7fdc8a", 120], parked: ["Parked", "#8f8f8f", 11000],
  parked_low: ["Parked, low battery", "#8f8f8f", 44000], alert: ["Alert", "#ff6a5c", 2700], lost: ["Lost", "#ff9d4d", 5400] }; // name, colour, longest normal gap
const PLAY = "M3 1l11 7-11 7z", PAUSE = "M3 2h4v12H3zM9 2h4v12H9z";

const map = L.map("map", { zoomControl: false, zoomAnimation: !matchMedia("(prefers-reduced-motion: reduce)").matches }).setView([54, -2.5], 6);
L.control.zoom({ position: "topright" }).addTo(map);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);
const route = L.layerGroup().addTo(map);

let latest, rows = [], drives = [], range = 86400, end = 0; // rows run oldest to newest
let head = null, losing;       // time being viewed, or null for live
let follow = true, marker, ghost, timer, player, confirming, request = 0;

const now = () => Date.now() / 1000;
const mph = kmh => `${Math.round(kmh * 0.621371)} mph`;
const clock = t => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const day = t => new Date(t * 1000).toDateString() === new Date().toDateString() ? "Today"
  : new Date(t * 1000).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
const good = r => r.fix && !r.untrusted;

function span(s) {
  s = Math.max(0, Math.round(s));
  const [n, unit] = s < 60 ? [s, "second"] : s < 3600 ? [Math.floor(s / 60), "minute"]
    : s < 172800 ? [Math.floor(s / 3600), "hour"] : [Math.floor(s / 86400), "day"];
  return `${n} ${unit}${n === 1 ? "" : "s"}`;
}

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} :
    { method: "POST", headers: { "X-Requested-By": "tracker" }, body: JSON.stringify(body) });
  if (r.status === 401 && path !== "/v1/login") { showLogin(); throw new Error("signed out"); }
  return r;
}

function showLogin() {
  clearTimeout(timer); pause(); request++;
  route.clearLayers();
  for (const m of [marker, ghost]) if (m) m.remove();
  marker = ghost = latest = null; rows = []; drives = []; head = null; follow = true;
  $("list").replaceChildren();
  document.title = "Car tracker";
  $("app").hidden = true; $("login").hidden = false; $("password").focus();
}

function showApp() {
  $("login").hidden = true;
  if ($("app").hidden) { $("app").hidden = false; map.invalidateSize(); }
}

/* Status */

function headline(r) {
  if (r.mode === "alert") return r.tamper ? "Tracker tampered with" : !r.car_power ? "Car power cut" : "Moved with the ignition off";
  if (r.silent) return "Tracker has gone quiet";
  if (r.mode === "lost") return r.speed_kmh > 5 ? `Lost, moving at ${mph(r.speed_kmh)}` : "Lost, not moving";
  if (r.mode === "driving") return `Driving at ${mph(r.speed_kmh)}`;
  let since = r.time;
  for (let i = rows.length - 1; i >= 0 && rows[i].mode.startsWith("parked"); i--) since = rows[i].time;
  return now() - since > 60 ? `Parked for ${span(now() - since)}` : "Just parked";
}

function battery(id, v, digits, [level, words]) {
  $(id + "-v").textContent = v === null ? "No reading" : `${v.toFixed(digits)} V`;
  $(id + "-s").textContent = words;
  $(id + "-v").parentElement.className = level;
}

function drawStatus() {
  const r = latest, t = r.trusted, warn = [];
  $("status").className = r.mode === "alert" ? "alert" : r.silent ? "" : r.mode;
  $("headline").textContent = headline(r);
  document.title = headline(r);
  $("heard").textContent = `Last report ${span(now() - r.last_heard)} ago on ${LINK[r.link][0]}`;
  if (r.mode === "alert" && r.silent) warn.push("The tracker has also stopped reporting.");
  if (r.untrusted) warn.push("GPS looks wrong. Showing the last position that made sense.");
  else if (!r.fix) warn.push(t ? "No GPS signal. Showing the last known position." : "No GPS position yet.");
  if (r.lost_wanted && r.mode !== "lost") warn.push("Lost mode is waiting for the tracker. It checks in about once an hour when parked, less often on a low battery.");
  if (!r.lost_wanted && r.mode === "lost") warn.push("Lost mode turns off at the next report.");
  if (r.mode === "parked_low") warn.push("Tracker battery is low, so it reports less often.");
  $("warning").textContent = warn.join(" "); $("warning").hidden = !warn.length;

  $("directions").hidden = $("copy").hidden = !t;
  if (t) $("directions").href = `https://www.google.com/maps/dir/?api=1&destination=${t.lat},${t.lon}`;
  $("clear").hidden = r.mode !== "alert";
  $("clear").disabled = r.clear_pending;
  if (r.clear_pending) $("clear").textContent = "Clears at the next report";
  else if (!confirming) $("clear").textContent = "Clear alert";

  if (!losing) $("lost").textContent = r.lost_wanted ? "Turn off lost mode" : "Car is lost";
  $("lost").setAttribute("aria-pressed", String(r.lost_wanted));

  battery("car", r.car_v, 1, r.car_v === null ? ["", "Not connected"] : r.car_v >= 13.2 ? ["", "Charging"] : r.car_v >= 12.4 ? ["", "Healthy"]
    : r.car_v >= 12.2 ? ["low", "Getting low"] : ["bad", "Low, may not start"]);
  const pct = r.cell_pct;
  battery("cell", r.cell_v, 2, pct ? [pct >= 30 ? "" : pct >= 20 ? "low" : "bad", `${pct}%${r.charging ? ", charging" : ""}`]
    : r.charging ? ["", "Charging"] : r.cell_v >= 3.2 ? ["", "Healthy"]
    : r.cell_v >= 3.1 ? ["low", "Getting low"] : ["bad", "Low"]);
}

/* Drives */

function findDrives() {
  const out = [];
  let d = null, last = null;
  for (const r of rows) {
    if (r.mode !== "driving" || (last && r.time - last.time > 600)) d = null;
    if (r.mode === "driving") {
      if (!d) out.push(d = { from: r.time, to: r.time, metres: 0, at: null });
      d.to = r.time;
      if (good(r)) { const p = L.latLng(r.lat, r.lon); if (d.at) d.metres += d.at.distanceTo(p); d.at = p; }
    }
    last = r;
  }
  return out;
}

function drawDrives() {
  $("nodrives").hidden = drives.length > 0;
  $("nodrives").textContent = range < 2592000 ? "None in this time range. Try a longer one below." : "None in the last 30 days.";
  const focused = document.activeElement.dataset ? document.activeElement.dataset.from : null;
  $("list").replaceChildren(...drives.slice().reverse().map(d => {
    const li = document.createElement("li"), b = document.createElement("button");
    for (const text of [`${day(d.from)}, ${clock(d.from)} to ${clock(d.to)}`, `${(d.metres / 1609.34).toFixed(1)} mi`]) {
      const s = document.createElement("span"); s.textContent = text; b.append(s);
    }
    b.dataset.from = d.from;
    b.addEventListener("click", () => openDrive(d));
    li.append(b);
    return li;
  }));
  markDrive();
  const again = focused && $("list").querySelector(`[data-from="${focused}"]`);
  if (again) again.focus({ preventScroll: true });
}

function markDrive() {
  for (const b of $("list").querySelectorAll("button")) {
    const d = drives.find(d => d.from === Number(b.dataset.from));
    b.setAttribute("aria-current", String(head !== null && head >= d.from && head <= d.to));
  }
}

function openDrive(d) {
  pause(); setHead(d.from);
  const pts = rows.filter(r => r.time >= d.from && r.time <= d.to && good(r)).map(r => [r.lat, r.lon]);
  if (pts.length) { follow = false; map.fitBounds(pts, { padding: [30, 30], maxZoom: 16 }); $("centre").hidden = false; }
}

/* Map */

function drawMap() {
  route.clearLayers();
  const pts = rows.filter(good);
  let line = null, style = "";
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i], lost = b.time - a.time > 600, key = b.mode + lost;
    if (!line || key !== style) {
      line = L.polyline([[a.lat, a.lon]], { color: MODE[b.mode][1], weight: 5, interactive: false,
        lineCap: "butt", lineJoin: "miter", dashArray: lost ? "3 9" : null }).addTo(route);
      style = key;
    }
    line.addLatLng([b.lat, b.lon]);
  }
  const t = latest.trusted;
  if (!t) return;
  const kind = latest.mode === "alert" ? "alert" : latest.silent ? "old" : latest.mode;
  const icon = L.divIcon({ className: `car ${kind}`, iconSize: [22, 22] });
  if (marker) marker.setLatLng([t.lat, t.lon]).setIcon(icon);
  else marker = L.marker([t.lat, t.lon], { icon, alt: "Car", keyboard: false, interactive: false }).addTo(map);
  if (follow && head === null) map.setView([t.lat, t.lon], Math.max(map.getZoom(), 15));
}

/* Timeline */

const rowAt = t => { let a = null; for (const r of rows) { if (r.time > t) break; a = r; } return a; };

function setHead(t) {
  head = t;
  $("live").setAttribute("aria-pressed", String(t === null));
  $("scrub").value = t === null ? 1000 : 1000 * (1 - (end - t) / range);
  drawHead();
}

function drawHead() {
  const r = head === null ? null : rowAt(head);
  let text = rows.length ? "Drag the timeline to look back" : "No reports in this time range";
  if (head !== null) text = !r ? `${day(head)}, ${clock(head)}: no reports yet`
    : `${day(head)}, ${clock(head)}: ${head - r.time > MODE[r.mode][2] ? "no contact" : r.mode === "driving" ? mph(r.speed_kmh) : MODE[r.mode][0].toLowerCase()} on ${LINK[r.link][0]}`
      .replace(/no contact on .*/, "no contact");
  $("readout").textContent = text;
  $("scrub").setAttribute("aria-valuetext", head === null ? "Live" : text);
  let p = null;
  if (r) for (const x of rows) { if (x.time > head) break; if (good(x)) p = x; }
  if (!p) { if (ghost) { ghost.remove(); ghost = null; } }
  else {
    if (!ghost) ghost = L.marker([p.lat, p.lon], { icon: L.divIcon({ className: "ghost", iconSize: [16, 16] }), zIndexOffset: 1000, interactive: false, keyboard: false }).addTo(map);
    ghost.setLatLng([p.lat, p.lon]);
    if (!map.getBounds().pad(-.1).contains([p.lat, p.lon])) { follow = false; $("centre").hidden = false; map.panTo([p.lat, p.lon]); }
  }
  markDrive(); drawLanes();
}

function drawLanes() {
  const c = $("canvas"), w = c.clientWidth, h = 78, lane = 26, dpr = devicePixelRatio || 1;
  c.width = w * dpr; c.height = h * dpr;
  const g = c.getContext("2d"), X = t => w * (1 - (end - t) / range);
  g.scale(dpr, dpr);
  g.fillStyle = "#2b2b2b";
  for (let i = 1; i < 6; i++) g.fillRect(Math.round(w * i / 6), 0, 1, h);

  const clips = (y, key, look) => { // merge neighbouring reports into one block
    let s = null;
    const flush = () => {
      if (!s) return;
      const [name, colour] = look[s.k], x = Math.max(0, X(s.a)), width = Math.max(3, X(s.b) - x - 1);
      g.fillStyle = colour; g.fillRect(x, y + 2, width, lane - 4);
      g.font = "600 15px Afacad, sans-serif"; g.textBaseline = "middle";
      if (g.measureText(name).width + 12 < width) { g.fillStyle = "#000"; g.fillText(name, x + 6, y + lane / 2 + 1); }
    };
    rows.forEach((r, i) => {
      const stop = Math.min(i + 1 < rows.length ? rows[i + 1].time : end, r.time + MODE[r.mode][2]);
      if (s && s.k === r[key] && r.time - s.b < 1) s.b = stop;
      else { flush(); s = { k: r[key], a: r.time, b: stop }; }
    });
    flush();
  };
  clips(0, "mode", MODE);
  clips(lane, "link", LINK);

  const wired = rows.some(r => r.car_v !== null), volt = r => wired ? r.car_v : r.cell_v; // no car reading: show the tracker's battery
  const [low, high, cutoff] = wired ? [11.6, 14.8, 12.2] : [3, 4.3, 3.3];
  const Y = v => h - 3 - (Math.min(high, Math.max(low, v)) - low) / (high - low) * (lane - 6);
  g.fillStyle = "#7a3a34"; g.fillRect(0, Math.round(Y(cutoff)), w, 1);
  g.strokeStyle = "#f4f4f4"; g.lineWidth = 1.5; g.beginPath();
  const volts = rows.filter(r => volt(r) !== null);
  volts.forEach((r, i) => { const x = X(r.time), y = Y(volt(r)); if (i) { g.lineTo(x, Y(volt(volts[i - 1]))); g.lineTo(x, y); } else g.moveTo(x, y); });
  if (volts.length) g.lineTo(w, Y(volt(volts[volts.length - 1])));
  g.stroke();

  if (head !== null) { const x = Math.min(w - 2, Math.max(0, X(head) - 1)); g.fillStyle = "#000"; g.fillRect(x - 1, 0, 4, h); g.fillStyle = "#fff"; g.fillRect(x, 0, 2, h); }
}

function pause() {
  clearInterval(player); player = null;
  $("play").setAttribute("aria-label", "Play route"); $("playicon").setAttribute("d", PLAY);
}

function play() {
  if (player) return pause();
  const pts = rows.filter(good);
  if (!pts.length) return;
  let i = head === null ? 0 : pts.findIndex(r => r.time > head);
  if (i < 0) i = 0;
  $("play").setAttribute("aria-label", "Pause"); $("playicon").setAttribute("d", PAUSE);
  const every = Math.min(200, Math.max(30, 15000 / pts.length)); // whole range in about 15 seconds
  setHead(pts[i].time);
  player = setInterval(() => { if (++i >= pts.length) pause(); else setHead(pts[i].time); }, every);
}

function jump(way) {
  const at = head === null ? Infinity : head;
  const d = way < 0 ? drives.filter(d => d.from < at - 1).pop() : drives.find(d => d.from > at + 1);
  if (d) openDrive(d); else if (way > 0) goLive();
}

function goLive() { pause(); follow = true; $("centre").hidden = true; setHead(null); if (latest) drawMap(); }

/* Data */

async function refresh() {
  clearTimeout(timer);
  const mine = ++request;
  try {
    const to = now();
    const [a, b] = await Promise.all([api("/v1/latest"), api(`/v1/history?limit=5000&since=${Math.floor(to - range)}`)]);
    if (a.status !== 404 && !(a.ok && b.ok)) throw new Error("server");
    const next = a.status === 404 ? null : await a.json(), list = a.status === 404 ? [] : await b.json();
    if (mine !== request) return;
    showApp();
    if (!next) {
      $("headline").textContent = "Waiting for the first report";
      $("heard").textContent = "The car shows up here once the tracker connects.";
      $("warning").hidden = true;
      $("actions").hidden = $("stats").hidden = true;
    } else $("actions").hidden = $("stats").hidden = false;
    latest = next; end = to;
    rows = list.reverse().sort((p, q) => p.time - q.time);
    drives = findDrives();
    if (head !== null && head < end - range) { pause(); head = null; }
    if (latest) { drawStatus(); drawMap(); }
    drawDrives(); setHead(head);
  } catch (e) {
    if (e.message === "signed out" || mine !== request) return;
    showApp();
    if (!latest) { $("headline").textContent = "Can't reach the server"; $("actions").hidden = $("stats").hidden = true; }
    $("warning").textContent = latest ? "Can't reach the server, so this may be out of date. Retrying." : "Check your connection. Retrying.";
    $("warning").hidden = false;
  }
  timer = setTimeout(refresh, latest && latest.mode === "lost" ? 5000 : 15000);
}

$("login").addEventListener("submit", async e => {
  e.preventDefault();
  $("login-error").textContent = "";
  try {
    const r = await api("/v1/login", { password: $("password").value });
    if (r.ok) { $("password").value = ""; return refresh(); }
    $("login-error").textContent = r.status === 429 ? "Too many attempts. Wait a minute and try again." : "Wrong password.";
  } catch { $("login-error").textContent = "Can't reach the server. Check your connection."; }
});
$("clear").addEventListener("click", async () => {
  if (!confirming) { // second tap within five seconds confirms
    $("clear").textContent = "Tap again to clear";
    confirming = setTimeout(() => { confirming = null; if (latest) drawStatus(); }, 5000);
    return;
  }
  clearTimeout(confirming); confirming = null;
  try {
    const r = await api("/v1/clear-alert", {});
    if (!r.ok) throw new Error("server");
    latest.clear_pending = true; drawStatus();
  } catch (e) { if (e.message !== "signed out") $("clear").textContent = "Didn't clear. Try again"; }
});
$("lost").addEventListener("click", async () => {
  const on = !latest.lost_wanted;
  if (!losing) {
    $("lost").textContent = on ? "Tap again to track it" : "Tap again to turn off";
    losing = setTimeout(() => { losing = null; if (latest) drawStatus(); }, 5000);
    return;
  }
  clearTimeout(losing); losing = null;
  try {
    const r = await api("/v1/lost", { on });
    if (!r.ok) throw new Error("server");
    latest.lost_wanted = on; drawStatus();
  } catch (e) { if (e.message !== "signed out") $("lost").textContent = "Didn't change. Try again"; }
});
$("copy").addEventListener("click", async () => {
  const t = latest.trusted;
  try { await navigator.clipboard.writeText(`${t.lat.toFixed(6)}, ${t.lon.toFixed(6)}`); $("copy").textContent = "Copied"; }
  catch { $("copy").textContent = "Couldn't copy"; }
  setTimeout(() => { $("copy").textContent = "Copy location"; }, 2000);
});
$("logout").addEventListener("click", async () => {
  try { const r = await api("/v1/logout", {}); if (r.ok) showLogin(); } catch { $("logout").textContent = "Didn't sign out. Try again"; }
});
$("ranges").addEventListener("click", e => {
  if (!e.target.dataset.s) return;
  range = Number(e.target.dataset.s);
  for (const b of $("ranges").children) b.setAttribute("aria-pressed", String(b === e.target));
  pause(); head = null; refresh();
});
$("scrub").addEventListener("input", () => {
  pause();
  const v = Number($("scrub").value);
  if (v >= 1000) goLive(); else setHead(end - range * (1 - v / 1000));
});
$("prev").addEventListener("click", () => jump(-1));
$("next").addEventListener("click", () => jump(1));
$("play").addEventListener("click", play);
$("live").addEventListener("click", goLive);
$("centre").addEventListener("click", goLive);
map.on("dragstart", () => { follow = false; $("centre").hidden = !latest || !latest.trusted; });
addEventListener("resize", () => { map.invalidateSize(); if (!$("app").hidden) drawLanes(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("app").hidden) refresh(); });
document.fonts.load("600 15px Afacad").then(() => { if (!$("app").hidden) drawLanes(); });
refresh();
