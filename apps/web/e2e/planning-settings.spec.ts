import { expect, test } from "@playwright/test";

/**
 * SCRUM-1231 — the settings gear opens over Plan Setup without dismissing it. The planner's
 * backdrop covers the top bar, so a real click used to land on the backdrop and close the planner,
 * and the Edit boat form could keep reading metres after the unit changed.
 */
test("the gear opens Settings over Plan Setup and the boat form reads the new units", async ({
  page,
}) => {
  await page.goto("/");
  const planning = page.getByRole("dialog", { name: "Plan Setup" });
  const settings = page.getByRole("dialog", { name: "Settings" });
  const form = page.getByTestId("edit-boat-form");

  await page.getByTestId("open-planning").click();
  await expect(planning).toBeVisible();
  // Plan Setup opens on Race alone until a race exists, then on the course section; the Boat
  // section opens from its tick. An earlier spec can have created a race already (SCRUM-1449).
  const saveRace = page.getByTestId("create-race");
  if (await saveRace.isVisible()) {
    await saveRace.click();
  }
  await expect(page.getByTestId("section-courses")).toBeVisible();
  await page.getByTestId("open-boat").click();
  await page.getByTestId("edit-boat").click();
  await expect(form).toBeVisible();
  await expect(form).toContainText("LOA, m");

  // A real pointer click at the gear while the planner covers the page.
  await page.getByTestId("open-settings").click();
  await expect(settings).toBeVisible();
  await expect(planning).toBeVisible();

  await settings.getByRole("radio", { name: /^Imperial/i }).check();
  await page.getByTestId("settings-done").click();
  await expect(settings).toHaveCount(0);
  await expect(planning).toBeVisible();
  await expect(form).toBeVisible();
  await expect(form).toContainText("LOA, ft");
  await expect(form).toContainText("Beam, ft");
  await expect(form).toContainText("Draft, ft");
  await expect(page.getByLabel("LOA, ft")).toHaveValue("39.67");
  await expect(page.getByLabel("Beam, ft")).toHaveValue("11.98");
  await expect(page.getByLabel("Draft, ft")).toHaveValue("6.99");

  // Escape closes Settings only; the boat form stays open underneath it.
  await page.getByTestId("open-settings").click();
  await expect(settings).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(settings).toHaveCount(0);
  await expect(planning).toBeVisible();
  await expect(form).toBeVisible();
});
