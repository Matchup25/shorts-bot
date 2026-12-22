import { Audio } from "@remotion/media";
import React from "react";
import { AbsoluteFill, Easing, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BODY, HAND } from "../fonts";
import { clamp, YELLOW } from "../theme";
import type { Word } from "../types";
import { DrawnLayer, DrawnMap } from "./Drawing";
import { INK, MarkerDefs } from "./Marker";
import type { DrawnScene, IllustratedProps } from "./types";

// The drawing: a 1000 x 1000 square, shown at 965 px. Drawing and captions stay above the part of the screen that
// YouTube and Instagram cover with the title and buttons (about the lowest 400 px).
const ART_TOP = 445;
const ART = 965;
const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

const Counter: React.FC<{ value: number; unit: string }> = ({ value, unit }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = interpolate(frame, [4, 0.9 * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const decimals = Number.isInteger(value) ? 0 : 1;
  return (
    <g fontFamily={HAND} fill={INK} textAnchor="middle">
      <text x={500} y={150} fontSize={210}>
        {(value * p).toFixed(decimals)}
        <tspan fontSize={104} dx={22}>{unit}</tspan>
      </text>
    </g>
  );
};

const Scene: React.FC<{ scene: DrawnScene; index: number; length: number }> = ({ scene, index, length }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const id = `s${index}`;
  const leave = interpolate(frame, [length - 5, length], [1, 0], clamp);
  const title = spring({ frame: frame - 3, fps, config: { damping: 15, stiffness: 160 } });
  return (
    <AbsoluteFill style={{ opacity: leave }}>
      {scene.title ? (
        <div style={{ position: "absolute", top: 270, left: 60, right: 60, textAlign: "center", fontFamily: HAND, fontSize: 104, lineHeight: 1, color: INK, opacity: title, translate: `0px ${(1 - title) * 40}px` }}>
          {scene.title.toUpperCase()}
        </div>
      ) : null}
      <svg viewBox="0 0 1000 1000" width={ART} height={ART} style={{ position: "absolute", left: (1080 - ART) / 2, top: ART_TOP, overflow: "visible", scale: interpolate(frame, [0, length], [1, 1.045], clamp) }}>
        <MarkerDefs id={id} />
        <g filter={`url(#${id}-hand)`} stroke={INK} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round" fill="none">
          {scene.map ? <g stroke="none"><DrawnMap map={scene.map} id={id} /></g> : null}
          {(scene.layers ?? []).map((l) => (
            <DrawnLayer key={l.id} layer={l} id={id} length={length} />
          ))}
        </g>
        {scene.number ? <Counter value={scene.number.value} unit={scene.number.unit} /> : null}
      </svg>
    </AbsoluteFill>
  );
};

/** Captions: 1-4 black words; a marker highlight sweeps behind the key words. */
const HighlightCaptions: React.FC<{ words: Word[]; emphasis: Set<string> }> = ({ words, emphasis }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const chunks = React.useMemo(() => {
    const res: Word[][] = [];
    let cur: Word[] = [];
    words.forEach((w, i) => {
      cur.push(w);
      const len = cur.reduce((n, x) => n + x.text.length + 1, 0) + (words[i + 1]?.text.length ?? 0);
      if (/[.,!?;:]$/.test(w.text) || cur.length === 4 || len > 21) {
        res.push(cur);
        cur = [];
      }
    });
    if (cur.length) res.push(cur);
    return res;
  }, [words]);
  const k = chunks.findIndex((c, i) => t >= c[0].start && t < (chunks[i + 1]?.[0].start ?? c[c.length - 1].end + 0.5));
  if (k < 0) return null;
  const chunk = chunks[k];
  const pop = spring({ frame: (t - chunk[0].start) * fps, fps, config: { damping: 14, stiffness: 260, mass: 0.5 } });
  return (
    <div style={{ position: "absolute", top: 1428, left: 50, right: 50, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 20, rowGap: 6, scale: interpolate(pop, [0, 1], [0.88, 1]) }}>
      {chunk.map((w, i) => {
        const hot = /\d/.test(w.text) || emphasis.has(norm(w.text));
        const sweep = interpolate(t - w.start, [0, 0.16], [0, 100], clamp);
        return (
          <span key={i} style={{ fontFamily: BODY, fontWeight: 900, fontSize: 78, lineHeight: 1.18, letterSpacing: -1.5, color: INK, padding: "0 12px", margin: "0 -12px", borderRadius: 8, background: hot ? `linear-gradient(178deg, transparent 22%, ${YELLOW} 22%, ${YELLOW} 88%, transparent 88%) no-repeat 0 0 / ${sweep}% 100%` : undefined }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};

/** World in a Shot, drawn style: white paper, marker drawings that move, highlighted captions. */
export const IllustratedShort: React.FC<IllustratedProps> = ({ channel, kicker, headline, audio, scenes, words, emphasis = [] }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const keys = React.useMemo(() => new Set(emphasis.map(norm)), [emphasis]);
  const starts = scenes.map((s, i) => (i === 0 ? 0 : Math.round(s.start * fps) - 3));
  const firstEnd = starts[1] ?? durationInFrames;
  return (
    <AbsoluteFill style={{ backgroundColor: "white" }}>
      {scenes.map((scene, i) => {
        const len = (starts[i + 1] ?? durationInFrames) - starts[i];
        return (
          <Sequence key={i} from={starts[i]} durationInFrames={len} name={`Drawing ${i + 1}`}>
            <Scene scene={scene} index={i} length={i === scenes.length - 1 ? len + 6 : len} />
          </Sequence>
        );
      })}
      {frame < firstEnd ? (
        <div style={{ position: "absolute", left: 80, right: 120, top: 190, opacity: interpolate(frame, [firstEnd - 5, firstEnd], [1, 0], clamp) }}>
          <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, letterSpacing: 3, color: INK }}>{kicker.toUpperCase()}</div>
          <div style={{ fontFamily: BODY, fontWeight: 900, fontSize: headline.length > 34 ? 74 : 88, lineHeight: 1.03, letterSpacing: -3, color: INK, marginTop: 14 }}>{headline}</div>
        </div>
      ) : null}
      <HighlightCaptions words={words} emphasis={keys} />
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 330, textAlign: "center", fontFamily: BODY, fontWeight: 800, fontSize: 26, letterSpacing: 5, color: "rgba(23,23,28,0.45)" }}>
        {channel.toUpperCase()}
      </div>
      <div style={{ position: "absolute", left: 0, top: 0, height: 12, width: `${(frame / durationInFrames) * 100}%`, backgroundColor: YELLOW }} />
      <Audio src={staticFile(audio)} />
    </AbsoluteFill>
  );
};
