// A mark's symbol, decided once, so the chart and the key beside it cannot disagree (SCRUM-819).
//
// Three flavours, told apart by shape first and colour second — a crew looking at a chart on a phone
// in the sun gets nothing from a colour alone, and a colour-blind crew gets nothing from it either.
// The precedence is the ticket's: a mark that carries a routing constraint reads as constrained even
// when it also carries a note, because the constraint is the thing the planner acts on; the note is
// still in the modal, one click away.

import type { Waypoint } from "./waypoints";

export type SymbolShape = "circle" | "square" | "diamond";
export type SymbolFlavour = "plain" | "constrained" | "commented";
/** Which colour the symbol takes; the chart maps these to its own tokens. */
export type SymbolTone = "plain" | "port" | "starboard" | "comment";

export type MarkSymbol = {
  flavour: SymbolFlavour;
  shape: SymbolShape;
  tone: SymbolTone;
  /** The side, when the mark has one, so the side is on the mark and not only in its tooltip. */
  side: "P" | "S" | "";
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

export function markSymbol(waypoint: Waypoint): MarkSymbol {
  const side = constrainedSide(waypoint.rounding);
  if (side !== null) {
    return {
      flavour: "constrained",
      shape: "diamond",
      tone: side,
      side: side === "port" ? "P" : "S",
      meaning: `keep to ${side}`,
    };
  }
  if ((waypoint.note ?? "").trim() !== "") {
    return {
      flavour: "commented",
      shape: "square",
      tone: "comment",
      side: "",
      meaning: "has a comment",
    };
  }
  return {
    flavour: "plain",
    shape: "circle",
    tone: "plain",
    side: "",
    meaning: "no constraint or comment",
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
 * The three flavours as the key beside the chart names them. Ordered plain, constrained, commented
 * so the key reads as the precedence rule: what a mark is, then what it gains.
 */
export const SYMBOL_KEY: readonly {
  shape: SymbolShape;
  tone: SymbolTone;
  /** The letter the glyph carries, so the key shows the same mark as the chart (SCRUM-1017). */
  side: MarkSymbol["side"];
  label: string;
}[] = [
  { shape: "circle", tone: "plain", side: "", label: "no constraint" },
  { shape: "diamond", tone: "port", side: "P", label: "keep to port or starboard" },
  { shape: "square", tone: "comment", side: "", label: "a comment (a constraint wins)" },
];
