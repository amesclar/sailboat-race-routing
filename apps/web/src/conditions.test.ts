import { describe, expect, it } from "vitest";

import { changeMargin, DEFAULT_CONDITIONS, startsAt, toConditions } from "./conditions";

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
