// How plan numbers read on the page. Kept out of the components so a formatter can be tested
// directly and so the schedule module exports only its component.

import type { Plan } from "./api";

/** One clock time, in the reader's zone; a schedule is read on the boat's own clock. */
export function clock(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour12: false, hour: "2-digit", minute: "2-digit" });
}

export function dateOf(iso: string): string {
  return new Date(iso).toLocaleDateString([], { month: "short", day: "numeric" });
}

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;
const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

/**
 * A day as a person says it: `Tue 10 Dec`, in the reader's zone.
 *
 * The words are the app's own rather than the browser locale's, because a line that said `Tue,
 * Dec 10` in one browser and `Tue 10 Dec` in another would be a different line for the same hour
 * (SCRUM-893).
 */
export function weekdayDate(iso: string): string {
  const at = new Date(iso);
  return `${WEEKDAYS[at.getDay()]} ${at.getDate()} ${MONTHS[at.getMonth()]}`;
}

/**
 * A saved plan's start hour as one plain line (SCRUM-1498): `Plan start 07:00 PST · Sat 7 Nov 2026`,
 * in the reader's zone.
 */
export function planStartLine(iso: string): string {
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) {
    return "";
  }
  const parts = new Intl.DateTimeFormat("en-US", { timeZoneName: "short" }).formatToParts(at);
  const zone = parts.find((part) => part.type === "timeZoneName")?.value ?? "";
  return `Plan start ${clock(iso)}${zone ? ` ${zone}` : ""} · ${weekdayDate(iso)} ${at.getFullYear()}`;
}

/**
 * A date and time in the reader's zone: `Sat 5 Dec 2026 13:00 UTC` (SCRUM-1496). An unreadable
 * timestamp comes back as its raw text so the footer never invents a time.
 */
export function dateTimeText(iso: string): string {
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) {
    return iso;
  }
  const parts = new Intl.DateTimeFormat("en-US", { timeZoneName: "short" }).formatToParts(at);
  const zone = parts.find((part) => part.type === "timeZoneName")?.value ?? "";
  return `${weekdayDate(iso)} ${at.getFullYear()} ${clock(iso)}${zone ? ` ${zone}` : ""}`;
}

/** Duration as a person reads it: `1 h 59 min`, or `42 min` under the hour. */
export function elapsed(seconds: number): string {
  const total = Math.round(seconds / 60);
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  return hours > 0 ? `${hours} h ${minutes} min` : `${minutes} min`;
}

/** Warnings the plan raises about itself rather than about one leg — the course, its kind. */
export function courseWarnings(plan: Plan): string[] {
  const onLegs = new Set(plan.legs.flatMap((leg) => leg.warnings ?? []));
  return plan.warnings.filter((warning) => !onLegs.has(warning));
}
