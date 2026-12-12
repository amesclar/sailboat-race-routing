import { describe, expect, it } from "vitest";

import { RECORDED_CONDITIONS } from "./conditionsFixture";
import {
  CHART_STEPS,
  chartReading,
  conditionsWindow,
  coordinateLabel,
  directionLabel,
  provenanceLine,
  readableReport,
  stepHour,
  waveNotice,
} from "./chartConditions";

describe("stepHour", () => {
  it("rounds the clock down to the hour, so a page opened mid-hour reads one hour", () => {
    expect(stepHour(new Date("2026-11-07T10:59:00Z"), 0).toISOString()).toBe(
      "2026-11-07T10:00:00.000Z",
    );
    expect(stepHour(new Date("2026-11-07T10:01:00Z"), 0).toISOString()).toBe(
      "2026-11-07T10:00:00.000Z",
    );
  });

  it("adds the step's own hours, and treats a step outside the bar as now", () => {
    const base = new Date("2026-11-07T10:00:00Z");
    expect(stepHour(base, 1).toISOString()).toBe("2026-11-07T12:00:00.000Z");
    expect(stepHour(base, 5).toISOString()).toBe("2026-11-07T20:00:00.000Z");
    expect(stepHour(base, 99).toISOString()).toBe("2026-11-07T10:00:00.000Z");
    expect(CHART_STEPS.map((step) => step.label)).toEqual([
      "Now",
      "+2h",
      "+4h",
      "+6h",
      "+8h",
      "+10h",
    ]);
  });
});

describe("conditionsWindow", () => {
  it("asks for the shown hour and the five after it", () => {
    expect(conditionsWindow("2026-11-07T10:00:00.000Z")).toEqual({
      start: "2026-11-07T10:00:00.000Z",
      end: "2026-11-07T16:00:00.000Z",
    });
    expect(conditionsWindow("2026-11-07T10:00:00.000Z", 2).end).toBe("2026-11-07T12:00:00.000Z");
  });
});

describe("chartReading", () => {
  it("takes the report's own nearest hour for each series, with its provenance", () => {
    const reading = chartReading(RECORDED_CONDITIONS, "2026-11-07T10:30:00.000Z");
    expect(reading).not.toBeNull();
    expect(reading?.wind.knots).toBe(15.4);
    expect(reading?.wind.fromDeg).toBe(212);
    expect(reading?.wind.source).toBe("NOAA HRRR (3 km) via Open-Meteo");
    expect(reading?.wind.mode).toBe("archived");
    expect(reading?.wind.age_hours).toBe(0);
    expect(reading?.current.driftKnots).toBe(0.82);
    expect(reading?.current.setDeg).toBe(20);
    expect(reading?.current.stations).toHaveLength(2);
    expect(reading?.waves?.heightM).toBe(0.6);
    expect(reading?.waves?.periodS).toBe(7.2);
    // 10:30 is as far from the 10:00 tide as from the 11:00 one; the later sample is not preferred.
    expect(reading?.tide?.heightM).toBe(1.23);
    expect(reading?.tide?.stationName).toBe("Friday Harbor");
    expect(reading?.tide?.datum).toBe("MLLW");
    expect(reading?.tide?.source).toContain("CO-OPS tide predictions");
  });

  it("moves to the later hour when that is the nearer one", () => {
    const reading = chartReading(RECORDED_CONDITIONS, "2026-11-07T11:20:00.000Z");
    expect(reading?.tide?.heightM).toBe(1.45);
    expect(reading?.wind.knots).toBe(13.1);
  });

  it("says missing rather than calm when the tide or the waves did not come back", () => {
    const reading = chartReading(
      { ...RECORDED_CONDITIONS, tide: null, waves: null },
      "2026-11-07T10:00:00.000Z",
    );
    expect(reading?.tide).toBeNull();
    expect(reading?.waves).toBeNull();
    expect(reading?.wind.knots).toBe(15.4);
  });

  it("returns nothing when the wind series has no hours to read", () => {
    const empty = { ...RECORDED_CONDITIONS, wind: { ...RECORDED_CONDITIONS.wind, samples: [] } };
    expect(chartReading(empty, "2026-11-07T10:00:00.000Z")).toBeNull();
  });
});

describe("readableReport", () => {
  it("accepts a report with hours and refuses anything else", () => {
    expect(readableReport(RECORDED_CONDITIONS)).toBe(RECORDED_CONDITIONS);
    expect(readableReport([])).toBeNull();
    expect(readableReport(null)).toBeNull();
    expect(readableReport("conditions")).toBeNull();
    expect(readableReport({ wind: { samples: [] } })).toBeNull();
    expect(readableReport({ current: { samples: [] } })).toBeNull();
  });
});

describe("the readout's words", () => {
  it("names a place with its hemisphere", () => {
    expect(coordinateLabel(48.53, -122.95)).toBe("48.530° N, 122.950° W");
    expect(coordinateLabel(-33.9, 18.4)).toBe("33.900° S, 18.400° E");
  });

  it("prints a series' source, mode, resolution and age on one line", () => {
    expect(provenanceLine(RECORDED_CONDITIONS.wind)).toBe(
      "NOAA HRRR (3 km) via Open-Meteo · archived, 3 km · 0 h old",
    );
    expect(provenanceLine(RECORDED_CONDITIONS.current)).toBe(
      "Wasp Passage narrows, San Juan Channel, south entrance · prediction · 0 h old",
    );
  });

  it("pads a direction to three digits", () => {
    expect(directionLabel(20)).toBe("020°");
    expect(directionLabel(212.4)).toBe("212°");
  });

  it("passes on the API's own sentence about the waves, and nothing when it sent none", () => {
    expect(waveNotice(RECORDED_CONDITIONS)).toContain("reference only");
    expect(waveNotice({ ...RECORDED_CONDITIONS, warnings: [] })).toBeNull();
    expect(waveNotice(null)).toBeNull();
  });
});
