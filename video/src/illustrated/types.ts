import type { Word } from "../types";

/** How a drawn layer moves. All drawings live in a 1000 x 1000 square. */
export type Motion =
  | "none" // simply there
  | "pop" // springs up from nothing
  | "slam" // drops in big and fast (opening hit)
  | "draw" // the pen draws its lines, then the colour fills in
  | "enter-left" // drives in from the left and stops in its place
  | "enter-right"
  | "enter-top"
  | "enter-bottom"
  | "cross-right" // crosses the whole picture from left to right
  | "cross-left"
  | "float" // hovers gently
  | "sway" // swings around its pivot (tree, flag, sign)
  | "spin" // turns around its pivot (wheel, propeller, clock hand)
  | "shake"
  | "pulse";

export type Layer = {
  id: string;
  svg: string; // SVG shapes; fill="blue" etc. uses the marker colours below
  motion?: Motion;
  at?: number; // 0-1: when in the scene it starts (default 0)
  pivot?: [number, number]; // for spin, sway, pop, pulse
  turns?: number; // spin: turns per second (default 1.5); with "once": total turns
  emoji?: string; // body of a library drawing (32 x 32), redrawn with markers at "size"
  size?: number;
  flip?: boolean; // mirror it (library vehicles face left)
  name?: string;
  place?: [number, number, number]; // move and resize the whole layer: [x, y, scale]
  parts?: Layer[]; // moving parts that travel with the layer (the wheels of a car)
};

export type MapSpec = {
  country: string;
  pins?: { label: string; lat: number; lon: number; side?: "left" | "right" }[];
  route?: [number, number][]; // [lat, lon] points
  color?: string;
};

export type DrawnScene = {
  start: number;
  end: number;
  title?: string; // hand-lettered words above the drawing
  layers?: Layer[];
  map?: MapSpec;
  number?: { value: number; unit: string };
};

export type IllustratedProps = {
  channel: string;
  kicker: string; // small line above the headline, e.g. "ORKNEY, SCOTLAND"
  headline: string; // big headline of the opening scene
  audio: string;
  duration: number;
  scenes: DrawnScene[];
  words: Word[];
  emphasis?: string[];
};
