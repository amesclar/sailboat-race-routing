import { expect, test } from "@playwright/test";

/**
 * The first spec (SCRUM-1060): the harness works when a real browser loads the planner, the API
 * answers through Vite's proxy, and MapLibre gets a WebGL context. It asserts the opening screen
 * only — the map's own state arrives with the bridge (SCRUM-1062) and the recorded stack
 * (SCRUM-1063). The planning modal is not opened here: its "Run page" region exists only while it
 * is open, and a spec that opens it belongs to the suite that seeds a course.
 */
test("the planner loads, the API answers, and the chart draws", async ({ page, request }) => {
  const health = await request.get("/health");
  expect(health.status()).toBe(200);

  await page.goto("/");

  const chart = page.getByRole("group", { name: "Course chart" });
  await expect(chart).toBeVisible();
  // The top bar carries the chart pick, the weather model pick and its own controls.
  await expect(page.getByRole("group", { name: "Map and weather model" })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Chart" })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Model" })).toBeVisible();
  await expect(
    page.getByRole("group", { name: "Top bar controls" }).getByRole("button", { name: "Settings" }),
  ).toBeVisible();
  await expect(page.getByRole("group", { name: "Forecast steps" })).toBeVisible();

  // MapLibre appends its canvas to the chart's container. A canvas with a width means the map
  // started in a real engine, which is the one thing jsdom cannot do.
  const canvas = chart.locator("canvas");
  await expect(canvas).toHaveCount(1);
  await expect
    .poll(() => canvas.evaluate((element: HTMLCanvasElement) => element.width))
    .toBeGreaterThan(0);
});
