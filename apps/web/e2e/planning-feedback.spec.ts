import { expect, test } from "@playwright/test";

/**
 * SCRUM-1242 — the feedback button opens over Plan Setup without dismissing it. The planner's
 * backdrop covers the top bar, so a real click used to land on the backdrop and close the planner
 * instead of opening Feedback.
 */
test("the feedback button opens Feedback over Plan Setup and Escape closes Feedback only", async ({
  page,
}) => {
  await page.goto("/");
  const planning = page.getByRole("dialog", { name: "Plan Setup" });

  await page.getByTestId("open-planning").click();
  await expect(planning).toBeVisible();

  // A real pointer click at the speech-bubble spot while the planner covers the page.
  await page.getByTestId("feedback-link").click();
  await expect(page.getByTestId("feedback-unavailable")).toBeVisible();
  await expect(planning).toBeVisible();

  // Escape closes Feedback only; the planner stays open underneath it.
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("feedback-unavailable")).toHaveCount(0);
  await expect(planning).toBeVisible();
  await expect(page.getByTestId("feedback-link")).toBeFocused();
});
