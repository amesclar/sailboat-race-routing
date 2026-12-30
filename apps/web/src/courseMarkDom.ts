// The DOM each chart marker is made of: a course mark with its tooltip, one route finding, the
// pill a searched place shows (SCRUM-992), and the plan's waypoint and sail-change symbols
// (SCRUM-1423). Plain elements, with no map, so a test can build them.

import {
  COMMENT_BADGE_CLASS,
  GLYPH_CLASS,
  LOCK_BADGE_CLASS,
  MARK_LINE_CLASS,
  MARK_LOG_LINE_CLASS,
  MARKER_TEXT_CLASS,
  SAIL_STAR_CLASS,
  WAYPOINT_CIRCLE_CLASS,
} from "./markStyle";
import { markSymbol, markTooltip, type MarkGlyph } from "./markSymbol";
import type { SailChange } from "./printing";
import { FINDING_STYLE, type ValidationFinding } from "./validation";
import type { PlanWaypoint, Waypoint } from "./waypoints";

/** The line symbol for a start, finish or log mark: a short line across the course with its mark. */
function lineSymbolElement(glyph: "start" | "finish" | "log", label: string, frame: string): HTMLElement {
  const symbol = document.createElement("span");
  symbol.dataset.glyph = glyph;
  symbol.className = "relative inline-flex flex-col items-center";
  const line = document.createElement("span");
  line.className = glyph === "log" ? MARK_LOG_LINE_CLASS : MARK_LINE_CLASS;
  symbol.append(line);
  if (glyph !== "log") {
    const flag = document.createElement("span");
    flag.className =
      "absolute -top-[0.7rem] left-1/2 -translate-x-1/2 rounded bg-panel/90 px-[0.1rem] text-[0.72rem] leading-none text-ink";
    flag.textContent = glyph === "start" ? "⚑" : "🏁";
    symbol.append(flag);
  }
  const caption = document.createElement("span");
  caption.className =
    `mt-[0.1rem] inline-flex items-center gap-[0.1rem] rounded bg-panel/90 px-[0.15rem] ${MARKER_TEXT_CLASS} leading-none font-bold text-ink`;
  if (glyph === "log") {
    const clock = document.createElement("span");
    clock.textContent = "◷";
    clock.setAttribute("aria-hidden", "true");
    caption.append(clock);
  }
  const words = document.createElement("span");
  words.textContent = label;
  const markFrame = document.createElement("span");
  markFrame.textContent = frame;
  markFrame.className = "font-normal opacity-75";
  caption.append(words, markFrame);
  symbol.append(caption);
  return symbol;
}

/** The shape part of a round mark: triangle for port, square for starboard, circle for no side. */
function roundSymbolElement(glyph: "triangle" | "square" | "circle", frame: string): HTMLElement {
  const shape = document.createElement("span");
  shape.dataset.glyph = glyph;
  const base =
    glyph === "triangle"
      ? `relative inline-flex h-7 min-w-9 items-end justify-center px-[0.2rem] pb-[0.15rem] ${MARKER_TEXT_CLASS} font-bold whitespace-nowrap`
      : `relative inline-flex h-7 min-w-9 items-center justify-center px-[0.2rem] ${MARKER_TEXT_CLASS} font-bold whitespace-nowrap`;
  shape.className = `${base} ${GLYPH_CLASS[glyph]}`;
  const text = document.createElement("span");
  text.textContent = frame;
  shape.append(text);
  return shape;
}

/** One mark on the chart: its frame, its role symbol and the amber comment dot when it has one. */
export function markElement(
  waypoint: Waypoint,
  frame: string,
  selected: boolean,
): HTMLButtonElement {
  const symbol = markSymbol(waypoint);
  const element = document.createElement("button");
  element.type = "button";
  element.dataset.mapMarker = "1";
  element.dataset.glyph = symbol.glyph;
  element.dataset.role = symbol.role;
  element.className =
    "group relative inline-flex cursor-pointer items-center justify-center border-0 bg-transparent p-0";
  const shape =
    symbol.glyph === "start" || symbol.glyph === "finish" || symbol.glyph === "log"
      ? lineSymbolElement(
          symbol.glyph,
          symbol.glyph === "log" ? waypoint.name : symbol.glyph === "start" ? "Start" : "Finish",
          frame,
        )
      : roundSymbolElement(symbol.glyph as "triangle" | "square" | "circle", frame);
  if (selected) {
    shape.classList.add("ring-2", "ring-accent");
  }
  element.append(shape);
  if (symbol.comment) {
    const badge = document.createElement("span");
    badge.dataset.commentBadge = "true";
    badge.className = COMMENT_BADGE_CLASS;
    badge.setAttribute("aria-hidden", "true");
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

const WAYPOINT_LABELS: Record<Exclude<PlanWaypoint["kind"], "sail_change">, string> = {
  start: "Start",
  tack: "Tack",
  gybe: "Gybe",
  user: "Waypoint",
};

/** One plan waypoint: a small circle with its id, or a star with its id for a sail change. */
export function waypointElement(waypoint: PlanWaypoint): HTMLElement {
  const element = document.createElement("div");
  element.dataset.mapMarker = "1";
  element.dataset.waypoint = waypoint.kind;
  element.dataset.waypointKind = waypoint.kind;
  element.dataset.waypointId = waypoint.id;
  element.dataset.userMoved = String(waypoint.user_moved);
  element.className = "relative inline-flex items-center justify-center";
  const locked = waypoint.user_moved ? ", user moved, locked" : "";
  if (waypoint.kind === "sail_change") {
    const star = document.createElement("span");
    star.className = SAIL_STAR_CLASS;
    star.dataset.glyph = "star";
    const glyph = document.createElement("span");
    glyph.className = "text-[0.95rem] leading-none text-accent";
    glyph.textContent = "★";
    glyph.setAttribute("aria-hidden", "true");
    const id = document.createElement("span");
    id.textContent = waypoint.id;
    star.append(glyph, id);
    element.append(star);
    const title = `Sail change waypoint ${waypoint.id}${locked}`;
    element.title = title;
    element.setAttribute("role", "img");
    element.setAttribute("aria-label", title);
  } else {
    const circle = document.createElement("span");
    circle.className = WAYPOINT_CIRCLE_CLASS;
    circle.dataset.glyph = "waypoint-circle";
    circle.textContent = waypoint.id;
    element.append(circle);
    const title = `${WAYPOINT_LABELS[waypoint.kind]} waypoint ${waypoint.id}${locked}`;
    element.title = title;
    element.setAttribute("role", "img");
    element.setAttribute("aria-label", title);
  }
  if (waypoint.user_moved) {
    const lock = document.createElement("span");
    lock.className = LOCK_BADGE_CLASS;
    lock.dataset.lockBadge = "true";
    lock.textContent = "🔒";
    lock.setAttribute("aria-hidden", "true");
    element.append(lock);
  }
  return element;
}

/** A leg's sail change before the plan carries waypoints: the same star with the leg's id. */
export function sailChangeMarkerElement(change: SailChange): HTMLElement {
  return waypointElement({
    id: change.waypoint,
    latitude: change.latitude,
    longitude: change.longitude,
    kind: "sail_change",
    order: 0,
    user_moved: false,
  });
}

/** One finding on the chart: its level's colour, and a mark that is not a level's twin. */
export function findingElement(finding: ValidationFinding, selected: boolean): HTMLButtonElement {
  const style = FINDING_STYLE[finding.level];
  const element = document.createElement("button");
  element.type = "button";
  element.dataset.mapMarker = "1";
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
  element.dataset.mapMarker = "1";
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

export type { MarkGlyph };
