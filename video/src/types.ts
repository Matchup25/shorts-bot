export type Word = {
  text: string;
  start: number; // seconds
  end: number; // seconds
};

export type Media = {
  type: "video" | "image";
  src: string; // path inside public/
  credit?: string;
  width?: number;
  height?: number;
};

export type Scene = {
  start: number; // seconds
  end: number; // seconds
  headline: string;
  kind: "media" | "stat" | "map";
  media: Media; // for "map" scenes: a dark placeholder (not shown)
  place?: { label: string; country: string; lat: number; lon: number }; // "map" scenes
  media2?: Media; // second shot for the second half of the scene (faster rhythm)
  media3?: Media; // third shot: a new picture about every 2 seconds
  stat?: { value: string; unit: string };
  transition: "zoom" | "whip-left" | "whip-right" | "flash" | "cut" | "fade";
};

export type Flash = {
  start: number; // seconds
  end: number; // seconds
  bg: "black" | "white";
  words: Word[]; // spoken one at a time, big, on the plain screen
};

export type ShortProps = {
  channel: string;
  accent?: string; // channel colour (default yellow)
  look?: "3d"; // "3d": stills get a slow orbiting camera (explainer channel)
  category: string;
  label?: string; // text of the category chip, e.g. "FOOTBALL WEEK" (default: the category)
  audio: string; // path inside public/
  duration: number; // seconds
  scenes: Scene[];
  words: Word[];
  flashes?: Flash[]; // word flashes on black/white (style of the reference reel)
  emphasis?: string[]; // key words (lowercase, letters/digits only) coloured in the captions
  bright?: boolean; // lighter pictures: less darkening over the footage (dynamic style, Dec 22 2026)
  pace?: "doc"; // documentary style (Dec 2026): about 3 s per shot, cuts on the music's beat, soft dissolves
  beats?: number[]; // beats of the background music (seconds), for cutting on the beat
};
