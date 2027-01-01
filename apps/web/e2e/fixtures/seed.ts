import type { APIRequestContext, APIResponse } from "@playwright/test";

/**
 * A boat and a course of three marks, created through the API (SCRUM-1061). A spec that needs a
 * course to look at starts here, not from whatever the database holds, and calls `removeSeed`
 * afterwards. The event and its leg stay: the API offers no delete for them, and the database is
 * the throwaway file the config names, removed before the next run.
 */
export type Seed = {
  boatId: number;
  eventId: number;
  legId: number;
  courseId: number;
  marks: readonly string[];
};

const API = "/api/v1";

/** Three marks in San Juan County, the place the recorded weather covers. */
export const SEED_MARKS = [
  { name: "Start", latitude: 48.531, longitude: -122.951 },
  { name: "Mark 1", latitude: 48.545, longitude: -122.971 },
  { name: "Finish", latitude: 48.559, longitude: -122.988 },
] as const;

/** A name no other run used, so a leftover row cannot be mistaken for this run's. */
function runName(what: string): string {
  return `e2e ${what} ${Date.now().toString(36)}`;
}

async function checked(response: APIResponse, what: string): Promise<APIResponse> {
  if (!response.ok()) {
    throw new Error(`${what} failed: ${response.status()} ${await response.text()}`);
  }
  return response;
}

/** The hull the seeded boat links to (SCRUM-1206): the stored J/120 type, made when absent. */
async function hullTypeId(request: APIRequestContext): Promise<number> {
  const types = await (
    await checked(await request.get(`${API}/boat-types`), "reading the boat types")
  ).json();
  const j120 = types.find((entry: { name: string }) => entry.name.trim() === "J/120");
  if (j120 !== undefined) {
    return j120.id;
  }
  const created = await (
    await checked(
      await request.post(`${API}/boat-types`, { data: { name: "J/120" } }),
      "seeding the boat type",
    )
  ).json();
  return created.id;
}

export async function seedCourse(request: APIRequestContext): Promise<Seed> {
  const boat = await (
    await checked(
      await request.post(`${API}/boats`, {
        data: { name: runName("boat"), boat_type_id: await hullTypeId(request) },
      }),
      "seeding the boat",
    )
  ).json();

  const event = await (
    await checked(
      await request.post(`${API}/events`, {
        data: {
          name: runName("event"),
          starts_on: "2026-11-07",
          time_zone: "America/Los_Angeles",
          legs: [{ number: 1, name: "Race 1" }],
        },
      }),
      "seeding the event",
    )
  ).json();
  const legId: number = event.legs[0].id;

  const course = await (
    await checked(
      await request.post(`${API}/legs/${legId}/courses`, {
        data: {
          marks: SEED_MARKS.map((mark, position) => ({ ...mark, position })),
        },
      }),
      "seeding the course",
    )
  ).json();

  return {
    boatId: boat.id,
    eventId: event.id,
    legId,
    courseId: course.id,
    marks: SEED_MARKS.map((mark) => mark.name),
  };
}

export async function removeSeed(request: APIRequestContext, seed: Seed): Promise<void> {
  await checked(await request.delete(`${API}/courses/${seed.courseId}`), "removing the course");
  await checked(await request.delete(`${API}/boats/${seed.boatId}`), "removing the boat");
}
