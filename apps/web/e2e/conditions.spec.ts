import { expect, test } from "@playwright/test";

import { conditions, RECORDED } from "./fixtures/recorded";

/**
 * The stack the suite runs on is the recorded one (SCRUM-1063). Two answers prove it: the recorded
 * weekend comes back with wind and current from the committed files, and a day the recording does
 * not hold is refused with the window named, never filled with nearby data. A live stack would fail
 * the second and pass the first only with the network up.
 */
test("the recorded weekend answers with its own wind, and a day outside it is refused", async ({
  request,
}) => {
  const recorded = await conditions(request, RECORDED.start, RECORDED.end);
  expect(recorded.status()).toBe(200);
  const body = await recorded.json();
  expect(body.wind.samples.length).toBeGreaterThan(0);
  expect(body.wind.samples[0].knots).toBeGreaterThanOrEqual(0);
  expect(body.current.samples.length).toBeGreaterThan(0);

  const outside = await conditions(request, RECORDED.uncoveredStart, RECORDED.uncoveredEnd);
  expect(outside.status()).toBe(422);
  const refusal = await outside.json();
  expect(refusal.detail).toContain("2026-11-07");
});
