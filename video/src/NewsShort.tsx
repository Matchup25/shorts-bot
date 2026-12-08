import { Audio } from "@remotion/media";
import React from "react";
import { AbsoluteFill, Sequence, staticFile, useVideoConfig } from "remotion";
import { Brand, Credit, Flash, Grain, Progress, Shade } from "./components/Chrome";
import { Captions } from "./components/Captions";
import { Headline } from "./components/Headline";
import { MapScene, PlaceLabel } from "./components/MapScene";
import { SceneMedia } from "./components/SceneMedia";
import { Stat } from "./components/Stat";
import { WordFlash } from "./components/WordFlash";
import "./fonts";
import { AccentContext, YELLOW } from "./theme";
import type { ShortProps } from "./types";

const OVERLAP = 10; // frames the next scene overlaps the previous one (its entrance)
const SHOT = 2.2; // seconds per shot: a new picture (or a punch-in on the same one) about every 2 seconds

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
  const keys = React.useMemo(() => new Set(emphasis), [emphasis]);
  const { fps, durationInFrames } = useVideoConfig();
  const starts = scenes.map((s, i) => (i === 0 ? 0 : Math.round(s.start * fps) - 4));
  const orbit = look === "3d";

  return (
    <AccentContext.Provider value={accent ?? YELLOW}>
    <AbsoluteFill style={{ backgroundColor: "black" }}>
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
        const shots = Math.min(3, Math.max(1, Math.round(span / (SHOT * fps))));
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
                <Sequence key={`m${i}-${k}`} from={from + a} durationInFrames={Math.max(1, b - a)} name={`Scene ${i + 1}${"abc"[k]}`}>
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
