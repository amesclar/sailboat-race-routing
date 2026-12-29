import { describe, expect, it } from "vitest";

import { leaderElement, samePoint, waypointOffsets } from "./markerLayout";

const START = { id: "M01", latitude: 48.5, longitude: -122.9 };

describe("waypointOffsets", () => {
  it("leaves a waypoint alone when it shares no point with a mark or another waypoint", () => {
    const offsets = waypointOffsets([START], [
      { id: "WP01", latitude: 48.6, longitude: -122.8, kind: "start" },
    ]);
    expect(offsets.get("WP01")).toEqual([0, 0]);
  });

  it("moves a waypoint off a mark it shares a point with, without changing the point", () => {
    const waypoint = { id: "WP01", latitude: 48.5, longitude: -122.9, kind: "start" };
    const offsets = waypointOffsets([START], [waypoint]);
    expect(samePoint(START, waypoint)).toBe(true);
    expect(offsets.get("WP01")).toEqual([0, 26]);
    expect(waypoint).toMatchObject({ latitude: 48.5, longitude: -122.9 });
  });

  it("keeps a circled waypoint and an overlapping sail-change star apart", () => {
    const tack = { id: "WP02", latitude: 48.7, longitude: -122.7, kind: "tack" };
    const star = { id: "WP03", latitude: 48.70002, longitude: -122.7, kind: "sail_change" };
    const offsets = waypointOffsets([], [star, tack]);
    expect(offsets.get("WP02")).toEqual([0, 0]);
    expect(offsets.get("WP03")).toEqual([0, 26]);
    expect(offsets.get("WP02")).not.toEqual(offsets.get("WP03"));
  });

  it("gives every waypoint its own slot when a mark and two waypoints share a point", () => {
    const start = { id: "WP01", latitude: 48.5, longitude: -122.9, kind: "start" };
    const star = { id: "WP02", latitude: 48.5, longitude: -122.9, kind: "sail_change" };
    const offsets = waypointOffsets([START], [star, start]);
    expect(offsets.get("WP01")).toEqual([0, 26]);
    expect(offsets.get("WP02")).toEqual([0, -26]);
  });
});

describe("leaderElement", () => {
  it("draws a leader line from an offset symbol back to its point", () => {
    const line = leaderElement([0, 26]);
    expect(line.dataset.markerLeader).toBe("true");
    expect(line.getAttribute("aria-hidden")).toBe("true");
    expect(line.style.height).toBe("26px");
    expect(line.style.transform).toContain("rotate");
  });
});
