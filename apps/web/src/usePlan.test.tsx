import { act, renderHook } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Plan, PlanRequest } from "./api";
import type { PlanInputs } from "./planInputs";
import { PLAN, mockApi } from "./runTestKit";
import { usePlan } from "./usePlan";
import type { Waypoint } from "./waypoints";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.2805, longitude: -122.4415 },
  { name: "Finish", latitude: 47.3098, longitude: -122.3872 },
];

const PLAN_WITH_WAYPOINTS = {
  ...PLAN,
  waypoints: [
    { id: "WP01", latitude: 47.28, longitude: -122.44, kind: "start", order: 0, user_moved: false },
    { id: "WP02", latitude: 47.3, longitude: -122.39, kind: "tack", order: 1, user_moved: true },
  ],
} as unknown as Plan;

const REQUEST: PlanRequest = {
  course_id: 11,
  boat_id: 1,
  polar_set_id: 7,
  starts_at: "2026-11-07T10:00:00Z",
  change_margin: 0.02,
};

const REPLANNED = {
  ...PLAN_WITH_WAYPOINTS,
  waypoints: [
    { id: "WP01", latitude: 47.28, longitude: -122.44, kind: "start", order: 0, user_moved: false },
    { id: "WP03", latitude: 47.29, longitude: -122.42, kind: "user", order: 1, user_moved: true },
    { id: "WP02", latitude: 47.3, longitude: -122.39, kind: "tack", order: 2, user_moved: true },
  ],
} as unknown as Plan;

function setup() {
  return renderHook(() => {
    const [plan, setPlan] = useState<Plan | null>(PLAN_WITH_WAYPOINTS);
    const [cursor, setCursor] = useState<number | null>(0);
    const [plannedWith, setPlannedWith] = useState<PlanRequest | null>(REQUEST);
    const [openSavedId, setOpenSavedId] = useState<number | null>(null);
    const state = usePlan({
      leg: { id: 5, number: 1, name: "Day one" },
      course: COURSE,
      courseId: 11,
      boatId: 1,
      polarId: 7,
      conditions: { startDate: "2026-11-07", startTime: "10:00", marginPercent: "2" },
      windModel: "",
      routed: false,
      act: async (work) => {
        await work();
      },
      onPlanned: () => undefined,
      onStoredCourse: () => undefined,
      plan,
      setPlan,
      cursor,
      setCursor,
      plannedWith,
      setPlannedWith,
      freshInputs: () => ({}) as unknown as PlanInputs,
      openSavedId,
      setOpenSavedId,
      onRouteChoice: () => undefined,
      showPlanCourse: () => undefined,
    });
    return { ...state, plan, plannedWith, openSavedId };
  });
}

describe("usePlan waypoint editing (SCRUM-1422)", () => {
  it("adds a locked waypoint on the track at once and keeps it pending until Replan", () => {
    const { result } = setup();
    expect(result.current.waypoints).toHaveLength(2);
    expect(result.current.pendingWaypoints).toEqual([]);

    act(() => result.current.addTrackWaypoint(47.285, -122.43));
    expect(result.current.waypoints).toHaveLength(3);
    expect(result.current.waypoints[2]).toMatchObject({
      id: "WP03",
      kind: "user",
      user_moved: true,
      latitude: 47.285,
      longitude: -122.43,
    });
    expect(result.current.pendingWaypoints).toEqual(["WP03"]);
  });

  it("drags a waypoint and locks it, and releases a lock from the dialog", () => {
    const { result } = setup();

    act(() => result.current.dragWaypoints(["WP01"], 0.001, 0.002));
    expect(result.current.waypoints[0]).toMatchObject({
      latitude: 47.281,
      longitude: -122.438,
      user_moved: true,
    });
    expect(result.current.pendingWaypoints).toEqual(["WP01"]);

    act(() => result.current.setWaypointLock("WP02", false));
    expect(result.current.waypoints[1].user_moved).toBe(false);
    expect(result.current.pendingWaypoints).toEqual(["WP01", "WP02"]);
  });

  it("posts the user-moved waypoints in track order with the routed solver on Replan", async () => {
    const { result } = setup();
    const { posted } = mockApi((method, url) => {
      if (method === "POST" && url === "/api/v1/legs/5/plans") {
        return { body: REPLANNED };
      }
      return { status: 404, body: { detail: "no route" } };
    });

    // WP02 is already locked; drag it past WP01 and add a new waypoint nearer the start.
    act(() => result.current.dragWaypoints(["WP02"], 0, -0.06));
    act(() => result.current.addTrackWaypoint(47.285, -122.44));
    expect(result.current.pendingWaypoints).toEqual(["WP02", "WP03"]);

    await act(async () => {
      await result.current.replan();
    });

    const body = posted.find((call) => call.url === "/api/v1/legs/5/plans")?.body as
      | Record<string, unknown>
      | undefined;
    expect(body?.route).toBe(true);
    expect(body?.hard_waypoints).toEqual([
      { id: "WP03", latitude: 47.285, longitude: -122.44 },
      { id: "WP02", latitude: 47.3, longitude: -122.45 },
    ]);
    expect(result.current.plan).toBe(REPLANNED);
    expect(result.current.openSavedId).toBeNull();
    expect(result.current.waypoints).toHaveLength(3);
    expect(result.current.pendingWaypoints).toEqual([]);
    expect(result.current.replanning).toBe(false);
  });
});
