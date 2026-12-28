// A mark's symbol, decided once, so the chart and the key beside it cannot disagree (SCRUM-819).
//
// The chart symbol (SCRUM-1423) follows the role and rounding side of the mark: a round mark kept
// to port is a red triangle, kept to starboard a green square, and with no side a neutral circle.
// A start, finish or log mark draws its own line symbol. A comment is a badge beside the symbol,
// not a shape of its own, so the shape always says how the mark is rounded.
//
// `shape`, `tone` and `side` keep the older print/export fields until T7 (SCRUM-1421) moves the
// printed picture to the new symbols. The chart reads `glyph`, `role` and `comment`.

import { type MarkRole, type Waypoint, roleOf } from "./waypoints";

/** The chart's own shape names for a mark symbol. */
export type MarkGlyph = "triangle" | "square" | "circle" | "start" | "finish" | "log";
/** The shape name the printed picture still reads. Open so T7 can extend it without breaking print. */
export type SymbolShape = "circle" | "square" | "diamond" | (string & {});
/** Which colour the symbol takes; the chart maps these to its own tokens. */
export type SymbolTone = "plain" | "port" | "starboard" | "comment";

export type MarkSymbol = {
  /** The mark's role: round, start, finish or log. */
  role: MarkRole;
  /** The symbol the chart and its key draw (SCRUM-1423). */
  glyph: MarkGlyph;
  /** Legacy shape for the printed picture until T7. */
  shape: SymbolShape;
  tone: SymbolTone;
  /** The side, when the mark has one, for the printed picture until T7. */
  side: "P" | "S" | "";
  /** True when the mark carries a non-empty comment: the chart draws an amber dot beside it. */
  comment: boolean;
  /** What the symbol says, in words: the marker's accessible name and the key's own label. */
  meaning: string;
};

/**
 * A constraint is a side the planner can read — port or starboard. `"none"` (and an absent
 * `rounding`) is a mark rounded normally: the crew chose "no side", which changes nothing.
 */
function constrainedSide(rounding: Waypoint["rounding"]): "port" | "starboard" | null {
  return rounding === "port" || rounding === "starboard" ? rounding : null;
}

function glyphFor(role: MarkRole, side: "port" | "starboard" | null): MarkGlyph {
  if (role !== "round") {
    return role;
  }
  if (side === "port") {
    return "triangle";
  }
  if (side === "starboard") {
    return "square";
  }
  return "circle";
}

function meaningFor(
  role: MarkRole,
  side: "port" | "starboard" | null,
  comment: boolean,
): string {
  if (role === "start") {
    return "start line";
  }
  if (role === "finish") {
    return "finish line";
  }
  if (role === "log") {
    return "log line";
  }
  if (side !== null) {
    return `keep to ${side}`;
  }
  return comment ? "has a comment" : "no constraint or comment";
}

export function markSymbol(waypoint: Waypoint): MarkSymbol {
  const side = constrainedSide(waypoint.rounding);
  const role = roleOf(waypoint);
  const comment = (waypoint.note ?? "").trim() !== "";
  // The printed picture's shape keeps its old precedence (constraint, then comment) until T7.
  const shape: SymbolShape = side !== null ? "diamond" : comment ? "square" : "circle";
  return {
    role,
    glyph: glyphFor(role, side),
    shape,
    tone: side ?? "plain",
    side: side === "port" ? "P" : side === "starboard" ? "S" : "",
    comment,
    meaning: meaningFor(role, side, comment),
  };
}

/**
 * What a mark says on hover and on focus (SCRUM-849): the same three facts its modal shows, in the
 * modal's own words. The browser's native tooltip sat away from the mark and covered it, and a
 * reader could not tell which mark it described; this one is anchored to the mark it belongs to.
 */
export function markTooltip(
  waypoint: Waypoint,
  frame: string,
): { heading: string; side: string; position: string } {
  return {
    heading: `${frame} ${waypoint.name}`,
    side: markSymbol(waypoint).meaning,
    position: `${waypoint.latitude}, ${waypoint.longitude}`,
  };
}

/**
 * Which side of the symbol a side's letter is drawn on (SCRUM-848): P on the mark's left, S on its
 * right, so the letter sits on the side the crew must leave. No side draws no letter.
 */
export function sidePlacement(side: MarkSymbol["side"]): "left" | "right" | "none" {
  return side === "P" ? "left" : side === "S" ? "right" : "none";
}

/**
 * The chart's mark key (SCRUM-1423): the rounding shapes, the line marks and the comment badge.
 * The old wording for port/starboard and comments stays in the labels so the mark dialog's own
 * test and copy still read them; the labels add the new shape words.
 */
export const SYMBOL_KEY: readonly {
  glyph: MarkGlyph;
  tone: SymbolTone;
  comment?: boolean;
  label: string;
}[] = [
  { glyph: "triangle", tone: "port", label: "round to port (red triangle)" },
  { glyph: "square", tone: "starboard", label: "round to starboard (green square)" },
  { glyph: "circle", tone: "plain", label: "no side (neutral circle)" },
  { glyph: "start", tone: "plain", label: "Start line with flag" },
  { glyph: "finish", tone: "plain", label: "Finish line with checkered flag" },
  { glyph: "log", tone: "plain", label: "Log line with clock" },
  {
    glyph: "circle",
    tone: "plain",
    comment: true,
    label: "a comment (a constraint wins) - amber dot badge",
  },
];

/** The waypoint key entries: a circle for every waypoint, a star for a sail change, and the lock. */
export const WAYPOINT_KEY: readonly {
  kind: "waypoint" | "sail_change" | "lock";
  label: string;
  note: string;
}[] = [
  {
    kind: "waypoint",
    label: "Waypoint",
    note: "a small circle with its id: start, tack, gybe or user",
  },
  { kind: "sail_change", label: "Sail change", note: "a star with its id" },
  { kind: "lock", label: "User-moved waypoint", note: "a lock glyph badge on the waypoint" },
];
