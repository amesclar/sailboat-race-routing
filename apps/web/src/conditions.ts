// The conditions form's state and the two conversions into the API's shape. Separate from the
// component so the margin's percent-to-fraction step is proved by a test rather than by reading.

import type { ConditionsReport, ConditionsSource } from "./api";

export type ConditionInputs = {
  startDate: string;
  startTime: string;
  /** Percent, as a person says it: 2. */
  marginPercent: string;
};

export const DEFAULT_CONDITIONS: ConditionInputs = {
  startDate: new Date().toISOString().slice(0, 10),
  startTime: "10:00",
  marginPercent: "2",
};

/** A local date and time as the timestamp the API takes: the browser's zone is the crew's. */
export function startsAt(date: string, time: string): string {
  return new Date(`${date}T${time || "00:00"}`).toISOString();
}

/** The hours a conditions fetch covers: the plan's own window (SCRUM-858). */
export const FETCH_HOURS = 6;
const HOUR_MS = 3_600_000;

/**
 * The window to ask the weather for, given the time the plan starts (SCRUM-858).
 *
 * The form's default start is often already past, which turned Get wind data into an error a crew
 * could not act on, so a window that straddles now moves to the next whole hour: the hours shown
 * are then forecast hours rather than a half reconstructed preview. The API answers a straddling
 * window too, in two halves (SCRUM-924), so no caller meets a refusal. A window wholly in the past
 * stays archived, and a future one is asked for as it is.
 */
export function fetchWindow(
  start: string,
  now: Date = new Date(),
): { start: string; end: string; moved: boolean } {
  const at = new Date(start).getTime();
  const after = now.getTime();
  if (at + FETCH_HOURS * HOUR_MS <= after || at > after) {
    return {
      start,
      end: new Date(at + FETCH_HOURS * HOUR_MS).toISOString(),
      moved: false,
    };
  }
  const next = Math.floor(after / HOUR_MS) * HOUR_MS + HOUR_MS;
  return {
    start: new Date(next).toISOString(),
    end: new Date(next + FETCH_HOURS * HOUR_MS).toISOString(),
    moved: true,
  };
}

/** The margin travels as a fraction; the field says percent, so the division happens once, here. */
export function changeMargin(inputs: ConditionInputs): number {
  return Number(inputs.marginPercent) / 100;
}

/** The sample closest in time to the start, so the form shows the hour the plan begins in. */
function nearest<T extends { at: string }>(samples: T[], at: string): T {
  const target = Date.parse(at);
  return samples.reduce((best, sample) =>
    Math.abs(Date.parse(sample.at) - target) < Math.abs(Date.parse(best.at) - target)
      ? sample
      : best,
  );
}

/**
 * What the page says about the weather it read for the start (SCRUM-891).
 *
 * The page shows this line and no numbers: the plan asks the API for the series itself, so the
 * reading is a preview of the hour the boat leaves in, not an input to the plan.
 */
export function noteOf(
  report: ConditionsReport,
  at: string,
): { source: ConditionsSource; note: string } {
  const wind = nearest(report.wind.samples, at);
  const current = nearest(report.current.samples, at);
  const tide = report.tide?.samples.length
    ? ` Tide at ${report.tide.station_name}: ${nearest(report.tide.samples, at).height_m.toFixed(2)} m.`
    : "";
  const resolution = report.wind.resolution_km ? `, ${report.wind.resolution_km} km` : "";
  // The data date is the model's own run time; when it has none the line says so (SCRUM-1106).
  const dataDate = report.wind.model_run_at
    ? ` Its data date is ${report.wind.model_run_at}.`
    : " The model gives no data date.";
  return {
    source: {
      source: report.wind.source,
      mode: report.wind.mode,
      retrieved_at: report.wind.retrieved_at,
      model_run_at: report.wind.model_run_at,
      resolution_km: report.wind.resolution_km,
      detail: `${report.wind.detail}; current from ${report.current.stations.join(", ")}`,
    },
    note:
      `${report.wind.source} (${report.wind.mode}${resolution}), retrieved ` +
      `${report.wind.retrieved_at}: wind ${wind.knots.toFixed(1)} kn from ` +
      `${Math.round(wind.from_deg)}°, current ${current.drift_knots.toFixed(2)} kn setting ` +
      `${Math.round(current.set_deg)}°.${tide}${dataDate}`,
  };
}
