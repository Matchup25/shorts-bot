import { getBoundingBox } from "@remotion/paths";
import React, { useMemo } from "react";
import { INK, MARKERS } from "./Marker";

const rgb = (h: string) => {
  const x = h.length === 4 ? h.slice(1).replace(/./g, "$&$&") : h.slice(1, 7);
  return [0, 2, 4].map((i) => parseInt(x.slice(i, i + 2), 16));
};
/** White stays white, black becomes ink, every other colour becomes the closest marker. */
const nearest = (fill: string): string => {
  if (!/^#[0-9a-f]{3,8}$/i.test(fill)) return "grey";
  const [r, g, b] = rgb(fill);
  if (Math.min(r, g, b) > 225) return "white";
  if (Math.max(r, g, b) < 45) return "ink";
  const [hue, sat, light] = hsl(r, g, b);
  if (sat < 0.16) return light > 0.45 ? "grey" : "dark";
  if (light < 0.22 && sat < 0.45) return "dark";
  if (hue >= 15 && hue < 48 && light < 0.47) return "brown";
  if (hue >= 12 && hue < 50 && light > 0.72) return hue < 32 ? "skin" : "sand";
  if (hue >= 185 && hue < 250 && light > 0.82) return "sky";
  if (hue >= 205 && hue < 255 && light < 0.36) return "navy";
  if ((hue >= 325 || hue < 12) && light > 0.7) return "pink";
  if (hue < 14 || hue >= 338) return "red";
  if (hue < 40) return "orange";
  if (hue < 68) return "yellow";
  if (hue < 168) return "green";
  if (hue < 188) return "teal";
  if (hue < 238) return "blue";
  if (hue < 290) return "purple";
  return "pink";
};

const hsl = (r: number, g: number, b: number): [number, number, number] => {
  const [x, y, z] = [r / 255, g / 255, b / 255];
  const max = Math.max(x, y, z);
  const min = Math.min(x, y, z);
  const l = (max + min) / 2;
  const d = max - min;
  if (d === 0) return [0, 0, l];
  const h = max === x ? ((y - z) / d + 6) % 6 : max === y ? (z - x) / d + 2 : (x - y) / d + 4;
  return [h * 60, d / (1 - Math.abs(2 * l - 1)), l];
};

type Shape = { d: string; fill: string; big: boolean };

const parse = (body: string): Shape[] => {
  const out: Shape[] = [];
  const stack: string[] = [];
  const attr = (s: string, n: string) => new RegExp(`\\b${n}="([^"]*)"`).exec(s)?.[1];
  const re = /<(g|path|circle|ellipse|rect)\b([^>]*?)(\/?)>|<\/g>/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(body))) {
    if (m[0] === "</g>") {
      stack.pop();
      continue;
    }
    const fill = attr(m[2], "fill") ?? stack[stack.length - 1] ?? "#000";
    if (m[1] === "g") {
      if (!m[3]) stack.push(fill);
      continue;
    }
    const n = (k: string) => Number(attr(m![2], k) ?? 0);
    let d = attr(m[2], "d");
    if (m[1] === "circle" || m[1] === "ellipse") {
      const rx = m[1] === "circle" ? n("r") : n("rx");
      const ry = m[1] === "circle" ? n("r") : n("ry");
      d = `M${n("cx") - rx} ${n("cy")} a${rx} ${ry} 0 1 0 ${2 * rx} 0 a${rx} ${ry} 0 1 0 ${-2 * rx} 0 Z`;
    } else if (m[1] === "rect") d = `M${n("x")} ${n("y")} h${n("width")} v${n("height")} h${-n("width")} Z`;
    if (!d || fill === "none") continue;
    const b = getBoundingBox(d);
    out.push({ d, fill: nearest(fill), big: Math.max(b.x2 - b.x1, b.y2 - b.y1) > 4.2 && Math.min(b.x2 - b.x1, b.y2 - b.y1) > 0.9 });
  }
  return out;
};

/** A library drawing redrawn with markers: striped colours and a black outline of constant thickness. */
export const Emoji: React.FC<{ body: string; size: number; flip?: boolean; uid: string }> = ({ body, size, flip, uid }) => {
  const shapes = useMemo(() => parse(body), [body]);
  const k = size / 32;
  const used = [...new Set(shapes.map((s) => s.fill))].filter((f) => MARKERS[f]);
  return (
    <g transform={`${flip ? `translate(${size} 0) scale(-1 1) ` : ""}scale(${k})`}>
      <defs>
        {used.map((name) => (
          <pattern key={name} id={`${uid}-${name}`} width={420} height={54} patternUnits="userSpaceOnUse" patternTransform={`scale(${0.85 / k})`}>
            <rect width={420} height={54} fill={MARKERS[name][0]} stroke="none" />
            <path
              d="M-10 9 C 60 4, 130 15, 210 9 S 350 3, 430 9 M-10 27 C 70 33, 150 21, 230 28 S 360 32, 430 27 M-10 45 C 50 40, 140 50, 200 44 S 340 41, 430 45"
              stroke={MARKERS[name][1]}
              strokeWidth={8}
              fill="none"
            />
          </pattern>
        ))}
      </defs>
      {/* a thin paper edge all around, so a drawing never melts into a backdrop of the same colour */}
      {shapes.filter((s) => s.big).map((s, i) => (
        <path key={`h${i}`} d={s.d} fill="white" stroke="white" strokeWidth={26 / k} />
      ))}
      {shapes.map((s, i) => (
        <path
          key={i}
          d={s.d}
          fill={s.fill === "white" ? "white" : s.fill === "ink" ? INK : `url(#${uid}-${s.fill})`}
          stroke={s.big ? INK : "none"}
          strokeWidth={s.big ? 7 / k : 0}
        />
      ))}
    </g>
  );
};
