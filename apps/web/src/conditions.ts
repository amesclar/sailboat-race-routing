// The conditions form's state and the two conversions into the API's shape. Separate from the
// component so the margin's percent-to-fraction step is proved by a test rather than by reading.

import type { Conditions, ConditionsReport, ConditionsSource } from "./api";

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
 * Turn a conditions report into the two vectors the form holds, plus what the plan must carry.
 *
 * The report is a series, not a single reading; taking the sample nearest the start is the same
 * choice the evaluator makes implicitly by planning with one vector, and saying so beats hiding it.
 */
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
