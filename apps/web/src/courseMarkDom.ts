// The DOM each chart marker is made of: a course mark with its tooltip, one route finding, and the
// pill a searched place shows (SCRUM-992). Plain elements, with no map, so a test can build them.

import { markSymbol, markTooltip, sidePlacement } from "./markSymbol";
import { SHAPE_CLASS, TONE_CLASS } from "./markStyle";
import { FINDING_STYLE, type ValidationFinding } from "./validation";
import type { Waypoint } from "./waypoints";

/** One mark on the chart: its frame, its symbol, and the side letter when it carries one. */
export function markElement(
  waypoint: Waypoint,
  frame: string,
  selected: boolean,
): HTMLButtonElement {
  const symbol = markSymbol(waypoint);
  const element = document.createElement("button");
  element.type = "button";
  element.className =
    "group relative inline-flex cursor-pointer items-center justify-center border-0 bg-transparent p-0";
  const shape = document.createElement("span");
  shape.className = [
    // A thicker band, so the side's colour reads at chart size rather than as a hairline round the
    // frame (SCRUM-912).
    "relative inline-flex h-6 w-6 items-center justify-center border-2 text-[0.6rem] font-bold",
    SHAPE_CLASS[symbol.shape],
    TONE_CLASS[symbol.tone],
    selected ? "ring-2 ring-accent" : "",
  ]
    .filter(Boolean)
    .join(" ");
  const text = document.createElement("span");
  text.className = `relative ${symbol.shape === "diamond" ? "-rotate-45" : ""}`;
  text.textContent = frame;
  shape.append(text);
  // The shape goes on first, so the side's letter is painted over it rather than under it
  // (SCRUM-1017): the letter sat behind the shape and read as missing.
  element.append(shape);
  // The letter sits on the side it names, and outside the rotated text so a diamond's turn never
  // tips it over (SCRUM-848).
  if (symbol.side !== "") {
    const badge = document.createElement("span");
    const edge = sidePlacement(symbol.side) === "left" ? "-left-[0.4rem]" : "-right-[0.4rem]";
    badge.className = `absolute top-1/2 z-[1] -translate-y-1/2 rounded-full bg-sea px-[0.15rem] text-[0.55rem] font-bold leading-none text-ink ${edge}`;
    badge.textContent = symbol.side;
    element.append(badge);
  }
  // The tooltip is anchored to this mark and reads the same as its modal (SCRUM-849); the native
  // title was drawn away from the mark and hid it instead of naming it.
  const tooltip = markTooltip(waypoint, frame);
  const tip = document.createElement("span");
  tip.className =
    "pointer-events-none absolute bottom-[calc(100%+0.3rem)] left-1/2 z-[1] hidden w-max max-w-[13rem] -translate-x-1/2 flex-col gap-[0.1rem] rounded-[0.35rem] border border-hairline bg-panel/95 px-[0.45rem] py-[0.25rem] text-left text-[0.68rem] leading-tight font-normal text-ink shadow-lg group-hover:flex group-focus-visible:flex";
  const heading = document.createElement("span");
  heading.className = "font-bold";
  heading.textContent = tooltip.heading;
  const sideText = document.createElement("span");
  sideText.className = "text-muted";
  sideText.textContent = tooltip.side;
  const place = document.createElement("span");
  place.className = "tabular-nums text-muted";
  place.textContent = tooltip.position;
  tip.append(heading, sideText, place);
  element.append(tip);
  // The accessible name is those three facts, so a screen reader hears what the tooltip shows.
  element.setAttribute("aria-label", `${tooltip.heading} — ${tooltip.side}, ${tooltip.position}`);
  return element;
}

/** One finding on the chart: its level's colour, and a mark that is not a level's twin. */
export function findingElement(finding: ValidationFinding, selected: boolean): HTMLButtonElement {
  const style = FINDING_STYLE[finding.level];
  const element = document.createElement("button");
  element.type = "button";
  element.className =
    "inline-flex h-5 w-5 cursor-pointer items-center justify-center rounded-full border text-[0.7rem] font-bold" +
    ` ${style.marker}${selected ? " ring-2 ring-accent" : ""}`;
  element.textContent = finding.level === "blocking" ? "×" : "!";
  element.title = `${style.label}: ${finding.message} (${finding.code})`;
  element.setAttribute("aria-label", element.title);
  return element;
}

/** A searched place on the water: its name over the precision its capture earned. */
export function placeMarkerElement(label: string, detail: string): HTMLDivElement {
  const element = document.createElement("div");
  element.dataset.testid = "place-marker";
  element.className =
    "flex flex-col items-center gap-[0.1rem] rounded-[0.35rem] border border-hairline bg-panel/95 px-[0.45rem] py-[0.25rem] text-center text-[0.68rem] leading-tight text-ink shadow-lg";
  const name = document.createElement("span");
  name.className = "font-bold";
  name.textContent = label;
  const line = document.createElement("span");
  line.className = "tabular-nums text-[0.62rem] text-muted";
  line.textContent = detail;
  element.append(name, line);
  return element;
}
