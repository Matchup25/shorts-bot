import { Audio } from "@remotion/media";
import React from "react";
import { AbsoluteFill, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Brand, Credit, Flash, Grain, Progress, Shade } from "./components/Chrome";
import { Captions } from "./components/Captions";
import { Headline } from "./components/Headline";
import { MapScene, PlaceLabel } from "./components/MapScene";
import { SceneMedia } from "./components/SceneMedia";
import { Stat } from "./components/Stat";
import { WordFlash } from "./components/WordFlash";
import "./fonts";
import { AccentContext, clamp, YELLOW } from "./theme";
import type { ShortProps } from "./types";

const OVERLAP = 10; // frames the next scene overlaps the previous one (its entrance)
const SHOT = 1.8; // seconds per shot: a new picture (or a punch-in on the same one) about every 2 seconds
const MAX_SHOTS = 4;
const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

export const NewsShort: React.FC<ShortProps> = ({
  channel,
  category,
  label,
  audio,
  scenes,
  words,
  accent,
  look,
  flashes = [],
  emphasis = [],
}) => {
  const { fps, durationInFrames } = useVideoConfig();
  const keys = React.useMemo(() => new Set(emphasis), [emphasis]);
  // "beat": the picture punches in a little on every key word and number (the reference reel hits these moments
  // with bass impacts; we keep it silent and do it with the camera)
  const hits = React.useMemo(
    () =>
      words
        .filter((w) => /\d/.test(w.text) || keys.has(norm(w.text)))
        .filter((w) => !flashes.some((f) => w.start >= f.start && w.start < f.end))
        .map((w) => w.start),
    [words, keys, flashes],
  );
  const frame = useCurrentFrame();
  const t = frame / fps;
  const lastHit = hits.filter((h) => h <= t).pop();
  const beat = lastHit === undefined ? 0 : interpolate(t - lastHit, [0, 0.07, 0.45], [0, 1, 0], clamp);
  const starts = scenes.map((s, i) => (i === 0 ? 0 : Math.round(s.start * fps) - 4));
  const orbit = look === "3d";

  return (
    <AccentContext.Provider value={accent ?? YELLOW}>
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <AbsoluteFill style={{ scale: 1 + 0.045 * beat }}>
      {scenes.map((scene, i) => {
        const from = starts[i];
        const next = i + 1 < scenes.length ? starts[i + 1] : durationInFrames;
        const len = Math.max(1, next - from + OVERLAP);
        const darken = scene.kind === "stat" ? 0.55 : 0.88;
        // Fast rhythm: a scene is split into shots of about 2 s (up to 3): its pictures in turn, and a punch-in
        // on the same picture when it has fewer pictures than shots.
        if (scene.kind === "map" && scene.place) {
          return (
            <Sequence key={`m${i}`} from={from} durationInFrames={len} name={`Scene ${i + 1} (map)`}>
              <MapScene place={scene.place} index={i} />
            </Sequence>
          );
        }
        const span = next - from;
        const shots = Math.min(MAX_SHOTS, Math.max(1, Math.round(span / (SHOT * fps))));
        if (shots === 1) {
          return (
            <Sequence key={`m${i}`} from={from} durationInFrames={len} name={`Scene ${i + 1}`}>
              <SceneMedia scene={scene} index={i} darken={darken} orbit={orbit} />
            </Sequence>
          );
        }
        const pool = [scene.media, scene.media2, scene.media3].filter((m): m is NonNullable<typeof m> => Boolean(m));
        return (
          <React.Fragment key={`m${i}`}>
            {Array.from({ length: shots }, (_, k) => {
              const a = Math.round((k * span) / shots);
              const b = k === shots - 1 ? len : Math.round(((k + 1) * span) / shots) + 2;
              const media = pool[k % pool.length];
              const reused = k >= pool.length;
              return (
                <Sequence key={`m${i}-${k}`} from={from + a} durationInFrames={Math.max(1, b - a)} name={`Scene ${i + 1}${"abcd"[k]}`}>
                  <SceneMedia
                    scene={k === 0 ? scene : { media, transition: "cut" }}
                    index={i}
                    part={k}
                    darken={darken}
                    orbit={orbit}
                    zoom={reused ? (k % 2 === 1 ? 1.3 : 1.16) : 1}
                    trimBefore={reused && media.type === "video" ? a : undefined}
                  />
                </Sequence>
              );
            })}
          </React.Fragment>
        );
      })}
      </AbsoluteFill>

      <Shade />

      {scenes.map((scene, i) => {
        const from = starts[i];
        const next = i + 1 < scenes.length ? starts[i + 1] : durationInFrames;
        const len = Math.max(1, next - from);
        return (
          <Sequence key={`t${i}`} from={from} durationInFrames={len} name={`Text ${i + 1}`} layout="none">
            {scene.kind === "stat" && scene.stat ? <Stat value={scene.stat.value} unit={scene.stat.unit} /> : null}
            {scene.kind === "map" && scene.place ? <PlaceLabel place={scene.place} /> : null}
            <Headline text={scene.headline} big={i === 0} exitAt={len} />
            <Credit text={scene.kind === "map" ? undefined : scene.media.credit} />
          </Sequence>
        );
      })}

      <Brand channel={channel} category={category} label={label} />
      <Captions words={words} mode="keywords" emphasis={keys} hideDuring={flashes} />

      {scenes.slice(1).map((scene, i) =>
        scene.transition === "flash" ? (
          <Sequence key={`f${i}`} from={starts[i + 1]} durationInFrames={8} layout="none">
            <Flash strength={0.6} />
          </Sequence>
        ) : null,
      )}

      {flashes.map((f, i) => {
        const from = Math.round(f.start * fps);
        return (
          <Sequence key={`w${i}`} from={from} durationInFrames={Math.max(1, Math.round(f.end * fps) - from)} name={`Word flash ${i + 1}`}>
            <WordFlash flash={f} emphasis={keys} />
          </Sequence>
        );
      })}

      <Grain />
      <Progress />
      <Audio src={staticFile(audio)} />
    </AbsoluteFill>
    </AccentContext.Provider>
  );
};
