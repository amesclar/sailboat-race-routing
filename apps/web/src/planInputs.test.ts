import { describe, expect, it } from "vitest";

import type { PlanRequest, SavedPlanInputs } from "./api";
import {
  AUTOMATIC_MODEL,
  NOT_RECORDED,
  type PlanInputs,
  freshPlanInputs,
  marginText,
  planInputsText,
  savedPlanInputs,
  startText,
} from "./planInputs";

function row(inputs: PlanInputs, label: string) {
  const found = inputs.rows.find((candidate) => candidate.label === label);
  if (found === undefined) {
    throw new Error(`no row named ${label}`);
  }
  return found;
}

const REQUEST: PlanRequest = {
  course_id: 3,
  boat_id: 1,
  polar_set_id: 2,
  starts_at: "2026-11-07T15:00:00Z",
  change_margin: 0.02,
};

const SAVED: SavedPlanInputs = {
  starts_at: "2026-11-07T14:30:00Z",
  conditions: { wind_from_deg: 90, wind_knots: 12, current_set_deg: 0, current_drift_knots: 0.5 },
  conditions_source: {
    source: "NOAA HRRR",
    mode: "forecast",
    retrieved_at: "2026-11-06T21:00:00Z",
  },
  change_margin: 0.075,
  tuning: {
    adjustment_factor: 1.0,
    change_margin: 0.075,
    sail_change_penalty_seconds: 60,
    tack_gybe_penalty_seconds: 15,
  },
  step_seconds: 5,
  time_zone: "America/Los_Angeles",
  course_name: "Day one",
  boat_dimensions: "LOA 12.09 m, beam 3.65 m, draft 2.13 m",
  marks: [
    { name: "Start", latitude: 48.5, longitude: -122.9, rounding: null },
    { name: "Peapod Rocks", latitude: 48.6, longitude: -122.8, rounding: null },
    { name: "Finish", latitude: 48.55, longitude: -122.75, rounding: null },
  ],
  request: { ...REQUEST, model: "ncep_gfs_seamless" },
  pins: {
    boat: {
      name: "Margaret II",
      type: "J/120",
      draft_m: 2.13,
      class_table: "J/120 class table",
      sails: ["Main", "Genoa 1"],
    },
    polars: { name: "ORC certificate", source: "ORC", confidence: "measured" },
    course: { version: 4 },
  },
};

describe("the plan inputs", () => {
  it("reads an opened saved plan from its frozen inputs only", () => {
    const inputs = savedPlanInputs(SAVED);

    expect(inputs.kind).toBe("saved");
    expect(inputs.heading).toBe("This saved plan was made with");
    expect(row(inputs, "Boat").value).toBe("Margaret II");
    expect(row(inputs, "Boat").detail).toBe("LOA 12.09 m, beam 3.65 m, draft 2.13 m");
    expect(row(inputs, "Polar table").value).toBe("ORC certificate · measured polar");
    expect(row(inputs, "Polar table").detail).toBe("Source: ORC");
    expect(row(inputs, "Course").value).toBe("Day one · version 4 · 3 marks");
    expect(row(inputs, "Start").value).toMatch(/Sat 7 Nov 2026 06:30/);
    expect(row(inputs, "Start").detail).toBe("America/Los_Angeles");
    expect(row(inputs, "Weather model").value).toBe("ncep_gfs_seamless");
    expect(row(inputs, "Sail-change margin").value).toBe("7.5%");
    // The boat performance values, sails on board and crew times come from the snapshot (SCRUM-1484).
    expect(row(inputs, "Hull").value).toBe("J/120");
    expect(row(inputs, "Draft").value).toBe("2.13 m");
    expect(row(inputs, "Class table").value).toBe("J/120 class table");
    expect(row(inputs, "Sails on board").value).toBe("Main, Genoa 1");
    expect(row(inputs, "Crew sail-change time").value).toBe("60 s");
    expect(row(inputs, "Tack/gybe time").value).toBe("15 s");
    expect(inputs.rows.map((entry) => entry.label)).not.toContain("Route");
    expect(row(inputs, "Wind, current, waves").value).toBe("NOAA HRRR (forecast)");
  });

  it("reads a fresh plan from the request it posted and the picks that made it", () => {
    const inputs = freshPlanInputs({
      request: { ...REQUEST, model: "ncep_gfs_seamless" },
      marks: 6,
      legName: "Leg 1",
      boatName: "J/120 - Generic",
      hull: "J/120",
      polarName: "J/120 generic",
      polarSource: "WindRegatta class page",
      polarConfidence: "generic",
      polarImportedAt: "2026-12-05T12:00:00Z",
      modelLabel: "NOAA GFS (0.11°) via Open-Meteo",
      courseVersion: 3,
      timeZone: "America/Los_Angeles",
      conditionsNote: "NOAA HRRR (forecast, 3 km), retrieved 2026-11-06T21:00:00Z",
      draftM: 2.13,
      classTable: "J/120 class table",
      sails: ["Main", "Genoa 1"],
      sailChangeSeconds: 90,
      tackGybeSeconds: 15,
    });

    expect(inputs.kind).toBe("fresh");
    expect(inputs.heading).toBe("This plan was made with");
    expect(row(inputs, "Boat").value).toBe("J/120 - Generic");
    expect(row(inputs, "Boat").detail).toBe("hull J/120");
    expect(row(inputs, "Polar table").value).toBe("J/120 generic · generic polar");
    expect(row(inputs, "Polar table").detail).toBe(
      "Source: WindRegatta class page · loaded Dec 5",
    );
    expect(row(inputs, "Course").value).toBe("Leg 1 · version 3 · 6 marks");
    expect(row(inputs, "Start").value).toMatch(/Sat 7 Nov 2026 07:00/);
    expect(row(inputs, "Weather model").value).toBe("NOAA GFS (0.11°) via Open-Meteo");
    expect(row(inputs, "Sail-change margin").value).toBe("2%");
    expect(row(inputs, "Hull").value).toBe("J/120");
    expect(row(inputs, "Draft").value).toBe("2.13 m");
    expect(row(inputs, "Class table").value).toBe("J/120 class table");
    expect(row(inputs, "Sails on board").value).toBe("Main, Genoa 1");
    expect(row(inputs, "Crew sail-change time").value).toBe("90 s");
    expect(row(inputs, "Tack/gybe time").value).toBe("15 s");
    expect(inputs.rows.map((entry) => entry.label)).not.toContain("Route");
    expect(row(inputs, "Wind, current, waves").value).toContain("NOAA HRRR");
  });

  it("names the automatic model chain when the request names no model", () => {
    const inputs = freshPlanInputs({
      request: REQUEST,
      marks: 2,
      legName: null,
      boatName: null,
      hull: null,
      polarName: null,
      polarSource: null,
      polarConfidence: null,
      modelLabel: null,
      timeZone: "UTC",
      conditionsNote: null,
    });

    expect(row(inputs, "Weather model").value).toBe(AUTOMATIC_MODEL);
    expect(inputs.rows.map((entry) => entry.label)).not.toContain("Route");
    expect(row(inputs, "Wind, current, waves").value).toBe("no source recorded for this plan.");
    expect(inputs.summary).toContain("automatic model");
  });

  it("shows Not recorded for a field an old saved plan does not carry, never a page value", () => {
    const old: SavedPlanInputs = {
      ...SAVED,
      starts_at: "",
      request: { ...REQUEST, starts_at: "" },
      conditions_source: null,
      time_zone: "",
      tuning: undefined,
      pins: {
        boat: { name: "Margaret II" },
        polars: { name: "ORC certificate", source: "", confidence: "estimated" },
        course: { version: 1 },
      },
    };
    const inputs = savedPlanInputs(old);

    expect(row(inputs, "Start").value).toBe(NOT_RECORDED);
    // A plan saved before these fields existed reads Not recorded (SCRUM-1484).
    expect(row(inputs, "Hull").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Draft").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Class table").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Sails on board").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Crew sail-change time").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Tack/gybe time").value).toBe(NOT_RECORDED);
    expect(row(inputs, "Start").detail).toBeUndefined();
    expect(row(inputs, "Polar table").value).toBe("ORC certificate · estimate polar");
    expect(row(inputs, "Polar table").detail).toBe("Source: source not given");
    expect(row(inputs, "Course").value).toBe("Day one · version 1 · 3 marks");
    expect(row(inputs, "Wind, current, waves").value).toBe("no source recorded for this plan.");
    const bare: SavedPlanInputs = {
      ...old,
      course_name: "",
      boat_dimensions: "",
      marks: [],
      pins: {
        boat: { name: "" },
        polars: { name: "", source: "", confidence: "generic" },
        course: { version: 1 },
      },
      starts_at: "",
      request: { ...REQUEST, starts_at: "" },
    };
    const missing = savedPlanInputs(bare);
    expect(row(missing, "Boat").value).toBe(NOT_RECORDED);
    expect(missing.rows.map((entry) => entry.label)).not.toContain("Route");
  });

  it("formats the margin as a percent and drops trailing zeros", () => {
    expect(marginText(0.02)).toBe("2%");
    expect(marginText(0.075)).toBe("7.5%");
    expect(marginText(0.1)).toBe("10%");
    expect(marginText(null)).toBe(NOT_RECORDED);
  });

  it("reads a start in its zone and falls back to the local zone for an unknown one", () => {
    expect(startText("2026-11-07T15:00:00Z", "America/Los_Angeles")).toMatch(
      /^Sat 7 Nov 2026 07:00 .+$/,
    );
    expect(startText("2026-11-07T15:00:00Z", "Not/AZone")).toMatch(/^Sat 7 Nov 2026/);
    expect(startText("not a date", "UTC")).toBe("not a date");
    expect(startText(null, "UTC")).toBe(NOT_RECORDED);
  });

  it("writes the block as plain text for the clipboard and a report (SCRUM-1516)", () => {
    const text = planInputsText({
      kind: "fresh",
      heading: "This plan was made with",
      summary: "J/120 - Generic",
      rows: [
        { label: "Boat", value: "J/120 - Generic", detail: "hull J/120" },
        { label: "Course", value: "Day one · 3 marks" },
      ],
    });
    expect(text).toBe(
      "This plan was made with\nBoat: J/120 - Generic\n  hull J/120\nCourse: Day one · 3 marks",
    );
  });
});
