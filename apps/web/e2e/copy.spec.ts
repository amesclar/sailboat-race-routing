import { expect, test } from "@playwright/test";

/**
 * SCRUM-680 — the version a report copies. The clipboard and its permission are the browser's, so
 * this is the one check that proves the copy really reaches it, and that the button says so.
 */
test.use({ permissions: ["clipboard-read", "clipboard-write"] });

test("the footer's version button puts the build on the clipboard", async ({ page }) => {
  await page.goto("/");

  const button = page.getByTestId("copy-version");
  await expect(button).toHaveText(/^v\d/);

  await button.click();
  await expect(button).toHaveText(/copied/);

  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("v");
  expect(copied.length).toBeGreaterThan(1);
});
