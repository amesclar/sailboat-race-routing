import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { PlanningModal } from "./PlanningModal";

/** A page with the control that opens the planner, so the focus can go back to it. */
function Harness() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" data-testid="opener" onClick={() => setOpen(true)}>
        Open the planner
      </button>
      {open ? (
        <PlanningModal title="Plan Setup" onClose={() => setOpen(false)}>
          <p>Available courses</p>
        </PlanningModal>
      ) : null}
    </>
  );
}

describe("PlanningModal", () => {
  it("moves the focus to the heading and keeps Tab inside it", () => {
    render(
      <PlanningModal title="Plan Setup" onClose={() => undefined}>
        <button type="button">Only control</button>
      </PlanningModal>,
    );

    const health = screen.getByRole("link", { name: /api health/i });
    const close = screen.getByTestId("close-planning");
    const last = screen.getByRole("button", { name: "Done" });

    // The heading takes the focus as it opens, so the reader starts at the top (SCRUM-950).
    expect(screen.getByTestId("planning-heading")).toHaveFocus();

    // Tab off the last control comes back to the first, and shift-Tab the other way.
    last.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(health).toHaveFocus();

    health.focus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();

    expect(close).toBeInTheDocument();
  });

  it("opens at the top of its body and puts the focus back on its opener (SCRUM-950)", () => {
    render(<Harness />);
    const opener = screen.getByTestId("opener");
    opener.focus();
    fireEvent.click(opener);

    const body = screen.getByTestId("planning-body");
    expect(screen.getByTestId("planning-heading")).toHaveFocus();
    expect(body.scrollTop).toBe(0);

    // A crew that scrolled on the last visit gets the same top on the next one.
    body.scrollTop = 240;
    fireEvent.click(screen.getByTestId("done-planning"));
    expect(opener).toHaveFocus();

    fireEvent.click(opener);
    expect(screen.getByTestId("planning-body").scrollTop).toBe(0);
    expect(screen.getByTestId("planning-heading")).toHaveFocus();
  });

  it("puts Cancel and Done at the foot, each its own gesture", () => {
    const onClose = vi.fn();
    const onCancel = vi.fn();
    const onDone = vi.fn();
    render(
      <PlanningModal title="Plan Setup" onClose={onClose} onCancel={onCancel} onDone={onDone}>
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
        title="Plan Setup"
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
      <PlanningModal title="Plan Setup" onClose={() => undefined}>
        <p>Course</p>
      </PlanningModal>,
    );

    expect(screen.queryByTestId("planning-bar")).toBeNull();
  });

  it("closes from the backdrop only when the press starts and ends there (SCRUM-1199)", () => {
    const onClose = vi.fn();
    render(
      <PlanningModal title="Plan Setup" onClose={onClose}>
        <p>Course</p>
      </PlanningModal>,
    );
    const backdrop = screen.getByTestId("planning-backdrop");
    const dialog = screen.getByRole("dialog", { name: "Plan Setup" });

    // The second click of a file-picker double-click can land on the backdrop with no press there.
    fireEvent.click(backdrop);
    expect(onClose).not.toHaveBeenCalled();

    // A press that starts in the dialog and ends on the backdrop, or the reverse, does not close it.
    fireEvent.mouseDown(dialog);
    fireEvent.mouseUp(backdrop);
    fireEvent.click(backdrop);
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.mouseDown(backdrop);
    fireEvent.mouseUp(dialog);
    fireEvent.click(backdrop);
    expect(onClose).not.toHaveBeenCalled();

    // A single click wholly on the backdrop still closes the planner.
    fireEvent.mouseDown(backdrop);
    fireEvent.mouseUp(backdrop);
    fireEvent.click(backdrop);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes when the page gives the footer no handlers of its own", () => {
    const onClose = vi.fn();
    render(
      <PlanningModal title="Plan Setup" onClose={onClose}>
        <p>Course</p>
      </PlanningModal>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
