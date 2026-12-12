import { expect, test, type Page } from "@playwright/test";

/**
 * SCRUM-738 — the chart's conditions hour. The step buttons move the hour the chart and the readout
 * ask about, and the readout names it. Both are read here: the line the footer prints, and the hour
 * the page publishes through the bridge (SCRUM-1062), which is what a spec can compare.
 */
function bridgeHour(page: Page) {
  return page.evaluate(
    () => (window as unknown as { __e2e?: { hour: string | null } }).__e2e?.hour ?? null,
  );
}

test("a forecast step moves the hour the readout names", async ({ page }) => {
  await page.goto("/?debug-map=1");

  const shown = page.getByTestId("shown-hour");
  await expect(shown).toContainText("Showing now");
  const firstHour = await bridgeHour(page);
  expect(firstHour).not.toBeNull();

  await page.getByTestId("time-step-2").click();

  await expect(page.getByTestId("time-step-2")).toHaveAttribute("aria-pressed", "true");
  await expect(shown).not.toContainText("Showing now");
  await expect.poll(() => bridgeHour(page)).not.toBe(firstHour);
});
