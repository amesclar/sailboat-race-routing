import { describe, expect, it } from "vitest";

import { viewportReport } from "./viewport";
import { versionBlock } from "./versionInfo";

// One fixed set of facts for every field: the block is text, so it is asserted as text
// (SCRUM-1091, SCRUM-680). Anything the test does not pass is read from the browser or jsdom.
const FACTS = {
  url: "http://localhost:5173/?debug-map=1",
  viewport: "1491x1012 @1.25, screen 1920x1080",
  timezone: "America/Los_Angeles",
  userAgent: "Mozilla/5.0 (Macintosh) Chrome/138.0.0.0",
  race: "Puget Sound race",
  leg: "Day one",
  plan: "unsaved" as const,
  course: { name: "Imported from small-clean-course.gpx", id: 12, marks: 5 },
  boat: {
    name: "J/120 - Margaret II",
    id: 3,
    type: "J/120",
    polar: { name: "J/120 class table", id: 7, confidence: "generic" },
  },
  planInputs: {
    start: "2026-11-07T10:00:00.000Z",
    model: "ncep_hrrr_conus",
    margin: 0.02,
    units: "nautical",
    bearings: "degrees",
  },
  chart: {
    zoom: 10.5,
    latitude: 48.51234,
    longitude: -122.98765,
    base: "paper_chart",
    overlay: "wind",
    step: "+2h",
    hour: "12:00",
  },
};

describe("versionBlock", () => {
  it("writes one line per field, the build first and no blank lines", () => {
    expect(versionBlock("0.2.6-abc1234", FACTS).split("\n")).toEqual([
      "Sailboat race routing v0.2.6-abc1234",
      "Page: http://localhost:5173/?debug-map=1",
      "Viewport: 1491x1012 @1.25, screen 1920x1080",
      "Timezone: America/Los_Angeles",
      "Browser: Mozilla/5.0 (Macintosh) Chrome/138.0.0.0",
      "State: race Puget Sound race · leg Day one · plan unsaved · course Imported from small-clean-course.gpx, 12, 5 marks",
      "Boat: J/120 - Margaret II (3) · J/120 · polar J/120 class table (7), generic",
      "Plan inputs: start 2026-11-07T10:00:00.000Z · model ncep_hrrr_conus · margin 2% · units nautical · bearings degrees",
      "Chart: zoom 10.5 · centre 48.51234, -122.98765 · base paper_chart · overlay wind · step +2h (12:00)",
    ]);
  });

  it("appends the full plan inputs text when a plan is on screen (SCRUM-1516)", () => {
    const withInputs = versionBlock("0.2.6-abc1234", {
      ...FACTS,
      planInputsText: "This plan was made with\nBoat: J/120 - Margaret II\n  hull J/120\nWind, current, waves: HRRR 3 km, fetched 10:00",
    });
    expect(withInputs.split("\n").slice(-4)).toEqual([
      "This plan was made with",
      "Boat: J/120 - Margaret II",
      "  hull J/120",
      "Wind, current, waves: HRRR 3 km, fetched 10:00",
    ]);
    expect(withInputs).toContain("Plan inputs: start 2026-11-07T10:00:00.000Z");
  });

  it("leaves the block as it was when no plan inputs text is passed (SCRUM-1516)", () => {
    const plain = versionBlock("0.2.6-abc1234", FACTS);
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, planInputsText: null })).toBe(plain);
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, planInputsText: "  " })).toBe(plain);
  });

  it("names a saved plan by its id", () => {
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, plan: 42 })).toContain(
      "State: race Puget Sound race · leg Day one · plan 42 · course",
    );
  });

  it("leaves zoom and centre out while the chart has not settled (SCRUM-680)", () => {
    const block = versionBlock("0.2.6-abc1234", {
      ...FACTS,
      chart: { ...FACTS.chart, zoom: null, latitude: null, longitude: null },
    });

    expect(block).not.toContain("zoom");
    expect(block).not.toContain("centre");
    // The rest of the chart line still names what the chart shows, so nothing looks truncated.
    expect(block).toContain("Chart: base paper_chart · overlay wind · step +2h (12:00)");
  });

  it("says none for every state field that is missing", () => {
    const block = versionBlock("0.2.6-abc1234", {
      url: "http://localhost:5173/",
      viewport: "1491x1012 @1, screen 1920x1080",
      timezone: "America/Los_Angeles",
      userAgent: "Chrome",
    });

    expect(block.split("\n")).toContain(
      "State: race none · leg none · plan none · course none",
    );
    expect(block).toContain("Boat: none");
    expect(block).toContain("Plan inputs: none");
    expect(block).toContain("Chart: none");
  });

  it("names a boat with no polar set and its own margin", () => {
    const block = versionBlock("0.2.6-abc1234", {
      ...FACTS,
      boat: { name: "Olson 25", id: 5, type: null, polar: null },
      planInputs: { ...FACTS.planInputs, margin: 0.075 },
    });

    expect(block).toContain("Boat: Olson 25 (5) · none · polar none");
    expect(block).toContain("margin 7.5%");
    expect(block).not.toContain("route ");
  });

  it("says auto for a plan with no model and none for its missing inputs", () => {
    const block = versionBlock("0.2.6-abc1234", {
      ...FACTS,
      planInputs: { start: "2026-11-07T10:00:00.000Z", model: null, margin: null },
    });

    expect(block).toContain(
      "Plan inputs: start 2026-11-07T10:00:00.000Z · model auto · margin none · units none · bearings none",
    );
  });

  it("clips the browser to the length a report accepts, and says unknown when it has none", () => {
    const long = "x".repeat(400);
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, userAgent: long })).toContain(
      `Browser: ${"x".repeat(200)}`,
    );
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, userAgent: "" })).toContain(
      "Browser: unknown",
    );
    expect(versionBlock("0.2.6-abc1234", { ...FACTS, timezone: "" })).toContain(
      "Timezone: unknown",
    );
  });

  it("reads the page address and viewport from the browser when they are not passed", () => {
    const block = versionBlock("0.2.6-abc1234", {});
    const lines = block.split("\n");

    expect(lines[1]).toBe(`Page: ${window.location.href}`);
    expect(lines[2]).toBe(`Viewport: ${viewportReport()}`);
  });
});
