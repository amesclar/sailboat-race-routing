import { expect, test } from "@playwright/test";

import { removeSeed, seedCourse, type Seed } from "./fixtures/seed";

/**
 * The seed works when a course of three marks reads back exactly as it was written, and when the
 * clean-up leaves no course and no boat behind (SCRUM-1061). A spec that seeds in `beforeAll`
 * without this check can pass for weeks while its rows pile up.
 */
test.describe("the seed", () => {
  let seed: Seed | undefined;

  test.afterEach(async ({ request }) => {
    if (seed) {
      await removeSeed(request, seed);
      seed = undefined;
    }
  });

  test("a course reads back with its three marks, and the clean-up removes it", async ({
    request,
  }) => {
    seed = await seedCourse(request);

    const stored = await request.get(`/api/v1/legs/${seed.legId}/courses`);
    expect(stored.status()).toBe(200);
    const courses = await stored.json();
    const created = courses.find((course: { id: number }) => course.id === seed?.courseId);
    expect(created).toBeTruthy();
    expect(created.marks.map((mark: { name: string }) => mark.name)).toEqual([...seed.marks]);

    const { boatId, courseId, legId } = seed;
    await removeSeed(request, seed);
    seed = undefined;

    const after = await (await request.get(`/api/v1/legs/${legId}/courses`)).json();
    expect(after.some((course: { id: number }) => course.id === courseId)).toBe(false);
    expect((await request.get(`/api/v1/boats/${boatId}`)).status()).toBe(404);
  });
});
