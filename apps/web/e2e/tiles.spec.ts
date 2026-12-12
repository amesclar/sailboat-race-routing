import { expect, test } from "@playwright/test";

/**
 * SCRUM-907 — the water is never blank without a sentence. With every request outside the page
 * refused, the chart cannot draw its tiles, and the line over the water has to say why and what to
 * do about it. A page that settles quietly on blank water is the fault this catches.
 */
test("a chart whose tiles fail keeps the sentence that says what to do", async ({ page }) => {
  await page.route("**/*", (route) => {
    const host = new URL(route.request().url()).hostname;
    return host === "127.0.0.1" || host === "localhost"
      ? route.continue()
      : route.abort();
  });

  await page.goto("/");

  const notice = page.getByTestId("chart-tiles-notice");
  await expect(notice).toBeVisible();
  await expect(notice).toContainText("come from NOAA over the internet");
  await expect(notice).toContainText("No chart");
});
