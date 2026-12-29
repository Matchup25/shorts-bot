/* eslint-disable */
// @ts-nocheck
// Cartoon style (Dec 29 2026): drawing tools shared by the people, places and shots. Everything is plain canvas code.
export const W = 1080, H = 1920, K = "#17131c", PI = Math.PI, sin = Math.sin, cos = Math.cos;
export const S: any = { c: null, t: 0, skin: "#ffd9b8" };
const fx = (f) => (f === "skin" ? S.skin : f);
export const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const pr = (t, a, d) => clamp((t - a) / d);
export const eo = (x) => 1 - Math.pow(1 - x, 3);
export const eio = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
export const back = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.70158 * Math.pow(x - 1, 3) + 1.70158 * Math.pow(x - 1, 2));
export const pop = (t, a, d = 0.32) => back(pr(t, a, d));
export const rnd = (s) => () => {
  s |= 0; s = (s + 0x6d2b79f5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
export const hash = (s) => { let h = 7; for (const ch of String(s)) h = (Math.imul(h, 31) + ch.charCodeAt(0)) | 0; return Math.abs(h); };
export const g = (f) => { S.c.save(); f(); S.c.restore(); };
export const at = (x, y, s, r, f) => {
  const c = S.c; c.save(); c.translate(x, y); if (r) c.rotate(r);
  if (Array.isArray(s)) c.scale(s[0] || 1e-4, s[1] || 1e-4); else if (s !== 1) c.scale(s || 1e-4, s || 1e-4);
  f(); c.restore();
};
export const sh = (f, fill, lw = 9, st = K) => {
  const c = S.c; c.beginPath(); f(c);
  if (fill) { c.fillStyle = fx(fill); c.fill(); }
  if (lw) { c.lineWidth = lw; c.strokeStyle = st; c.lineJoin = "round"; c.lineCap = "round"; c.stroke(); }
};
export const el = (x, y, a, b, f, lw, st, r = 0) => sh((c) => c.ellipse(x, y, Math.max(0, a), Math.max(0, b ?? a), r, 0, 7), f, lw, st);
export const rr = (x, y, w, h, r, f, lw, st) => sh((c) => c.roundRect(x, y, w, h, r), f, lw, st);
export const pl = (p, f, lw, st, close = true) => sh((c) => { p.forEach((q, i) => (i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1]))); if (close) c.closePath(); }, f, lw, st);
export const ln = (p, lw, st) => pl(p, null, lw, st, false);
export const pa = (d, f, lw = 9, st = K) => { // an SVG path
  const c = S.c, p = new Path2D(d);
  if (f) { c.fillStyle = fx(f); c.fill(p); }
  if (lw) { c.lineWidth = lw; c.strokeStyle = st; c.lineJoin = "round"; c.lineCap = "round"; c.stroke(p); }
};
export const lg = (y0, y1, ...s) => { const q = S.c.createLinearGradient(0, y0, 0, y1); s.forEach((k, i) => q.addColorStop(i / (s.length - 1), k)); return q; };
export const rg = (x, y, r, ...s) => { const q = S.c.createRadialGradient(x, y, 0, x, y, r); s.forEach((k, i) => q.addColorStop(i / (s.length - 1), k)); return q; };
export const FONT = "Lilita";
export const tx = (s, x, y, z, f = "#fff", o = 0, al = "center") => {
  const c = S.c; c.font = `${z}px ${FONT}`; c.textAlign = al; c.textBaseline = "middle"; c.lineJoin = "round";
  if (o) { c.lineWidth = o; c.strokeStyle = K; c.strokeText(s, x, y); }
  c.fillStyle = f; c.fillText(s, x, y);
};
export const tw = (s, z) => { S.c.font = `${z}px ${FONT}`; return S.c.measureText(s).width; };
/** Text that shrinks to fit a width. */
export const fit = (s, x, y, z, w, f, o = 0) => { const m = tw(s, z); const q = m > w ? (z * w) / m : z; tx(s, x, y, q, f, o * (q / z)); return q; };
/** Text in 1-3 lines inside a box. */
export const box = (s, x, y, w, h, z, f, o = 0) => {
  const words = String(s).split(" "); let best = [String(s)], bz = 0;
  for (let n = 1; n <= Math.min(3, words.length); n++) {
    const lines = []; const goal = String(s).length / n; let cur = "";
    for (const q of words) { if (cur && lines.length < n - 1 && (cur + " " + q).length > goal + 2) { lines.push(cur); cur = q; } else cur = (cur + " " + q).trim(); }
    lines.push(cur);
    const zz = Math.min(z, (z * w) / Math.max(...lines.map((l) => tw(l, z))), h / (lines.length * 1.08));
    if (zz > bz * 1.08) { bz = zz; best = lines; }
  }
  best.forEach((l, i) => tx(l, x, y + (i - (best.length - 1) / 2) * bz * 1.05 + bz * 0.04, bz, f, o * Math.min(1, bz / z)));
  return bz;
};
const cache: any = {};
/** A still background is drawn once and reused. */
export const bg = (k, f) => {
  if (!cache[k]) {
    const keys = Object.keys(cache); if (keys.length > 14) delete cache[keys[0]];
    const o = document.createElement("canvas"); o.width = W + 300; o.height = H + 300;
    const m = S.c; S.c = o.getContext("2d"); S.c.translate(150, 150); f(); S.c = m; cache[k] = o;
  }
  S.c.drawImage(cache[k], -150, -150);
};
export const full = (f) => { S.c.fillStyle = f; S.c.fillRect(-150, -150, W + 300, H + 300); };
export const fr = (x, y, w, h, f) => { S.c.fillStyle = f; S.c.fillRect(x, y, w, h); };
export const cam = (z, x, y, f, r = 0) => { const c = S.c; c.save(); c.translate(W / 2, H / 2); c.scale(z, z); if (r) c.rotate(r); c.translate(-x, -y); f(); c.restore(); };
export const shadow = (x, y, w) => el(x, y, w, w * 0.16, "rgba(20,10,30,.26)", 0);
export const shade = (hex, k) => { // k<0 darker, k>0 lighter
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  const n = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).map((v) => Math.round(k < 0 ? v * (1 + k) : v + (255 - v) * k));
  return "#" + n.map((v) => clamp(v, 0, 255).toString(16).padStart(2, "0")).join("");
};
/* ---- drawings from the emoji library, with the same thick black outline as our own ---- */
export const SPRITES: any = {};
export const OWN: any = {}; // see own.ts
export const makeSprite = (img, size = 420) => {
  const pad = 26, o = document.createElement("canvas"); o.width = o.height = size + pad * 2;
  const c = o.getContext("2d"), s = document.createElement("canvas"); s.width = s.height = size + pad * 2;
  const q = s.getContext("2d"); q.drawImage(img, pad, pad, size, size);
  q.globalCompositeOperation = "source-in"; q.fillStyle = K; q.fillRect(0, 0, s.width, s.height);
  for (let i = 0; i < 28; i++) c.drawImage(s, 11 * cos((i * PI) / 14), 11 * sin((i * PI) / 14));
  c.drawImage(img, pad, pad, size, size);
  return o;
};
/** Library drawing, centred on x, standing on y. */
export const sprite = (name, x, y, size, flip = false) => {
  if (OWN[name]) { at(x, y, [(flip ? -size : size) / 420, size / 420], 0, OWN[name]); return true; }
  const o = SPRITES[name]; if (!o) return false;
  const k = size / 420, d = o.width * k, c = S.c;
  c.save(); c.translate(x, y); if (flip) c.scale(-1, 1); c.drawImage(o, -d / 2, -d + 26 * k, d, d); c.restore();
  return true;
};
export const rays = (x, y, a, b) => {
  full(a); at(x, y, 1, S.t * 0.35, () => { const c = S.c; c.fillStyle = b; for (let i = 0; i < 12; i++) { c.rotate(PI / 6); c.beginPath(); c.moveTo(0, 0); c.lineTo(-240, -2400); c.lineTo(240, -2400); c.fill(); } });
};
export const confetti = (t, sd, n = 80) => {
  if (t < 0) return; const r = rnd(sd), cs = ["#ff5d6c", "#ffd23f", "#4cc9f0", "#7ed043", "#b388ff"];
  for (let i = 0; i < n; i++) { const a = r() * PI * 2, v = 500 + r() * 1100, e = eo(clamp(t / 1.2)), q = r() - 0.5; at(540 + cos(a) * v * e, 800 + sin(a) * v * e + 240 * t * t, 1, t * 12 * q + i, () => rr(-15, -9, 30, 18, 3, cs[i % 5], 4)); }
};
