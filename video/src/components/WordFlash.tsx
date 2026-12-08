import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BODY } from "../fonts";
import { useAccent } from "../theme";
import type { Flash } from "../types";

const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

/**
 * "Rhythm breaker" from the reference reel: the picture disappears and the spoken words hit one at a time,
 * huge and centred, on a plain black (or white) screen. Hard cut in and out, a small pop on every word.
 * Rendered inside a <Sequence> that starts at flash.start, so frame 0 = the start of the flash.
 */
export const WordFlash: React.FC<{ flash: Flash; emphasis: Set<string> }> = ({ flash, emphasis }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  const t = flash.start + frame / fps;
  const dark = flash.bg !== "white";

  // the word being spoken (the last one that has started); before the first word starts, show the first one
  let idx = 0;
  flash.words.forEach((w, i) => {
    if (t >= w.start) idx = i;
  });
  const word = flash.words[idx];
  const text = word.text.replace(/["“”.,!?;:]/g, "");
  const local = Math.max(0, (t - Math.max(word.start, flash.start)) * fps);
  const pop = spring({ frame: local, fps, config: { damping: 12, stiffness: 320, mass: 0.5 } });

  const key = norm(text);
  const hot = /\d/.test(text) || emphasis.has(key);
  const size = Math.min(190, Math.floor(900 / Math.max(3, text.length * 0.62)));
  const color = dark ? (hot ? accent : "white") : "#0B0B0F";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: dark ? "#050507" : "#F7F7F5",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <span
        style={{
          fontFamily: BODY,
          fontWeight: 800,
          fontSize: size,
          lineHeight: 1,
          letterSpacing: -2,
          color,
          scale: interpolate(pop, [0, 1], [0.86, 1]),
          // on white, a key word gets an accent marker behind it
          background: !dark && hot ? `linear-gradient(transparent 62%, ${accent} 62%, ${accent} 92%, transparent 92%)` : undefined,
          padding: "0 12px",
        }}
      >
        {text}
      </span>
    </AbsoluteFill>
  );
};
