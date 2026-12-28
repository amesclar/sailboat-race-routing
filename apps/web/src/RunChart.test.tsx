import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ReplanBar } from "./RunChart";

describe("ReplanBar (SCRUM-1422)", () => {
  it("says when no waypoint edits are pending and keeps Replan disabled", () => {
    const onReplan = vi.fn();
    render(<ReplanBar pending={0} replanning={false} onReplan={onReplan} />);

    expect(screen.getByRole("group", { name: "Replan" })).toBeInTheDocument();
    expect(screen.getByTestId("replan-pending")).toHaveTextContent(
      "No waypoint edits are pending.",
    );
    const button = screen.getByRole("button", { name: "Replan" });
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(onReplan).not.toHaveBeenCalled();
  });

  it("says how many edits are pending and asks the planner on Replan", () => {
    const onReplan = vi.fn();
    const { rerender } = render(
      <ReplanBar pending={1} replanning={false} onReplan={onReplan} />,
    );
    expect(screen.getByTestId("replan-pending")).toHaveTextContent(
      "1 waypoint edit is pending until you press Replan.",
    );
    fireEvent.click(screen.getByRole("button", { name: "Replan" }));
    expect(onReplan).toHaveBeenCalledTimes(1);

    rerender(<ReplanBar pending={3} replanning={false} onReplan={onReplan} />);
    expect(screen.getByTestId("replan-pending")).toHaveTextContent(
      "3 waypoint edits are pending until you press Replan.",
    );
  });

  it("disables Replan while the request is out", () => {
    render(<ReplanBar pending={2} replanning onReplan={() => undefined} />);
    expect(screen.getByRole("button", { name: "Replan" })).toBeDisabled();
  });
});
