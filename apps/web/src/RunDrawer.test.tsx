import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { RunDrawer } from "./RunDrawer";
import { PLAN } from "./runTestKit";
import { DEFAULT_SETTINGS } from "./settings";

function renderDrawer(
  offSheet: { off: number; total: number } | null,
  onShowAll = vi.fn(),
  onClose = vi.fn(),
) {
  const utils = render(
    <RunDrawer
      open
      onClose={onClose}
      width={600}
      narrow={false}
      onResizeStart={() => undefined}
      onResizeKey={() => undefined}
      plan={PLAN}
      units={DEFAULT_SETTINGS.units}
      busy={false}
      onExport={() => undefined}
      onPrint={() => undefined}
      printable
      legId={null}
      plannedWith={null}
      openSavedId={null}
      onOpenSaved={() => undefined}
      offSheet={offSheet}
      onShowAll={onShowAll}
    />,
  );
  return { ...utils, onShowAll, onClose };
}

describe("RunDrawer off-sheet warning (SCRUM-1463)", () => {
  it("keeps the warning and Show all marks in the pinned action bar beside export and print", () => {
    const { onShowAll } = renderDrawer({ off: 2, total: 4 });

    const actions = screen.getByTestId("drawer-actions");
    const warning = screen.getByTestId("print-off-sheet");
    expect(warning).toHaveTextContent(
      "2 of 4 marks are off the chart and will not print. Adjust the view, or press Show all marks.",
    );
    const row = screen.getByTestId("off-sheet-row");
    const showAll = screen.getByRole("button", { name: "Show all marks" });
    expect(actions).toContainElement(row);
    expect(row).toContainElement(warning);
    expect(row).toContainElement(showAll);
    expect(actions).toContainElement(screen.getByTestId("plan-actions"));
    // The scrolling schedule body no longer carries the row.
    expect(screen.getByTestId("drawer-body")).not.toContainElement(row);
    fireEvent.click(showAll);
    expect(onShowAll).toHaveBeenCalledTimes(1);
  });

  it("shows neither the warning nor the button when every mark is in view", () => {
    renderDrawer(null);
    expect(screen.queryByTestId("off-sheet-row")).toBeNull();
    expect(screen.queryByTestId("print-off-sheet")).toBeNull();
    expect(screen.queryByRole("button", { name: "Show all marks" })).toBeNull();
  });

  it("keeps Export / Print, Save and Close in the pinned bottom group (SCRUM-1480)", () => {
    const { onClose } = renderDrawer(null);
    const actions = screen.getByTestId("drawer-actions");
    expect(within(actions).getByTestId("print-plan")).toBeInTheDocument();
    expect(within(actions).getByTestId("save-plan-action")).toHaveTextContent("Save");
    expect(within(actions).getByTestId("close-results")).toHaveTextContent("Close");
    // The group reads Export / Print, Save, Close.
    const buttons = within(within(actions).getByTestId("plan-actions"))
      .getAllByRole("button")
      .map((button) => button.getAttribute("data-testid"));
    expect(buttons.indexOf("save-plan-action")).toBeGreaterThan(buttons.indexOf("print-plan"));
    expect(buttons.indexOf("close-results")).toBeGreaterThan(buttons.indexOf("save-plan-action"));
    fireEvent.click(within(actions).getByTestId("close-results"));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("shows one expandable legend in place of the separate manoeuvre card (SCRUM-1480)", () => {
    renderDrawer(null);
    const drawer = screen.getByTestId("drawer-body");
    expect(within(drawer).getByTestId("map-legend")).toBeInTheDocument();
    expect(within(drawer).queryByTestId("manoeuvre-key")).toBeNull();
  });
});
