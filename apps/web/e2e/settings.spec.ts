import { expect, test } from "@playwright/test";

/**
 * SCRUM-679 — the settings dialog closes from inside it. Four ways out are browser facts: the ×,
 * **Done**, Escape wherever the focus sits, and the backdrop. jsdom cannot press a real Escape, and
 * a modal that traps the page is the fault the section exists to catch.
 */
test("the settings dialog closes from the ×, Done, Escape and the backdrop", async ({ page }) => {
  await page.goto("/");
  const dialog = page.getByRole("dialog", { name: "Settings" });

  // Opened from the keyboard: the bar is wider than a 1280 window once every control is drawn, so
  // the gear can sit outside the visible area, and a focus plus Enter is what a crew would do anyway.
  const open = async () => {
    await page.getByTestId("open-settings").focus();
    await page.keyboard.press("Enter");
    await expect(dialog).toBeVisible();
  };
  const closed = async () => expect(dialog).toHaveCount(0);

  await open();
  await page.getByTestId("settings-close").click();
  await closed();

  await open();
  await page.getByTestId("settings-done").click();
  await closed();

  await open();
  await page.keyboard.press("Escape");
  await closed();

  await open();
  await page.getByTestId("settings-backdrop").click({ position: { x: 4, y: 4 } });
  await closed();
});
