import React from "react";
import { AbsoluteFill } from "remotion";
import { BODY } from "../fonts";
import { YELLOW } from "../theme";
import { DrawnLayer, DrawnMap } from "./Drawing";
import { INK, MarkerDefs, MARKERS } from "./Marker";
import type { Layer, MapSpec } from "./types";

export type CoverProps = {
  channel: string;
  kicker: string;
  lines: string[]; // 1-3 short lines, the hook of THIS video
  hot: number; // which line gets the yellow marker
  color: string; // marker colour of the background
  layout: number; // 0 words on top, 1 words at the bottom, 2 words on top with a tilted picture
  main?: Layer; // the subject, in a 1000 x 1000 square
  extra?: Layer;
  map?: MapSpec;
};

const RAYS = Array.from({ length: 14 }, (_, i) => i * (360 / 14));

/** Cover of one Short: seen as a small tile, so one giant subject, a few huge words and one flat colour.
 * Everything important sits in the middle 1080 x 1340, which every grid shows. */
export const Cover: React.FC<CoverProps> = ({ channel, kicker, lines, hot, color, layout, main, extra, map }) => {
  const c = MARKERS[color] ? color : "blue";
  const top = layout !== 1;
  const longest = Math.max(...lines.map((l) => l.length), 1);
  const size = Math.min(172, Math.floor(1010 / (longest * 0.68)), lines.length > 3 ? 112 : lines.length > 2 ? 142 : 172);
  const words = lines.length * size * 1.16;
  const artSize = Math.min(1000, 1340 - words - 90);
  const artTop = top ? 300 + words + 70 : 290;
  const cy = artTop + artSize / 2;
  return (
    <AbsoluteFill style={{ backgroundColor: MARKERS[c][0] }}>
      <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{ position: "absolute" }}>
        <MarkerDefs id="bg" wobble={12} />
        <rect width={1080} height={1920} fill={`url(#bg-${c})`} />
        {/* light rays behind the subject */}
        <g filter="url(#bg-hand)" opacity={0.5}>
          {RAYS.map((a) => (
            <path key={a} d={`M540 ${cy} L${540 + 1700 * Math.cos((a * Math.PI) / 180)} ${cy + 1700 * Math.sin((a * Math.PI) / 180)} L${540 + 1700 * Math.cos(((a + 12) * Math.PI) / 180)} ${cy + 1700 * Math.sin(((a + 12) * Math.PI) / 180)} Z`} fill={MARKERS[c][1]} />
          ))}
        </g>
        <g filter="url(#bg-hand)">
          <circle cx={540} cy={cy} r={artSize * 0.5} fill="white" stroke={INK} strokeWidth={11} />
        </g>
      </svg>
      <svg viewBox="0 0 1000 1000" width={artSize} height={artSize} style={{ position: "absolute", left: (1080 - artSize) / 2, top: artTop, overflow: "visible", rotate: layout === 2 ? "-5deg" : "0deg" }}>
        <MarkerDefs id="cv" wobble={6} />
        <g filter="url(#cv-hand)" stroke={INK} strokeWidth={9} strokeLinejoin="round" strokeLinecap="round" fill="none">
          {map ? <g stroke="none"><DrawnMap map={map} id="cv" /></g> : null}
          {main ? <DrawnLayer layer={main} id="cv" length={300} /> : null}
          {extra ? <DrawnLayer layer={extra} id="cv" length={300} /> : null}
        </g>
      </svg>
      <div style={{ position: "absolute", left: 0, right: 0, top: top ? 285 : 290 + artSize + 50, display: "flex", flexDirection: "column", alignItems: "center", gap: size * 0.05 }}>
        {lines.map((l, i) => (
          <div key={i} style={{ fontFamily: BODY, fontWeight: 900, fontSize: size, lineHeight: 1.02, letterSpacing: -size * 0.035, color: INK, backgroundColor: i === hot ? YELLOW : "white", border: `9px solid ${INK}`, borderRadius: 16, padding: `${size * 0.02}px ${size * 0.18}px ${size * 0.05}px`, rotate: `${i % 2 ? 1.2 : -1.4}deg`, whiteSpace: "nowrap", zIndex: i === hot ? 2 : 1 }}>
            {l}
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 212, textAlign: "center", fontFamily: BODY, fontWeight: 900, fontSize: 34, letterSpacing: 6, color: INK }}>
        {(kicker || channel).toUpperCase()}
      </div>
    </AbsoluteFill>
  );
};
