import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PlanningModal } from "./PlanningModal";

describe("PlanningModal", () => {
  it("moves the focus into the dialog and keeps Tab inside it", () => {
    render(
      <PlanningModal title="Route planning" onClose={() => undefined}>
        <button type="button">Only control</button>
      </PlanningModal>,
    );

    const health = screen.getByRole("link", { name: /api health/i });
    const close = screen.getByTestId("close-planning");
    const only = screen.getByRole("button", { name: "Only control" });

    // The first control in the dialog takes the focus as it opens.
    expect(health).toHaveFocus();

    // Tab off the last control comes back to the first, and shift-Tab the other way.
    only.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(health).toHaveFocus();

    health.focus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(only).toHaveFocus();

    expect(close).toBeInTheDocument();
  });
});
