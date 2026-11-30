import { geoGraticule10, geoOrthographic, geoPath } from "d3-geo";
import React from "react";
import { AbsoluteFill } from "remotion";
import { BODY, HEAD } from "../fonts";
import { YELLOW } from "../theme";
import { COUNTRIES, findCountry } from "../weekly/geo";

const BLUE = "#38BDF8"; // the "EXPLAINED" colour of the videos
const INK = "#07080D";

/** A real globe (Natural Earth) with a few places from our curiosities highlighted. */
const BrandGlobe: React.FC<{
  size: number;
  rotate: [number, number];
  highlight: string[];
  pins: { lat: number; lon: number; label?: string; left?: boolean }[];
  labels?: boolean;
}> = ({ size, rotate, highlight, pins, labels = false }) => {
  const r = (size / 2) * 0.94;
  const projection = geoOrthographic().scale(r).translate([size / 2, size / 2]).rotate([rotate[0], rotate[1], 0]).clipAngle(90);
  const path = geoPath(projection);
  const land = COUNTRIES.features.map((f) => path(f) ?? "").join(" ");
  const hi = highlight.map((c) => findCountry(c)).filter(Boolean).map((f) => path(f!) ?? "").join(" ");
  return (
    <svg width={size} height={size} style={{ overflow: "visible" }}>
      <defs>
        <radialGradient id="bg-ocean" cx="38%" cy="32%" r="78%">
          <stop offset="0%" stopColor="#1E2A4D" />
          <stop offset="100%" stopColor="#090D1A" />
        </radialGradient>
        <radialGradient id="bg-atmo" cx="50%" cy="50%" r="50%">
          <stop offset="88%" stopColor="rgba(255,210,63,0)" />
          <stop offset="100%" stopColor="rgba(255,210,63,0.28)" />
        </radialGradient>
      </defs>
      <circle cx={size / 2} cy={size / 2} r={r * 1.07} fill="url(#bg-atmo)" />
      <path d={path({ type: "Sphere" }) ?? ""} fill="url(#bg-ocean)" stroke="rgba(255,210,63,0.55)" strokeWidth={size / 260} />
      <path d={path(geoGraticule10()) ?? ""} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth={size / 700} />
      <path d={land} fill="#2B3557" stroke="#4A5582" strokeWidth={size / 1400} />
      <path d={hi} fill={YELLOW} stroke="#FFF3C4" strokeWidth={size / 900} style={{ filter: "drop-shadow(0 0 14px rgba(255,210,63,0.85))" }} />
      {pins.map((p, i) => {
        const xy = projection([p.lon, p.lat]);
        if (!xy) return null;
        return (
          <g key={i}>
            <circle cx={xy[0]} cy={xy[1]} r={size / 70} fill="none" stroke={BLUE} strokeWidth={size / 320} opacity={0.7} />
            <circle cx={xy[0]} cy={xy[1]} r={size / 160} fill={BLUE} stroke="white" strokeWidth={size / 500} />
            {labels && p.label ? (
              <text x={p.left ? xy[0] - size / 40 : xy[0] + size / 40} y={xy[1] + size / 160} textAnchor={p.left ? "end" : "start"}
                fill="white" fontFamily={BODY} fontWeight={800}
                fontSize={size / 34} letterSpacing={1.5} style={{ paintOrder: "stroke" }} stroke={INK} strokeWidth={size / 160}>
                {p.label}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
};

/** Profile picture (YouTube and Instagram): the viewfinder of the old logo around a globe with a question mark. */
export const ChannelAvatar: React.FC = () => (
  <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 45%, #1C2340 0%, #0B0E19 70%)" }}>
    <div style={{ position: "absolute", left: 150, top: 150 }}>
      <BrandGlobe size={500} rotate={[-10, -38]} highlight={[]} pins={[]} />
    </div>
    <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ fontFamily: HEAD, fontSize: 470, lineHeight: 1, color: YELLOW, marginTop: 30,
        textShadow: `0 0 40px rgba(255,210,63,0.55), 0 10px 0 ${INK}` }}>?</div>
    </div>
    <svg width={800} height={800} style={{ position: "absolute", inset: 0 }}>
      {[[140, 140, 1, 1], [660, 140, -1, 1], [140, 660, 1, -1], [660, 660, -1, -1]].map(([x, y, sx, sy], i) => (
        <path key={i} d={`M${x} ${y + 92 * sy} V${y} H${x + 92 * sx}`} fill="none" stroke="white" strokeWidth={20} strokeLinecap="round" strokeLinejoin="round" />
      ))}
      <circle cx={214} cy={214} r={20} fill={BLUE} />
    </svg>
  </AbsoluteFill>
);

/** YouTube banner 2560x1440; everything important sits in the 1546x423 area shown on phones. */
export const ChannelBanner: React.FC = () => (
  <AbsoluteFill style={{ background: "linear-gradient(115deg, #0B0E19 0%, #121833 55%, #0B0E19 100%)" }}>
    <AbsoluteFill style={{ backgroundImage: "radial-gradient(rgba(255,255,255,0.08) 1.5px, transparent 1.5px)", backgroundSize: "36px 36px" }} />
    {/* globe on the right, visible on desktop and TV */}
    <div style={{ position: "absolute", left: 1880, top: 300 }}>
      <BrandGlobe size={840} rotate={[-38, -40]} highlight={["Belgium", "Netherlands", "Iceland"]}
        pins={[{ lat: 51.44, lon: 4.93, label: "BAARLE", left: true }, { lat: 54.71, lon: 20.51, label: "KALININGRAD" },
          { lat: 41.9, lon: 12.45, label: "VATICAN" }, { lat: 64.1, lon: -21.9, label: "ICELAND", left: true }]} labels />
    </div>
    {/* small globe on the left (Asia) */}
    <div style={{ position: "absolute", left: 120, top: 520 }}>
      <BrandGlobe size={400} rotate={[-104, -32]} highlight={["China"]} pins={[{ lat: 39.9, lon: 116.4 }]} />
    </div>
    <div style={{ position: "absolute", left: 507, top: 508, width: 1546, height: 423, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
      <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 34, letterSpacing: 10, color: BLUE, marginBottom: 10 }}>WORLD EXPLAINED</div>
      <div style={{ fontFamily: HEAD, fontSize: 168, lineHeight: 1, color: "white", letterSpacing: 2 }}>
        WORLD IN A <span style={{ color: YELLOW }}>SHOT</span>
      </div>
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 44, color: "#DCE3F5", marginTop: 22 }}>
        Why the world is the way it is <span style={{ color: YELLOW }}>?</span>
      </div>
      <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 28, letterSpacing: 5, color: "#8E9AC0", marginTop: 18 }}>
        4 NEW CURIOSITIES EVERY DAY
      </div>
    </div>
  </AbsoluteFill>
);
