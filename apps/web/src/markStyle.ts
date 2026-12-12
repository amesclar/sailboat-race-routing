// The mark's shape and colour as classes, in one place: the chart's markers (SCRUM-819) and the key
// the mark's modal shows (SCRUM-883) read the same two tables, so a diamond in the key is the diamond
// on the water.

import type { SymbolShape, SymbolTone } from "./markSymbol";

export const SHAPE_CLASS: Record<SymbolShape, string> = {
  circle: "rounded-full",
  square: "rounded-[0.2rem]",
  diamond: "rotate-45 rounded-[0.15rem]",
};

export const TONE_CLASS: Record<SymbolTone, string> = {
  plain: "border-accent bg-sea text-accent",
  port: "border-alert-edge bg-alert-bg text-alert-ink",
  starboard: "border-good bg-sea text-good",
  comment: "border-warn-edge bg-warn-bg text-warn-ink",
};
