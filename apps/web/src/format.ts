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
