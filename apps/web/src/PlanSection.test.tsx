import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { PlanSection } from "./PlanSection";

/** One fold over the same scroll body the planning modal gives it. */
function Harness({
  initial = false,
  withField = true,
}: {
  initial?: boolean;
  withField?: boolean;
}) {
  const [open, setOpen] = useState(initial);
  return (
    <div data-testid="planning-body">
      <PlanSection
        id="race"
        title="Race"
        summary="Race 1 · 1/1/2027 · Day one"
        open={open}
        onOpen={() => setOpen(true)}
        onClose={() => setOpen(false)}
      >
        {withField ? (
          <>
            <p>A sentence before the fields.</p>
            <label>
              Race name
              <input />
            </label>
            <button type="button">Save</button>
          </>
        ) : (
          <p>Only a note here.</p>
        )}
      </PlanSection>
    </div>
  );
}

describe("PlanSection (SCRUM-1512)", () => {
  it("opens with focus on the first enterable field and returns it to Change on Close", () => {
    render(<Harness />);

    fireEvent.click(screen.getByTestId("section-race-change"));
    expect(screen.getByRole("textbox", { name: /race name/i })).toHaveFocus();

    fireEvent.click(screen.getByTestId("section-race-close"));
    expect(screen.getByTestId("section-race-change")).toHaveFocus();
  });

  it("takes the section heading when the opened section has no field", () => {
    render(<Harness withField={false} />);

    fireEvent.click(screen.getByTestId("section-race-change"));
    expect(screen.getByRole("heading", { name: "Race" })).toHaveFocus();
  });

  it("leaves the focus alone when the section is open on arrival", () => {
    render(<Harness initial />);

    // The section is open from the first render, so nothing in it takes the focus.
    expect(screen.getAllByRole("textbox")[0]).not.toHaveFocus();
    expect(document.body).toHaveFocus();
  });
});
