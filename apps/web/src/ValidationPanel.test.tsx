import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ValidationPanel } from "./ValidationPanel";
import { NOT_CHECKED_SENTENCE, type ValidationReport } from "./validation";

const BLOCKING = {
  level: "blocking" as const,
  code: "land",
  message: "the route crosses Alcatraz Island",
  latitude: 37.8267,
  longitude: -122.423,
  subject: "Alcatraz Island",
  waypoint: "WP02",
  evidence: "the recorded land grid calls the 1 km cell at this point land",
};

const WARNING = {
  level: "warning" as const,
  code: "shoal",
  message: "the route passes over a shoal 3.2 m deep",
  latitude: 37.821,
  longitude: -122.41,
  subject: "shoal 3.2 m",
  waypoint: "WP03",
  evidence: "",
};

const REPORT: ValidationReport = {
  course_id: 11,
  ok: false,
  positions: 3,
  blocking: [BLOCKING],
  warnings: [WARNING],
  checked_against: { source: "the recorded San Francisco Bay chart", retrieved_at: "2026-12-02T00:00:00Z" },
};

const UNCHECKED: ValidationReport = {
  ...REPORT,
  ok: true,
  blocking: [],
  warnings: [
    {
      level: "warning",
      code: "land_not_checked",
      message: NOT_CHECKED_SENTENCE,
      latitude: 37.8,
      longitude: -122.4,
      subject: "route",
      waypoint: "WP01",
      evidence: "",
    },
  ],
  checked_against: null,
};

describe("ValidationPanel", () => {
  it("names the waypoint first and keeps the evidence behind Why (SCRUM-908)", () => {
    render(
      <ValidationPanel report={REPORT} blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );

    // The row a reader scans starts with the mark, then the one-sentence message.
    expect(screen.getByTestId("finding-0")).toHaveTextContent("WP02");
    expect(screen.getByTestId("finding-0")).toHaveTextContent("the route crosses Alcatraz Island");
    // The grid it came from is not in the row; it is one click away, with the position and code.
    expect(screen.getByTestId("finding-0")).not.toHaveTextContent("recorded land grid");
    const why = screen.getAllByText("Why")[0].closest("details");
    expect(why).toHaveTextContent("recorded land grid");
    expect(why).toHaveTextContent("WP02 at 37.82670, -122.42300");
    // The panel says which marks the check looked at.
    expect(screen.getByTestId("route-check-on-screen")).toHaveTextContent(
      /marks on screen.*Check again/i,
    );
  });

  it("lists blocking before warning, each with its code and message", () => {
    render(
      <ValidationPanel report={REPORT} blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );

    const panel = screen.getByTestId("route-check");
    expect(panel).toHaveTextContent("1 blocking finding, 1 warning");
    expect(screen.getByTestId("finding-0")).toHaveTextContent("Blocking");
    expect(screen.getByTestId("finding-0")).toHaveTextContent("land");
    expect(screen.getByTestId("finding-0")).toHaveTextContent("the route crosses Alcatraz Island");
    expect(screen.getByTestId("finding-1")).toHaveTextContent("Warning");
    expect(screen.getByTestId("finding-1")).toHaveTextContent("shoal");
    expect(screen.getByTestId("route-check-against")).toHaveTextContent(
      "the recorded San Francisco Bay chart",
    );
  });

  it("selects a finding and hands the page its position", () => {
    const onSelect = vi.fn();
    render(
      <ValidationPanel report={REPORT} blocked={null} onCheck={() => undefined} onSelect={onSelect} />,
    );

    fireEvent.click(screen.getByTestId("finding-1"));

    expect(onSelect).toHaveBeenCalledWith(WARNING, 1);
  });

  it("rings the selected finding's row", () => {
    render(
      <ValidationPanel
        report={REPORT}
        blocked={null}
        selected={0}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );
    expect(screen.getByTestId("finding-0")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("finding-1")).toHaveAttribute("aria-pressed", "false");
  });

  it("says land was not checked, in the API's words, instead of a clean list", () => {
    render(
      <ValidationPanel report={UNCHECKED} blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );

    expect(screen.getByTestId("route-check-verdict")).toHaveTextContent("Not checked against land");
    expect(screen.getByTestId("route-check-not-checked")).toHaveTextContent(
      /land and shoal boundaries were not checked/i,
    );
    // The one thing it must never say: that the water is clear.
    expect(screen.queryByTestId("route-check-clear")).toBeNull();
    expect(screen.getByTestId("route-check")).not.toHaveTextContent(/no blocking findings/i);
    expect(screen.queryByTestId("route-check-against")).toBeNull();
  });

  it("says so when the check failed, and asks again on the button", () => {
    const onCheck = vi.fn();
    render(
      <ValidationPanel
        report={null}
        error="legs: no leg with that id"
        blocked={null}
        onCheck={onCheck}
        onSelect={() => undefined}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("legs: no leg with that id");
    fireEvent.click(screen.getByTestId("check-route"));
    expect(onCheck).toHaveBeenCalledTimes(1);
  });

  it("says why no check can be made, and disables the button", () => {
    render(
      <ValidationPanel
        report={null}
        blocked="Draw at least two marks before the route can be checked."
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );
    expect(screen.getByTestId("route-check-needed")).toHaveTextContent(/at least two marks/i);
    expect(screen.getByTestId("check-route")).toBeDisabled();
  });

  it("keeps the findings and says they are for the marks as they were checked (SCRUM-885)", () => {
    render(
      <ValidationPanel
        report={REPORT}
        blocked={null}
        stale
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    expect(screen.getByTestId("finding-0")).toHaveTextContent("the route crosses Alcatraz Island");
    expect(screen.getByTestId("route-check-stale")).toHaveTextContent(/as they were checked/i);
    expect(screen.getByTestId("check-route")).not.toBeDisabled();
    expect(screen.getByTestId("check-route")).toHaveTextContent("Check again");
  });

  it("says it is checking while the request is out", () => {
    render(
      <ValidationPanel report={null} busy blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );
    expect(screen.getByTestId("route-check-busy")).toHaveTextContent("Checking the route…");
    expect(screen.getByTestId("check-route")).toBeDisabled();
  });
});

describe("the panel's pre-flight gaps (SCRUM-944)", () => {
  const GAP = {
    level: "warning" as const,
    code: "depth_gap",
    message: "The depth recording has no data along leg 2; the route was checked through it anyway.",
    latitude: 48.44,
    longitude: -122.99,
    subject: "depth",
    waypoint: "WP03",
    evidence: "the recorded grid covers no cell at this point",
  };

  it("says one sentence naming the places, in a live region", () => {
    render(
      <ValidationPanel
        report={{ ...REPORT, blocking: [], ok: true, warnings: [WARNING, GAP] }}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    const line = screen.getByTestId("route-check-gaps");
    expect(line).toHaveAttribute("role", "status");
    expect(line.textContent).toBe(
      "The plan had insufficient data in WP03 along the course.",
    );
    // The gap is still a row in the list, so the chart marker and the sentence agree.
    expect(screen.getAllByTestId(/^finding-/)[1].textContent).toContain("depth_gap");
  });

  it("names the sources the page knows are missing", () => {
    render(
      <ValidationPanel
        report={{ ...REPORT, warnings: [GAP] }}
        missing={["wind and current series"]}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    expect(screen.getByTestId("route-check-gaps").textContent).toBe(
      "The plan had insufficient data in WP03 along the course. No data for: wind and current series.",
    );
  });

  it("prints no gap line when there is no gap", () => {
    render(
      <ValidationPanel
        report={{ ...REPORT, warnings: [] }}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    expect(screen.queryByTestId("route-check-gaps")).toBeNull();
  });
});

describe("finding anchors and Move waypoint (SCRUM-1421)", () => {
  const MARK = {
    ...BLOCKING,
    waypoint: "WP03",
    anchor: { kind: "mark" as const, id: "3" },
  };
  const LEG = {
    ...BLOCKING,
    code: "crosses_land",
    waypoint: "WP02",
    anchor: { kind: "leg" as const, id: "2" },
  };
  const WPOINT = {
    ...WARNING,
    code: "enters_restricted_area",
    waypoint: "WP04",
    anchor: { kind: "waypoint" as const, id: "WP04" },
  };
  const ANCHORED: ValidationReport = {
    ...REPORT,
    blocking: [MARK, LEG],
    warnings: [WPOINT],
    positions: 4,
  };

  it("names the mark, the waypoint and the leg each finding sits on", () => {
    render(
      <ValidationPanel report={ANCHORED} blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );

    expect(screen.getByTestId("finding-0")).toHaveTextContent("Mark 3");
    expect(screen.getByTestId("finding-1")).toHaveTextContent("Leg 2");
    expect(screen.getByTestId("finding-2")).toHaveTextContent("WP04");
  });

  it("offers Move waypoint on every row and hands the page the finding", () => {
    const onMove = vi.fn();
    render(
      <ValidationPanel
        report={ANCHORED}
        blocked={null}
        onCheck={() => undefined}
        onSelect={() => undefined}
        onMove={onMove}
      />,
    );

    fireEvent.click(screen.getByTestId("move-finding-0"));
    fireEvent.click(screen.getByTestId("move-finding-1"));
    fireEvent.click(screen.getByTestId("move-finding-2"));
    expect(onMove).toHaveBeenNthCalledWith(1, MARK, 0);
    expect(onMove).toHaveBeenNthCalledWith(2, LEG, 1);
    expect(onMove).toHaveBeenNthCalledWith(3, WPOINT, 2);
  });

  it("prints no Move waypoint when the page gives no handler", () => {
    render(
      <ValidationPanel report={ANCHORED} blocked={null} onCheck={() => undefined} onSelect={() => undefined} />,
    );
    expect(screen.queryByTestId("move-finding-0")).toBeNull();
  });
});

describe("the rounding sides (SCRUM-965, SCRUM-1033)", () => {
  const REVIEW = {
    level: "warning" as const,
    code: "rounding_side_mismatch",
    message: "Please review WP01, WP04 — the rounding side does not match the chart",
    latitude: 37.8,
    longitude: -122.4,
    subject: "North mark",
    waypoint: "WP01",
    evidence: "WP01: the course says port, the route passes to starboard",
  };

  it("keeps a side the chart disagrees with as one row, and never lists the marks with no side", () => {
    const report: ValidationReport = { ...REPORT, blocking: [], warnings: [REVIEW] };

    render(
      <ValidationPanel
        report={report}
        rounding={[
          { waypoint: "WP07", side: "port" },
          { waypoint: "WP12", side: "starboard" },
        ]}
        blocked={null}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    // One row, naming every mark it is about: the marks with no side cost no row at all.
    expect(screen.getByTestId("finding-0")).toHaveTextContent(
      "Please review WP01, WP04 — the rounding side does not match the chart",
    );
    expect(screen.getByTestId("finding-0")).toHaveTextContent("WP01");
    expect(screen.queryByTestId("finding-1")).toBeNull();
    expect(screen.queryByTestId("rounding-unstated")).toBeNull();

    // The sides the course does state are still named once, by the page.
    expect(screen.getByTestId("rounding-recorded")).toHaveTextContent(
      "Rounding recorded: WP07 port, WP12 starboard.",
    );
  });

  it("keeps the other findings as rows, in the panel's own order", () => {
    const report: ValidationReport = {
      ...REPORT,
      blocking: [BLOCKING],
      warnings: [REVIEW, WARNING],
    };

    render(
      <ValidationPanel
        report={report}
        rounding={[{ waypoint: "WP02", side: "port" }]}
        blocked={null}
        onCheck={() => undefined}
        onSelect={() => undefined}
      />,
    );

    expect(screen.getByTestId("rounding-recorded")).toHaveTextContent("Rounding recorded: WP02 port.");
    expect(screen.getByTestId("finding-0")).toHaveTextContent("the route crosses Alcatraz Island");
    expect(screen.getByTestId("finding-1")).toHaveTextContent("Please review WP01, WP04");
    expect(screen.getByTestId("finding-2")).toHaveTextContent("the route passes over a shoal");
  });
});
