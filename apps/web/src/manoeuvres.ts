// The chart's tacks and gybes (SCRUM-1124).
//
// A routed leg is a line of points; each point keeps the heading and the true wind angle it was
// steered at. The server finds each turn across the wind's axis and hands the leg its manoeuvres,
// so the page draws them and counts them without a second rule. A walked leg is a straight line
// with no points, and a plan saved before the reading existed carries no marks.

import type { Manoeuvre, ManoeuvreKind, PlannedLeg } from "./api";
import { clock } from "./format";

/** One manoeuvre on the chart: the plan's mark, with the leg it belongs to. */
export type ManoeuvreMark = Manoeuvre & { leg: number };

/** Every tack and gybe in the plan, in leg and point order. */
export function planManoeuvres(legs: readonly PlannedLeg[]): ManoeuvreMark[] {
  return legs.flatMap((leg) =>
    (leg.manoeuvres ?? []).map((mark) => ({ ...mark, leg: leg.index })),
  );
}

/** How many tacks and how many gybes the plan's routed legs make. */
export function manoeuvreCounts(marks: readonly Manoeuvre[]): { tacks: number; gybes: number } {
  return {
    tacks: marks.filter((mark) => mark.kind === "tack").length,
    gybes: marks.filter((mark) => mark.kind === "gybe").length,
  };
}

/**
 * The two marks as the chart and its key draw them: a letter, and a shape that tells them apart
 * without colour — a tack is a square, a gybe a round badge.
 */
export const MANOEUVRE_STYLE: Record<
  ManoeuvreKind,
  { label: string; letter: string; note: string; shape: string }
> = {
  tack: {
    label: "Tack",
    letter: "T",
    note: "a turn through the wind's bow",
    shape: "rounded-[0.2rem]",
  },
  gybe: {
    label: "Gybe",
    letter: "G",
    note: "a turn through dead downwind",
    shape: "rounded-full",
  },
};

const MANOEUVRE_MARK_CLASS =
  "flex h-[1.1rem] w-[1.1rem] items-center justify-center border border-ink bg-panel text-[0.78rem] leading-none font-bold text-ink";

/** One tack or gybe as the chart's marker: a DOM element, like the marks and the sail chips. */
export function manoeuvreMarkElement(mark: Manoeuvre): HTMLElement {
  const style = MANOEUVRE_STYLE[mark.kind];
  const element = document.createElement("div");
  element.dataset.mapMarker = "1";
  element.className = `${MANOEUVRE_MARK_CLASS} ${style.shape}`;
  element.dataset.manoeuvre = mark.kind;
  element.textContent = style.letter;
  const title = `${style.label} at ${clock(mark.arrived_at)}`;
  element.title = title;
  element.setAttribute("role", "img");
  element.setAttribute("aria-label", title);
  return element;
}
