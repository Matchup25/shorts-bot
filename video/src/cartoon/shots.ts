/* eslint-disable */
// @ts-nocheck
// Puts a shot together from its description (bot/cartoon.py writes it): place, people, things, words. Every element
// has its own zone on the screen (badge and words on top, bubble, air, people, captions), so nothing can cover the rest.
import { geoMercator, geoPath } from "d3-geo";
import { S, K, W, PI, sin, cos, clamp, lerp, pr, eo, eio, back, pop, rnd, hash, g, at, sh, el, rr, pl, ln, tx, tw, fit, box, bg, full, fr, cam, shadow, shade, sprite, rays, confetti, lg } from "./core";
import { person, frog, SKIN, HAIRC, HAIR, COSTUME } from "./people";
import "./own";
import { PLACE, drawPlace, rain, mood } from "./places";
import { COUNTRIES, findCountry } from "../weekly/geo";

const PAIRS = { orange: ["#ffb347", "#ffc56b"], blue: ["#4cc0e8", "#6fd2f2"], purple: ["#7a5cc9", "#9476dc"], red: ["#f0604d", "#ff8066"], green: ["#4fbf6a", "#70d488"], yellow: ["#ffd23f", "#ffe07a"], pink: ["#ff86a8", "#ffa5bf"], navy: ["#26356b", "#33468a"], teal: ["#2fb0a6", "#50c8be"], dark: ["#2a2438", "#3a3250"] };
const pair = (k) => PAIRS[k] || PAIRS.orange;
const FEET = 1610;
const POSX = { left: 0, center: 1, middle: 1, right: 2 };
const ZERO = ["space", "orbit"], SUIT = ["space", "orbit", "moon", "mars"];

/* ---- one thing (library drawing) with its motion ---- */
const thing = (o, x, y, size, u, len) => {
  const a = o.at0 || 0, v = u - a; if (v < 0) return;
  const m = o.motion || "pop", flip = !!o.flip; let k = 1, dx = 0, dy = 0, r = 0;
  const idle = sin(u * 3.1 + x) * 0.03;
  if (m === "pop") k = pop(v, 0); else if (m === "slam") { const p = pr(v, 0, 0.16); dy = -1500 * (1 - p * p); r = (1 - p) * 0.3; } else if (m === "left") dx = -1200 * (1 - eo(pr(v, 0, 0.5))); else if (m === "right") dx = 1200 * (1 - eo(pr(v, 0, 0.5)));
  else if (m === "cross") dx = lerp(-1150, 1150, pr(v, 0, Math.max(1, len - a))) * (flip ? -1 : 1); else if (m === "float") { k = pop(v, 0); dy = sin(u * 2.2 + x) * 26; } else if (m === "spin") { k = pop(v, 0); r = u * 3; } else if (m === "shake") { k = pop(v, 0); dx = sin(u * 60) * 9; } else if (m === "grow") k = lerp(0.35, 1.12, eo(pr(v, 0, Math.max(0.8, len - a)))); else if (m === "shrink") k = lerp(1.15, 0.3, eo(pr(v, 0, Math.max(0.8, len - a)))); else if (m === "bounce") { k = pop(v, 0); dy = -Math.abs(sin(u * 6)) * 60; } else if (m === "rise") dy = lerp(900, 0, eo(pr(v, 0, 0.8))); else if (m === "flyaway") dy = -1700 * Math.pow(pr(v, 0.35, 1.1), 2); else if (m === "pulse") k = pop(v, 0) * (1 + 0.07 * sin(u * 8)); else if (m === "swing") { k = pop(v, 0); r = sin(u * 4) * 0.2; }
  const spinning = m === "spin";
  at(x + dx, y + dy, k, spinning ? 0 : r + idle, () => {
    if (spinning) at(0, -size / 2, 1, r, () => sprite(o.name, 0, size / 2, size, flip)); else sprite(o.name, 0, 0, size, flip);
    if (o.label) { const z = 58, w = Math.min(420, tw(o.label.toUpperCase(), z) + 50); rr(-w / 2, -size - 92, w, 78, 16, "#fff", 9); fit(o.label.toUpperCase(), 0, -size - 51, z, w - 30, K); }
  });
};
const heldItem = (name) => (name ? () => sprite(name, 0, 82, 190) : null);

/** Row of people and ground things, left to right, centred and scaled to fit. */
const row = (shot, cast, u, len, o: any = {}) => {
  const ppl = (shot.people || []).map((p, i) => ({ ...cast[p.id], ...p, kind: "p", ord: (POSX[p.at] ?? (i ? 2 : 1)) + i * 0.01 }));
  const things = (shot.things || []).filter((q) => (q.level || "ground") === "ground").flatMap((q, i) => Array.from({ length: Math.min(6, q.count || 1) }, (_, j) => ({ ...q, kind: "t", at0: (q.at0 || 0) + j * 0.12, ord: (POSX[q.at] ?? 2) + 0.3 + i * 0.01 + j * 0.001 })));
  const all = [...ppl, ...things].sort((a, b) => a.ord - b.ord);
  if (!all.length) return [];
  const TS = { S: 200, M: 300, L: 420, XL: 560 }, PS = { S: 0.72, M: 1, L: 1.15 };
  const FT = o.feet || FEET, wd = (q) => (q.kind === "p" ? (q.pose === "lie" ? 720 : 330) * (PS[q.size] || 1) * ({ child: 0.75, baby: 0.6 }[q.age] || 1) * (["cheer", "wave", "point", "shrug", "float", "show", "dance"].includes(q.pose) ? 1.15 : 1) : (TS[q.size] || 300) * (q.count > 1 ? 0.8 : 1) * 0.95);
  const total = all.reduce((a, q) => a + wd(q), 0), k = Math.min(o.max || 1.36, 1010 / total), place = PLACE[shot.place] || {}, fly = ZERO.includes(shot.place) || place.water && shot.place === "underwater" || shot.place === "spacestation";
  const spare = Math.max(0, 1010 - total * k), gap = all.length > 1 ? Math.min(90, spare / (all.length + 1)) : 0; let x = 540 - (total * k + gap * (all.length - 1)) / 2;
  if (all.length === 1 && all[0].ord < 0.5) x = 90; if (all.length === 1 && all[0].ord >= 1.9) x = 990 - total * k;
  const out = [];
  all.forEach((q, i) => {
    const w = wd(q) * k, cx = x + w / 2; x += w + gap;
    if (q.kind === "t") { if (!o.feet) shadow(cx, FEET + 6, w * 0.36); thing(q, cx, FT + 8, (TS[q.size] || 300) * k * (q.count > 1 ? 0.8 : 1), u, len); return; }
    let pose = q.pose, cost = q.costume; if (fly && ["stand", "walk", "run", undefined].includes(pose)) pose = "float"; if (SUIT.includes(shot.place) && !["robot", "ghost", "angel", "superhero"].includes(cost)) cost = "astronaut"; if (shot.place === "underwater" && !["diver", "astronaut", "swimwear"].includes(cost)) cost = "diver";
    const s = k * (PS[q.size] || 1), up = fly ? 60 : 0; let px = cx, py = FEET - up;
    const en = q.enter; if (en === "left") px -= 900 * (1 - eo(pr(u, 0, 0.6))); if (en === "right") px += 900 * (1 - eo(pr(u, 0, 0.6))); if (en === "drop") py -= 1700 * (1 - Math.pow(pr(u, 0, 0.22), 2)); if (en === "run" ) px = lerp(-250, 1330, pr(u, 0, len));
    const facing = q.flip ?? (all.length > 1 && i === all.length - 1 && ["point", "talk", "push", "throw"].includes(q.pose));
    person(px, py, s * (en === "pop" ? pop(u, 0) : 1), { ...q, pose, costume: cost, flip: facing, item: heldItem(q.item), noShadow: fly }, S.t);
    const kid = { child: 0.72, baby: 0.5, teen: 0.9 }[q.age] || 1; out.push({ x: px, top: py - 640 * s * kid - (q.hat || COSTUME[cost]?.h ? 60 : 0), q });
  });
  return out;
};
const air = (shot, u, len) => {
  const list = (shot.things || []).filter((q) => q.level === "air"); if (!list.length) return;
  const TS = { S: 170, M: 240, L: 330, XL: 420 };
  const all = list.flatMap((q) => Array.from({ length: Math.min(6, q.count || 1) }, (_, j) => ({ ...q, at0: (q.at0 || 0) + j * 0.1 })));
  const n = all.length, slot = 980 / n;
  all.forEach((q, i) => { const busy = (shot.people || []).length > 0, z = Math.min(busy ? 250 : 420, TS[q.size] || 240, slot * 0.92); thing({ ...q, label: n > 1 && i === 0 ? "" : q.label, motion: q.motion || "float" }, 50 + slot * (n === 1 && busy ? { left: 0.22, right: 0.8 }[q.at] ?? 0.72 : i + 0.5), (busy ? 690 : 800) + (i % 2 ? 46 : 0), z, u, len); });
};
const falling = (shot, u) => { (shot.things || []).filter((q) => q.level === "rain").forEach((q) => { for (let i = 0; i < 16; i++) { const p = (u * 0.55 + i * 0.0625 * 1.0) % 1; at(((i * 233) % 1060) + 10, p * 2300 - 200, 1, u * 2 + i, () => sprite(q.name, 0, 60, 120)); } }); };

/* ---- words ---- */
const words = (w, u) => {
  if (!w || !w.value) return; const v = String(w.value).toUpperCase(), k = pop(u, w.at0 || 0.1); if (k <= 0) return;
  const f = { yellow: "#ffd23f", red: "#ff5d3c", green: "#38c172", blue: "#3f8fe0", white: "#fff", dark: "#2c2350" }[w.color] || "#ffd23f", cx = 690, cy = 275;
  if (w.style === "stamp") { at(cx, cy + 40, lerp(2.4, 1, eo(pr(u, w.at0 || 0.1, 0.18))), -0.13, () => { const c = w.color === "green" ? "#38a35f" : "#e2463f"; rr(-310, -92, 620, 184, 18, "rgba(255,255,255,.9)", 0); rr(-310, -92, 620, 184, 18, null, 17, c); box(v, 0, 0, 560, 160, 130, c); }); return; }
  at(cx, cy, k, w.style === "sign" ? 0 : 0.02 * sin(u * 4) - 0.02, () => { const big = v.length < 9; rr(-330, -112, 660, 232, 34, "rgba(0,0,0,.22)", 0); rr(-338, -124, 676, 232, 34, f, 12); box(v, 0, -8, 600, 196, big ? 170 : 124, "#fff", big ? 24 : 18); });
};
const bubble = (text, who, u) => {
  if (!text || !who) return; const k = pop(u, 0.08); if (k <= 0) return; const v = String(text).toUpperCase();
  const y = clamp(who.top - 170, 540, 760), x = clamp(who.x, 380, 700), tip = clamp(who.x, x - 220, x + 220);
  const w = clamp(tw(v, 78) + 90, 260, 660), h = v.length > 15 ? 210 : 140;
  at(x, y, k, 0.012 * sin(u * 5), () => { const t = clamp(tip - x, -w / 2 + 70, w / 2 - 70); pl([[t - 36, h / 2 - 10], [t + 6, h / 2 + 88], [t + 44, h / 2 - 10]], "#fff", 11); rr(-w / 2, -h / 2, w, h, 54, "#fff", 11); fr(t - 30, h / 2 - 16, 68, 16, "#fff"); box(v, 0, 0, w - 60, h - 30, 78, K); });
};
export const badge = (b, k) => {
  if (!b || !b.value) return; const v = String(b.value);
  at(190, 250, k, -0.04, () => { rr(-132, -96, 264, 228, 26, "rgba(0,0,0,.25)", 0); rr(-140, -108, 280, 228, 26, "#fffdf5", 10); sh((c) => c.roundRect(-140, -108, 280, 70, [26, 26, 0, 0]), "#ff5d3c", 10); fit(String(b.label || "").toUpperCase(), 0, -70, 54, 240, "#fff"); fit(v.toUpperCase(), 0, 26, v.length > 4 ? 84 : 122, 250, K); if (b.role) { rr(-158, 92, 316, 66, 18, "#2c2350", 9); fit(b.role.toUpperCase(), 0, 127, 46, 280, "#ffd23f"); } });
};
const extras = (sd, i) => { const r = rnd(sd + i * 17), f = r() > 0.5; const sk = ["light", "tan", "brown", "dark", "pale", "olive", "deep"], hc = ["black", "brown", "blonde", "ginger", "chestnut", "grey"], fh = ["bob", "long", "ponytail", "bun", "afro", "pigtails"], mh = ["short", "curly", "buzz", "spiky", "slick", "bald"]; return { id: "x" + i, sex: f ? "f" : "m", skin: sk[(r() * 7) | 0], hair: (f ? fh : mh)[(r() * 6) | 0], haircolor: hc[(r() * 6) | 0], costume: ["tshirt", "hoodie", "stripes", "shirt", "sweater", "blouse", "dress"][(r() * (f ? 7 : 5)) | 0], age: "adult", ph: r() * 10 }; };

/* ---- special shots ---- */
const mapShot = (m, u) => {
  const key = "map" + m.country + m.lat;
  const c = findCountry(m.country); const pj = geoMercator();
  let shape: any = c, mid = Number(m.lon) || 0;
  if (c && c.geometry.type === "MultiPolygon") { const bx = (p) => { let xs = p[0].map((q) => q[0]); if (Math.max(...xs) - Math.min(...xs) > 180) xs = xs.map((x) => (x < 0 ? x + 360 : x)); const ys = p[0].map((q) => q[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; }; const ps = c.geometry.coordinates, bs = ps.map(bx), sz = (b) => (b[2] - b[0]) * (b[3] - b[1]), B = bs.reduce((a, b) => (sz(b) > sz(a) ? b : a)), w = Math.max(4, (B[2] - B[0]) * 0.6), h = Math.max(4, (B[3] - B[1]) * 0.6); mid = (B[0] + B[2]) / 2; shape = { ...c, geometry: { type: "MultiPolygon", coordinates: ps.filter((_, i) => bs[i][2] > B[0] - w && bs[i][0] < B[2] + w && bs[i][3] > B[1] - h && bs[i][1] < B[3] + h) } }; }
  pj.rotate([-mid, 0]);
  if (shape) pj.fitExtent([[190, 560], [890, 1280]], shape); else pj.scale(500).center([0, m.lat || 0]).translate([540, 900]);
  if (pj.scale() > 5200) { pj.scale(5200); const q = pj([m.lon || 0, m.lat || 0]); const t = pj.translate(); pj.translate([t[0] + 540 - q[0], t[1] + 920 - q[1]]); }
  pj.clipExtent([[-150, -150], [1230, 2070]]);
  const z = lerp(0.72, 1, eio(pr(u, 0, 0.9)));
  cam(z, 540, 920, () => {
    full("#5bb8ea"); bg(key, () => { full("#5bb8ea"); const path = geoPath(pj, S.c); const r = rnd(3); for (let i = 0; i < 40; i++) { const x = r() * 1300 - 100, y = r() * 2100 - 100; sh((q) => { q.moveTo(x, y); q.quadraticCurveTo(x + 20, y - 14, x + 40, y); q.quadraticCurveTo(x + 60, y + 14, x + 80, y); }, null, 5, "#8fd2f5"); } COUNTRIES.features.forEach((f) => { if (f === c) return; S.c.beginPath(); path(f); S.c.fillStyle = "#e9dfb8"; S.c.fill(); S.c.lineWidth = 4; S.c.strokeStyle = "#b9a878"; S.c.stroke(); }); });
    if (c) { const path = geoPath(pj, S.c); S.c.save(); S.c.beginPath(); path(c); S.c.fillStyle = u % 0.8 < 0.4 || u > 1.6 ? "#ff8a3c" : "#ffb347"; S.c.fill(); S.c.lineWidth = 10; S.c.strokeStyle = K; S.c.lineJoin = "round"; S.c.stroke(); S.c.restore(); }
  });
  const p = pj([Number(m.lon) || 0, Number(m.lat) || 0]) || [540, 920], q = [540 + (p[0] - 540) * z, 920 + (p[1] - 920) * z], d = pr(u, 0.55, 0.22), y = q[1] - 900 * (1 - d * d);
  if (d > 0) { el(q[0], q[1] + 4, 40 * d, 14 * d, "rgba(0,0,0,.3)", 0); sh((c2) => { c2.moveTo(q[0], y); c2.bezierCurveTo(q[0] - 110, y - 130, q[0] - 80, y - 260, q[0], y - 260); c2.bezierCurveTo(q[0] + 80, y - 260, q[0] + 110, y - 130, q[0], y); }, "#e2463f", 11); el(q[0], y - 172, 34, 34, "#fff", 9); }
  if (m.label) at(540, 470, pop(u, 0.85), -0.02, () => { const v = m.label.toUpperCase(), w = Math.min(940, tw(v, 110) + 90); rr(-w / 2, -80, w, 160, 26, "#fff", 12); fit(v, 0, 4, 110, w - 60, K); });
};
const numShot = (sh0, u, len) => {
  const [a, b] = pair(sh0.color); rays(540, 900, a, b); const n = Number(sh0.to), f = Number(sh0.from || 0), v = f + (n - f) * eo(pr(u, 0.05, Math.min(1.3, len * 0.6)));
  const dec = Number.isInteger(n) ? 0 : 1, big = (sh0.prefix || "") + (n >= 1000 && !(n > 1400 && n < 2100 && !sh0.unit) ? Math.round(v).toLocaleString("en-US") : v.toFixed(dec)) + (sh0.suffix || "");
  const q = (sh0.things || [])[0]; if (q) thing({ ...q, motion: q.motion || "float", at0: 0 }, 540, 1290, 440, u, len);
  const done = u > Math.min(1.35, len * 0.6 + 0.05); at(540, 640, pop(u, 0) * (done ? 1 + 0.05 * Math.abs(sin(u * 5)) : 1), -0.03, () => { fit(big, 0, 0, 330, 980, "#fff", 44); }); if (sh0.unit) at(540, 835, pop(u, 0.25), -0.03, () => { const s = sh0.unit.toUpperCase(), w = Math.min(960, tw(s, 100) + 80); rr(-w / 2, -66, w, 132, 26, "#2c2350", 11); fit(s, 0, 4, 100, w - 50, "#ffd23f"); });
};
const crowdShot = (s0, u, len) => {
  const from = Number(s0.from || 0), to = Number(s0.to || 0), drop = to < from, t1 = len * 0.45; full(lg(0, 1900, "#ffd98a", "#ff9d6b"));
  const fall = drop ? pr(u, t1, 0.5) : 0, z = lerp(drop ? 1.25 : 1.9, 0.95, eio(pr(u, 0, Math.min(1.2, len * 0.6)))), N = 91, keepN = Math.max(1, Math.min(60, to < 90 ? to : Math.round((N * to) / Math.max(1, from)))), keep = new Set(); { const r = rnd(hash(s0.unit) + 5); while (drop && keep.size < Math.min(keepN, 40)) keep.add(((r() * 5) | 0) * 13 + 2 + ((r() * 9) | 0)); }
  cam(z, 540, 1150, () => { fr(-900, 760, 2900, 2400, "#d9794f"); const few = !drop && to < 91; let n = 0; for (let j = 0; j < 7; j++) for (let i = 0; i < 13; i++) { if (few && (i < 2 || i > 10 || j * 9 + i - 2 >= to)) { n++; continue; } const id = n++, e = { ...extras(77, id), ...(s0.extrasCostume ? { costume: s0.extrasCostume } : {}) }, x = (i - 6) * 122 + 540 + (j % 2) * 61, y = 1060 + j * 118, v = (id * 37 % 100) / 100, kp = !drop || keep.has(id); let k = 1; if (fall > 0 && !kp) { k = 1 - clamp(fall * 1.6 - v * 0.6); if (k <= 0) continue; } person(x, y, 0.56 * k * (kp && fall > 0 ? 1 + 0.15 * back(fall) : 1), { ...e, autoHat: !!s0.extrasCostume, face: fall > 0 ? (kp ? "happy" : "shock") : "smile", pose: fall > 0 && kp ? "cheer" : id % 5 === 0 ? "wave" : "stand", noShadow: 1 }); } });
  const nn = drop ? (fall > 0 ? Math.round(lerp(from, to, eo(fall))) : Math.round(from * eo(pr(u, 0, t1 * 0.7)))) : Math.round(lerp(from, to, eo(pr(u, 0.1, len * 0.55)))), fin = drop ? fall > 0.9 : u > len * 0.65;
  at(690, 300, 1 + 0.12 * sin(PI * fall), 0, () => { rr(-330, -130, 660, 260, 40, fin ? "#38a35f" : "#2c2350", 13); fit(nn.toLocaleString("en-US") + (s0.suffix && (!drop || !fall) ? s0.suffix : ""), 0, -24, 170, 600, "#fff", 18); fit(String((fall > 0.5 && s0.unit2) || s0.unit || "").toUpperCase(), 0, 84, 60, 600, "#ffd23f"); });
};
const boardShot = (s0, u, len, cast) => {
  const paper = s0.style === "paper"; if (paper) rays(540, 900, ...pair(s0.color || "teal")); else drawPlace(s0.place || "school", s0.time);
  const L = (s0.labels || []).slice(0, 5), x = 90, w = 900, y = 440, h = 690;
  at(0, lerp(-200, 0, eo(pr(u, 0, 0.3))), 1, 0, () => { rr(x, y, w, h, paper ? 22 : 14, paper ? "#fffdf5" : "#2f7d5b", paper ? 12 : 30, K); if (!paper) rr(x, y, w, h, 14, null, 17, "#9a6234"); const ink = paper ? K : "#f3fff6"; let y0 = y + 90; if (s0.title) { fit(s0.title.toUpperCase(), 540, y0, 92, w - 120, paper ? "#e2463f" : "#ffe27a"); ln([[x + 80, y0 + 58], [x + w - 80, y0 + 58]], 7, ink); y0 += 135; } const st = Math.min(118, (y + h - 40 - y0) / Math.max(1, L.length)); L.forEach((l, i) => { const t0 = l.at0 ?? 0.15 + i * Math.min(0.55, (len * 0.65) / L.length), k = pop(u, t0, 0.25); if (k <= 0) return; at(x + 100, y0 + i * st + 10, k, 0, () => { const m = l.mark; rr(-32, -32, 64, 64, 12, m === "x" ? "#ff5d3c" : m === "check" ? "#38c172" : "#ffd23f", 8); if (m === "x") { ln([[-14, -14], [14, 14]], 11, "#fff"); ln([[14, -14], [-14, 14]], 11, "#fff"); } else if (m === "check") ln([[-16, 2], [-4, 14], [18, -14]], 11, "#fff"); else tx(String(i + 1), 0, 3, 48, K); }); S.c.save(); S.c.globalAlpha = clamp(k); const v = String(l.text || l).toUpperCase(), z = Math.min(72, (72 * (w - 230)) / tw(v, 72)); tx(v, x + 165, y0 + i * st + 13, z, ink, 0, "left"); S.c.restore(); }); });
  row({ ...s0, place: s0.place, people: (s0.people || []).slice(0, 2).map((p) => ({ ...p, size: "S" })), things: [] }, cast, u, len, { max: 0.9 });
};
const stackShot = (s0, u, len, cast) => {
  drawPlace(s0.place, s0.time); const L = (s0.labels || []).slice(0, 4), q = { ...cast[(s0.people || [])[0]?.id], ...(s0.people || [])[0] }, ts = L.map((l, i) => l.at0 ?? 0.3 + (i * (len - 0.9)) / Math.max(1, L.length)), last = ts[ts.length - 1], hit = u > last + 0.14, shk = hit ? sin(u * 90) * 22 * Math.exp(-(u - last - 0.14) * 7) : 0, sq = hit ? 0.1 + 0.13 * Math.exp(-(u - last - 0.14) * 3) : 0, kid = { child: 0.72, teen: 0.9, baby: 0.6 }[q.age] || 1;
  at(shk, shk * 0.5, 1, 0, () => { person(540, FEET, [1][0] * 1.1, { ...q, hat: "none", pose: "lift", face: hit ? "squeeze" : u > ts[1] ? "shock" : "smile" }); let y = FEET - 1.1 * kid * 655 * (1 - sq * 0.25) + 24; const cs = ["#4fa35f", "#3f7fd0", "#e08a2e", "#c93a4a"]; L.forEach((l, i) => { const big = i === L.length - 1 && L.length > 1, h = big ? 170 : 96, w = big ? 740 : 560 + ((i * 47) % 60); y -= h; const p = pr(u, ts[i], 0.16); if (p <= 0) return; at(540 + (i % 2 ? 14 : -12), lerp(-400, y, p * p), 1, p < 1 ? 0 : i % 2 ? 0.012 : -0.014, () => { rr(-w / 2, 0, w, h, 12, big ? cs[3] : cs[i % 3], 11); rr(-w / 2 + 14, h - 28, w - 14, 18, 4, "#fff6df", 6); fit(String(l.text || l).toUpperCase(), 0, h / 2 - 8, big ? 130 : 70, w - 60, "#fff", big ? 20 : 12); }); }); });
};
const compareShot = (s0, u, len, cast) => {
  const P2 = [s0.left || {}, s0.right || {}]; P2.forEach((p, i) => g(() => { const y0 = i * 960; S.c.beginPath(); S.c.rect(0, y0, W, 960); S.c.clip(); const [a, b] = pair(p.color || (i ? "orange" : "teal")); at(0, y0 - 480, 1, 0, () => { if (i) rays(540, 960, a, b); else full(a); }); const k = eo(pr(u, i * 0.18, 0.28)), sx = lerp(i ? 1700 : -620, p.thing ? 340 : 540, k); const has = p.person && cast[p.person.id]; S.t += 0; if (has) person(p.thing ? sx : lerp(i ? 1700 : -620, 540, k), y0 + (i ? 700 : 1240), i ? 0.98 : 1.32, { ...cast[p.person.id], ...p.person, item: heldItem(p.person.item), noShadow: 1 }); if (p.thing) thing({ name: p.thing, motion: i ? "right" : "left" }, has ? 770 : 540, y0 + (has ? (i ? 700 : 850) : i ? 400 : 830), has ? (i ? 330 : 380) : i ? 330 : 430, u, len); if (p.label) at(i ? 540 : 690, y0 + (i ? 780 : 250), pop(u, 0.25 + i * 0.3), i ? 0.02 : -0.03, () => { const v = p.label.toUpperCase(), w = Math.min(i ? 900 : 660, tw(v, 100) + 80); rr(-w / 2, -72, w, 144, 24, i ? "#ffd23f" : "#fff", 12); fit(v, 0, 4, 100, w - 50, i ? "#fff" : K, i ? 18 : 0); }); }));
  fr(-10, 950, 1100, 20, K); if (s0.versus !== false) at(130, 960, pop(u, 0.35), -0.1, () => { el(0, 0, 92, 92, "#e2463f", 12); tx("VS", 0, 4, 92, "#fff", 14); });
};
const chartShot = (s0, u, len) => {
  const [a, b] = pair(s0.color || "blue"); full(a); for (let i = 0; i < 9; i++) ln([[-150, 560 + i * 110], [1230, 560 + i * 110]], 5, b); const B = (s0.bars || []).slice(0, 4), mx = Math.max(...B.map((q) => Math.abs(Number(q.value)) || 0), 1e-9), w = 860 / B.length, cs = ["#ffd23f", "#ff5d3c", "#7ed043", "#b388ff"];
  B.forEach((q, i) => { const p = eo(pr(u, 0.1 + i * 0.22, 0.7)), h = Math.max(14, (640 * (Number(q.value) || 0)) / mx) * p, x = 110 + i * w + w * 0.12, ww = w * 0.76; rr(x, 1270 - h, ww, h, [18, 18, 0, 0], cs[i % 4], 11); if (q.thing) at(x + ww / 2, 1270 - h - 20, 1, 0, () => sprite(q.thing, 0, 0, Math.min(190, ww * 0.8))); else if (p > 0.6) fit(String(q.show || q.value), x + ww / 2, 1270 - h - 56, 78, ww + 20, "#fff", 16); if (q.thing && p > 0.6 && h > 110) fit(String(q.show || q.value), x + ww / 2, 1270 - h + 60, 70, ww - 24, "#fff", 14); fit(String(q.label || "").toUpperCase(), x + ww / 2, 1530, 58, ww + 26, "#fff", 12); }); ln([[70, 1270], [1010, 1270]], 13);
};

/* ---- one shot ---- */
const shotDraw = (s, cast, u, len, i) => {
  const kind = s.kind || "scene";
  if (kind === "map" && s.map) return mapShot(s.map, u);
  if (kind === "number") { numShot(s, u, len); return; }
  if (kind === "chart") { chartShot(s, u, len); words(s.words, u); return; }
  if (kind === "crowd") return crowdShot(s, u, len);
  if (kind === "compare") return compareShot(s, u, len, cast);
  if (kind === "board") { boardShot(s, u, len, cast); return; }
  if (kind === "stack") { stackShot(s, u, len, cast); words(s.words, u); return; }
  if (kind === "close") {
    const p = (s.people || [])[0], [a, b] = pair(s.color || ["orange", "purple", "blue", "red"][i % 4]); rays(540, 900, a, b);
    cam(1 + u * 0.07, 540, 1050, () => { const f = (s.things || []).slice(0, 3); if (f.length) for (let j = 0; j < 9; j++) { const an = j * 0.698 + u * 0.5, d = 580 + (j % 3) * 90; sprite(f[j % f.length].name, 540 + cos(an) * d * 0.8, 1030 + sin(an) * d, 170); } if (p) person(540, { child: 1800, baby: 1700 }[{ ...cast[p.id], ...p }.age] || 1990, { child: 2.1, baby: 2.4 }[{ ...cast[p.id], ...p }.age] || 1.86, { ...cast[p.id], ...p, item: heldItem(p.item), noShadow: 1 }); });
    words(s.words, u); if (p?.say) bubble(p.say, { x: 540, top: 800 }, u); return;
  }
  if (kind === "burst") {
    const q = (s.things || [])[0], [a, b] = pair(s.color || ["blue", "orange", "green", "purple"][i % 4]); rays(540, 980, a, b); if (q) { if ((s.things || []).length > 1) { row({ things: s.things.slice(0, 3).map((x) => ({ ...x, level: "ground", size: "L" })) }, cast, u, len, { feet: 1240 }); } else thing({ ...q, motion: q.motion || "slam", at0: 0 }, 540, 1290, 700, u, len); } words(s.words, u); return;
  }
  // scene
  const nEl = (s.people || []).length + (s.things || []).filter((q) => (q.level || "ground") === "ground").length, zm = nEl > 1 ? 0.18 : 0.42;
  const c = s.camera, z0 = c === "zoomout" ? lerp(1.9, 1, eio(pr(u, 0.05, Math.min(1.1, len * 0.7)))) : c === "zoomin" ? lerp(1, 1 + zm, eio(pr(u, 0, len))) : c === "close" ? 1 + zm * 0.75 + u * 0.03 : i % 2 ? 1.0 + u * 0.022 : 1.05 - Math.min(0.05, u * 0.016), sk = c === "shake" ? Math.exp(-u * 1.1) * 16 : 0; let heads = [];
  cam(z0, 540 + sin(u * 70) * sk, (c === "zoomout" || c === "zoomin" || c === "close" ? lerp(960, 1080, clamp(z0 - 1)) : 960) + cos(u * 83) * sk, () => {
    drawPlace(s.place, s.time); const n = Math.min(7, s.extras || 0); if (n) for (let j = 0; j < n; j++) person(((j + 0.5) * 1080) / n, 1440 + (j % 2) * 24, 0.72, { ...extras(hash(s.place) % 99, j), costume: s.extrasCostume || extras(hash(s.place) % 99, j).costume, autoHat: !!s.extrasCostume, pose: s.extrasPose || (j % 3 ? "stand" : "wave"), face: s.extrasFace || "smile" });
    air(s, u, len); heads = row(s, cast, u, len); falling(s, u);
    const pl0 = PLACE[s.place] || {}; if (s.frog !== false) { const fl = pl0.zero || s.place === "underwater", crowded = (s.people || []).length + (s.things || []).filter((q) => (q.level || "ground") === "ground").length > 2; frog(s.frogAt === "right" ? 960 : 120, fl ? 1560 + sin(u * 3) * 24 : crowded ? 1760 : 1690, crowded ? 0.82 : 1, { helmet: SUIT.includes(s.place), goggles: s.place === "underwater", hat: s.frogHat, face: s.frogFace, hop: ["happy", "laugh"].includes((s.people || [])[0]?.face) ? 26 : 0, look: 0.6, rot: fl ? sin(u) * 0.3 : 0 }); }
    if (s.weather === "rain" || s.weather === "storm") rain(); if (s.weather === "storm" && (u * 1.7) % 1 < 0.09) full("rgba(255,255,255,.65)"); if (s.weather === "snow" && s.place !== "snow") for (let j = 0; j < 50; j++) el((j * 173) % 1100, ((j * 97 + S.t * 160) % 2100) - 60, 6 + (j % 4) * 3, undefined, "#fff", 0);
    if (pl0.bars) for (let j = 0; j < 7; j++) { ln([[j * 170 + 30, -150], [j * 170 + 30, 2100]], 34); ln([[j * 170 + 30, -150], [j * 170 + 30, 2100]], 18, "#8d95a8"); }
  });
  if (s.effect === "confetti") confetti(u, i + 4); if (s.effect === "laugh") [[200, 860], [860, 820], [520, 740]].forEach((q, j) => at(q[0], q[1] - u * 40, pop(u, 0.06 + j * 0.08), [-0.2, 0.2, 0.05][j], () => tx("HA HA", 0, 0, 92, "#fff", 20)));
  if (s.effect === "poof") { const b = pop(u, len * 0.35); if (b > 0) at(540, 900, b, 0, () => { const p = []; for (let j = 0; j < 22; j++) { const r = j % 2 ? 170 : 270, q = (j * PI) / 11; p.push([cos(q) * r, sin(q) * r]); } pl(p, "#ffd23f", 12); box((s.effectText || "BOOM!").toUpperCase(), 0, 0, 330, 150, 130, "#fff", 24); }); }
  if (s.effect === "question") [[230, 700, -0.2], [850, 660, 0.2], [540, 560, 0]].forEach((q, j) => at(q[0], q[1] + sin(u * 4 + j) * 16, pop(u, j * 0.12), q[2], () => tx("?", 0, 0, 210, "#ffd23f", 30)));
  const sp = heads.map((h) => h).find((h) => h.q.say); if (sp) bubble(sp.q.say, { x: 540 + (sp.x - 540) * z0, top: c === "close" ? 700 : sp.top }, u); words(s.words, u);
};

/* ---- captions ---- */
let CH: any = null, CW: any = null;
const chunks = (w) => { if (CW === w) return CH; const out = []; let b = []; w.forEach((q, i) => { b.push(q); const n = w[i + 1], l = b.map((x) => x.text).join(" ").length; if (!n || /[.?!:;]["”')]*$/.test(q.text) || (/,$/.test(q.text) && l > 5) || l + n.text.length > 13 || n.start - q.end > 0.3) { out.push(b); b = []; } }); CW = w; CH = out; return out; };
export const captions = (w, t) => {
  const C = chunks(w), i = C.findIndex((b, j) => t >= b[0].start - 0.03 && t < Math.min(C[j + 1] ? C[j + 1][0].start - 0.03 : 1e9, b[b.length - 1].end + 0.45)); if (i < 0) return;
  const b = C[i], k = lerp(0.82, 1, back(pr(t, b[0].start - 0.03, 0.14))), s = b.map((q) => q.text.toUpperCase().replace(/[,.;:"“”]+$/g, "").replace(/^["“”]+/, "")); let z = 118; const sp = 30; let ww = s.map((x) => tw(x, z)), tot = ww.reduce((a, q) => a + q, 0) + sp * (s.length - 1); if (tot > 930) { const f = 930 / tot; z *= f; ww = ww.map((q) => q * f); tot = 930; }
  at(540, 1385, k, 0, () => { let x = -tot / 2; s.forEach((v, j) => { const on = t >= b[j].start - 0.03 && (j === s.length - 1 || t < b[j + 1].start - 0.03); tx(v, x + 3, 9, z, K, 32, "left"); tx(v, x, 0, z, on ? "#ffe14a" : "#fff", 27, "left"); x += ww[j] + sp; }); });
};

/** The whole frame at t seconds. */
export const drawFrame = (c, p, t) => {
  S.c = c; S.t = t; c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.clearRect(0, 0, W, 1920); let i = p.shots.length - 1; while (i > 0 && t < p.shots[i].start) i--; const s = p.shots[i], u = t - s.start, len = s.end - s.start;
  const punch = i ? 1 + 0.05 * (1 - eo(pr(u, 0, 0.22))) : 1; c.save(); cam(punch, 540, 960, () => shotDraw(s, p.cast, u, len, i)); c.restore();
  const b = s.badge, q = i ? p.shots[i - 1].badge : null, same = q && b && q.value === b.value && q.role === b.role; if (b && s.kind !== "none") badge(b, same ? 1 : lerp(0.6, 1, back(pr(u, 0, 0.3)))); captions(p.words, t);
  c.globalAlpha = 0.75; tx((p.channel || "").toUpperCase(), 540, 1880, 30, "#fff", 7); c.globalAlpha = 1;
};
/** The cover: one face, one thing, a few huge words. All that matters sits between y = 290 and y = 1630. */
export const drawCover = (c, p) => {
  S.c = c; S.t = 0.62; c.setTransform(1, 0, 0, 1, 0, 0); const [a, b] = pair(p.color); rays(540, 1150, a, b); const q = p.person; const solo = !p.thing;
  if (p.thing) sprite(p.thing, q ? 790 : 540, q ? 1600 : 1620, q ? 520 : 820); if (q) person(solo ? 540 : 330, { child: 1780, baby: 1700 }[q.age] || 1880, { child: 1.75, baby: 1.9 }[q.age] || 1.5, { ...q, item: null, noShadow: 1 });
  const L = p.lines || [], hot = p.hot ?? L.length - 1; const z = Math.min(230, ...L.map((l) => (230 * 960) / tw(l, 230)), 560 / (L.length * 1.05)); L.forEach((l, i) => at(540, 330 + z * 0.55 + i * z * 1.06, 1, i % 2 ? 0.018 : -0.022, () => tx(l, 0, 0, z, i === hot ? "#ffe14a" : "#fff", 40)));
  if (p.badge) at(0, 0, 1, 0, () => {}); frog(930, 1850, 1.1, {});
};
