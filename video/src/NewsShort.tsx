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

const HIT = 6; // dynamic style: frame at which the opening picture slams in, with the sound (assemble.HIT_AT)
const OVERLAP = 10; // frames the next scene overlaps the previous one (its entrance)
const SHOT = 1.8; // seconds per shot: a new picture (or a punch-in on the same one) about every 2 seconds
const MAX_SHOTS = 4;
// Documentary style (Dec 2026): a shot lasts about 3 s, only real different pictures (no punch-in jump cuts),
// cuts land on the music's beat, and shots dissolve into each other.
const DOC_SHOT = 3.0;
const DOC_MAX_SHOTS = 3;
const DOC_DISSOLVE = 10; // frames two shots of the same scene overlap

/** Move a cut to the nearest beat of the music (within 0.3 s), never making a shot shorter than 1 s. */
const onBeat = (frame: number, beats: number[], fps: number, lo: number, hi: number) => {
  let best = frame;
  let dist = 0.3 * fps + 1;
  for (const b of beats) {
    const f = Math.round(b * fps);
    const d = Math.abs(f - frame);
    if (d < dist && f >= lo && f <= hi) {
      best = f;
      dist = d;
    }
  }
  return best;
};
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
  pace,
  bright = false,
  beats = [],
}) => {
  const doc = pace === "doc";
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
  // Opening hit: an extreme close-up for 0.2 s, then the whole picture snaps in with a shake and one soft flash.
  const since = frame - HIT;
  const hitScale = !bright ? 1 : since < 0 ? 2.6 : interpolate(since, [0, 3, 9], [1.35, 0.99, 1], clamp);
  const shake = bright && since >= 0 && since < 12 ? (1 - since / 12) * 22 : 0;

  return (
    <AccentContext.Provider value={accent ?? YELLOW}>
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <AbsoluteFill
        style={{
          scale: (1 + 0.045 * beat) * hitScale * (1 + shake / 400),
          translate: `${Math.sin(since * 2.4) * shake}px ${Math.cos(since * 3.1) * shake}px`,
          filter: bright && since < 0 ? "brightness(0.5)" : undefined,
        }}
      >
      {scenes.map((scene, i) => {
        const from = starts[i];
        const next = i + 1 < scenes.length ? starts[i + 1] : durationInFrames;
        const len = Math.max(1, next - from + OVERLAP);
        const darken = scene.kind === "stat" ? (bright ? 0.68 : 0.55) : bright ? 1.08 : 0.88;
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
        const pool = [scene.media, scene.media2, scene.media3].filter((m): m is NonNullable<typeof m> => Boolean(m));
        const shots = doc
          ? Math.min(DOC_MAX_SHOTS, pool.length, Math.max(1, Math.round(span / (DOC_SHOT * fps))))
          : Math.min(MAX_SHOTS, Math.max(1, Math.round(span / (SHOT * fps))));
        if (shots === 1) {
          return (
            <Sequence key={`m${i}`} from={from} durationInFrames={len} name={`Scene ${i + 1}`}>
              <SceneMedia scene={scene} index={i} darken={darken} orbit={orbit} doc={doc} />
            </Sequence>
          );
        }
        // cut points: evenly spread, moved onto the music's beat in the documentary style
        const cuts = Array.from({ length: shots + 1 }, (_, k) => Math.round((k * span) / shots));
        if (doc && beats.length) {
          for (let k = 1; k < shots; k++) {
            const lo = from + cuts[k - 1] + fps;
            const hi = from + Math.round(((k + 1) * span) / shots) - fps;
            cuts[k] = onBeat(from + cuts[k], beats, fps, lo, hi) - from;
          }
        }
        return (
          <React.Fragment key={`m${i}`}>
            {Array.from({ length: shots }, (_, k) => {
              const a = cuts[k];
              const b = k === shots - 1 ? len : cuts[k + 1] + (doc ? DOC_DISSOLVE : 2);
              const media = pool[k % pool.length];
              const reused = k >= pool.length;
              return (
                <Sequence key={`m${i}-${k}`} from={from + a} durationInFrames={Math.max(1, b - a)} name={`Scene ${i + 1}${"abcd"[k]}`}>
                  <SceneMedia
                    scene={k === 0 ? scene : { media, transition: doc ? "fade" : "cut" }}
                    index={i}
                    part={k}
                    darken={darken}
                    orbit={orbit}
                    doc={doc}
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

      <Shade bright={bright} />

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

      {bright ? (
        <Sequence from={HIT} durationInFrames={8} layout="none">
          <Flash strength={0.45} />
        </Sequence>
      ) : null}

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
