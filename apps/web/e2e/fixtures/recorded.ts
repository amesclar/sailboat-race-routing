import type { APIRequestContext } from "@playwright/test";

/**
 * The committed weather recording (SCRUM-1063): the place and the weekend `fixtures/weather/`
 * holds, and nothing else. The API reads that directory when `CONDITIONS_RECORDINGS` points at it
 * and refuses any request outside it with the window named, so a spec asks about this window and
 * knows what answer to expect.
 */
export const RECORDED = {
  latitude: 48.53,
  longitude: -122.95,
  start: "2026-11-07T00:00:00Z",
  end: "2026-11-08T00:00:00Z",
  /** A day the recording does not cover, so a refusal is the answer the API must give. */
  uncoveredStart: "2026-12-12T00:00:00Z",
  uncoveredEnd: "2026-12-13T00:00:00Z",
} as const;

/** Ask `/v1/conditions` through Vite's `/api` proxy, the same path the page uses. */
export function conditions(request: APIRequestContext, start: string, end: string) {
  return request.get("/api/v1/conditions", {
    params: {
      latitude: RECORDED.latitude,
      longitude: RECORDED.longitude,
      start,
      end,
    },
  });
}
