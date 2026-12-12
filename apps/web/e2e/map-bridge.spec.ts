import { expect, test, type Page } from "@playwright/test";

/**
 * The map bridge (SCRUM-1062). Two things are proved here: the page nobody asked to debug
 * publishes nothing, and the page opened with `?debug-map=1` lets a spec read the hour and the
 * marks the chart draws — the fact a canvas cannot give.
 */
type Bridge = {
  hour: string | null;
  course: { latitude: number; longitude: number }[];
};

function bridge(page: Page) {
  return page.evaluate(() => (window as unknown as { __e2e?: Bridge }).__e2e ?? null);
}

test("the page publishes nothing without the flag", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("group", { name: "Course chart" })).toBeVisible();

  expect(await bridge(page)).toBeNull();
});

test("with the flag the bridge names the hour and every mark the chart draws", async ({ page }) => {
  await page.goto("/?debug-map=1");

  const chart = page.getByRole("group", { name: "Course chart" });
  await expect(chart).toBeVisible();
  await expect.poll(async () => (await bridge(page))?.hour ?? null).not.toBeNull();

  const before = (await bridge(page))?.course.length ?? 0;
  await chart.click({ position: { x: 320, y: 320 } });

  await expect
    .poll(async () => (await bridge(page))?.course.length ?? 0)
    .toBe(before + 1);

  const course = (await bridge(page))?.course ?? [];
  const last = course[course.length - 1];
  expect(Number.isFinite(last.latitude)).toBe(true);
  expect(Number.isFinite(last.longitude)).toBe(true);
});
