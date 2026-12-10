// The chart's sail-change marks (SCRUM-840).
//
// The plan changes sail at a point and a minute in its schedule; the printed plan draws a chip there
// (SCRUM-830). The chart had none, so a crew could read the schedule or the sheet but not the water.
// This module draws the same chip on the chart: a white box with a dark edge and the `▾` prefix the
// print uses, then the time it happens, because a mark on the water without a minute says nothing.
//
// The chip's words live here and the print keeps them one degree smaller: the same box, edge and
// prefix, at the size paper and a screen each need. `sailMarkers.test.ts` holds the words.

import { elapsed } from "./format";
import type { SailChange } from "./printing";

/** The chip's words: the print's `▾ sail`, then how long after the start the change happens. */
export function sailChipText(change: SailChange): string {
  return `▾ ${change.sail} · ${elapsed(change.from)}`;
}

/** What the chip says in full, for its tooltip and a screen reader: the sail, the minute, the mark. */
export function sailChipTitle(change: SailChange): string {
  return `Sail changes to ${change.sail}, ${elapsed(change.from)} after the start, at ${change.mark}`;
}

/** The chip's box: the print chip's white ground, dark edge and tight padding, at screen size. */
export const SAIL_CHIP_CLASS =
  "whitespace-nowrap border border-black bg-white px-[0.18rem] text-[0.68rem] leading-[1.25] text-black";

/** One change as the chart's marker: a DOM element, like the marks and the weather glyphs. */
export function sailElement(change: SailChange): HTMLElement {
  const element = document.createElement("div");
  element.className = SAIL_CHIP_CLASS;
  element.dataset.sailChange = change.sail;
  element.textContent = sailChipText(change);
  element.title = sailChipTitle(change);
  element.setAttribute("role", "img");
  element.setAttribute("aria-label", sailChipTitle(change));
  return element;
}
