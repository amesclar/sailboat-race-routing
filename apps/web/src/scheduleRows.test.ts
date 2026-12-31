import { describe, expect, it } from "vitest";

import type { Plan } from "./api";
import { TACK_HEADING, scheduleRows } from "./scheduleRows";

// A saved plan with a sail change inside leg 1, a tack and a user waypoint in the track order, so
// every row kind is present (SCRUM-1490).
const PLAN = {
  distance_nm: 12,
  duration_seconds: 5400,
  arrived_at: "2026-11-07T17:30:00Z",
  warnings: [],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP04",
      from_mark: "Start",
      to_mark: "Peapod Rocks",
      bearing_deg: 312.4,
      distance_nm: 8.1,
      twa_deg: 56.5,
      tws_knots: 12,
      wind_from_deg: 205,
      current_set_deg: 14,
      current_drift_knots: 0.58,
      boat_speed_knots: 7.56,
      ground_speed_knots: 7.98,
      sail: "Genoa 4",
      outside_range: false,
      started_at: "2026-11-07T16:00:00Z",
      arrived_at: "2026-11-07T17:00:00Z",
      warnings: [],
      sail_changes: [
        { sail: "SM", distance_nm: 3.1, from_seconds: 1800, latitude: 48.52, longitude: -122.94 },
      ],
      manoeuvres: [
        { kind: "tack", latitude: 48.5, longitude: -122.96, arrived_at: "2026-11-07T16:20:00Z" },
      ],
    },
    {
      index: 2,
      from_waypoint: "WP04",
      to_waypoint: "WP05",
      from_mark: "Peapod Rocks",
      to_mark: "Finish",
      bearing_deg: 210.1,
      distance_nm: 3.9,
      twa_deg: 120,
      tws_knots: 11,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 7.1,
      ground_speed_knots: 7.25,
      sail: "SM",
      outside_range: false,
      started_at: "2026-11-07T17:00:00Z",
      arrived_at: "2026-11-07T17:30:00Z",
      warnings: [],
      end_tws_knots: 10.5,
      end_wind_from_deg: 214,
    },
  ],
  waypoints: [
    { id: "WP01", latitude: 48.6, longitude: -123.0, kind: "start", order: 0, user_moved: false },
    { id: "WP02", latitude: 48.5, longitude: -122.96, kind: "tack", order: 1, user_moved: false },
    { id: "WP03", latitude: 48.52, longitude: -122.94, kind: "user", order: 2, user_moved: true },
    { id: "WP04", latitude: 48.45, longitude: -122.9, kind: "user", order: 3, user_moved: true },
    { id: "WP05", latitude: 48.4, longitude: -122.88, kind: "user", order: 4, user_moved: true },
  ],
} as unknown as Plan;

describe("scheduleRows (SCRUM-1490)", () => {
  it("lists a row per point and sail change, in course order", () => {
    const rows = scheduleRows(PLAN);
    expect(rows.map((row) => `${row.point} ${row.detail}`)).toEqual([
      "WP01 M01 · Start",
      "WP02 Tack",
      "sc1 Sail change to SM",
      "WP03 Waypoint",
      "WP04 M02 · Peapod Rocks",
      "WP05 M03 · Finish",
    ]);
  });

  it("puts the leg facts only on the row where the leg starts", () => {
    const rows = scheduleRows(PLAN);
    const start = rows[0];
    expect(start.legStart).toBe(true);
    expect(start.state).toBe("planned");
    expect(start.tack).toEqual({ bearing_deg: 312.4, wind_from_deg: 205 });
    expect(start.nm).toBe(8.1);
    expect(start.legSeconds).toBe(3600);
    // The values at the point are the plan's own leg-start values.
    expect(start).toMatchObject({
      sail: "Genoa 4",
      tws: 12,
      twa: 56.5,
      sog: 7.98,
      sow: 7.56,
      current: { set_deg: 14, drift_knots: 0.58 },
      eta: "2026-11-07T16:00:00Z",
    });
    // Every row except the leg starts and the finish carries no leg facts or readings.
    for (const row of rows.slice(0, -1).filter((entry) => !entry.legStart)) {
      expect(row.state).toBeNull();
      expect(row.tack).toBeNull();
      expect(row.nm).toBeNull();
      expect(row.legSeconds).toBeNull();
      // A point the plan stored no reading for shows no value: nothing is interpolated.
      expect(row.tws).toBeNull();
      expect(row.twa).toBeNull();
      expect(row.sog).toBeNull();
      expect(row.sow).toBeNull();
      expect(row.current).toBeNull();
    }
  });

  it("gives the sail change its sail, time and next sail after it", () => {
    const rows = scheduleRows(PLAN);
    const change = rows[2];
    expect(change.point).toBe("sc1");
    expect(change.sail).toBe("SM");
    expect(change.eta).toBe(new Date("2026-11-07T16:30:00Z").toISOString());
    expect(change.change?.leg.index).toBe(1);
    // The user waypoint after the change sails with the changed sail; the tack before it with
    // the leg's own start sail.
    expect(rows[3].sail).toBe("SM");
    expect(rows[3].eta).toBeNull();
    expect(rows[1].sail).toBe("Genoa 4");
    expect(rows[1].eta).toBe(new Date("2026-11-07T16:20:00Z").toISOString());
  });

  it("closes the table with the finish point and the wind at arrival", () => {
    const rows = scheduleRows(PLAN);
    const finish = rows[rows.length - 1];
    expect(finish.point).toBe("WP05");
    expect(finish.detail).toBe("M03 · Finish");
    expect(finish.eta).toBe("2026-11-07T17:30:00Z");
    expect(finish.tws).toBe(10.5);
    expect(finish.sail).toBe("SM");
  });

  it("names the tack column so it is clear the leg goes to the next point", () => {
    expect(TACK_HEADING).toBe("Tack (to next point)");
  });

  it("returns no rows for a plan with no legs", () => {
    expect(scheduleRows({ ...PLAN, legs: [] })).toEqual([]);
  });

  it("keeps a plan without waypoints on its leg starts and the finish", () => {
    const rows = scheduleRows({ ...PLAN, waypoints: undefined } as unknown as Plan);
    expect(rows.map((row) => row.point)).toEqual(["WP01", "sc1", "WP04", "WP05"]);
  });

  it("puts a waypoint with no stored moment after the timed events, in track order", () => {
    const source = PLAN as unknown as {
      waypoints: { id: string; latitude: number; longitude: number }[];
    };
    const plan = {
      ...PLAN,
      waypoints: source.waypoints.map((waypoint) =>
        waypoint.id === "WP02" ? { ...waypoint, latitude: 48.49, longitude: -122.97 } : waypoint,
      ),
    } as unknown as Plan;
    const rows = scheduleRows(plan);
    expect(rows.map((row) => row.point)).toEqual(["WP01", "sc1", "WP02", "WP03", "WP04", "WP05"]);
    expect(rows[2].eta).toBeNull();
  });
});
