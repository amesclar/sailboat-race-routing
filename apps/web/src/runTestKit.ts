// The fixtures and the fetch double the run page's tests share (SCRUM-1008). Not a test file: the
// page's test and the cards' tests each take what they need from here, so a body or a boat is
// written once.

import { vi } from "vitest";

import type { Plan } from "./api";
import { RECORDED_CONDITIONS } from "./conditionsFixture";

export const BOAT = { id: 1, name: "J/120" };
export const MARGARET = { id: 2, name: "Margaret II" };
/** A hull a crew added with its own table (SCRUM-951). */
export const STORED_TYPE = {
  id: 9,
  name: "Express 37",
  loa_m: 11.28,
  beam_m: 3.35,
  draft_m: 1.83,
  source: "express37.csv",
};
export const POLAR = {
  id: 7,
  name: "J/120 generic",
  source: "class seed",
  confidence: "generic" as const,
  points: [{ twa_deg: 90, tws_knots: 12, speed_knots: 8.1 }],
};
export const RACE = {
  id: 3,
  name: "Puget Sound race",
  legs: [{ id: 5, number: 1, name: "Day one" }],
};
export const MODELS = [
  {
    id: "ncep_hrrr_conus",
    label: "NOAA HRRR (3 km) via Open-Meteo",
    resolution_km: 3,
    area: "CONUS: the lower 48 states and the coastal waters around them",
    update_hours: 1,
    forecast_horizon_hours: 384,
    archive_starts_on: "2018-01-01",
  },
  {
    id: "ncep_gfs_seamless",
    label: "NOAA GFS (0.11°) via Open-Meteo",
    resolution_km: 13,
    area: "global",
    update_hours: 6,
    forecast_horizon_hours: 384,
    archive_starts_on: "2018-01-01",
  },
];

export const PLAN: Plan = {
  course_kind: "verified",
  distance_nm: 12.4,
  duration_seconds: 4600,
  arrived_at: "2026-11-07T11:16:40Z",
  warnings: [],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Peapod Rocks",
      bearing_deg: 312,
      distance_nm: 6.2,
      twa_deg: 102,
      tws_knots: 12,
      wind_from_deg: 205,
      current_set_deg: 14,
      current_drift_knots: 0.58,
      boat_speed_knots: 7.9,
      ground_speed_knots: 8.2,
      sail: "Spinnaker light",
      outside_range: false,
      started_at: "2026-11-07T10:00:00Z",
      arrived_at: "2026-11-07T10:45:00Z",
      warnings: [],
    },
    {
      index: 2,
      from_waypoint: "WP02",
      to_waypoint: "WP03",
      from_mark: "Peapod Rocks",
      to_mark: "Finish",
      bearing_deg: 140,
      distance_nm: 6.2,
      twa_deg: 70,
      tws_knots: 12,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 6.9,
      ground_speed_knots: 7.1,
      sail: "Genoa 2",
      outside_range: false,
      started_at: "2026-11-07T10:45:00Z",
      arrived_at: "2026-11-07T11:16:40Z",
      warnings: [],
    },
  ],
};

/** The route check's answer: a blocked route, checked against the recorded chart (SCRUM-659). */
export const VALIDATION = {
  course_id: 11,
  ok: false,
  positions: 3,
  blocking: [
    {
      level: "blocking",
      code: "land",
      message: "the route crosses Alcatraz Island",
      latitude: 37.8267,
      longitude: -122.423,
      subject: "Alcatraz Island",
      waypoint: "WP02",
      evidence: "",
    },
  ],
  warnings: [],
  checked_against: {
    source: "the recorded San Francisco Bay chart",
    retrieved_at: "2026-12-02T00:00:00Z",
  },
};

/** The same check for a route it passes: the plan runs the check first, so most tests need this. */
export const CLEAN = { ...VALIDATION, ok: true, blocking: [] };

export type Reply = { status?: number; body?: unknown };
export type Handler = (method: string, url: string, body: unknown) => Reply;

/** Answer fetch from a route table, and keep the plan bodies the page posted. */
export function mockApi(handler: Handler) {
  const posted: { url: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    const { status = 200, body: reply = null } = handler(init?.method ?? "GET", url, body);
    if (init?.method === "POST") {
      posted.push({ url, body });
    }
    return {
      ok: status < 400,
      status,
      json: async () => reply,
      blob: async () => new Blob(),
    } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, posted };
}

export const ROUTES: Handler = (method, url) => {
  if (url === "/api/v1/boats") return { body: [BOAT] };
  if (url === "/api/v1/boat-types") return { body: [] };
  if (url === "/api/v1/events") return { body: [RACE] };
  if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
  if (method === "GET" && url === "/api/v1/legs/5/courses") return { body: [] };
  if (method === "DELETE" && url.startsWith("/api/v1/courses/")) return { status: 204 };
  if (method === "POST" && url === "/api/v1/legs/5/courses") {
    return { status: 201, body: { id: 11, leg_id: 5, kind: "verified", marks: [] } };
  }
  if (method === "POST" && url === "/api/v1/water-coverage") {
    return { body: { current_station_in_range: true, in_depth_box: false, notice: null } };
  }
  if (method === "POST" && url === "/api/v1/legs/5/plans") return { body: PLAN };
  if (method === "POST" && url === "/api/v1/legs/5/validation") return { body: CLEAN };
  // The chart's readout asks on mount, before any plan exists (SCRUM-738).
  if (url.startsWith("/api/v1/conditions")) return { body: RECORDED_CONDITIONS };
  return { status: 404, body: { detail: `no route for ${method} ${url}` } };
};
