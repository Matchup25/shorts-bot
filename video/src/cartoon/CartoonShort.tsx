import { Audio } from "@remotion/media";
import { loadFont } from "@remotion/fonts";
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT, makeSprite, SPRITES } from "./core";
import { drawCover, drawFrame } from "./shots";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type CartoonProps = { channel: string; audio: string; duration: number; cast: Record<string, any>; shots: any[]; words: any[]; sprites: Record<string, string> };
export type CartoonCoverProps = { color: string; lines: string[]; hot: number; person?: any; thing?: string; sprites: Record<string, string> };

const font = loadFont({ family: FONT, url: staticFile("fonts/LilitaOne.woff2"), weight: "400" });

/** The library drawings of this video, ready to be painted. */
const useSprites = (list: Record<string, string>) => {
  const [ready, setReady] = useState(false);
  const [handle] = useState(() => delayRender("drawings"));
  useEffect(() => {
    const load = Object.entries(list ?? {}).map(async ([name, body]) => {
      const img = new Image();
      img.src = "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 32 32" width="420" height="420">${body}</svg>`);
      try {
        await img.decode();
        SPRITES[name] = makeSprite(img);
      } catch {
        // a drawing that does not load is simply not shown
      }
    });
    Promise.all([font, ...load]).then(() => {
      setReady(true);
    });
  }, [list]);
  return { ready, handle };
};

export const CartoonShort: React.FC<CartoonProps> = (props) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { ready, handle } = useSprites(props.sprites);
  useLayoutEffect(() => {
    const c = ref.current?.getContext("2d");
    if (!c || !ready) return;
    drawFrame(c, props, frame / fps);
    continueRender(handle);
  }, [frame, fps, ready, handle, props]);
  return (
    <AbsoluteFill style={{ backgroundColor: "#17131c" }}>
      <canvas ref={ref} width={1080} height={1920} />
      {props.audio ? <Audio src={staticFile(props.audio)} /> : null}
    </AbsoluteFill>
  );
};

export const CartoonCover: React.FC<CartoonCoverProps> = (props) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const { ready, handle } = useSprites(props.sprites);
  useLayoutEffect(() => {
    const c = ref.current?.getContext("2d");
    if (!c || !ready) return;
    drawCover(c, props);
    continueRender(handle);
  }, [ready, handle, props]);
  return <canvas ref={ref} width={1080} height={1920} />;
};
