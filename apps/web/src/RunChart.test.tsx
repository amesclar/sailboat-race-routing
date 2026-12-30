import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ReplanBar } from "./RunChart";
import { checkMissingLine } from "./validation";

describe("ReplanBar (SCRUM-1422, SCRUM-1458)", () => {
  it("shows no Replan bar when no waypoint edits are pending", () => {
    const onReplan = vi.fn();
    const { container } = render(
      <ReplanBar pending={0} replanning={false} onReplan={onReplan} />,
    );

    expect(screen.queryByRole("group", { name: "Replan" })).not.toBeInTheDocument();
    expect(container).toBeEmptyDOMElement();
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

describe("Route check missing series (SCRUM-1464)", () => {
  it("does not report the map hour's failure when the plan hour has data", () => {
    expect(checkMissingLine(true, "2026-11-07T10:00:00Z", null, "no data at Now")).toEqual([]);
  });

  it("still names wind and current when the plan hour lacks the series", () => {
    expect(checkMissingLine(true, "2026-11-07T10:00:00Z", "no series", null)).toEqual([
      "wind and current series",
    ]);
  });

  it("reads the map hour when no plan is open", () => {
    expect(checkMissingLine(false, null, null, "no series")).toEqual([
      "wind and current series",
    ]);
  });
});
