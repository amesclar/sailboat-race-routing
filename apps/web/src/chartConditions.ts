// The chart's conditions readout (SCRUM-738): which hour the time bar names, the window that hour
// is fetched in, and which sample of the report belongs to it. No plan is needed, and nothing is
// interpolated: the readout shows the report's own hour, with the provenance that produced it, so
// the numbers on the chart can be traced to a source a crew can look up.

import type { ConditionsReport, Provenance } from "./api";
import { clock, weekdayDate } from "./format";

/** The time bar's steps, in hours from the hour the page opened. */
export const CHART_STEPS = [
  { label: "Now", hours: 0 },
  { label: "+2h", hours: 2 },
  { label: "+4h", hours: 4 },
  { label: "+6h", hours: 6 },
  { label: "+8h", hours: 8 },
  { label: "+10h", hours: 10 },
] as const;

/** The window a readout asks for: the shown hour and the five after it. */
export const WINDOW_HOURS = 6;

/** Default top position of the Conditions readout, below the top bar. */
export const READOUT_TOP_REM = 3.4;
/** Top position while the Replan bar shows: the readout sits in its own row below the bar (SCRUM-1500). */
export const READOUT_BELOW_REPLAN_TOP_REM = 6.4;
/** The Replan bar's top row below the top bar; the readout moves below it (SCRUM-1500). */
export const REPLAN_BAR_TOP_REM = 3.6;

const HOUR_MS = 3_600_000;

/**
 * The hour a step names: the clock rounded down to the hour, plus the step's offset.
 *
 * Rounding down is what makes the readout stable: a page opened at 10:59 and one opened at 10:01
 * both ask for the 10:00 hour, so the numbers on the chart do not change while the crew reads them.
 */
export function stepHour(base: Date, step: number): Date {
  const start = new Date(base);
  start.setMinutes(0, 0, 0);
  const offset = CHART_STEPS[step]?.hours ?? 0;
  return new Date(start.getTime() + offset * HOUR_MS);
}

/** The day an hour falls on, in the reader's zone, as a value two hours can be compared by. */
function dayKey(iso: string): string {
  const at = new Date(iso);
  return `${at.getFullYear()}-${at.getMonth()}-${at.getDate()}`;
}

/**
 * The line under the readout's title: which step was pressed and the hour it counts from
 * (SCRUM-893). The start hour is the hour the page opened on, rounded down, so the line stays true
 * while the page is left open and never says "now" twice.
 *
 * A shown hour on a later day starts with that day: `Tue 10 Dec · start 21:00 · +10h`. The date is
 * under the title too, but a reader can miss it, and this is the line that explains the hour.
 */
export function stepLine(at: string, openedOn: string, step: string): string {
  const start = `Start ${clock(openedOn)}`;
  const pressed = step === CHART_STEPS[0].label ? "now" : step;
  if (dayKey(at) === dayKey(openedOn)) {
    return `${start} · ${pressed}`;
  }
  return `${weekdayDate(at)} · start ${clock(openedOn)} · ${pressed}`;
}

/** The start and end the API takes for a shown hour. */
export function conditionsWindow(
  at: string,
  hours: number = WINDOW_HOURS,
): { start: string; end: string } {
  return { start: at, end: new Date(Date.parse(at) + hours * HOUR_MS).toISOString() };
}

/** The sample nearest in time to the hour shown: the report's own hour, never an average of two. */
function nearest<T extends { at: string }>(samples: readonly T[], at: string): T | null {
  const target = Date.parse(at);
  let best: T | null = null;
  for (const sample of samples) {
    if (
      best === null ||
      Math.abs(Date.parse(sample.at) - target) < Math.abs(Date.parse(best.at) - target)
    ) {
      best = sample;
    }
  }
  return best;
}

/** A series' provenance without its samples: the fields the readout prints under a value. */
function meta({
  source,
  mode,
  detail,
  resolution_km,
  retrieved_at,
  model_run_at,
  age_hours,
}: Provenance): Provenance {
  return { source, mode, detail, resolution_km, retrieved_at, model_run_at, age_hours };
}

export type WindReading = { fromDeg: number; knots: number } & Provenance;
export type CurrentReading = { setDeg: number; driftKnots: number; stations: string[] } & Provenance;
export type WaveReading = { heightM: number; periodS: number | null } & Provenance;
export type TideReading = {
  heightM: number;
  station: string;
  stationName: string;
  datum: string;
} & Provenance;

export type ChartReading = {
  at: string;
  wind: WindReading;
  current: CurrentReading;
  waves: WaveReading | null;
  tide: TideReading | null;
};

/**
 * The four values for one hour, each with the provenance of the series it came from. Wind and
 * current are always in a report; the tide and the waves may not be, and a missing one reads as
 * missing rather than as calm water.
 */
export function chartReading(report: ConditionsReport, at: string): ChartReading | null {
  const wind = nearest(report.wind.samples, at);
  const current = nearest(report.current.samples, at);
  if (wind === null || current === null) {
    return null;
  }
  const tideSample = report.tide === null ? null : nearest(report.tide.samples, at);
  const waveSample = report.waves === null ? null : nearest(report.waves.samples, at);
  return {
    at,
    wind: { ...meta(report.wind), fromDeg: wind.from_deg, knots: wind.knots },
    current: {
      ...meta(report.current),
      stations: report.current.stations,
      setDeg: current.set_deg,
      driftKnots: current.drift_knots,
    },
    waves:
      report.waves === null || waveSample === null
        ? null
        : {
            ...meta(report.waves),
            heightM: waveSample.height_m,
            periodS: waveSample.period_s,
          },
    tide:
      report.tide === null || tideSample === null
        ? null
        : {
            ...meta(report.tide.provenance),
            heightM: tideSample.height_m,
            station: report.tide.station,
            stationName: report.tide.station_name,
            datum: tideSample.datum,
          },
  };
}

/**
 * A body the readout can read, or null. A page that asked for conditions and got something else —
 * an empty list, an error object the client could not turn into a sentence — says so rather than
 * printing four blanks as though the weather were calm.
 */
export function readableReport(body: unknown): ConditionsReport | null {
  if (body === null || typeof body !== "object") {
    return null;
  }
  const candidate = body as { wind?: { samples?: unknown }; current?: { samples?: unknown } };
  if (!Array.isArray(candidate.wind?.samples) || !Array.isArray(candidate.current?.samples)) {
    return null;
  }
  return body as ConditionsReport;
}

/** The API's own sentence about why the waves are not shown, when it sent one. */
export function waveNotice(report: ConditionsReport | null): string | null {
  if (report === null) {
    return null;
  }
  return report.warnings.find((warning) => warning.toLowerCase().startsWith("waves")) ?? null;
}

/** A place as a crew reads coordinates: degrees to three decimals, with the hemisphere. */
export function coordinateLabel(latitude: number, longitude: number): string {
  const north = latitude >= 0 ? "N" : "S";
  const east = longitude >= 0 ? "E" : "W";
  return `${Math.abs(latitude).toFixed(3)}° ${north}, ${Math.abs(longitude).toFixed(3)}° ${east}`;
}

/** Where a series came from, in one line: source, mode, resolution and how old the copy is. */
export function provenanceLine(provenance: Provenance): string {
  const resolution = provenance.resolution_km ? `, ${provenance.resolution_km} km` : "";
  return `${provenance.source} · ${provenance.mode}${resolution} · ${Math.round(provenance.age_hours)} h old`;
}

/** A direction as the readout says it: whole degrees, zero-padded to three. */
export function directionLabel(degrees: number): string {
  return `${String(Math.round(degrees)).padStart(3, "0")}°`;
}
