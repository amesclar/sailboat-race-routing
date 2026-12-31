import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Plan } from "./api";
import { clock, courseWarnings, elapsed } from "./format";
import { DEFAULT_SETTINGS, PRESET_UNITS } from "./settings";
import { Schedule } from "./Schedule";

const LEG_WARNING =
  "leg 2 (Peapod Rocks -> Finish): no polar data at 37° TWA in 12.0 kn — a boat cannot hold 37° TWA, so this leg needs a tack as drawn";
const COURSE_WARNING =
  "the route is the fastest path found on a 0.25 NM grid at 10° heading steps; a finer grid is a different, more expensive answer";

const PLAN: Plan = {
  distance_nm: 15.52,
  duration_seconds: 7182,
  arrived_at: "2026-11-07T17:59:42Z",
  warnings: [LEG_WARNING, COURSE_WARNING],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Peapod Rocks",
      bearing_deg: 312.4,
      distance_nm: 8.1,
      twa_deg: 56.5,
      tws_knots: 12,
      wind_from_deg: 205,
      current_set_deg: 14,
      current_drift_knots: 0.58,
      boat_speed_knots: 7.56,
      ground_speed_knots: 7.98,
      sail: "Genoa 4",
      outside_range: false,
      started_at: "2026-11-07T16:00:00Z",
      arrived_at: "2026-11-07T16:54:08Z",
      warnings: [],
    },
    {
      index: 2,
      from_waypoint: "WP02",
      to_waypoint: "WP03",
      from_mark: "Peapod Rocks",
      to_mark: "Finish",
      bearing_deg: 210.1,
      distance_nm: 7.42,
      twa_deg: 37,
      tws_knots: 12,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 7.55,
      ground_speed_knots: 7.25,
      sail: "Mainsail",
      outside_range: true,
      started_at: "2026-11-07T16:54:08Z",
      arrived_at: "2026-11-07T17:59:42Z",
      warnings: [LEG_WARNING],
    },
  ],
};

describe("Schedule", () => {
  // SCRUM-1382: an export refused by the server puts its sentence beside the export buttons.
  it("shows an export refusal beside the export buttons", () => {
    const { rerender } = render(
      <Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />,
    );
    expect(screen.queryByTestId("export-error")).toBeNull();

    const refusal =
      'the plan has a gap on leg 1 (Start -> West mark): land. No file is written. These legs are estimated. Please update the segment marked "Gap" and replan.';
    rerender(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        exportError={refusal}
      />,
    );
    const actions = screen.getByTestId("plan-actions");
    expect(within(actions).getByTestId("export-error")).toHaveTextContent(refusal);
    expect(within(actions).getByRole("alert")).toHaveTextContent(/No file is written/);
  });

  it("puts each leg's warning under that leg, not in a footer", () => {
    render(<Schedule plan={PLAN}  units={DEFAULT_SETTINGS.units}  onExport={() => undefined} />);

    const second = screen.getByTestId("leg-2");
    expect(within(second).getByRole("note")).toHaveTextContent(LEG_WARNING);
    // The clean leg carries nothing.
    expect(within(screen.getByTestId("leg-1")).queryByRole("note")).not.toBeInTheDocument();
    // The course-level warning appears once, in the warning block above the table (SCRUM-1351).
    expect(screen.getByTestId("plan-warning-block")).toHaveTextContent(COURSE_WARNING);
    expect(within(second).queryByText(COURSE_WARNING)).not.toBeInTheDocument();
  });

  it("shows a long leg warning in full, so the drawer has every word to wrap (SCRUM-862)", () => {
    const long =
      `leg 3 (Finish -> Start): ${Array.from({ length: 12 }, () => "the reading is outside the posted series").join(", ")}`;
    const plan: Plan = {
      ...PLAN,
      legs: [{ ...PLAN.legs[0], warnings: [long] }],
    };
    render(
      <Schedule
        plan={plan}
        
        units={DEFAULT_SETTINGS.units}
        
        onExport={() => undefined}
      />,
    );

    // Nothing slices the sentence before the layout sees it: the wrap is the layout's job.
    const note = within(screen.getByTestId("leg-1")).getByRole("note");
    expect(note.tagName).toBe("DETAILS");
    expect(note.textContent).toContain(long);
  });

  it("follows the page's time bar to the leg the boat is on (SCRUM-1024)", () => {
    const { rerender } = render(
      <Schedule
        plan={PLAN}
        
        units={DEFAULT_SETTINGS.units}
        
        onExport={() => undefined}
        atSeconds={0}
      />,
    );
    expect(screen.getByTestId("schedule-cursor")).toHaveTextContent("leg 1 of 2");
    expect(screen.getByTestId("leg-1")).toHaveAttribute("aria-current", "step");
    expect(screen.getByTestId("leg-2")).not.toHaveAttribute("aria-current");

    // Past the first leg's arrival the reading and the mark move to the second.
    rerender(
      <Schedule
        plan={PLAN}
        
        units={DEFAULT_SETTINGS.units}
        
        onExport={() => undefined}
        atSeconds={3600}
      />,
    );
    expect(screen.getByTestId("schedule-cursor")).toHaveTextContent("leg 2 of 2");
    expect(screen.getByTestId("schedule-cursor")).toHaveTextContent("WP02");
    expect(screen.getByTestId("leg-2")).toHaveAttribute("aria-current", "step");
    expect(screen.getByTestId("leg-1")).not.toHaveAttribute("aria-current");
  });

  it("marks a gap and the legs after it, and says they are estimated (SCRUM-1105)", () => {
    const plan: Plan = {
      ...PLAN,
      warnings: ['These legs are estimated. Please update the segment marked "Gap" and replan.'],
      legs: [
        { ...PLAN.legs[0], state: "gap" },
        { ...PLAN.legs[1], state: "provisional" },
      ],
      gaps: [
        {
          index: 1,
          from_waypoint: "WP01",
          to_waypoint: "WP02",
          reason: "the boat makes 1.00 kn through the water against 9.00 kn of current",
        },
      ],
    };
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.getByTestId("plan-gap")).toHaveTextContent("WP01 → WP02");
    expect(screen.getByTestId("plan-gap")).toHaveTextContent("These legs are estimated.");
    expect(screen.getByRole("columnheader", { name: "State" })).toBeInTheDocument();
    expect(screen.getByTestId("leg-state-1")).toHaveTextContent("Gap");
    expect(screen.getByTestId("leg-state-2")).toHaveTextContent("Estimated");
    // The leg cell keeps only the waypoints and their names; the state has its own column.
    expect(within(screen.getByTestId("leg-1")).getByRole("rowheader")).not.toHaveTextContent("Gap");
    expect(within(screen.getByTestId("leg-1")).getByRole("cell", { name: "Gap" })).toBeInTheDocument();
  });

  it("says nothing about gaps when the plan has none (SCRUM-1105)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.queryByTestId("plan-gap")).toBeNull();
    expect(screen.getByTestId("leg-state-1")).toHaveTextContent("Planned");
    expect(screen.getByTestId("leg-state-2")).toHaveTextContent("Planned");
  });

  it("says what the print will carry: the map too, or the tables alone (SCRUM-872, SCRUM-1354)", () => {
    const { rerender } = render(
      <Schedule
        plan={PLAN}
        
        units={DEFAULT_SETTINGS.units}
        
        onExport={() => undefined}
        onPrint={() => undefined}
      />,
    );
    fireEvent.click(screen.getByTestId("print-plan"));
    expect(screen.getByTestId("print-choice-screen")).toHaveTextContent("Print this screen");
    expect(screen.getByTestId("print-choice-screen")).toHaveTextContent(
      "Saves to PDF through your browser's print dialog.",
    );
    expect(screen.getByTestId("print-choice-screen")).not.toHaveTextContent("(tables)");

    // A chart licensed for display only is not copied onto the sheet, so the card stops promising it.
    rerender(
      <Schedule
        plan={PLAN}
        
        units={DEFAULT_SETTINGS.units}
        
        onExport={() => undefined}
        onPrint={() => undefined}
        printsMap={false}
      />,
    );
    expect(screen.getByTestId("print-choice-screen")).toHaveTextContent("Print this screen (tables)");
    expect(screen.getByTestId("print-choice-screen")).toHaveTextContent(
      "This chart's terms do not allow its picture to be copied. The sheet prints the marks and tables without the chart picture.",
    );
    expect(screen.getByTestId("print-choice-screen")).not.toHaveTextContent("Saves to PDF");
  });

  it("names the waypoints the exports use and the sail per leg", () => {
    render(<Schedule plan={PLAN}  units={DEFAULT_SETTINGS.units}  onExport={() => undefined} />);

    expect(screen.getByTestId("leg-1")).toHaveTextContent("WP01");
    expect(screen.getByTestId("leg-1")).toHaveTextContent("Genoa 4");
    expect(screen.getByTestId("leg-2")).toHaveTextContent("WP02");
    expect(screen.getByTestId("leg-2")).toHaveTextContent("WP03");
    expect(screen.getByTestId("leg-2")).toHaveTextContent("Mainsail");
  });

  it("shows one point row for a leg that keeps one sail, plus the finish (SCRUM-1122, SCRUM-1490)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    const rows = within(screen.getByTestId("leg-1")).getAllByRole("row");
    // Leg 1 starts at WP01; no sail-change row. The finish row closes the last leg.
    expect(rows.map((row) => row.getAttribute("data-testid"))).toEqual(["leg-1-row-WP01"]);
    expect(screen.getByTestId("leg-2-row-WP03")).toHaveTextContent("WP03");
    expect(screen.queryByTestId("leg-1-change-0")).toBeNull();
  });

  it("puts a sail change inside a leg under that leg's row, in time order (SCRUM-1122)", () => {
    const plan: Plan = {
      ...PLAN,
      legs: [
        {
          ...PLAN.legs[0],
          sail_changes: [
            { sail: "SM", distance_nm: 1.8, from_seconds: 1440, latitude: 0, longitude: 0 },
          ],
        },
        PLAN.legs[1],
      ],
    };
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    const rows = within(screen.getByTestId("leg-1")).getAllByRole("row");
    expect(rows).toHaveLength(2);
    // The leg-start row still shows the sail the leg starts with.
    expect(rows[0]).toHaveTextContent("Genoa 4");
    // The change row sits right under it, as point sc1 with its own sail and arrival time.
    expect(rows[1]).toBe(screen.getByTestId("leg-1-change-0"));
    expect(rows[1]).toHaveTextContent("sc1");
    expect(rows[1]).toHaveTextContent("Sail change to SM");
    expect(rows[1]).toHaveTextContent("SM");
    expect(rows[1]).toHaveTextContent(clock("2026-11-07T16:24:00Z"));
  });

  it("orders several sail changes inside one leg by when they happen (SCRUM-1122)", () => {
    const plan: Plan = {
      ...PLAN,
      legs: [
        {
          ...PLAN.legs[0],
          sail_changes: [
            { sail: "J2", distance_nm: 4.2, from_seconds: 3600, latitude: 0, longitude: 0 },
            { sail: "SM", distance_nm: 1.8, from_seconds: 900, latitude: 0, longitude: 0 },
          ],
        },
      ],
    };
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    const rows = within(screen.getByTestId("leg-1")).getAllByRole("row");
    expect(rows.map((row) => row.getAttribute("data-testid"))).toEqual([
      "leg-1-row-WP01",
      "leg-1-change-0",
      "leg-1-change-1",
      "leg-1-row-WP02",
    ]);
    expect(screen.getByTestId("leg-1-change-0")).toHaveTextContent("sc1");
    expect(screen.getByTestId("leg-1-change-0")).toHaveTextContent("SM");
    expect(screen.getByTestId("leg-1-change-0")).toHaveTextContent(
      clock("2026-11-07T16:15:00Z"),
    );
    expect(screen.getByTestId("leg-1-change-1")).toHaveTextContent("sc2");
    expect(screen.getByTestId("leg-1-change-1")).toHaveTextContent("J2");
    expect(screen.getByTestId("leg-1-change-1")).toHaveTextContent(
      clock("2026-11-07T17:00:00Z"),
    );
  });

  it("prints the sampled current beside each leg and the tack it is sailed on", () => {
    render(<Schedule plan={PLAN}  units={DEFAULT_SETTINGS.units}  onExport={() => undefined} />);

    // Wind ° is gone from the table (SCRUM-1355): the wind is read as TWS and TWA.
    expect(screen.queryByRole("columnheader", { name: /wind/i })).toBeNull();
    expect(screen.getByTestId("leg-1")).not.toHaveTextContent("205°");
    expect(screen.getByTestId("leg-1")).toHaveTextContent("014° 0.58 kn");
    expect(screen.getByTestId("leg-2")).toHaveTextContent("020° 0.82 kn");
    // P: the wind comes from the left of the 312.4° course; S: from the right of the 210.1° one.
    expect(screen.getByTestId("leg-1-tack")).toHaveTextContent("P");
    expect(screen.getByTestId("leg-2-tack")).toHaveTextContent("S");
  });

  it("keeps the agreed column order (SCRUM-1355)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.getAllByRole("columnheader").map((heading) => heading.textContent)).toEqual([
      "Point",
      "State",
      "Sail",
      "Tack (to next point)",
      "SOG kn",
      "TWS kn",
      "TWA °",
      "SOW kn",
      "CUR",
      "nm",
      "Leg time",
      "ETA",
    ]);
  });

  it("reads SOG from the ground speed and SOW from the speed through the water (SCRUM-1355)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    const cells = within(screen.getByTestId("leg-1-row-WP01"))
      .getAllByRole("cell")
      .map((cell) => cell.textContent);
    // Leg 1 starts at WP01: ground speed 7.98 kn, boat speed through the water 7.56 kn, and the
    // leg to the next point takes 54 min.
    expect(cells).toEqual([
      "Planned",
      "Genoa 4",
      "P",
      "7.98",
      "12.0",
      "56.5",
      "7.56",
      "014° 0.58 kn",
      "8.10",
      "54 min",
      expect.stringMatching(/^\d{2}:\d{2}/),
    ]);
  });

  it("shows a dash in Tack when a leg has no wind reading (SCRUM-1355)", () => {
    const plan: Plan = {
      ...PLAN,
      legs: [{ ...PLAN.legs[0], wind_from_deg: Number.NaN }],
    };
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.getByTestId("leg-1-tack")).toHaveTextContent("—");
  });

  it("scrolls the table sideways inside a named region, with Point as the row heading (SCRUM-1355, SCRUM-1490)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    const region = screen.getByRole("region", { name: "Schedule table" });
    expect(within(region).getByRole("table")).toBeInTheDocument();
    expect(within(region).getByRole("columnheader", { name: "Point" })).toBeInTheDocument();
    // Each point's first cell stays a row heading so the pinned column keeps its meaning.
    expect(within(region).getByRole("rowheader", { name: /WP01/ })).toBeInTheDocument();
    expect(within(region).getByRole("rowheader", { name: /M01 · Start/ })).toBeInTheDocument();
  });

  it("says the tack counts the leg from this point to the next point (SCRUM-1490)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);
    expect(
      screen.getByRole("columnheader", { name: "Tack (to next point)" }),
    ).toBeInTheDocument();
  });

  it("reads wind and current in the chosen bearings and names the format (SCRUM-1272)", () => {
    const { rerender } = render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        bearings="degrees"
      />,
    );
    expect(screen.getByRole("columnheader", { name: "CUR" })).toBeInTheDocument();
    expect(within(screen.getByTestId("leg-1")).getByTestId("leg-1-current")).toHaveTextContent("014°");

    rerender(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        bearings="cardinal"
      />,
    );
    expect(screen.getByRole("columnheader", { name: "CUR (cardinal)" })).toBeInTheDocument();
    // 014° rounds to NNE, as the readout names it (bearings.ts).
    expect(within(screen.getByTestId("leg-1")).getByTestId("leg-1-current")).toHaveTextContent("NNE");
    expect(screen.getByTestId("leg-1")).not.toHaveTextContent("014°");

    rerender(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        bearings="barbs"
      />,
    );
    expect(screen.getByRole("columnheader", { name: "CUR (barb)" })).toBeInTheDocument();
    expect(within(screen.getByTestId("leg-1")).getByTestId("schedule-current-chevron")).toBeInTheDocument();
    // The drawing carries the direction; a screen reader reads the degrees and the point, and the
    // drift stays beside both.
    expect(screen.getByTestId("leg-1")).toHaveTextContent("014°, NNE");
    expect(screen.getByTestId("leg-1")).toHaveTextContent("0.58 kn");
  });

  it("has no illustrative box and no separate weather provenance line (SCRUM-1043, SCRUM-1351)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.queryByTestId("illustrative")).toBeNull();
    // The provenance line left the top of the schedule for Show inputs (SCRUM-1351).
    expect(screen.queryByTestId("conditions-line")).toBeNull();
    expect(screen.queryByText(/Wind and current/i)).toBeNull();
    expect(screen.queryByText(/sampled from the series named above/i)).toBeNull();
    // The polar and the margin are read on their own cards, not here.
    expect(screen.queryByTestId("schedule-polar")).toBeNull();
    expect(screen.queryByText(/speed gain/i)).toBeNull();
  });

  it("has no separate legend of its own; one expandable legend lives in the panel (SCRUM-1480)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);
    expect(screen.queryByTestId("leg-legend-toggle")).toBeNull();
    expect(screen.queryByTestId("leg-legend")).toBeNull();
  });

  it("keeps the table header sticky while the rows scroll (SCRUM-1480)", () => {
    render(<Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);
    const thead = screen.getByTestId("schedule").querySelector("thead");
    expect(thead?.className).toContain("sticky");
    expect(thead?.className).toContain("top-0");
  });

  it("has no totals sentence under the table (SCRUM-1355)", () => {
    render(<Schedule plan={PLAN}  units={DEFAULT_SETTINGS.units}  onExport={() => undefined} />);
    expect(screen.queryByText(/15\.52 nm · 2 h 0 min/)).toBeNull();
    expect(screen.queryByText(/arrive \d{2}:\d{2} on/)).toBeNull();
  });

  it("puts the plan's warnings in one warning block above the table (SCRUM-1351)", () => {
    const { unmount } = render(
      <Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />,
    );

    // The block is in the app's warning style and sits above the table.
    const block = screen.getByTestId("plan-warning-block");
    expect(block).toHaveTextContent(COURSE_WARNING);
    expect(block.className).toContain("bg-warn-bg");
    expect(block.className).toContain("border-warn-edge");
    const table = screen.getByRole("region", { name: "Schedule table" });
    expect(
      block.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    unmount();

    // A plan with no warning has no block.
    const clean: Plan = { ...PLAN, warnings: [], legs: PLAN.legs.map((leg) => ({ ...leg, warnings: [] })) };
    render(<Schedule plan={clean} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);
    expect(screen.queryByTestId("plan-warning-block")).toBeNull();
  });

  it("offers one Download pulldown with the five choices and calls back for each (SCRUM-1491)", () => {
    const onExport = vi.fn();
    render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={onExport}
        onPrint={() => undefined}
      />,
    );

    const buttons = within(screen.getByTestId("plan-actions")).getAllByRole("button");
    expect(buttons.map((button) => button.textContent?.trim())).toEqual([
      "Download ▾",
      "Print plan… ▾",
    ]);
    const trigger = screen.getByRole("button", { name: "Download ▾" });
    fireEvent.click(trigger);
    const items = within(screen.getByRole("menu", { name: "Download choices" })).getAllByRole(
      "menuitem",
    );
    expect(items.map((item) => item.textContent?.trim())).toEqual([
      "CSV",
      "Marks for course",
      "Waypoints for track",
      "Marks and waypoints",
      "Planned route",
    ]);
    fireEvent.click(items[0] as HTMLElement);
    expect(onExport).toHaveBeenNthCalledWith(1, "csv");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Planned route" }));
    expect(onExport).toHaveBeenNthCalledWith(2, "planned-route");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Waypoints for track" }));
    expect(onExport).toHaveBeenNthCalledWith(3, "waypoints");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Marks and waypoints" }));
    expect(onExport).toHaveBeenNthCalledWith(4, "marks-waypoints");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Marks for course" }));
    expect(onExport).toHaveBeenNthCalledWith(5, "marks");
  });

  it("asks before a one-object download while both marks and waypoints are shown (SCRUM-1491)", () => {
    const onExport = vi.fn();
    render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={onExport}
        markCount={3}
        waypointCount={2}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Marks for course" }));
    const confirm = screen.getByTestId("download-confirm");
    expect(confirm).toHaveTextContent(
      "Marks and waypoints currently shown. Only marks will be downloaded.",
    );
    expect(onExport).not.toHaveBeenCalled();
    fireEvent.click(within(confirm).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByTestId("download-confirm")).toBeNull();
    expect(onExport).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Waypoints for track" }));
    expect(screen.getByTestId("download-confirm")).toHaveTextContent(
      "Marks and waypoints currently shown. Only waypoints will be downloaded.",
    );
    fireEvent.click(screen.getByRole("button", { name: "Download" }));
    expect(onExport).toHaveBeenCalledWith("waypoints");
  });

  it("opens the print choice with two cards, each with a picture and a name, and runs the chosen callback (SCRUM-1354)", () => {
    const onExport = vi.fn();
    const onPrint = vi.fn();
    render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={onExport}
        onPrint={onPrint}
      />,
    );

    const trigger = screen.getByRole("button", { name: "Print plan… ▾" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("menu", { name: "Print plan choices" })).toBeNull();

    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const menu = screen.getByRole("menu", { name: "Print plan choices" });
    const items = within(menu).getAllByRole("menuitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Plan summary (PDF)");
    expect(items[0]).toHaveTextContent("The plan's tables only");
    expect(items[1]).toHaveTextContent("Print this screen");
    // Each card has a small decorative picture above its name.
    for (const item of items) {
      const picture = item.querySelector("svg[aria-hidden='true']");
      const name = item.querySelector(".font-semibold");
      expect(picture).not.toBeNull();
      expect(name).not.toBeNull();
      expect(
        (picture as Element).compareDocumentPosition(name as Node) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
    // The note says both choices can save a PDF, with different contents.
    expect(screen.getByTestId("print-plan-note")).toHaveTextContent(
      "Both can save a PDF, but the files hold different things.",
    );

    // The first card asks for the server PDF, and the popup closes.
    fireEvent.click(items[0]);
    expect(onExport).toHaveBeenCalledWith("pdf");
    expect(screen.queryByRole("menu", { name: "Print plan choices" })).toBeNull();

    // The second card runs the browser print.
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: /Print this screen/ }));
    expect(onPrint).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu", { name: "Print plan choices" })).toBeNull();
  });

  it("closes the print choice on Escape and returns focus, and moves focus with the arrow keys (SCRUM-1354)", () => {
    render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        onPrint={() => undefined}
      />,
    );

    const trigger = screen.getByRole("button", { name: "Print plan… ▾" });
    fireEvent.click(trigger);
    const first = screen.getByTestId("print-choice-summary");
    const second = screen.getByTestId("print-choice-screen");
    // Focus lands on the first card when the popup opens.
    expect(first).toHaveFocus();

    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(second).toHaveFocus();
    fireEvent.keyDown(second, { key: "ArrowRight" });
    expect(first).toHaveFocus();
    fireEvent.keyDown(first, { key: "ArrowLeft" });
    expect(second).toHaveFocus();

    fireEvent.keyDown(second, { key: "Escape" });
    expect(screen.queryByRole("menu", { name: "Print plan choices" })).toBeNull();
    expect(trigger).toHaveFocus();

    // A press outside the bar closes the popup too.
    fireEvent.click(trigger);
    expect(screen.getByRole("menu", { name: "Print plan choices" })).toBeInTheDocument();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("menu", { name: "Print plan choices" })).toBeNull();
  });

  it("shows no action bar inside the print view (SCRUM-1354)", () => {
    render(
      <Schedule
        plan={PLAN}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
        actions={false}
      />,
    );
    expect(screen.queryByTestId("plan-actions")).toBeNull();
  });

});

describe("formatting", () => {
  it("reads a duration as hours and minutes", () => {
    expect(elapsed(7182)).toBe("2 h 0 min");
    expect(elapsed(2520)).toBe("42 min");
    expect(elapsed(59)).toBe("1 min");
  });

  it("prints a clock time without seconds", () => {
    expect(clock("2026-11-07T16:54:08Z")).toMatch(/^\d{2}:\d{2}$/);
  });

  it("keeps only the warnings no leg carries", () => {
    expect(courseWarnings(PLAN)).toEqual([COURSE_WARNING]);
  });

  it("reads speeds and distances in the units in force", () => {
    render(
      <Schedule
        plan={PLAN}
        
        units={PRESET_UNITS.metric}
        
        onExport={() => undefined}
      />,
    );

    expect(screen.getByRole("columnheader", { name: "TWS km/h" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "km" })).toBeInTheDocument();
    // The plan's own values read in the chosen unit: one conversion, in the shared module.
    expect(screen.getByTestId("leg-1")).toHaveTextContent("22.2");
    expect(screen.getByTestId("schedule")).toHaveTextContent("km");
  });
});

const ALTERNATE_WARNING =
  "This plan may cross areas not covered by existing reference data.";
const ALTERNATE_MESSAGE =
  "The course could be finished 05:00 sooner, but the track touches areas not covered by existing reference data.";

function planWithDepthPlans(depthPlans: Record<string, unknown>): Plan {
  return { ...PLAN, depth_plans: depthPlans } as unknown as Plan;
}

describe("Depth plans in the results table (SCRUM-1422)", () => {
  it("offers the faster alternate, and warns only while the alternate is shown", () => {
    const plan = planWithDepthPlans({
      shown: "baseline",
      baseline: { elapsed_seconds: 4600, warning: false },
      alternate: { elapsed_seconds: 4300, message: ALTERNATE_MESSAGE, warning: true },
    });
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.getByTestId("alternate-offer")).toHaveTextContent(ALTERNATE_MESSAGE);
    expect(screen.queryByTestId("alternate-warning")).not.toBeInTheDocument();
    expect(screen.getByTestId("depth-baseline")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("depth-alternate")).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(screen.getByRole("button", { name: "Show alternate plan" }));
    expect(screen.getByTestId("alternate-warning")).toHaveTextContent(ALTERNATE_WARNING);
    expect(screen.getByTestId("depth-alternate")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("depth-baseline")).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByTestId("alternate-offer")).not.toBeInTheDocument();

    // The toggle goes back to the baseline, and the offer returns.
    fireEvent.click(screen.getByTestId("depth-baseline"));
    expect(screen.queryByTestId("alternate-warning")).not.toBeInTheDocument();
    expect(screen.getByTestId("alternate-offer")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("depth-alternate"));
    expect(screen.getByTestId("alternate-warning")).toBeInTheDocument();
  });

  it("shows the warning and no toggle when the alternate is the only plan", () => {
    const plan = planWithDepthPlans({
      shown: "alternate",
      baseline: null,
      alternate: { elapsed_seconds: 4300, message: null, warning: true },
    });
    render(<Schedule plan={plan} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />);

    expect(screen.getByTestId("alternate-warning")).toHaveTextContent(ALTERNATE_WARNING);
    expect(screen.queryByTestId("depth-toggle")).not.toBeInTheDocument();
    expect(screen.queryByTestId("show-alternate-plan")).not.toBeInTheDocument();
  });

  it("shows nothing extra when the plan carries a baseline only or no depth plans", () => {
    const { rerender } = render(
      <Schedule
        plan={planWithDepthPlans({ shown: "baseline", baseline: { elapsed_seconds: 4600 }, alternate: null })}
        units={DEFAULT_SETTINGS.units}
        onExport={() => undefined}
      />,
    );
    expect(screen.queryByTestId("alternate-offer")).not.toBeInTheDocument();
    expect(screen.queryByTestId("depth-toggle")).not.toBeInTheDocument();
    expect(screen.queryByTestId("alternate-warning")).not.toBeInTheDocument();

    rerender(
      <Schedule plan={PLAN} units={DEFAULT_SETTINGS.units} onExport={() => undefined} />,
    );
    expect(screen.queryByTestId("depth-toggle")).not.toBeInTheDocument();
  });
});
