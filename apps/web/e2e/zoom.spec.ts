import { expect, test } from "@playwright/test";

/**
 * SCRUM-735 — the chart's zoom and compass. The level the control prints is the camera MapLibre
 * owns, so a press that changes nothing is visible here and invisible in jsdom, which has no map.
 */
test("the zoom level rises on +, falls on −, and returns to where it started", async ({ page }) => {
  await page.goto("/");

  const level = page.getByTestId("zoom-level");
  await expect(level).toBeVisible();
  const start = Number(await level.textContent());

  await page.getByTestId("zoom-in").click();
  await expect.poll(async () => Number(await level.textContent())).toBeGreaterThan(start);

  const raised = Number(await level.textContent());
  await page.getByTestId("zoom-out").click();
  await expect.poll(async () => Number(await level.textContent())).toBeLessThan(raised);

  await expect.poll(async () => Number(await level.textContent())).toBe(start);
});
