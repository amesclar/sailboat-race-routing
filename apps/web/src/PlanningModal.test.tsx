import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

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
    const last = screen.getByRole("button", { name: "Done" });

    // The first control in the dialog takes the focus as it opens.
    expect(health).toHaveFocus();

    // Tab off the last control comes back to the first, and shift-Tab the other way.
    last.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(health).toHaveFocus();

    health.focus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();

    expect(close).toBeInTheDocument();
  });

  it("puts Cancel and Done at the foot, each its own gesture", () => {
    const onClose = vi.fn();
    const onCancel = vi.fn();
    const onDone = vi.fn();
    render(
      <PlanningModal title="Route planning" onClose={onClose} onCancel={onCancel} onDone={onDone}>
        <p>Course</p>
      </PlanningModal>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Done" }));

    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onDone).toHaveBeenCalledTimes(1);
    // Neither is the × : leaving through the footer is the page's call.
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByTestId("cancel-planning")).toHaveTextContent("Cancel");
    expect(screen.getByTestId("done-planning")).toHaveTextContent("Done");

    // The footer stays outside the scrolling body: the panels can grow, the ways out cannot move.
    const body = screen.getByTestId("planning-body");
    expect(within(body).queryByTestId("cancel-planning")).toBeNull();
    expect(within(body).queryByTestId("done-planning")).toBeNull();
    expect(within(body).getByText("Course")).toBeInTheDocument();
  });

  it("pins the bar between the scrolling body and the footer (SCRUM-911)", () => {
    render(
      <PlanningModal
        title="Route planning"
        onClose={() => undefined}
        bar={<button type="button">Plan the leg</button>}
      >
        <p>Course</p>
      </PlanningModal>,
    );

    const body = screen.getByTestId("planning-body");
    const bar = screen.getByTestId("planning-bar");

    // The bar is not in the scroll, so a long panel cannot push the plan button out of view.
    expect(within(body).queryByTestId("planning-bar")).toBeNull();
    expect(within(bar).getByRole("button", { name: "Plan the leg" })).toBeInTheDocument();
    // It sits above the footer's two ways out, not beside them.
    expect(bar.compareDocumentPosition(screen.getByTestId("cancel-planning"))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  it("draws no bar when the page gives it none", () => {
    render(
      <PlanningModal title="Route planning" onClose={() => undefined}>
        <p>Course</p>
      </PlanningModal>,
    );

    expect(screen.queryByTestId("planning-bar")).toBeNull();
  });

  it("closes when the page gives the footer no handlers of its own", () => {
    const onClose = vi.fn();
    render(
      <PlanningModal title="Route planning" onClose={onClose}>
        <p>Course</p>
      </PlanningModal>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
