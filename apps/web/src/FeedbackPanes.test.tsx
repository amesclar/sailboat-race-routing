import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FeedbackFiled, FeedbackLayer, FeedbackUnavailable } from "./FeedbackPanes";

const layer = {
  build: "0.2.3-abc1234",
  stampClass: "",
  onClose: () => undefined,
  onFiled: () => undefined,
};

describe("FeedbackPanes", () => {
  it("says a build cannot file, and closes from its button", () => {
    const onClose = vi.fn();
    render(<FeedbackUnavailable onClose={onClose} />);

    expect(screen.getByRole("dialog", { name: "Feedback" })).toBeTruthy();
    expect(
      screen.getByText("This build cannot file a report: the feedback endpoint is not configured here."),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes the acknowledgement on Escape", () => {
    const onClose = vi.fn();
    render(<FeedbackFiled onClose={onClose} />);

    expect(screen.getByRole("dialog", { name: "Thank you" })).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("draws nothing while it is closed", () => {
    const { container } = render(
      <FeedbackLayer open={false} filed={false} enabled={false} {...layer} />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("leaves the acknowledgement to stand alone, without the copy block", () => {
    render(<FeedbackLayer open filed enabled {...layer} />);

    expect(screen.getByTestId("feedback-filed")).toBeTruthy();
    expect(screen.queryByText("Copy for chat or a ticket:")).toBeNull();
  });
});
