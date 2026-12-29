import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Plan, PolarSet } from "./api";
import type { Bearings } from "./bearings";
import { clock, elapsed } from "./format";
import type { ChartPicture } from "./printing";
import { markSymbol } from "./markSymbol";
import { PlanPrint } from "./PlanPrint";
import { DEFAULT_SETTINGS } from "./settings";
import { instantOf, timelineOf } from "./timeline";
import { labels, type Waypoint } from "./waypoints";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.28, longitude: -122.44, role: "start" },
  {
    name: "Peapod Rocks",
    latitude: 47.3412,
    longitude: -122.5127,
    rounding: "port",
    note: "tide rips",
  },
  { name: "Finish", latitude: 47.3098, longitude: -122.3872, role: "finish" },
];

type PrintPlan = Plan & { waypoints?: unknown; depth_plans?: unknown };

const PLAN: PrintPlan = {
  course_kind: "verified",
  distance_nm: 12.4,
  duration_seconds: 4600,
  arrived_at: "2026-11-07T11:16:40Z",
  warnings: [],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Peapod Rocks",
      bearing_deg: 312,
      distance_nm: 6.2,
      twa_deg: 102,
      tws_knots: 12,
      wind_from_deg: 205,
      current_set_deg: 14,
      current_drift_knots: 0.58,
      boat_speed_knots: 7.9,
      ground_speed_knots: 8.2,
      sail: "Spinnaker light",
      outside_range: false,
      started_at: "2026-11-07T10:00:00Z",
      arrived_at: "2026-11-07T10:45:00Z",
      warnings: [],
    },
    {
      index: 2,
      from_waypoint: "WP02",
      to_waypoint: "WP03",
      from_mark: "Peapod Rocks",
      to_mark: "Finish",
      bearing_deg: 140,
      distance_nm: 6.2,
      twa_deg: 70,
      tws_knots: 12,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 6.9,
      ground_speed_knots: 7.1,
      sail: "Genoa 2",
      outside_range: false,
      started_at: "2026-11-07T10:45:00Z",
      arrived_at: "2026-11-07T11:16:40Z",
      warnings: [],
    },
  ],
};

const POLAR: PolarSet = {
  id: 7,
  name: "J/120 generic",
  source: "class seed",
  confidence: "generic",
  points: [],
};

const READINGS = timelineOf(PLAN, COURSE);

// The chart hands the print each mark's symbol, so the fixture asks the same function the chart
// asks: a change to one shape cannot leave this test behind (SCRUM-909).
const POINTS = [
  { x: 0.1, y: 0.2 },
  { x: 0.5, y: 0.4 },
  { x: 0.9, y: 0.8 },
];

const PICTURE: ChartPicture = {
  image: "data:image/png;base64,AAAA",
  width: 800,
  height: 600,
  marks: COURSE.map((waypoint, index) => {
    const symbol = markSymbol(waypoint);
    return {
      ...POINTS[index],
      frame: labels(COURSE.length)[index],
      name: waypoint.name,
      shape: symbol.shape,
      tone: symbol.tone,
      side: symbol.side,
    };
  }),
  glyphs: [
    {
      x: 0.4,
      y: 0.3,
      svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48"><path d="M24 30 L24 8"/></svg>',
    },
  ],
  sails: [{ x: 0.5, y: 0.4, sail: "Genoa 2", waypoint: "WP02" }],
};

function show({
  picture = PICTURE,
  chart = "paper_chart" as const,
  course = COURSE,
  readings = READINGS,
  plan = PLAN,
  bearings = "degrees",
  onPictureReady,
}: {
  picture?: ChartPicture | null;
  chart?: "paper_chart" | "esri_satellite";
  course?: Waypoint[];
  readings?: typeof READINGS;
  plan?: PrintPlan;
  bearings?: Bearings;
  onPictureReady?: () => void;
} = {}) {
  return render(
    <PlanPrint
      legName="Day one"
      boatName="J/120"
      plan={plan}
      polar={POLAR}
      course={course}
      readings={readings}
      picture={picture}
      chart={chart}
      overlays={["seamarks"]}
      units={DEFAULT_SETTINGS.units}
      bearings={bearings}
      onPictureReady={onPictureReady}
    />,
  );
}

describe("PlanPrint", () => {
  it("lays its widest table out inside the page it sets (SCRUM-1048)", () => {
    show();

    // The marks table is the widest at six columns. It takes the sheet's width and sets no minimum,
    // so a narrower page wraps rather than pushing a column onto a second sheet.
    expect(screen.getByTestId("print-marks")).toHaveClass("w-full");
    for (const table of screen.getAllByRole("table")) {
      expect(table.className).not.toMatch(/min-w-/);
    }
  });

  it("carries the planning-only sentence at its foot (SCRUM-1042)", () => {
    show();

    expect(screen.getByTestId("print-disclaimer")).toHaveTextContent(
      "The boat and polar data are used for planning purposes only and are not certified to be correct.",
    );
  });

  it("prints the schedule table without the action bar (SCRUM-1354)", () => {
    show();

    expect(screen.getByTestId("print-plan-view")).not.toHaveTextContent("Export GPX");
    expect(screen.getByTestId("print-plan-view")).not.toHaveTextContent("Print plan");
  });

  it("names the leg, its hours, the boat and the plan's own totals", () => {
    show();

    expect(screen.getByRole("heading", { name: /route plan — day one/i })).toBeInTheDocument();
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent(
      `${clock("2026-11-07T10:00:00Z")}`,
    );
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent(elapsed(4600));
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent("J/120");
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent(/J\/120 generic/);
    expect(screen.getByTestId("print-notice")).toHaveTextContent(
      /Planned routes are suggestions, not navigation instructions/,
    );
  });

  it("prints the schedule's current as compass points when the setting asks (SCRUM-1272, SCRUM-1355)", () => {
    show({ bearings: "cardinal" });

    const sheet = screen.getByTestId("print-plan-view");
    // The printed sheet reuses the screen's schedule: the wind is read as TWS and TWA, and the
    // current keeps the chosen bearing format.
    expect(sheet).toHaveTextContent("CUR (cardinal)");
    expect(sheet).toHaveTextContent("NNE");
    expect(sheet).not.toHaveTextContent("014°");
    expect(sheet).not.toHaveTextContent("Wind (cardinal)");
  });

  it("prints the schedule's current as a barb when the setting asks (SCRUM-1272, SCRUM-1355)", () => {
    show({ bearings: "barbs" });

    const first = within(screen.getByTestId("leg-1"));
    expect(first.getByTestId("schedule-current-chevron")).toBeInTheDocument();
    expect(first.queryByTestId("schedule-wind-barb")).toBeNull();
    expect(screen.getByTestId("leg-1")).toHaveTextContent("014°, NNE");
  });

  it("tells the page when the picture is ready to print, not before (SCRUM-877)", () => {
    const ready = vi.fn();
    show({ onPictureReady: ready });
    expect(ready).not.toHaveBeenCalled();

    fireEvent.load(screen.getByAltText(/the planned track on the chart/i));

    expect(ready).toHaveBeenCalledTimes(1);
  });

  it("draws the chart, its marks, the sail change and the base's credit", () => {
    const { container } = show();

    expect(screen.getByAltText(/the planned track on the chart/i)).toHaveAttribute(
      "src",
      PICTURE.image,
    );
    const picture = screen.getByTestId("print-picture");
    expect(within(picture).getByTitle("WP01 Start")).toBeInTheDocument();
    expect(within(picture).getByTitle("WP03 Finish")).toBeInTheDocument();
    expect(within(picture).getByTestId("print-sail-0")).toHaveTextContent(/★ Genoa 2/);
    // The weather glyph is the chart's own SVG, drawn over the picture.
    expect(container.querySelectorAll("svg")).toHaveLength(1);
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent(/© NOAA Office of Coast Survey/);
    expect(screen.getByTestId("print-plan-view")).toHaveTextContent(/Not for navigation/);
    // SCRUM-1387: the credit sits inside the chart figure, which avoids a page break, and the
    // picture's width is capped so the figure fits one page.
    const figure = screen.getByTestId("print-chart-figure");
    expect(figure).toHaveClass("break-inside-avoid");
    expect(figure).toHaveTextContent(/© NOAA Office of Coast Survey/);
    expect(figure).toHaveTextContent(/Not for navigation/);
    expect(picture.style.width).toContain("min(100%");
  });

  it("draws each mark in the glyph, role and comment badge its own symbol gives it (SCRUM-1423)", () => {
    show();

    const picture = screen.getByTestId("print-picture");
    // Start is the start line; Peapod Rocks is round to port with a comment dot; Finish is the line.
    expect(within(picture).getByTestId("print-mark-WP01")).toHaveAttribute("data-glyph", "start");
    expect(within(picture).getByTestId("print-mark-WP01")).toHaveAttribute("data-role", "start");
    expect(within(picture).getByTestId("print-mark-WP02")).toHaveAttribute("data-glyph", "triangle");
    expect(within(picture).getByTestId("print-mark-WP02")).toHaveAttribute("data-role", "round");
    expect(
      within(picture).getByTestId("print-mark-WP02").querySelector("[data-comment-badge]"),
    ).not.toBeNull();
    expect(within(picture).getByTestId("print-mark-WP03")).toHaveAttribute("data-glyph", "finish");
    expect(within(picture).getByTestId("print-mark-WP03")).toHaveAttribute("data-role", "finish");
  });

  it("prints waypoints, the sail-change star, the lock and the alternate depth warning", () => {
    const plan: PrintPlan = {
      ...PLAN,
      waypoints: [
        { id: "WP01", latitude: 47.28, longitude: -122.44, kind: "start", order: 0, user_moved: false },
        {
          id: "WP04",
          latitude: 47.33,
          longitude: -122.47,
          kind: "sail_change",
          order: 1,
          user_moved: false,
        },
        { id: "U1", latitude: 47.31, longitude: -122.42, kind: "user", order: 2, user_moved: true },
      ],
      depth_plans: {
        baseline: null,
        alternate: {
          elapsed_seconds: 4000,
          track: [],
          message:
            "The course could be finished 00:10 sooner, but the track touches areas not covered by existing reference data.",
          warning: true,
        },
        shown: "alternate",
      },
    };

    show({ plan });

    expect(screen.getByTestId("print-depth-warning")).toHaveTextContent(
      "The course could be finished 00:10 sooner",
    );
    const picture = screen.getByTestId("print-picture");
    expect(within(picture).getByTestId("print-waypoint-WP01")).toHaveAttribute("data-kind", "start");
    expect(within(picture).getByTestId("print-waypoint-WP04")).toHaveAttribute(
      "data-kind",
      "sail_change",
    );
    expect(within(picture).getByTestId("print-waypoint-U1")).toHaveAttribute(
      "data-user-moved",
      "true",
    );
    const waypoints = screen.getByTestId("print-waypoints");
    expect(waypoints).toHaveTextContent("WP01");
    expect(waypoints).toHaveTextContent("WP04");
    expect(waypoints).toHaveTextContent("Sail change");
    expect(waypoints).toHaveTextContent("User waypoint");
    expect(waypoints).toHaveTextContent("🔒 user-moved");
  });

  it("lists the sail change once, with the leg it starts", () => {
    show();

    const changes = screen.getByTestId("print-sail-changes");
    expect(within(changes).getAllByRole("row")).toHaveLength(2);
    expect(changes).toHaveTextContent("WP02");
    expect(changes).toHaveTextContent("Peapod Rocks");
    expect(changes).toHaveTextContent("Genoa 2");
    expect(changes).toHaveTextContent(clock(instantOf(PLAN, 2700)!));
  });

  it("lists every mark with its constraint and comment", () => {
    show();

    const marks = screen.getByTestId("print-marks");
    expect(within(marks).getAllByRole("row")).toHaveLength(4);
    expect(marks).toHaveTextContent("WP01");
    expect(marks).toHaveTextContent("Keep to port");
    expect(marks).toHaveTextContent("tide rips");
    expect(marks).toHaveTextContent("47.34120");
  });

  it("prints a 20-mark course's marks in full", () => {
    const course = Array.from({ length: 20 }, (_, index) => ({
      name: `Mark ${index + 1}`,
      latitude: 47.28 + index / 1000,
      longitude: -122.44 - index / 1000,
    }));
    show({ course, readings: [] });

    const marks = screen.getByTestId("print-marks");
    expect(within(marks).getAllByRole("row")).toHaveLength(21);
    expect(marks).toHaveTextContent("WP20");
  });

  it("refuses a chart whose terms stop at display, and says so in its own words", () => {
    show({ chart: "esri_satellite" });

    expect(screen.queryByAltText(/the planned track on the chart/i)).toBeNull();
    expect(screen.getByTestId("print-picture-missing")).toHaveTextContent(
      /Esri's basemap terms cover a live display/i,
    );
    // The tables still print: the refusal is about the picture, not the plan.
    expect(screen.getByTestId("print-marks")).toBeInTheDocument();
  });

  it("says the chart could not be captured rather than printing an empty picture", () => {
    show({ picture: null });

    expect(screen.getByTestId("print-picture-missing")).toHaveTextContent(
      /could not be captured/i,
    );
  });

  describe("a mark off the chart (SCRUM-1098, SCRUM-1332)", () => {
    // The finish is outside the picture: the camera did not have it in view.
    const OFF_SHEET: ChartPicture = {
      ...PICTURE,
      marks: PICTURE.marks.map((mark, index) =>
        index === 2 ? { ...mark, x: 1.4 } : mark,
      ),
    };

    it("prints how many marks are off the chart, with no choices on the sheet", () => {
      show({ picture: OFF_SHEET });

      const warning = screen.getByTestId("print-off-sheet");
      expect(warning).toHaveTextContent("1 of 3 marks is off the chart and is not in the picture.");
      expect(within(warning).queryAllByRole("radio")).toHaveLength(0);
      // One picture, the view the chart showed: printing never waits or splits the course.
      expect(screen.getAllByTestId("print-picture")).toHaveLength(1);
    });

    it("says nothing, and prints one page, when every mark is on the picture", () => {
      show();

      expect(screen.queryByTestId("print-off-sheet")).toBeNull();
      expect(screen.getAllByTestId("print-picture")).toHaveLength(1);
    });

    it("leaves the tables and the copy alone", () => {
      show({ picture: OFF_SHEET });

      expect(within(screen.getByTestId("print-marks")).getAllByRole("row")).toHaveLength(4);
      expect(within(screen.getByTestId("print-sail-changes")).getAllByRole("row")).toHaveLength(2);
      expect(screen.getByTestId("print-notice")).toBeInTheDocument();
    });
  });
});
