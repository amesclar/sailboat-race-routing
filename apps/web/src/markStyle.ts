// The mark's shape and colour as classes, in one place: the chart's markers (SCRUM-819) and the key
// the mark's modal shows (SCRUM-883) read the same tables, so a triangle in the key is the triangle
// on the water (SCRUM-1423).

import type { SymbolShape, SymbolTone } from "./markSymbol";

/** Legacy shape classes for the printed picture until T7. */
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

/** The chart's round-mark glyphs: shape and colour together, without a size. */
export const GLYPH_CLASS: Record<"triangle" | "square" | "circle", string> = {
  triangle: "bg-[#d64545] text-white [clip-path:polygon(50%_0,100%_100%,0_100%)]",
  square: "rounded-[0.2rem] border-2 border-good bg-good text-sea",
  circle: "rounded-full border-2 border-accent bg-sea text-accent",
};

/** The amber dot beside a mark that carries a comment. */
export const COMMENT_BADGE_CLASS =
  "absolute -top-[0.25rem] -right-[0.25rem] z-[2] h-2 w-2 rounded-full border border-sea bg-warn-edge";

/** The chart's marker label size: readable at 100% zoom (SCRUM-1461). */
export const MARKER_TEXT_CLASS = "text-[0.72rem]";

/** The chart's waypoint circle, sail-change star and lock badge (SCRUM-1423, SCRUM-1461). */
export const WAYPOINT_CIRCLE_CLASS =
  "inline-flex h-6 min-w-6 items-center justify-center rounded-full border border-ink bg-panel px-[0.15rem] text-[0.72rem] leading-none font-bold text-ink";
export const SAIL_STAR_CLASS =
  "inline-flex items-center gap-[0.15rem] rounded bg-panel/90 px-[0.15rem] text-[0.72rem] leading-none font-bold text-ink";
export const LOCK_BADGE_CLASS =
  "pointer-events-none absolute -top-[0.45rem] -right-[0.45rem] z-[2] text-[0.65rem] leading-none";
export const MARK_LINE_CLASS = "block w-10 border-t-2 border-ink";
export const MARK_LOG_LINE_CLASS = "block w-10 border-t border-dashed border-ink";
