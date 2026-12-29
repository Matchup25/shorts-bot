import React from "react";
import { CalculateMetadataFunction, Composition, Still } from "remotion";
import demo from "./demo-props.json";
import cartoonDemo from "./cartoon/demo.json";
import weeklyDemo from "./weekly/demo-weekly.json";
import illustratedDemo from "./illustrated/demo.json";
import { Cover, type CoverProps } from "./illustrated/Cover";
import { IllustratedShort } from "./illustrated/IllustratedShort";
import type { IllustratedProps } from "./illustrated/types";
import { CartoonCover, CartoonShort, type CartoonCoverProps, type CartoonProps } from "./cartoon/CartoonShort";
import { NewsShort } from "./NewsShort";
import type { ShortProps } from "./types";
import type { ThumbProps, WeeklyProps } from "./weekly/types";
import { WeeklyShow } from "./weekly/WeeklyShow";
import { WeeklyThumb } from "./weekly/WeeklyThumb";
import { AvatarOption, ChannelAvatar, ChannelBanner } from "./brand/ChannelArt";

const FPS = 30;

const shortMeta: CalculateMetadataFunction<ShortProps> = ({ props }) => ({
  durationInFrames: Math.max(30, Math.ceil(props.duration * FPS)),
});

const illustratedMeta: CalculateMetadataFunction<IllustratedProps> = ({ props }) => ({
  durationInFrames: Math.max(30, Math.ceil(props.duration * FPS)),
});

const cartoonMeta: CalculateMetadataFunction<CartoonProps> = ({ props }) => ({
  durationInFrames: Math.max(30, Math.ceil(props.duration * FPS)),
});

const weeklyMeta: CalculateMetadataFunction<WeeklyProps> = ({ props }) => ({
  durationInFrames: Math.max(30, Math.ceil(props.duration * FPS)),
});

const thumbDemo: ThumbProps = {
  dateRange: "NOV 16 – 22, 2026",
  storyCount: 15,
  topHeadline: "Example headline of the week",
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="NewsShort"
      component={NewsShort}
      durationInFrames={1350}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={demo as ShortProps}
      calculateMetadata={shortMeta}
    />
    <Composition
      id="Cover"
      component={Cover}
      durationInFrames={120}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={{ channel: "World in a Shot", kicker: "Orkney, Scotland", lines: ["53-SECOND", "FLIGHT"], hot: 0, color: "blue", layout: 0 } as CoverProps}
    />
    <Composition
      id="IllustratedShort"
      component={IllustratedShort}
      durationInFrames={900}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={illustratedDemo as IllustratedProps}
      calculateMetadata={illustratedMeta}
    />
    <Composition
      id="CartoonShort"
      component={CartoonShort}
      durationInFrames={1500}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={cartoonDemo as CartoonProps}
      calculateMetadata={cartoonMeta}
    />
    <Composition
      id="CartoonCover"
      component={CartoonCover}
      durationInFrames={1}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={{ color: "orange", lines: ["10 OF", "8,000"], hot: 1, sprites: {} } as CartoonCoverProps}
    />
    <Composition
      id="WeeklyShow"
      component={WeeklyShow}
      durationInFrames={27000}
      fps={FPS}
      width={1920}
      height={1080}
      defaultProps={weeklyDemo as WeeklyProps}
      calculateMetadata={weeklyMeta}
    />
    <Still id="WeeklyThumb" component={WeeklyThumb} width={1280} height={720} defaultProps={thumbDemo} />
    <Still id="ChannelAvatar" component={ChannelAvatar} width={800} height={800} />
    <Still id="ChannelBanner" component={ChannelBanner} width={2560} height={1440} />
    <Still id="AvatarOption" component={AvatarOption} width={800} height={800} defaultProps={{ v: 1 }} />
  </>
);
