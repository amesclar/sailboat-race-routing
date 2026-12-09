import { describe, expect, it } from "vitest";

import { FETCH_HOURS, fetchWindow } from "./conditions";

import type { ConditionsReport } from "./api";
import {
  changeMargin,
  DEFAULT_CONDITIONS,
  fromReport,
  seriesFromReport,
  startsAt,
  toConditions,
} from "./conditions";

describe("conditions", () => {
  it("turns the percent a person types into the fraction the API takes", () => {
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "2" })).toBe(0.02);
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "7.5" })).toBe(0.075);
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "0" })).toBe(0);
  });

  it("sends the four vectors as numbers, not strings", () => {
    expect(toConditions({ ...DEFAULT_CONDITIONS, windFrom: "210", currentDrift: "0.6" })).toEqual({
      wind_from_deg: 210,
      wind_knots: 12,
      current_set_deg: 15,
      current_drift_knots: 0.6,
    });
  });

  it("reads the start as a timestamp with an offset, from the browser's zone", () => {
    const starts = startsAt("2026-11-07", "10:00");
    expect(new Date(starts).toISOString()).toBe(starts);
    expect(starts).toMatch(/Z$/);
  });
});

const REPORT: ConditionsReport = {
  latitude: 48.53,
  longitude: -122.95,
  start: "2026-11-07T10:00:00Z",
  end: "2026-11-07T16:00:00Z",
  wind: {
    source: "NOAA HRRR (3 km) via Open-Meteo",
    mode: "archived",
    detail: "an archived model forecast — a reconstruction, not an observation of the wind",
    resolution_km: 3,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    samples: [
      { at: "2026-11-07T10:00:00Z", from_deg: 205, knots: 13.2 },
      { at: "2026-11-07T11:00:00Z", from_deg: 212, knots: 15.4 },
    ],
  },
  current: {
    source: "Wasp Passage narrows, San Juan Channel, south entrance",
    mode: "prediction",
    detail: "harmonic current predictions from NOAA CO-OPS, not measurements",
    resolution_km: null,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    stations: ["Wasp Passage narrows", "San Juan Channel, south entrance"],
    samples: [
      { at: "2026-11-07T10:00:00Z", set_deg: 14, drift_knots: 0.58 },
      { at: "2026-11-07T11:00:00Z", set_deg: 20, drift_knots: 0.82 },
    ],
  },
  tide: {
    station: "9449880",
    station_name: "Friday Harbor",
    datum: "MLLW",
    provenance: {
      source: "NOAA CO-OPS tide predictions, Friday Harbor",
      mode: "prediction",
      detail: "harmonic tide predictions above mean lower low water",
      resolution_km: null,
      retrieved_at: "2026-12-05T21:30:00Z",
      model_run_at: null,
      age_hours: 0,
    },
    samples: [{ at: "2026-11-07T10:00:00Z", height_m: 1.234, datum: "MLLW" }],
  },
  waves: null,
  warnings: [],
};

describe("fromReport", () => {
  it("takes the hour the plan starts in, not the first row", () => {
    const got = fromReport(REPORT, "2026-11-07T10:55:00Z");
    expect(got.inputs).toEqual({
      windFrom: "212",
      windKnots: "15.4",
      currentSet: "20",
      currentDrift: "0.82",
    });
  });

  it("carries the source, the mode, the age and the resolution the sheet must print", () => {
    const got = fromReport(REPORT, "2026-11-07T10:00:00Z");
    expect(got.source.source).toBe("NOAA HRRR (3 km) via Open-Meteo");
    expect(got.source.mode).toBe("archived");
    expect(got.source.retrieved_at).toBe("2026-12-05T21:30:00Z");
    expect(got.source.resolution_km).toBe(3);
    expect(got.source.detail).toContain("current from Wasp Passage narrows");
    expect(got.note).toContain("archived, 3 km");
    expect(got.note).toContain("wind 13.2 kn from 205°");
    expect(got.note).toContain("Tide at Friday Harbor: 1.23 m");
  });

  it("posts the report's own hours as the series the plan walks", () => {
    const series = seriesFromReport(REPORT);
    expect(series.wind).toEqual(REPORT.wind.samples);
    expect(series.current).toEqual(REPORT.current.samples);
  });

  it("says so when there is no tide or no model resolution", () => {
    const got = fromReport({ ...REPORT, tide: null, wind: { ...REPORT.wind, resolution_km: null } }, "2026-11-07T10:00:00Z");
    expect(got.note).not.toContain("Tide at");
    expect(got.note).toContain("(archived), retrieved");
  });
});

describe("the window a conditions fetch asks for (SCRUM-858)", () => {
  // The API refuses a window that straddles now, so the page must never send one.
  const NOW = new Date("2026-12-08T15:00:00Z");

  it("asks for a future window as it is", () => {
    expect(fetchWindow("2026-12-08T17:00:00.000Z", NOW)).toEqual({
      start: "2026-12-08T17:00:00.000Z",
      end: "2026-12-08T23:00:00.000Z",
      moved: false,
    });
  });

  it("asks for a wholly past window as it is, so the archive answers it", () => {
    expect(fetchWindow("2026-12-08T06:00:00.000Z", NOW)).toEqual({
      start: "2026-12-08T06:00:00.000Z",
      end: "2026-12-08T12:00:00.000Z",
      moved: false,
    });
  });

  it("moves a window that straddles now to the next whole hour, and says it moved", () => {
    expect(fetchWindow("2026-12-08T10:00:00.000Z", NOW)).toEqual({
      start: "2026-12-08T16:00:00.000Z",
      end: "2026-12-08T22:00:00.000Z",
      moved: true,
    });
  });

  it("moves a start exactly on the hour, because a forecast must start after now", () => {
    expect(fetchWindow("2026-12-08T15:00:00.000Z", NOW).start).toBe("2026-12-08T16:00:00.000Z");
  });

  it("covers six hours, which is the plan's own window", () => {
    expect(FETCH_HOURS).toBe(6);
  });
});
