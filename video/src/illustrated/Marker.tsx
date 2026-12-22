import React from "react";
import { useCurrentFrame } from "remotion";

export const INK = "#17171C";
/** Marker colours: [base, stripe]. A drawing uses them by name: fill="blue". */
export const MARKERS: Record<string, [string, string]> = {
  red: ["#F2543D", "#FF7A62"],
  orange: ["#FF9A3D", "#FFB568"],
  yellow: ["#FFD23F", "#FFE27F"],
  green: ["#35C58A", "#63DBA8"],
  teal: ["#25B8B8", "#5AD2D0"],
  blue: ["#3BA7F5", "#6FC3FF"],
  navy: ["#33508F", "#4C6BB0"],
  purple: ["#A78BFA", "#C2AEFF"],
  pink: ["#FF8FB8", "#FFB1CE"],
  brown: ["#B97A4B", "#CC9468"],
  sand: ["#F6DDA6", "#FCEBC6"],
  skin: ["#F5C39B", "#FBD6B8"],
  grey: ["#BFC4CE", "#D5D9E0"],
  dark: ["#4A4E5C", "#5F6475"],
  sky: ["#CFEBFF", "#E3F4FF"],
};

/** The marker look: every colour is a fill of uneven horizontal strokes, and every line trembles a little,
 * redrawn a few times a second like hand-drawn animation. */
export const MarkerDefs: React.FC<{ id: string; wobble?: number }> = ({ id, wobble = 7 }) => {
  const frame = useCurrentFrame();
  const seed = 1 + (Math.floor(frame / 5) % 4);
  return (
    <defs>
      {Object.entries(MARKERS).map(([name, [base, stripe]]) => (
        <pattern key={name} id={`${id}-${name}`} width={420} height={54} patternUnits="userSpaceOnUse">
          <rect width={420} height={54} fill={base} />
          <path
            d="M-10 9 C 60 4, 130 15, 210 9 S 350 3, 430 9 M-10 27 C 70 33, 150 21, 230 28 S 360 32, 430 27 M-10 45 C 50 40, 140 50, 200 44 S 340 41, 430 45"
            stroke={stripe}
            strokeWidth={8}
            fill="none"
          />
        </pattern>
      ))}
      <filter id={`${id}-hand`} x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency={0.014} numOctaves={2} seed={seed} result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale={wobble} xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </defs>
  );
};

const ALLOWED = /<(?!\/?(?:g|path|rect|circle|ellipse|line|polyline|polygon)\b)[^>]*>/gi;

/** Only plain shapes, no scripts, links, images or text; marker colours by name. */
export const cleanSvg = (svg: string, id: string) =>
  svg
    .replace(ALLOWED, "")
    .replace(/\s(?:on\w+|href|xlink:href|style|class|filter)\s*=\s*("[^"]*"|'[^']*')/gi, "")
    .replace(/fill\s*=\s*["']([a-z]+)["']/gi, (all, name: string) =>
      MARKERS[name.toLowerCase()] ? `fill="url(#${id}-${name.toLowerCase()})"` : all,
    );
