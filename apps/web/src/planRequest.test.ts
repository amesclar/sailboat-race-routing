import { describe, expect, it } from "vitest";

import {
  planExportPath,
  planFileName,
  planRequestFor,
  replanRequest,
  savedPlanFileName,
} from "./planRequest";

const INPUTS = {
  courseId: 7,
  boatId: 3,
  polarId: 11,
  conditions: { startDate: "2026-11-07", startTime: "10:00", marginPercent: "2" },
  windModel: "",
};

describe("planRequestFor", () => {
  it("carries the three ids, the start and the margin", () => {
    const body = planRequestFor(INPUTS);

    expect(body.course_id).toBe(7);
    expect(body.boat_id).toBe(3);
    expect(body.polar_set_id).toBe(11);
    expect(body.starts_at).toBe(new Date("2026-11-07T10:00").toISOString());
    expect(body.change_margin).toBe(0.02);
  });

  it("names the model only when the crew chose one", () => {
    expect(planRequestFor(INPUTS).model).toBeUndefined();
    expect(planRequestFor({ ...INPUTS, windModel: "gfs" }).model).toBe("gfs");
  });

  it("carries no route flag: the API always routes over the water", () => {
    expect(planRequestFor(INPUTS)).not.toHaveProperty("route");
  });
});

describe("the export path and file name", () => {
  it("puts the GPX on its own sub-path and the other formats beside the plan", () => {
    expect(planExportPath(4, "gpx")).toBe("/api/v1/legs/4/plans/gpx");
    expect(planExportPath(4, "csv")).toBe("/api/v1/legs/4/plans.csv");
    expect(planExportPath(4, "pdf")).toBe("/api/v1/legs/4/plans.pdf");
  });

  it("names a plan's file from the leg, with no spaces", () => {
    expect(planFileName("Day one", "gpx")).toBe("plan-day-one.gpx");
  });

  it("names a saved plan's file from its id", () => {
    expect(savedPlanFileName(12, "csv")).toBe("saved-plan-12.csv");
  });
});

describe("replanRequest", () => {
  const BASE = planRequestFor(INPUTS);

  it("keeps the plan's own body and sends the hard waypoints in order", () => {
    const body = replanRequest(BASE, [
      { id: "U1", latitude: 47.3, longitude: -122.5 },
      { id: "WP04", latitude: 47.31, longitude: -122.51 },
    ]);
    expect(body.course_id).toBe(7);
    expect(body.boat_id).toBe(3);
    expect(body.polar_set_id).toBe(11);
    expect(body.starts_at).toBe(BASE.starts_at);
    expect(body).not.toHaveProperty("route");
    expect(body.hard_waypoints).toEqual([
      { id: "U1", latitude: 47.3, longitude: -122.5 },
      { id: "WP04", latitude: 47.31, longitude: -122.51 },
    ]);
    // The base request is left as it was: the export of the plan before the replan is unchanged.
    expect(BASE).not.toHaveProperty("route");
    expect(BASE).not.toHaveProperty("hard_waypoints");
  });

  it("sends no hard waypoints when none are locked", () => {
    const body = replanRequest(BASE, []);
    expect(body).not.toHaveProperty("route");
    expect(body).not.toHaveProperty("hard_waypoints");
  });
});
