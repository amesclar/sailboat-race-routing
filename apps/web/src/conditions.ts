// The conditions form's state and the two conversions into the API's shape. Separate from the
// component so the margin's percent-to-fraction step is proved by a test rather than by reading.

import type { Conditions } from "./api";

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
