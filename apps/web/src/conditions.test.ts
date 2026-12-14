import { describe, expect, it } from "vitest";

import { FETCH_HOURS, fetchWindow } from "./conditions";

import type { ConditionsReport } from "./api";
import { changeMargin, DEFAULT_CONDITIONS, noteOf, startsAt } from "./conditions";

describe("conditions", () => {
  it("turns the percent a person types into the fraction the API takes", () => {
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "2" })).toBe(0.02);
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "7.5" })).toBe(0.075);
    expect(changeMargin({ ...DEFAULT_CONDITIONS, marginPercent: "0" })).toBe(0);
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

describe("noteOf", () => {
  it("reads the hour the plan starts in, not the first row", () => {
    expect(noteOf(REPORT, "2026-11-07T10:55:00Z").note).toContain("wind 15.4 kn from 212°");
  });

  it("carries the source, the mode, the age and the resolution the line must print", () => {
    const got = noteOf(REPORT, "2026-11-07T10:00:00Z");
    expect(got.source.source).toBe("NOAA HRRR (3 km) via Open-Meteo");
    expect(got.note).toContain("from 205°");
    expect(got.source.mode).toBe("archived");
    expect(got.source.retrieved_at).toBe("2026-12-05T21:30:00Z");
    expect(got.source.resolution_km).toBe(3);
    expect(got.source.detail).toContain("current from Wasp Passage narrows");
    // The block carries the model's data date, null here because this source gives none (SCRUM-1106).
    expect(got.source.model_run_at).toBeNull();
    expect(got.note).toContain("archived, 3 km");
    expect(got.note).toContain("wind 13.2 kn from 205°");
    expect(got.note).toContain("Tide at Friday Harbor: 1.23 m");
  });

  it("says so when there is no tide or no model resolution", () => {
    const got = noteOf(
      { ...REPORT, tide: null, wind: { ...REPORT.wind, resolution_km: null } },
      "2026-11-07T10:00:00Z",
    );
    expect(got.note).not.toContain("Tide at");
    expect(got.note).toContain("(archived), retrieved");
  });

  it("names the model's data date, and says when the model gives none (SCRUM-1106)", () => {
    const dated = noteOf(
      { ...REPORT, wind: { ...REPORT.wind, model_run_at: "2026-12-05T18:00:00Z" } },
      "2026-11-07T10:00:00Z",
    );
    expect(dated.source.model_run_at).toBe("2026-12-05T18:00:00Z");
    expect(dated.note).toContain("Its data date is 2026-12-05T18:00:00Z.");

    const undated = noteOf(REPORT, "2026-11-07T10:00:00Z");
    expect(undated.note).toContain("The model gives no data date.");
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
