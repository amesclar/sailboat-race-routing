// The triage block both copy buttons paste into a ticket (SCRUM-1091, the footer's own block since
// SCRUM-680). One builder here, read when the button is pressed, so the footer and the Feedback
// copy bar paste the same text and the block names the state at that moment. Plain text, one field
// a line, because it is pasted into a ticket and nothing but the text has to survive the paste.
//
// Left out on purpose (owner decision, 22 Dec 2026): a plan id in the address (the page has none);
// the loaded data set label (the race, course and boat names and ids name the store); the outer
// window size (the viewport line carries it); and the full schedule, track, marks and API replies
// (too long to paste; the saved plan id or the inputs let a tester open the same state).

import { viewportReport } from "./viewport";

/** The name a copied block carries: the app's own, as the page title shows it. */
export const APP_NAME = "Sailboat race routing";

/** Feedback truncates the agent at 200 characters; this block keeps the same limit. */
export const MAX_USER_AGENT_LENGTH = 200;

/** The polar set the chosen boat plans with: its name, id and confidence. */
export type PolarFacts = {
  name: string;
  id: number;
  confidence?: string | null;
};

/** The chosen boat, as the block names it: name and id, type, and the polar set. */
export type BoatFacts = {
  name: string;
  id: number;
  type?: string | null;
  polar?: PolarFacts | null;
};

/** The course on the chart: its name, stored id (none when unsaved) and mark count. */
export type CourseFacts = {
  name?: string | null;
  id?: number | null;
  marks: number;
};

/** The inputs the plan on screen was made with, from the plan request or the saved plan. */
export type PlanInputFacts = {
  /** The start time, ISO with its offset. */
  start?: string | null;
  /** The wind model's id, or empty for the planner's own chain (`auto`). */
  model?: string | null;
  /** The sail-change margin as the request holds it, a fraction of boat speed. */
  margin?: number | null;
  /** The unit preset (`nautical`, `metric`, `imperial`, or `custom`). */
  units?: string | null;
  bearings?: string | null;
};

/** Where the chart is looking and what it shows. Zoom and centre are left out until it settles. */
export type ChartFacts = {
  zoom?: number | null;
  latitude?: number | null;
  longitude?: number | null;
  base?: string | null;
  overlay?: string | null;
  step?: string | null;
  hour?: string | null;
};

/** Every field the triage block can name. Anything missing reads `none` or `unknown`. */
export type TriageFacts = {
  /** The page's full address; read from the browser when absent. */
  url?: string;
  viewport?: string;
  timezone?: string;
  userAgent?: string;
  race?: string | null;
  leg?: string | null;
  /** A saved plan's id, `unsaved` for a plan on screen that is not saved, or `none`. */
  plan?: number | "unsaved" | null;
  course?: CourseFacts | null;
  boat?: BoatFacts | null;
  planInputs?: PlanInputFacts | null;
  /** The full plan inputs text from the Show inputs block, when a plan is on screen (SCRUM-1516). */
  planInputsText?: string | null;
  chart?: ChartFacts | null;
};

/** What the run page reports to the shell for the block: the race, course, boat and plan facts. */
export type RunFacts = Pick<TriageFacts, "race" | "leg" | "plan" | "course" | "boat"> & {
  planInputs?: Pick<PlanInputFacts, "start" | "model" | "margin"> | null;
  planInputsText?: string | null;
};

/** The chart's camera, in the chart's own units: degrees and zoom. */
export type CameraFacts = { zoom: number; latitude: number; longitude: number };

const UNKNOWN = "unknown";
const NONE = "none";

function browserTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone ?? "";
  } catch {
    return "";
  }
}

function orNone(value: string | null | undefined): string {
  return value === null || value === undefined || value.trim() === "" ? NONE : value;
}

/** `0.02` reads as `2%`; an absent margin reads `none`. */
function marginPercent(margin: number | null | undefined): string {
  if (typeof margin !== "number" || !Number.isFinite(margin)) {
    return NONE;
  }
  return `${Number((margin * 100).toFixed(2))}%`;
}

function stateLine(facts: TriageFacts): string {
  const plan = typeof facts.plan === "number" ? String(facts.plan) : orNone(facts.plan ?? null);
  const course =
    facts.course && facts.course.marks > 0
      ? `${orNone(facts.course.name)}, ${facts.course.id ?? NONE}, ${facts.course.marks} marks`
      : NONE;
  const parts = [
    `race ${orNone(facts.race)}`,
    `leg ${orNone(facts.leg)}`,
    `plan ${plan}`,
    `course ${course}`,
  ];
  return `State: ${parts.join(" · ")}`;
}

function boatLine(boat: BoatFacts | null | undefined): string {
  if (!boat) {
    return "Boat: none";
  }
  const polar = boat.polar
    ? `polar ${boat.polar.name} (${boat.polar.id}), ${orNone(boat.polar.confidence)}`
    : "polar none";
  return `Boat: ${boat.name} (${boat.id}) · ${orNone(boat.type)} · ${polar}`;
}

function planInputsLine(inputs: PlanInputFacts | null | undefined): string {
  if (!inputs) {
    return "Plan inputs: none";
  }
  const model =
    inputs.model !== null && inputs.model !== undefined && inputs.model.trim() !== ""
      ? inputs.model
      : "auto";
  return [
    `Plan inputs: start ${orNone(inputs.start)}`,
    `model ${model}`,
    `margin ${marginPercent(inputs.margin)}`,
    `units ${orNone(inputs.units)}`,
    `bearings ${orNone(inputs.bearings)}`,
  ].join(" · ");
}

function chartLine(chart: ChartFacts | null | undefined): string {
  if (!chart) {
    return "Chart: none";
  }
  const parts: string[] = [];
  // Zoom and centre are left out while the chart has not settled, so the line never reads
  // `zoom unknown` when no map is on screen.
  if (typeof chart.zoom === "number") {
    parts.push(`zoom ${chart.zoom}`);
  }
  if (typeof chart.latitude === "number" && typeof chart.longitude === "number") {
    parts.push(`centre ${chart.latitude.toFixed(5)}, ${chart.longitude.toFixed(5)}`);
  }
  parts.push(`base ${orNone(chart.base)}`);
  parts.push(`overlay ${orNone(chart.overlay)}`);
  if (chart.step !== null && chart.step !== undefined && chart.step !== "") {
    parts.push(`step ${chart.step} (${orNone(chart.hour)})`);
  } else {
    parts.push(`step ${orNone(chart.hour)}`);
  }
  return `Chart: ${parts.join(" · ")}`;
}

/**
 * The block, one field a line and no blank lines: the build first, because it is the field a report
 * cannot be read without, then the page and the browser's own facts, then the planner state.
 */
export function versionBlock(stamp: string, facts: TriageFacts): string {
  const url = facts.url ?? globalThis.location?.href ?? "";
  const timezone = facts.timezone ?? browserTimezone();
  const agent = (facts.userAgent ?? globalThis.navigator?.userAgent ?? "").slice(
    0,
    MAX_USER_AGENT_LENGTH,
  );
  const lines = [
    `${APP_NAME} v${stamp}`,
    `Page: ${url || UNKNOWN}`,
    `Viewport: ${facts.viewport ?? viewportReport()}`,
    `Timezone: ${timezone || UNKNOWN}`,
    `Browser: ${agent || UNKNOWN}`,
    stateLine(facts),
    boatLine(facts.boat),
    planInputsLine(facts.planInputs),
    chartLine(facts.chart),
  ];
  // A plan on screen brings its full inputs along, in the words the Show inputs block uses
  // (SCRUM-1516); with no plan the block is as it was.
  if (facts.planInputsText !== null && facts.planInputsText !== undefined && facts.planInputsText.trim() !== "") {
    lines.push(facts.planInputsText);
  }
  return lines.join("\n");
}

/** Put `text` on the clipboard through a control the page adds for the length of the call. */
function copyWithTextarea(text: string): boolean {
  if (typeof document === "undefined") {
    return false;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.append(area);
  area.select();
  let copied: boolean;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  area.remove();
  return copied;
}

/**
 * Copy the block, answering whether anything reached the clipboard: the clipboard API where the
 * browser allows it, a hidden textarea where it does not, and `false` when both are refused so the
 * page can say plainly that nothing was copied. Both copy buttons use this one helper.
 */
export async function copyVersionBlock(text: string): Promise<boolean> {
  const clipboard = globalThis.navigator?.clipboard;
  if (clipboard?.writeText) {
    try {
      await clipboard.writeText(text);
      return true;
    } catch {
      return copyWithTextarea(text);
    }
  }
  return copyWithTextarea(text);
}
