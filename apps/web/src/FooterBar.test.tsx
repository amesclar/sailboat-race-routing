// SCRUM-1498: while a saved plan is open the footer hides the forecast steps and the shown-hour
// line, and shows the plan's start hour as one plain line. Closing the plan brings them back.
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FooterBar } from "./FooterBar";
import { planStartLine } from "./format";

const START = "2026-11-07T10:00:00Z";

function footer(savedPlanStart: string | null) {
  const { rerender } = render(
    <FooterBar
      shownStep={0}
      onStep={() => undefined}
      shownAt="2026-11-07T10:00:00.000Z"
      build="0.2.7-test"
      copied="idle"
      onCopy={() => undefined}
      savedPlanStart={savedPlanStart}
    />,
  );
  return {
    rerender: () =>
      rerender(
        <FooterBar
          shownStep={0}
          onStep={() => undefined}
          shownAt="2026-11-07T10:00:00.000Z"
          build="0.2.7-test"
          copied="idle"
          onCopy={vi.fn()}
          savedPlanStart={null}
        />,
      ),
  };
}

describe("FooterBar saved plan line (SCRUM-1498)", () => {
  it("shows the plan start line instead of the forecast steps and shown-hour line", () => {
    footer(START);

    expect(screen.queryByRole("group", { name: "Forecast steps" })).toBeNull();
    expect(screen.queryByTestId("shown-hour")).toBeNull();
    expect(screen.getByTestId("plan-start-line")).toHaveTextContent(planStartLine(START));
    expect(screen.getByTestId("plan-start-line")).toHaveTextContent(/^Plan start \d{2}:\d{2} \S+ · Sat 7 Nov 2026$/);
  });

  it("restores the steps and shown-hour line when the saved plan closes", () => {
    const { rerender } = footer(START);
    expect(screen.getByTestId("plan-start-line")).toBeInTheDocument();

    rerender();

    expect(screen.getByRole("group", { name: "Forecast steps" })).toBeInTheDocument();
    expect(screen.getByTestId("time-step-0")).toHaveTextContent("Now");
    expect(screen.getByTestId("shown-hour")).toHaveTextContent("Showing now");
    expect(screen.queryByTestId("plan-start-line")).toBeNull();
  });

  it("keeps the forecast steps on a fresh plan or live page", () => {
    footer(null);

    expect(screen.getByRole("group", { name: "Forecast steps" })).toBeInTheDocument();
    expect(screen.getByTestId("shown-hour")).toBeInTheDocument();
    expect(screen.queryByTestId("plan-start-line")).toBeNull();
  });
});

describe("FooterBar weather facts (SCRUM-1496)", () => {
  it("shows the weather facts line left of the version", () => {
    render(
      <FooterBar
        shownStep={0}
        onStep={() => undefined}
        shownAt="2026-11-07T10:00:00.000Z"
        build="0.2.7-test"
        copied="idle"
        onCopy={() => undefined}
        modelFacts={{ line: "Wind model: NOAA HRRR · Last update: Not available · Retrieved: Sat 5 Dec 2026 13:30 UTC" }}
      />,
    );

    expect(screen.getByTestId("model-facts")).toHaveTextContent(
      "Wind model: NOAA HRRR · Last update: Not available · Retrieved: Sat 5 Dec 2026 13:30 UTC",
    );
  });

  it("shows Weather source not recorded for a saved plan with no source", () => {
    render(
      <FooterBar
        shownStep={0}
        onStep={() => undefined}
        shownAt="2026-11-07T10:00:00.000Z"
        build="0.2.7-test"
        copied="idle"
        onCopy={() => undefined}
        modelFacts={{ line: "Weather source not recorded" }}
      />,
    );

    expect(screen.getByTestId("model-facts")).toHaveTextContent("Weather source not recorded");
  });
});
