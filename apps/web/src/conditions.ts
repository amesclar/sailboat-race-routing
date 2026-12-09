// The conditions form's state and the two conversions into the API's shape. Separate from the
// component so the margin's percent-to-fraction step is proved by a test rather than by reading.

import type { Conditions, ConditionsReport, ConditionsSeries, ConditionsSource } from "./api";

export type ConditionInputs = {
  windFrom: string;
  windKnots: string;
  currentSet: string;
  currentDrift: string;
  startDate: string;
  startTime: string;
  /** Percent, as a person says it: 2. */
  marginPercent: string;
};

export const DEFAULT_CONDITIONS: ConditionInputs = {
  windFrom: "210",
  windKnots: "12",
  currentSet: "015",
  currentDrift: "0.6",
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

export function toConditions(inputs: ConditionInputs): Conditions {
  return {
    wind_from_deg: Number(inputs.windFrom),
    wind_knots: Number(inputs.windKnots),
    current_set_deg: Number(inputs.currentSet),
    current_drift_knots: Number(inputs.currentDrift),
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
 * Turn a conditions report into the two vectors the form shows, plus what the plan must carry.
 *
 * The form displays the hour the plan begins in. The plan itself walks the whole series, sampling
 * wind and current at each leg's start, so this reading is a preview rather than the plan's input.
 */
/** The hours the plan walks: the report's own samples, in the shape the plan body takes. */
export function seriesFromReport(report: ConditionsReport): ConditionsSeries {
  return {
    wind: report.wind.samples.map((sample) => ({
      at: sample.at,
      from_deg: sample.from_deg,
      knots: sample.knots,
    })),
    current: report.current.samples.map((sample) => ({
      at: sample.at,
      set_deg: sample.set_deg,
      drift_knots: sample.drift_knots,
    })),
  };
}

export function fromReport(
  report: ConditionsReport,
  at: string,
): { inputs: Partial<ConditionInputs>; source: ConditionsSource; note: string } {
  const wind = nearest(report.wind.samples, at);
  const current = nearest(report.current.samples, at);
  const tide = report.tide?.samples.length
    ? ` Tide at ${report.tide.station_name}: ${nearest(report.tide.samples, at).height_m.toFixed(2)} m.`
    : "";
  const resolution = report.wind.resolution_km ? `, ${report.wind.resolution_km} km` : "";
  return {
    inputs: {
      windFrom: String(Math.round(wind.from_deg)),
      windKnots: wind.knots.toFixed(1),
      currentSet: String(Math.round(current.set_deg)),
      currentDrift: current.drift_knots.toFixed(2),
    },
    source: {
      source: report.wind.source,
      mode: report.wind.mode,
      retrieved_at: report.wind.retrieved_at,
      resolution_km: report.wind.resolution_km,
      detail: `${report.wind.detail}; current from ${report.current.stations.join(", ")}`,
    },
    note:
      `${report.wind.source} (${report.wind.mode}${resolution}), retrieved ` +
      `${report.wind.retrieved_at}: wind ${wind.knots.toFixed(1)} kn from ` +
      `${Math.round(wind.from_deg)}°, current ${current.drift_knots.toFixed(2)} kn setting ` +
      `${Math.round(current.set_deg)}°.${tide}`,
  };
}
