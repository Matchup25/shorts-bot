import { geoMercator, geoPath } from "d3-geo";
import type { Feature, Geometry, MultiPolygon, Polygon } from "geojson";
import React, { useMemo } from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { HAND } from "../fonts";
import { clamp } from "../theme";
import { findCountry } from "../weekly/geo";
import { Emoji } from "./Emoji";
import { cleanSvg, INK } from "./Marker";
import type { Layer, MapSpec } from "./types";

const out = Easing.out(Easing.cubic);

/** One drawn layer with its motion. */
export const DrawnLayer: React.FC<{ layer: Layer; id: string; length: number }> = ({ layer, id, length }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const f = frame - Math.round((layer.at ?? 0) * length);
  const t = f / fps;
  const [px, py] = layer.pivot ?? [500, 500];
  const html = useMemo(() => cleanSvg(layer.svg, id), [layer.svg, id]);
  const motion = layer.motion ?? "none";
  const appear = spring({ frame: f, fps, config: { damping: 12, stiffness: 170, mass: 0.7 } });
  const at = (s: number) => `translate(${px} ${py}) scale(${s}) translate(${-px} ${-py})`;

  const far = 1150 / (layer.place?.[2] ?? 1); // travel in screen units, also when the drawing is scaled
  let transform = "";
  let opacity = f < 0 ? 0 : 1;
  const enter = interpolate(t, [0, 0.75], [1, 0], { ...clamp, easing: out });
  const bump = Math.sin(t * 14) * 2.2; // small bounce of something driving
  if (motion === "pop") transform = at(Math.max(0.001, appear));
  else if (motion === "slam") {
    const s = interpolate(f, [0, 4, 7, 11], [3.2, 0.94, 1.04, 1], clamp);
    transform = `${at(s)} rotate(${interpolate(f, [0, 5], [-14, 0], clamp)} ${px} ${py})`;
  } else if (motion === "enter-left") transform = `translate(${-far * enter} ${enter > 0.01 ? bump : 0})`;
  else if (motion === "enter-right") transform = `translate(${far * enter} ${enter > 0.01 ? bump : 0})`;
  else if (motion === "enter-top") transform = `translate(0 ${-far * enter})`;
  else if (motion === "enter-bottom") transform = `translate(0 ${far * enter})`;
  else if (motion === "cross-right" || motion === "cross-left") {
    const rest = Math.max(1, length - Math.round((layer.at ?? 0) * length));
    const p = interpolate(f, [0, rest], [-1, 1], clamp);
    transform = `translate(${(motion === "cross-right" ? 1 : -1) * p * far * 0.87} ${bump})`;
  } else if (motion === "float") transform = `translate(${Math.sin(t * 1.3) * 10} ${Math.sin(t * 2.1) * 16})`;
  else if (motion === "sway") transform = `rotate(${Math.sin(t * 2.4) * 5} ${px} ${py})`;
  else if (motion === "spin") transform = `rotate(${t * 360 * (layer.turns ?? 1.5)} ${px} ${py})`;
  else if (motion === "shake") transform = `translate(${Math.sin(t * 42) * 7} ${Math.cos(t * 37) * 5})`;
  else if (motion === "pulse") transform = at(1 + 0.06 * Math.sin(t * 6));
  else if (motion === "draw") opacity = f < 0 ? 0 : 1;

  const flip = layer.flip ? `translate(${layer.size ?? 1000} 0) scale(-1 1)` : undefined;
  const draw = motion === "draw" ? interpolate(t, [0, 0.9], [0, 1], { ...clamp, easing: Easing.inOut(Easing.quad) }) : 1;
  const place = layer.place ? `translate(${layer.place[0]} ${layer.place[1]}) scale(${layer.place[2]}) ` : "";
  return (
    <g transform={place + transform || undefined} opacity={opacity}>
      {layer.emoji ? (
        // never quite still: after it has arrived, every drawing keeps breathing a little
        <g transform={`rotate(${Math.sin(t * 2.6 + px) * 2.2} ${px} ${(layer.size ?? 300) * 0.95}) translate(0 ${-Math.abs(Math.sin(t * 2.6 + px)) * 9})`}>
          <Emoji body={layer.emoji} size={layer.size ?? 300} flip={layer.flip} uid={`${id}-${layer.id}`} />
        </g>
      ) : motion === "draw" ? (
        <>
          <g opacity={interpolate(t, [0.55, 1.1], [0, 1], clamp)} dangerouslySetInnerHTML={{ __html: html }} />
          {/* the pen: the same shapes without colour, their lines growing */}
          <g
            className="pen"
            style={{ ["--d" as string]: `${1 - draw}` }}
            dangerouslySetInnerHTML={{
              __html: html
                .replace(/fill="[^"]*"/g, 'fill="none"')
                .replace(/<(path|rect|circle|ellipse|line|polyline|polygon)\b/g, '<$1 pathLength="1" stroke-dasharray="1 1.05" style="stroke-dashoffset:var(--d)"'),
            }}
          />
        </>
      ) : (
        <g transform={flip}>
          <g dangerouslySetInnerHTML={{ __html: html }} />
          {(layer.parts ?? []).map((p) => (
            <DrawnLayer key={p.id} layer={p} id={id} length={length} />
          ))}
        </g>
      )}
      {motion === "draw" || layer.emoji
        ? (layer.parts ?? []).map((p) => <DrawnLayer key={p.id} layer={p} id={id} length={length} />)
        : null}
    </g>
  );
};

/** The biggest pieces of a country (far-away islands would make it tiny). */
const mainland = (c: Feature<Geometry>): Feature<Geometry> => {
  if (c.geometry.type !== "MultiPolygon") return c;
  const polys = (c.geometry as MultiPolygon).coordinates;
  const box = (p: number[][][]) => {
    const xs = p[0].map((q) => q[0]);
    const ys = p[0].map((q) => q[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  };
  const size = (b: number[]) => (b[2] - b[0]) * (b[3] - b[1]);
  const boxes = polys.map(box);
  const big = boxes.reduce((a, b) => (size(b) > size(a) ? b : a));
  const w = Math.max(4, (big[2] - big[0]) * 0.6);
  const h = Math.max(4, (big[3] - big[1]) * 0.6);
  const keep = polys.filter((_, i) => {
    const b = boxes[i];
    return b[2] > big[0] - w && b[0] < big[2] + w && b[3] > big[1] - h && b[1] < big[3] + h;
  });
  return { ...c, geometry: { type: "MultiPolygon", coordinates: keep } as unknown as Polygon };
};

/** A country that draws itself, with pins and a route that grows like a marker line. */
export const DrawnMap: React.FC<{ map: MapSpec; id: string }> = ({ map, id }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const { d, project } = useMemo(() => {
    const c = findCountry(map.country);
    const shape = c ? mainland(c) : undefined;
    const projection = geoMercator();
    if (shape) projection.fitExtent([[130, 90], [870, 940]], shape);
    return { d: shape ? (geoPath(projection)(shape) ?? "") : "", project: (lat: number, lon: number) => projection([lon, lat]) ?? [500, 500] };
  }, [map.country]);
  const line = interpolate(t, [0, 0.9], [0, 1], { ...clamp, easing: Easing.inOut(Easing.quad) });
  const route = (map.route ?? []).map(([lat, lon]) => project(lat, lon));
  const grow = interpolate(t, [1.0, 2.0], [0, 1], { ...clamp, easing: Easing.inOut(Easing.quad) });
  return (
    <g>
      <path d={d} fill={`url(#${id}-${map.color ?? "yellow"})`} stroke="none" opacity={interpolate(t, [0.35, 0.85], [0, 1], clamp)} />
      <path d={d} fill="none" stroke={INK} strokeWidth={6} strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - line} />
      {route.length > 1 ? (
        <path
          d={`M${route.map((p) => p.join(" ")).join(" L")}`}
          fill="none"
          stroke="#F2543D"
          strokeWidth={16}
          strokeLinecap="round"
          strokeLinejoin="round"
          pathLength={1}
          strokeDasharray="1 1"
          strokeDashoffset={1 - grow}
        />
      ) : null}
      {(map.pins ?? []).map((p, i) => {
        const [x, y] = project(p.lat, p.lon);
        const s = spring({ frame: frame - Math.round((0.8 + i * 0.35) * fps), fps, config: { damping: 9, stiffness: 190, mass: 0.6 } });
        const left = p.side ? p.side === "left" : x > 560;
        return (
          <g key={p.label} transform={`translate(${x} ${y}) scale(${Math.max(0.001, s)})`}>
            <path d="M0 0 C -44 -58 -46 -112 0 -116 C 46 -112 44 -58 0 0 Z" fill={`url(#${id}-red)`} stroke={INK} strokeWidth={6} strokeLinejoin="round" />
            <circle cx={0} cy={-76} r={15} fill="white" stroke={INK} strokeWidth={5} />
            <text x={left ? -58 : 58} y={-56} textAnchor={left ? "end" : "start"} fontFamily={HAND} fontSize={66} fill={INK} stroke="white" strokeWidth={12} paintOrder="stroke">
              {p.label.toUpperCase()}
            </text>
          </g>
        );
      })}
    </g>
  );
};
