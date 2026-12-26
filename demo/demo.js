"use strict";
// Stands in for the server and the car, so the real web app runs with made-up drives.
{
  L.Map.mergeOptions({ minZoom: 12, maxZoom: 17 });
  const loading = {}; // one picture of the area for each zoom level
  const sheet = z => loading[z] ||= new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = `map-${z}.png`; });
  L.tileLayer = (url, o) => {
    const layer = L.gridLayer({ ...o, minNativeZoom: 13, maxNativeZoom: 15, maxZoom: 17 });
    layer.createTile = ({ x, y, z }, done) => {
      const c = document.createElement("canvas"), [x0, y0] = CORNERS[z];
      c.width = c.height = 256;
      sheet(z).then(i => { c.getContext("2d").drawImage(i, (x0 - x) * 256, (y0 - y) * 256); done(null, c); }, () => done(null, c));
      return c;
    };
    return layer;
  };

  const t0 = Math.floor(Date.now() / 1000), H = 3600, now = () => Math.floor(Date.now() / 1000);
  let scene = "parked", from = t0, lost = null, clear = false; // lost: {on, at}
  const road = f => [51.5007 + .034 * f + .004 * Math.sin(f * 9), -.1246 + .045 * f + .005 * Math.sin(f * 14)];
  const report = (time, mode, [lat, lon], speed_kmh, cell_pct, link = "4g") => ({ time, received: time, link, mode, lat, lon, speed_kmh, cell_pct,
    cell_v: 3.3 + cell_pct * .0085, charging: mode === "driving", car_v: null, car_power: true, fix: true, untrusted: false, tamper: false });

  const past = [];
  const drive = (start, minutes, back) => {
    for (let i = 0, n = minutes * 4; i <= n; i++) {
      const f = back ? 1 - i / n : i / n;
      past.push(report(start + i * 15, "driving", road(f), Math.round(32 + 14 * Math.sin(i / 3)), 88, f > .4 && f < .6 ? "lorawan" : "4g"));
    }
  };
  const park = (start, end, f) => { for (let t = start; t < end; t += H) past.push(report(t, "parked", road(f), 0, 86)); };
  for (let d = 6; d >= 0; d--) {
    const day = t0 - d * 24 * H;
    drive(day - 20 * H, 14); park(day - 20 * H + 855, day - 11 * H, 1);
    drive(day - 11 * H, 17, true); park(day - 11 * H + 1035, day - 5 * H, 0);
    drive(day - 5 * H, 12); park(day - 5 * H + 735, d ? day - 4 * H : t0 - 300, 1);
  }

  const swing = s => 1 - Math.abs((s / 1200) % 2 - (Math.floor(s / 1200) % 2 ? 2 : 0)); // there and back, 20 minutes each way
  function rows() {
    const t = now(), out = past.slice(), tracked = lost && t - lost.at >= 6 ? lost.on : lost ? !lost.on : false;
    const until = lost ? lost.on ? tracked ? lost.at + 6 : t : lost.at + 6 : t;
    if (scene === "driving") for (let s = from - 480; s <= until; s += 15) out.push(report(s, "driving", road(swing(s - from + 480)), 40, 90));
    if (scene === "alert") for (let s = from - 300; s <= until; s += 30) out.push(report(s, "alert", road(1 - (s - from + 300) / 2400), 30, 84));
    if (tracked) {
      const start = lost.on ? lost.at + 6 : lost.from;
      for (let s = start; s <= t; s += 5) out.push(report(s, "lost", road(1 - .15 * (scene === "alert") - Math.min(.7, (s - start) / 900)), 34, 82));
    }
    return out;
  }

  const json = body => new Response(JSON.stringify(body), { status: 200 });
  window.fetch = async (path, o) => {
    if (path === "/v1/lost") {
      const { on } = JSON.parse(o.body);
      lost = { on, at: now(), from: lost ? lost.at + 6 : now() };
      setTimeout(() => { if (!on) { scene = "parked"; lost = null; mark(); } refresh(); }, 6500); // the tracker's next check-in
      return json({ ok: true });
    }
    if (path === "/v1/clear-alert") {
      clear = true;
      setTimeout(() => { if (clear) set("parked"); }, 6500);
      return json({ ok: true });
    }
    const all = rows();
    if (path.startsWith("/v1/history")) {
      const since = Number(new URLSearchParams(path.split("?")[1]).get("since"));
      return json(all.filter(r => r.time >= since).reverse());
    }
    const r = all[all.length - 1];
    return json({ ...r, silent: false, last_heard: r.time, clear_pending: clear, lost_wanted: !!(lost && lost.on), trusted: { lat: r.lat, lon: r.lon, time: r.time, link: r.link } });
  };

  const bar = document.createElement("div");
  bar.id = "demo";
  bar.innerHTML = `<span>Demo data</span><div class="group" role="group" aria-label="What the car is doing">${
    [["parked", "Parked"], ["driving", "Driving"], ["alert", "Stolen"]].map(([k, n]) => `<button data-k="${k}">${n}</button>`).join("")}</div>`;
  document.body.prepend(bar);
  const mark = () => { for (const b of bar.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.k === scene)); };
  const set = k => { scene = k; from = now(); lost = null; clear = false; mark();
    pause(); head = null; follow = true; $("centre").hidden = true; $("side").scrollTop = 0; refresh(); };
  bar.addEventListener("click", e => { if (e.target.dataset.k) set(e.target.dataset.k); });
  mark();
}
