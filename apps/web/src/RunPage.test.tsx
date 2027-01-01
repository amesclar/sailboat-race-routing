import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Plan } from "./api";
import type { ModelFacts } from "./modelFacts";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import roundWhidbey from "./fixtures/gpx/round-whidbey-2026-navionics-rte.gpx?raw";
import { parseCourseGpx } from "./gpx";
import { fileDate } from "./gpxExport";
import { PolarView } from "./PolarView";
import { printFileName } from "./printing";
import { RunPage } from "./RunPage";
import { DEFAULT_SETTINGS } from "./settings";
import type { RunFacts } from "./versionInfo";
import { sampleCourse } from "./waypoints";

import {
  BOAT,
  MARGARET,
  MODELS,
  PLAN,
  POLAR,
  RACE,
  ROUTES,
  STORED_TYPE,
  VALIDATION,
  type Handler,
  mockApi,
} from "./runTestKit";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** Captures the weather facts the page reports for the footer (SCRUM-1496). */
function FactsProbe() {
  const [facts, setFacts] = useState<ModelFacts | null>(null);
  return (
    <>
      <RunPage planningOpen drawerOpen onModelFacts={setFacts} />
      <output data-testid="facts-probe">{facts?.line ?? ""}</output>
    </>
  );
}

/** The shell owns whether the modal is open, so a test can close and reopen it. */
function ModalHarness() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        open planning
      </button>
      <RunPage planningOpen={open} drawerOpen onClosePlanning={() => setOpen(false)} />
    </>
  );
}

/** Put the course that ships on the chart: the modal's own way to change it, a file (SCRUM-975). */
async function drawSampleCourse() {
  await screen.findByLabelText("Upload GPX");
  const marks = sampleCourse()
    .map(
      (mark) =>
        `<wpt lat="${mark.latitude}" lon="${mark.longitude}"><name>${mark.name}</name></wpt>`,
    )
    .join("");
  const gpx = `<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">${marks}</gpx>`;
  fireEvent.change(screen.getByLabelText("Upload GPX"), {
    target: { files: [new File([gpx], "sample-course.gpx", { type: "application/gpx+xml" })] },
  });
  await waitFor(() =>
    expect(screen.getByTestId("chart-course")).toHaveTextContent(
      `${sampleCourse().length} marks on the chart`,
    ),
  );
  // The body opens the first missing piece on arrival; older tests then work in Boat and Start.
  for (const id of ["boat", "start"] as const) {
    await openSection(id);
  }
}

/** Open a folded Plan Setup section when it is not already open. */
async function openSection(id: "race" | "courses" | "boat" | "start") {
  const section = await screen.findByTestId(`section-${id}`);
  if (section.getAttribute("data-open") !== "true") {
    fireEvent.click(within(section).getByTestId(`section-${id}-change`));
  }
}

/** Open the Boat and polar section and its Polars fold. */
async function openPolarsFold() {
  await openSection("boat");
  fireEvent.click(await screen.findByTestId("boat-fold-polars"));
}

/** Draw the three-mark course, then press the one button that checks the route and plans it. */
async function drawAndPress() {
  await drawSampleCourse();
  fireEvent.click(await screen.findByRole("button", { name: /plan the route/i }));
}

async function drawAndPlan() {
  await drawAndPress();
  return screen.findByTestId("schedule");
}

describe("RunPage", () => {
  it("has no Route along the water checkbox and posts no route flag (SCRUM-1465)", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    expect(screen.queryByTestId("route-leg")).toBeNull();
    expect(screen.queryByText(/Route along the water/i)).toBeNull();
    const first = posted.find((call) => call.url === "/api/v1/legs/5/plans")?.body as
      | Record<string, unknown>
      | undefined;
    expect(first).not.toHaveProperty("route");
  });

  it("reports the race, course, boat and plan facts for the triage block (SCRUM-1091)", async () => {
    mockApi(ROUTES);
    const seen: RunFacts[] = [];
    render(<RunPage planningOpen drawerOpen onTriage={(facts) => seen.push(facts)} />);

    await drawAndPlan();

    const last = seen[seen.length - 1];
    expect(last.race).toBe("Puget Sound race");
    expect(last.leg).toBe("Day one");
    expect(last.plan).toBe("unsaved");
    expect(last.course).toEqual({
      name: "Imported from sample-course.gpx",
      id: 11,
      marks: sampleCourse().length,
    });
    expect(last.boat).toEqual({
      name: "J/120",
      id: 1,
      type: null,
      polar: { name: "J/120 generic", id: 7, confidence: "generic" },
    });
    expect(last.planInputs).not.toHaveProperty("route");
    expect(last.planInputs?.start).toMatch(/^\d{4}-\d{2}-\d{2}T/);
    expect(typeof last.planInputs?.margin).toBe("number");
    // A plan on screen brings its full inputs text for the version copy and the report (SCRUM-1516).
    expect(last.planInputsText).toContain("This plan was made with");
    expect(last.planInputsText).toContain("Wind, current, waves:");
  });

  it("plans a three-mark course into a schedule with a sail per leg", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    const schedule = await drawAndPlan();

    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("Spinnaker light");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("Genoa 2");
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("WP01");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("WP03");
    // Each leg shows the current it was actually sampled on; the wind reads as TWS and TWA.
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("014°");
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("0.58 kn");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("020°");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("0.82 kn");
    expect(within(schedule).getByTestId("leg-1-tack")).toHaveTextContent("P");
  });

  it("shows the no-current notice in Plan Setup and sends no plan request (SCRUM-1373)", async () => {
    const notice =
      "Water current data is not available for this area. No water current station is within 20 " +
      "nm of this course. The plan will use wind and wave data only.";
    const { posted } = mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/water-coverage") {
        return { body: { current_station_in_range: false, in_depth_box: true, notice } };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPress();

    const shown = await screen.findByTestId("water-coverage-notice");
    expect(shown).toHaveTextContent(notice);
    expect(posted.some((call) => call.url === "/api/v1/legs/5/validation")).toBe(false);
    expect(posted.some((call) => call.url === "/api/v1/legs/5/plans")).toBe(false);
    expect(screen.queryByTestId("schedule")).toBeNull();
  });

  it("reads the schedule's directions in the chosen bearings (SCRUM-1272)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen bearings="cardinal" />);

    const schedule = await drawAndPlan();

    expect(
      within(schedule).getByRole("columnheader", { name: "CUR (cardinal)" }),
    ).toBeInTheDocument();
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("NNE");
    expect(within(schedule).getByTestId("leg-1")).not.toHaveTextContent("014°");
  });

  it("offers the sail-change toggle only while the plan names a change", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    // No plan, no change, no box: a toggle that would draw nothing is not offered (SCRUM-840).
    expect(screen.queryByTestId("toggle-sail-changes")).toBeNull();

    await drawAndPlan();

    const toggle = screen.getByTestId("toggle-sail-changes") as HTMLInputElement;
    // The tick box lives at the top of the Plan Results panel, above the usage sentence (SCRUM-1351).
    expect(screen.getByTestId("drawer")).toContainElement(toggle);
    expect(screen.getByTestId("sail-changes-hint")).toHaveTextContent(
      "Shows sail-change chips on the chart",
    );
    expect(toggle.checked).toBe(true);
    fireEvent.click(toggle);
    expect(toggle.checked).toBe(false);
  });

  it("scrubs the plan's own clock without asking the API again", async () => {
    const { fetchMock } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    const slider = (await screen.findByTestId("time-cursor")) as HTMLInputElement;
    // The slider's last whole minute: a 4600 s plan ends its track at 4560 s (SCRUM-876).
    expect(slider.max).toBe("4560");

    const calls = fetchMock.mock.calls.length;
    fireEvent.change(slider, { target: { value: "2700" } });
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Genoa 2");
    // The schedule follows the bar: its reading names the leg and that leg's row is marked
    // (SCRUM-1024).
    expect(screen.getByTestId("schedule-cursor")).toHaveTextContent("leg 2 of 2");
    expect(screen.getByTestId("leg-2")).toHaveAttribute("aria-current", "step");

    fireEvent.change(slider, { target: { value: "60" } });
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Spinnaker light");
    expect(screen.getByTestId("schedule-cursor")).toHaveTextContent("leg 1 of 2");
    expect(screen.getByTestId("leg-1")).toHaveAttribute("aria-current", "step");

    // Every number in the readout came with the plan: a scrub is arithmetic, not a fetch.
    expect(fetchMock.mock.calls.length).toBe(calls);
  });

  it("prints the plan with its tables, and drops the copy when the dialog closes", async () => {
    const print = vi.fn();
    vi.stubGlobal("print", print);
    const before = document.title;
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByTestId("print-plan"));
    fireEvent.click(screen.getByTestId("print-choice-screen"));

    expect(print).toHaveBeenCalledTimes(1);
    // A saved PDF is named after the page's title, so the title is the course and the day while the
    // dialog is up (SCRUM-869).
    expect(document.title).toBe(printFileName("Day one", new Date()));
    const view = await screen.findByTestId("print-plan-view");
    expect(within(view).getByTestId("print-marks")).toHaveTextContent("Peapod Rocks");
    expect(within(view).getByTestId("print-sail-changes")).toHaveTextContent("Genoa 2");
    // jsdom draws no map, so the copy says the picture is missing instead of printing a blank one.
    expect(within(view).getByTestId("print-picture-missing")).toBeInTheDocument();

    act(() => {
      window.dispatchEvent(new Event("afterprint"));
    });
    expect(screen.queryByTestId("print-plan-view")).toBeNull();
    // And the page's own title comes back with it.
    expect(document.title).toBe(before);
  });

  it("prints again on a second press, even when the close arrives inside print() (SCRUM-875)", async () => {
    // Chrome's print() blocks until the dialog closes and can fire afterprint before it returns.
    const print = vi.fn(() => {
      window.dispatchEvent(new Event("afterprint"));
    });
    vi.stubGlobal("print", print);
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByTestId("print-plan"));
    fireEvent.click(screen.getByTestId("print-choice-screen"));
    // The event landed before the listener could have been added after print(): the copy still left.
    expect(screen.queryByTestId("print-plan-view")).toBeNull();

    fireEvent.click(screen.getByTestId("print-plan"));
    fireEvent.click(screen.getByTestId("print-choice-screen"));

    expect(print).toHaveBeenCalledTimes(2);
  });

  it("pins the action bar and puts Saved plans below the schedule in the same panel (SCRUM-1352)", async () => {
    mockApi((method, url, body) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return {
          body: [
            {
              id: 31,
              leg_id: 5,
              name: "Sunday plan",
              created_at: "2026-12-07T10:00:00Z",
              starts_at: "2026-11-07T10:00:00Z",
              legs: 1,
              distance_nm: 12.4,
              duration_seconds: 4600,
              arrived_at: "2026-11-07T11:16:40Z",
              warnings: 0,
            },
          ],
        };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await drawAndPlan();

    const drawer = screen.getByTestId("drawer");
    const body = screen.getByTestId("drawer-body");
    const actions = screen.getByTestId("drawer-actions");
    // The exports and the print button sit in the pinned bar, outside the scrolling body.
    expect(drawer).toContainElement(actions);
    expect(actions).toContainElement(screen.getByTestId("download-plan"));
    expect(actions).toContainElement(screen.getByTestId("print-plan"));
    expect(body).not.toContainElement(screen.getByTestId("print-plan"));
    // Saved plans is a section of the same scrolling panel, below the schedule.
    const schedule = screen.getByTestId("schedule");
    const saved = await screen.findByTestId("saved-plans");
    expect(body).toContainElement(schedule);
    expect(body).toContainElement(saved);
    expect(
      schedule.compareDocumentPosition(saved) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("moves the chart to a course chosen from the leg's list (SCRUM-861)", async () => {
    // The fit shows only on the canvas, so the page's own trace says it was asked for.
    window.history.replaceState(null, "", "/?debug-map=1");
    try {
      mockApi((method, url) => {
        if (method === "GET" && url === "/api/v1/legs/5/courses") {
          return {
            body: [
              {
                id: 21,
                leg_id: 5,
                marks: [
                  { id: 1, name: "Start", latitude: 48.5, longitude: -122.9, position: 0 },
                  { id: 2, name: "Finish", latitude: 48.6, longitude: -122.8, position: 1 },
                ],
              },
            ],
          };
        }
        return ROUTES(method, url, null);
      });
      render(<RunPage planningOpen drawerOpen />);

      fireEvent.click(await screen.findByTestId("select-21"));

      await waitFor(() => {
        const trace = (window as unknown as { __mapTrace?: { event: string }[] }).__mapTrace ?? [];
        expect(trace.some((entry) => entry.event === "fit:request")).toBe(true);
      });
    } finally {
      window.history.replaceState(null, "", "/");
      delete (window as unknown as { __mapTrace?: unknown }).__mapTrace;
    }
  });

  it("moves the chart to a saved plan when it opens (SCRUM-1039)", async () => {
    // The fit shows only on the canvas, so the page's own trace says it was asked for.
    window.history.replaceState(null, "", "/?debug-map=1");
    const traced = () =>
      (window as unknown as {
        __mapTrace?: { event: string; detail?: { panelInset?: number } }[];
      }).__mapTrace ?? [];
    try {
      const stored = {
        id: 31,
        leg_id: 5,
        name: "Sunday plan",
        created_at: "2026-12-07T10:00:00Z",
        plan: PLAN,
        inputs: {
          starts_at: "2026-11-07T10:00:00Z",
          conditions: {
            wind_from_deg: 205,
            wind_knots: 12,
            current_set_deg: 14,
            current_drift_knots: 0.58,
          },
          conditions_source: null,
          change_margin: 0.02,
          step_seconds: 5,
          route: false,
          time_zone: "America/Los_Angeles",
          course_name: "Day one",
          boat_dimensions: "LOA 12 m",
          marks: [
            { name: "Start", latitude: 48.5, longitude: -122.9, rounding: null },
            { name: "Finish", latitude: 48.6, longitude: -122.8, rounding: null },
          ],
          request: {
            course_id: 3,
            boat_id: 1,
            polar_set_id: 7,
            starts_at: "2026-11-07T10:00:00Z",
            conditions: {
              wind_from_deg: 205,
              wind_knots: 12,
              current_set_deg: 14,
              current_drift_knots: 0.58,
            },
            change_margin: 0.02,
            model: "gfs",
          },
          pins: {
            boat: { name: "J/120" },
            polars: { name: "J/120 generic", source: "class seed", confidence: "generic" },
            course: { version: 1 },
          },
        },
      };
      mockApi((method, url) => {
        if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
          return {
            body: [
              {
                id: 31,
                leg_id: 5,
                name: "Sunday plan",
                created_at: "2026-12-07T10:00:00Z",
                starts_at: "2026-11-07T10:00:00Z",
                legs: 1,
                distance_nm: 12.4,
                duration_seconds: 4600,
                arrived_at: "2026-11-07T11:16:40Z",
                warnings: 0,
              },
            ],
          };
        }
        if (method === "GET" && url === "/api/v1/saved-plans/31") return { body: stored };
        return ROUTES(method, url, null);
      });
      const onPlanHour = vi.fn();
      const onSavedModel = vi.fn();
      render(
        <RunPage
          planningOpen
          drawerOpen
          panelWidth={600}
          onPlanHour={onPlanHour}
          onSavedModel={onSavedModel}
        />,
      );

      // Nothing has asked the chart to move: the plan that opens is what does.
      expect(traced().some((entry) => entry.event === "fit:request")).toBe(false);

      fireEvent.click(await screen.findByTestId("open-31"));

      await waitFor(() => {
        expect(traced().some((entry) => entry.event === "fit:request")).toBe(true);
      });
      // The plan's own start hour is reported so the time bar moves there (SCRUM-1464).
      await waitFor(() => expect(onPlanHour).toHaveBeenCalledWith("2026-11-07T10:00:00Z"));
      // The saved plan's own weather model is reported so the top bar shows it (SCRUM-1489).
      await waitFor(() => expect(onSavedModel).toHaveBeenLastCalledWith("gfs"));
      // A current saved plan carries no planning-model note (SCRUM-1487).
      expect(screen.queryByTestId("plan-model-note")).toBeNull();
      // The fit inset follows the Plan Results panel's measured width (SCRUM-1350); at a 1024 px
      // window the 560 px chart minimum caps a 600 px remembered width to 464 px (SCRUM-1501).
      const fit = traced().find((entry) => entry.event === "fit:request");
      expect(fit?.detail?.panelInset).toBe(464);
    } finally {
      window.history.replaceState(null, "", "/");
      delete (window as unknown as { __mapTrace?: unknown }).__mapTrace;
    }
  });

  it("shows a fresh plan's inputs, captured with the plan (SCRUM-1262)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    const block = screen.getByTestId("plan-inputs");
    expect(block).toHaveTextContent(/Planned with/);
    expect(block).toHaveTextContent(/Puget Sound race, Day one — Planned with/);
    fireEvent.click(screen.getByTestId("plan-inputs-toggle"));
    const list = screen.getByTestId("plan-inputs-list");
    expect(list).toHaveTextContent("This plan was made with");
    expect(list).toHaveTextContent("J/120");
    expect(list).toHaveTextContent("J/120 generic · generic polar");
    expect(list).toHaveTextContent("Source: class seed");
    expect(list).toHaveTextContent("Day one · 3 marks");
    expect(list).toHaveTextContent("Automatic (HRRR, then GFS)");
    expect(list).toHaveTextContent("Sail-change margin");
    expect(list).toHaveTextContent("2%");
    expect(list).toHaveTextContent("Crew sail-change time");
    expect(list).toHaveTextContent("Tack/gybe time");
    expect(list).not.toHaveTextContent("Route along the water");
  });

  it("shows the boat performance values, sails and crew times of a fresh plan (SCRUM-1484)", async () => {
    const boat = {
      id: 1,
      name: "J/120 - Generic",
      type: "J/120",
      boat_type_id: 12,
      sails: [{ name: "Main" }, { name: "Genoa 1" }],
      sail_change_penalty_seconds: 60,
      tack_gybe_penalty_seconds: 15,
    };
    const hull = {
      id: 12,
      name: "J/120",
      loa_m: 12.09,
      beam_m: 3.65,
      draft_m: 2.13,
      polar_set_id: 7,
      polar_name: "J/120 class table",
      source: "class seed",
    };
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [boat] };
      if (url === "/api/v1/boat-types") return { body: [hull] };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    fireEvent.click(screen.getByTestId("plan-inputs-toggle"));
    const list = screen.getByTestId("plan-inputs-list");
    expect(list).toHaveTextContent("J/120 class table");
    expect(list).toHaveTextContent("2.13 m");
    expect(list).toHaveTextContent("Main, Genoa 1");
    expect(list).toHaveTextContent("60 s");
    expect(list).toHaveTextContent("15 s");
  });

  it("shows an opened saved plan's own inputs, not the page's (SCRUM-1262)", async () => {
    const stored = {
      id: 31,
      leg_id: 5,
      name: "Sunday plan",
      created_at: "2026-12-07T10:00:00Z",
      plan: PLAN,
      model_note:
        "This plan was made with planning model version 1; the current model is version 4. Changed since then: boat and sail age adjustment. Plan the route again to use the current model.",
      inputs: {
        starts_at: "2026-11-07T14:30:00Z",
        conditions: {
          wind_from_deg: 205,
          wind_knots: 12,
          current_set_deg: 14,
          current_drift_knots: 0.58,
        },
        conditions_source: {
          source: "NOAA HRRR",
          mode: "forecast",
          retrieved_at: "2026-11-06T21:00:00Z",
        },
        change_margin: 0.075,
        step_seconds: 5,
        route: true,
        time_zone: "America/Los_Angeles",
        course_name: "Sunday course",
        boat_dimensions: "LOA 12.09 m, beam 3.65 m, draft 2.13 m",
        marks: [
          { name: "Start", latitude: 48.5, longitude: -122.9, rounding: null },
          { name: "Peapod Rocks", latitude: 48.6, longitude: -122.8, rounding: null },
          { name: "Finish", latitude: 48.55, longitude: -122.75, rounding: null },
          { name: "Gate", latitude: 48.52, longitude: -122.7, rounding: null },
        ],
        request: {
          course_id: 3,
          boat_id: 1,
          polar_set_id: 2,
          starts_at: "2026-11-07T14:30:00Z",
          model: "ncep_gfs_seamless",
          change_margin: 0.075,
          route: true,
        },
        pins: {
          boat: { name: "Margaret II" },
          polars: { name: "ORC certificate", source: "ORC", confidence: "measured" },
          course: { kind: "imported", version: 4 },
        },
      },
    };
    mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return {
          body: [
            {
              id: 31,
              leg_id: 5,
              name: "Sunday plan",
              created_at: "2026-12-07T10:00:00Z",
              starts_at: "2026-11-07T14:30:00Z",
              legs: 2,
              distance_nm: 12.4,
              duration_seconds: 4600,
              arrived_at: "2026-11-07T11:16:40Z",
              warnings: 0,
            },
          ],
        };
      }
      if (method === "GET" && url === "/api/v1/saved-plans/31") return { body: stored };
      return ROUTES(method, url, null);
    });
    render(<FactsProbe />);

    fireEvent.click(await screen.findByTestId("open-31"));
    await screen.findByTestId("schedule");
    // An opened saved plan reads its frozen conditions source, not the live report (SCRUM-1496).
    await waitFor(() =>
      expect(screen.getByTestId("facts-probe")).toHaveTextContent(
        /^Wind model: NOAA HRRR · Last update: Not available · Retrieved: /,
      ),
    );
    // The planning-model note of an older saved plan sits inline at the top of the panel, above the
    // schedule (SCRUM-1487).
    const note = screen.getByTestId("plan-model-note");
    expect(note).toHaveTextContent("planning model version 1");
    expect(note).toHaveTextContent("current model is version 4");
    expect(note).toHaveTextContent("boat and sail age adjustment");
    expect(
      note.compareDocumentPosition(screen.getByTestId("schedule")) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    // The saved plan's time cursor card hides its weather rows and note (SCRUM-1498).
    const timeline = await screen.findByTestId("plan-timeline");
    expect(timeline).toHaveTextContent("Time");
    expect(within(timeline).queryByTestId("cursor-wind")).toBeNull();
    expect(within(timeline).queryByTestId("cursor-note")).toBeNull();
    // The header line is built from the saved plan's own inputs, not the page's picks (SCRUM-1351).
    const header = screen.getByTestId("plan-inputs-summary");
    expect(header).toHaveTextContent(/Margaret II/);
    expect(header).toHaveTextContent(/ORC certificate/);
    expect(header).not.toHaveTextContent("J/120 generic");
    fireEvent.click(screen.getByTestId("plan-inputs-toggle"));
    const list = screen.getByTestId("plan-inputs-list");

    expect(list).toHaveTextContent("This saved plan was made with");
    expect(list).toHaveTextContent("Margaret II");
    expect(list).toHaveTextContent("LOA 12.09 m, beam 3.65 m, draft 2.13 m");
    expect(list).toHaveTextContent("ORC certificate · measured polar");
    expect(list).toHaveTextContent("Source: ORC");
    expect(list).toHaveTextContent("Sunday course · version 4 · 4 marks");
    expect(list).toHaveTextContent("Sat 7 Nov 2026 06:30");
    expect(list).toHaveTextContent("America/Los_Angeles");
    expect(list).toHaveTextContent("ncep_gfs_seamless");
    expect(list).toHaveTextContent("7.5%");
    expect(list).not.toHaveTextContent("Route along the water");
    expect(list).toHaveTextContent("NOAA HRRR (forecast)");
    // None of the page's own picks show under the saved plan.
    expect(list).not.toHaveTextContent("J/120 generic");
    expect(list).not.toHaveTextContent("Day one");
    expect(list).not.toHaveTextContent("class seed");
  });

  it("checks the route before it plans, and plans on after a blocking finding (SCRUM-906, SCRUM-1284)", async () => {
    const { posted } = mockApi((method, url, body) =>
      method === "POST" && url === "/api/v1/legs/5/validation"
        ? { body: VALIDATION }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPress();

    const panel = await screen.findByTestId("route-check");
    expect(await within(panel).findByTestId("finding-0")).toHaveTextContent(
      "the route crosses Alcatraz Island",
    );
    expect(within(panel).getByTestId("route-check-verdict")).toHaveTextContent(
      "1 blocking finding",
    );
    // The finding is reported on the chart and no longer refuses the plan (SCRUM-1284).
    expect(within(panel).getByTestId("finding-0")).toHaveAttribute("aria-pressed", "false");

    // The check names the stored course and sends the marks that are drawn, in order.
    const check = posted.find((call) => call.url === "/api/v1/legs/5/validation");
    const body = check?.body as { course_id: number; positions: { latitude: number }[] };
    expect(body.course_id).toBe(11);
    expect(body.positions.map((position) => position.latitude)).toEqual(
      sampleCourse().map((mark) => mark.latitude),
    );
    // The plan request follows the check: the findings are not the answer for this press.
    expect(
      posted
        .filter(
          (call) =>
            call.url.endsWith("/water-coverage") ||
            call.url.endsWith("/validation") ||
            call.url.endsWith("/plans"),
        )
        .map((call) => call.url),
    ).toEqual([
      "/api/v1/water-coverage",
      "/api/v1/legs/5/validation",
      "/api/v1/legs/5/plans",
    ]);
    expect(await screen.findByTestId("schedule")).toBeTruthy();
  });

  it("shows a land chord as a gap leg when the check found blocking land (SCRUM-1284)", async () => {
    const gapped: Plan = {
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
          reason: "the track crosses land at 48.0512, -122.4830",
        },
      ],
    };
    const { posted } = mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/legs/5/validation") return { body: VALIDATION };
      if (method === "POST" && url === "/api/v1/legs/5/plans") return { body: gapped };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPress();

    const schedule = await screen.findByTestId("schedule");
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/plans")).toHaveLength(1);
    expect(within(schedule).getByTestId("plan-gap")).toHaveTextContent("WP01 → WP02");
    expect(within(schedule).getByRole("columnheader", { name: "State" })).toBeInTheDocument();
    expect(within(schedule).getByTestId("leg-state-1")).toHaveTextContent("Gap");
    expect(within(schedule).getByTestId("leg-state-2")).toHaveTextContent("Estimated");
    // The blocking finding that named the shore is still on the chart beside the gap.
    const panel = await screen.findByTestId("route-check");
    expect(within(panel).getByTestId("finding-0")).toHaveTextContent("Alcatraz Island");
  });

  it("keeps the findings after a mark is added, and re-checks the edited course (SCRUM-885)", async () => {
    let stored = 0;
    const { posted } = mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/legs/5/courses") {
        stored += 1;
        return { status: 201, body: { id: 10 + stored, leg_id: 5, marks: [] } };
      }
      if (method === "POST" && url === "/api/v1/legs/5/validation") {
        const id = (body as { course_id: number }).course_id;
        return { body: { ...VALIDATION, course_id: id } };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    // The modal's remaining edit control is the file: a fix to the course arrives as an import.
    const editedGpx = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">',
      '<wpt lat="47.2805" lon="-122.4415"><name>Start</name></wpt>',
      '<wpt lat="47.3098" lon="-122.3872"><name>Finish</name></wpt>',
      '<wpt lat="47.3105" lon="-122.3900"><name>Buoy</name></wpt>',
      "</gpx>",
    ].join("");

    await drawAndPress();
    expect(await screen.findByTestId("finding-0")).toHaveTextContent("Alcatraz Island");

    // The crew edits the course to fix what the list named: the list stays, marked as old.
    fireEvent.change(screen.getByLabelText("Upload GPX"), {
      target: { files: [new File([editedGpx], "edited.gpx", { type: "application/gpx+xml" })] },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));

    expect(screen.getByTestId("finding-0")).toHaveTextContent("Alcatraz Island");
    // The import stored the edited marks, so the answer no longer names the course on screen.
    await waitFor(() =>
      expect(screen.getByTestId("route-check-stale")).toHaveTextContent(/as they were checked/i),
    );
    expect(screen.getByTestId("check-route")).not.toBeDisabled();

    fireEvent.click(screen.getByTestId("check-route"));

    await waitFor(() =>
      expect(posted.filter((call) => call.url === "/api/v1/legs/5/validation")).toHaveLength(2),
    );
    // The check stored the edited marks first, then named the course it stored.
    expect(
      posted
        .filter((call) => call.url === "/api/v1/legs/5/validation")
        .map((call) => (call.body as { course_id: number }).course_id),
    ).toEqual([11, 12]);
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/courses")).toHaveLength(2);
    await waitFor(() => expect(screen.queryByTestId("route-check-stale")).toBeNull());
  });

  it("keeps the findings when a check is refused (SCRUM-885)", async () => {
    let checks = 0;
    mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/legs/5/validation") {
        checks += 1;
        if (checks > 1) {
          return { status: 500, body: { detail: "legs: no leg with that id" } };
        }
        return { body: VALIDATION };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPress();
    expect(await screen.findByTestId("finding-0")).toBeTruthy();

    fireEvent.click(screen.getByTestId("check-route"));

    expect(await screen.findByTestId("route-check-error")).toHaveTextContent(/no leg with that id/);
    expect(screen.getByTestId("finding-0")).toHaveTextContent("Alcatraz Island");
  });

  it("says a planned route is a suggestion, not a navigation instruction", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    const notice = screen.getByTestId("plan-notice");
    expect(notice).toHaveTextContent("Planned routes are suggestions, not navigation instructions");
    expect(notice).toHaveTextContent("Notices to Mariners");
  });

  it("shows Plan the route only once the course, the boat's polar and the start are set (SCRUM-937)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByTestId("tick-course");
    // Nothing reads conditions or a check before a course is set (SCRUM-906).
    expect(screen.queryByTestId("chart-readout")).toBeNull();
    expect(screen.queryByTestId("route-check")).toBeNull();
    // Absent, not grey (SCRUM-937): the list under the ticks names what is missing and where.
    expect(screen.queryByTestId("plan-leg")).toBeNull();
    expect(screen.getByTestId("tick-course")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      /Upload a course GPX file or create a course using the map/i,
    );
    // The Start section is folded on arrival; opened, it names where the conditions come from
    // (SCRUM-928).
    await openSection("start");
    expect(screen.getByTestId("model-line")).toHaveTextContent(/HRRR then GFS/);

    await drawSampleCourse();
    // The bar is pinned outside the scrolling body (SCRUM-911), so Plan the route cannot scroll away.
    expect(within(screen.getByTestId("planning-bar")).getByTestId("plan-leg")).toBeInTheDocument();
    expect(within(screen.getByTestId("planning-body")).queryByTestId("plan-leg")).toBeNull();
    expect(screen.getByTestId("tick-course")).toHaveAttribute("data-set", "true");
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "true");
    expect(screen.getByTestId("tick-start")).toHaveAttribute("data-set", "true");
    expect(screen.queryByTestId("plan-blocked")).toBeNull();

    // The third tick and the control read the same value, so clearing the start takes it away.
    fireEvent.change(screen.getByLabelText(/start time/i), { target: { value: "" } });
    expect(screen.queryByTestId("plan-leg")).toBeNull();
    expect(screen.getByTestId("tick-start")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      /start date and the start time in Start/i,
    );
  });

  it("offers no plan control on a fresh page, before a race exists (SCRUM-937)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/events") return { body: [] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url.startsWith("/api/v1/conditions")) return { body: RECORDED_CONDITIONS };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByTestId("planning-body");
    expect(screen.queryByTestId("plan-leg")).toBeNull();
    expect(screen.queryByRole("button", { name: /plan the route/i })).toBeNull();
    expect(screen.queryByTestId("check-route")).toBeNull();
  });

  it("names every missing piece, one line each, and the boat when the leg has none (SCRUM-937)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [] };
      if (url === "/api/v1/events") return { body: [RACE] };
      if (url.startsWith("/api/v1/conditions")) return { body: RECORDED_CONDITIONS };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByTestId("tick-boat");
    // Two pieces missing: two lines, not the first one only.
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(/Upload a course GPX file or create a course using the map/i);
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(/Choose the boat/i);

    await drawSampleCourse();
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      /Choose the boat in Boat and polar/i,
    );
    expect(screen.queryByTestId("plan-blocked")).not.toHaveTextContent(/Upload a course GPX file or create a course using the map/i);
    expect(screen.queryByTestId("plan-leg")).toBeNull();
  });

  it("names the type with no polar and keeps the plan off (SCRUM-1041)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [{ ...BOAT, type: "Olson 25" }] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();

    // The tick reads the polar as well as the boat, so it stays empty with no table (SCRUM-1041).
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
    expect(screen.queryByTestId("plan-leg")).toBeNull();
    // The card says the same in its own words, and offers no curve from a stand-in.
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
    expect(screen.queryByTestId("show-polar-chart")).toBeNull();
    // The schedule card says why it is empty, in the same words (SCRUM-1092), so a drawer with no
    // plan is never a blank page beside a chart.
    expect(screen.getByTestId("plan-no-polar")).toHaveTextContent(
      /The type Olson 25 has no polar set yet/,
    );
    expect(screen.getByTestId("plan-no-polar")).toHaveTextContent(/Boat and polar/);
  });

  it("fills the tick and shows Plan the route after the first upload, with no reload (SCRUM-1211)", async () => {
    const sample = {
      id: 9,
      name: "polar-sample",
      source: "source not given",
      confidence: "measured" as const,
      points: [{ twa_deg: 90, tws_knots: 12, speed_knots: 8.1 }],
    };
    let imported = false;
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [{ ...BOAT, type: "J/105" }] };
      if (url === "/api/v1/boat-types") return { body: [] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: imported ? [sample] : [] };
      if (method === "POST" && url === "/api/v1/boats/1/polar-sets/import") {
        imported = true;
        return { status: 201, body: sample };
      }
      return ROUTES(method, url, null);
    });
    render(
      <RunPage planningOpen drawerOpen>
        <PolarView units={DEFAULT_SETTINGS.units} insideCard />
      </RunPage>,
    );

    await drawSampleCourse();
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent("Boat needs polar to plan course. Please assign a polar.");
    expect(screen.queryByTestId("plan-leg")).toBeNull();

    await openPolarsFold();
    const file = new File(["TWA/TWS,4,6\n60,4.49,6.07\n"], "polar-sample.csv", { type: "text/csv" });
    fireEvent.change(await screen.findByLabelText(/polar file/i), { target: { files: [file] } });
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

    await waitFor(() =>
      expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "true"),
    );
    expect(screen.queryByTestId("plan-blocked")).toBeNull();
    expect(screen.getByTestId("plan-leg")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("boat-fold-boats"));
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(/polar-sample/);
  });

  it("refreshes the type, the card and the plan's polar id after a differing upload (SCRUM-1211)", async () => {
    const classPolar = { ...POLAR, name: "San Juan 24 class table", source: "class table" };
    const sample = {
      id: 9,
      name: "polar-sample",
      source: "source not given",
      confidence: "measured" as const,
      points: [{ twa_deg: 90, tws_knots: 12, speed_knots: 8.1 }],
    };
    let imported = false;
    const { posted } = mockApi((method, url) => {
      if (url === "/api/v1/boats") {
        return { body: [{ ...BOAT, type: imported ? "San Juan 24 (Generic)" : "San Juan 24" }] };
      }
      if (url === "/api/v1/boat-types") {
        return {
          body: imported
            ? [
                {
                  id: 10,
                  name: "San Juan 24 (Generic)",
                  loa_m: 7.32,
                  beam_m: 2.13,
                  draft_m: 1.22,
                  source: "polar-sample",
                },
              ]
            : [],
        };
      }
      if (url === "/api/v1/boats/1/polar-sets") return { body: imported ? [sample] : [classPolar] };
      if (method === "POST" && url === "/api/v1/boats/1/polar-sets/import") {
        imported = true;
        return { status: 201, body: sample };
      }
      return ROUTES(method, url, null);
    });
    render(
      <RunPage planningOpen drawerOpen>
        <PolarView units={DEFAULT_SETTINGS.units} insideCard />
      </RunPage>,
    );

    await drawSampleCourse();
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(/San Juan 24 class table/);

    await openPolarsFold();
    fireEvent.click(await screen.findByTestId("show-polar-form"));
    const file = new File(["TWA/TWS,4,6\n60,4.49,6.07\n"], "polar-sample.csv", { type: "text/csv" });
    fireEvent.change(await screen.findByLabelText(/polar file/i), { target: { files: [file] } });
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

    await waitFor(() =>
      expect(screen.getByTestId("polar-set-9")).toHaveAttribute("aria-pressed", "true"),
    );
    fireEvent.click(screen.getByTestId("boat-fold-boats"));
    await waitFor(() =>
      expect(screen.getByTestId("polar-strip")).toHaveTextContent(/polar-sample/),
    );
    expect(screen.getByTestId("polar-strip")).not.toHaveTextContent(/class table/);
    expect(screen.getByTestId("boats-same-table")).toHaveTextContent(
      /No other boat reads San Juan 24 \(Generic\)'s table\./,
    );

    fireEvent.click(screen.getByTestId("plan-leg"));
    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans")).toBe(true),
    );
    const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
    expect((plan?.body as { polar_set_id: number }).polar_set_id).toBe(9);
  });

  it("keeps the schedule card quiet on a boat whose type has a polar (SCRUM-1092)", async () => {
    mockApi((method, url) => ROUTES(method, url, null));
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByTestId("tick-boat");

    expect(screen.getByTestId("drawer")).toHaveTextContent(/No plan yet/);
    expect(screen.queryByTestId("plan-no-polar")).toBeNull();
  });

  it("shows No plan yet with Saved plans listed and no action bar (SCRUM-1353)", async () => {
    mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return {
          body: [
            {
              id: 31,
              leg_id: 5,
              name: "Sunday plan",
              created_at: "2026-12-07T10:00:00Z",
              starts_at: "2026-11-07T10:00:00Z",
              legs: 1,
              distance_nm: 12.4,
              duration_seconds: 4600,
              arrived_at: "2026-11-07T11:16:40Z",
              warnings: 0,
            },
          ],
        };
      }
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);

    expect(await screen.findByText("Sunday plan")).toBeInTheDocument();
    expect(screen.getByTestId("plan-empty")).toHaveTextContent(
      "No plan yet. Plan the route from Plan Setup: the schedule, its warnings and the exports and print appear here, and nothing is saved until then.",
    );
    expect(screen.queryByTestId("drawer-actions")).toBeNull();
    expect(screen.getByRole("heading", { name: "Plan Results" })).toBeInTheDocument();
    expect(screen.getByTestId("close-drawer")).toBeInTheDocument();
  });

  it("says the inputs changed when the boat changes, naming both boats (SCRUM-1353)", async () => {
    const J120 = { ...BOAT, id: 1, name: "Generic", type: "J/120" };
    const OLSON = { ...BOAT, id: 2, name: "Generic", type: "Olson 25" };
    const OLSON_POLAR = { ...POLAR, id: 8, name: "Olson 25 class table" };
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [J120, OLSON] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [OLSON_POLAR] };
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return {
          body: [
            {
              id: 31,
              leg_id: 5,
              name: "Sunday plan",
              created_at: "2026-12-07T10:00:00Z",
              starts_at: "2026-11-07T10:00:00Z",
              legs: 1,
              distance_nm: 12.4,
              duration_seconds: 4600,
              arrived_at: "2026-11-07T11:16:40Z",
              warnings: 0,
            },
          ],
        };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await drawAndPlan();
    expect(screen.getByTestId("schedule")).toBeInTheDocument();

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "olson" } });
    fireEvent.keyDown(field, { key: "Enter" });

    const note = await screen.findByTestId("plan-inputs-changed");
    expect(note).toHaveTextContent(
      "No plan for the current inputs. The boat is now Olson 25 - Generic; the plan on screen was made for J/120 - Generic. Plan the route to make a plan for these inputs.",
    );
    // The panel shows the sentence where the plan would be, above Saved plans, with no action bar.
    expect(screen.queryByTestId("schedule")).toBeNull();
    expect(screen.queryByTestId("drawer-actions")).toBeNull();
    expect(await screen.findByText("Sunday plan")).toBeInTheDocument();
    expect(screen.getByTestId("close-drawer")).toBeInTheDocument();
  });

  it("shows the no-polar sentence and no action bar when the new boat has no polar (SCRUM-1353)", async () => {
    const OLSON = { ...MARGARET, id: 2, name: "Margaret II", type: "Olson 25" };
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [BOAT, OLSON] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return {
          body: [
            {
              id: 31,
              leg_id: 5,
              name: "Sunday plan",
              created_at: "2026-12-07T10:00:00Z",
              starts_at: "2026-11-07T10:00:00Z",
              legs: 1,
              distance_nm: 12.4,
              duration_seconds: 4600,
              arrived_at: "2026-11-07T11:16:40Z",
              warnings: 0,
            },
          ],
        };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await drawAndPlan();

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - J/120"));
    fireEvent.change(field, { target: { value: "marg" } });
    fireEvent.keyDown(field, { key: "Enter" });

    expect(await screen.findByTestId("plan-no-polar")).toHaveTextContent(
      /The type Olson 25 has no polar set yet/,
    );
    expect(screen.getByTestId("plan-inputs-changed")).toHaveTextContent(
      /No plan for the current inputs/,
    );
    expect(screen.queryByTestId("schedule")).toBeNull();
    expect(screen.queryByTestId("drawer-actions")).toBeNull();
    expect(await screen.findByText("Sunday plan")).toBeInTheDocument();
    expect(screen.getByTestId("close-drawer")).toBeInTheDocument();
  });

  it("fills the width on a narrow window and keeps no drag handle there (SCRUM-1350)", () => {
    const original = window.innerWidth;
    Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: 800 });
    try {
      mockApi(ROUTES);
      render(<RunPage planningOpen drawerOpen />);

      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "100%" });
      expect(screen.queryByTestId("panel-resize-handle")).toBeNull();
      expect(screen.getByTestId("close-drawer")).toBeInTheDocument();
    } finally {
      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        writable: true,
        value: original,
      });
    }
  });

  it("narrows the boat list as the crew types, and Enter picks the first match (SCRUM-892)", async () => {
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - J/120"));
    fireEvent.change(field, { target: { value: "marg" } });
    expect(
      within(screen.getByRole("listbox", { name: "Boats" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["J/120 - Margaret II"]);

    fireEvent.keyDown(field, { key: "Enter" });

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    await waitFor(() => expect(field).toHaveValue("J/120 - Margaret II"));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("plans with the boat picked from the type-ahead field (SCRUM-1311)", async () => {
    const J120 = { ...BOAT, id: 1, name: "Generic", type: "J/120" };
    const OLSON = { ...BOAT, id: 2, name: "Generic", type: "Olson 25" };
    const SJ24 = { ...BOAT, id: 3, name: "Generic", type: "San Juan 24" };
    const J120_POLAR = { ...POLAR, id: 7, name: "J/120 class table", source: "class table" };
    const OLSON_POLAR = { ...POLAR, id: 8, name: "Olson 25 class table", source: "class table" };
    const { posted } = mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [J120, OLSON, SJ24] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [J120_POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [OLSON_POLAR] };
      if (url === "/api/v1/boats/3/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(
      <RunPage planningOpen drawerOpen>
        <PolarView units={DEFAULT_SETTINGS.units} insideCard />
      </RunPage>,
    );

    await drawSampleCourse();
    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "ol" } });
    // Before the pick, the plan still names J/120: its polar is the chosen one.
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(/J\/120 class table/);
    fireEvent.keyDown(field, { key: "Enter" });

    await waitFor(() =>
      expect(screen.getByTestId("polar-strip")).toHaveTextContent(/Olson 25 class table/),
    );
    fireEvent.click(await screen.findByTestId("plan-leg"));
    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans")).toBe(true),
    );
    const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
    expect((plan?.body as { polar_set_id: number }).polar_set_id).toBe(8);
  });

  it("carries no Find at ORC link or ORC/PHRF wording on the boat card (SCRUM-1213)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    const field = await screen.findByRole("combobox", { name: "Boat" });
    fireEvent.focus(field);
    fireEvent.click(screen.getByRole("option", { name: "J/120 - Margaret II" }));
    await screen.findByTestId("polar-strip");
    expect(screen.queryByTestId("find-at-orc")).toBeNull();
    expect(screen.queryByTestId("orc-note")).toBeNull();
    expect(document.body.textContent ?? "").not.toMatch(/\b(ORC|PHRF)\b/i);
    // Nothing in that row is inert: the class button that did nothing is gone.
    expect(screen.queryByTestId("search-polar-class")).toBeNull();
  });

  it("offers the stored boat types by id and shows the chosen type's dimensions (SCRUM-1206, SCRUM-1365)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13 },
      { ...STORED_TYPE, id: 3, name: "Olson 25", loa_m: 7.62, beam_m: 2.51, draft_m: 1.37 },
    ];
    mockApi((method, url, body) =>
      url === "/api/v1/boat-types" ? { body: types } : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const select = screen.getByTestId("boat-type") as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual(["J/120", "Olson 25"]);

    fireEvent.change(select, { target: { value: "3" } });
    expect(select.value).toBe("3");
    expect(screen.getByLabelText("LOA, m")).toHaveValue(7.62);
    expect(screen.getByLabelText("Beam, m")).toHaveValue(2.51);
    expect(screen.getByLabelText("Draft, m")).toHaveValue(1.37);
    expect(screen.getByText(/Polars are assigned through boat type/)).toBeInTheDocument();
  });

  it("shows the chosen boat's tuning values in the edit form (SCRUM-1206)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("edit-boat"));

    expect(screen.getByTestId("boat-adjustment")).toHaveValue(1);
    expect(screen.queryByTestId("boat-margin")).toBeNull();
    expect(screen.getByTestId("sail-change-margin")).toHaveValue(2);
    expect(screen.getByLabelText("Boat/Sail age correction")).toBeInTheDocument();
    expect(screen.getByLabelText("Sail change duration, s")).toHaveValue(90);
    expect(screen.getByLabelText("Tack/gybe duration, s")).toHaveValue(15);
  });


  it("opens the Polars fold with the Add polar form from Create a polar in the type form (SCRUM-1366)", async () => {
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      return ROUTES(method, url, body);
    });
    render(
      <RunPage planningOpen drawerOpen>
        <PolarView units={DEFAULT_SETTINGS.units} insideCard />
      </RunPage>,
    );

    await drawSampleCourse();
    await openSection("boat");
    fireEvent.click(screen.getByTestId("boat-fold-types"));
    fireEvent.click(await screen.findByTestId("add-boat-type"));
    fireEvent.click(await screen.findByTestId("create-polar-for-type"));

    expect(screen.getByTestId("boat-fold-polars")).toHaveAttribute("aria-pressed", "true");
    expect(await screen.findByRole("form", { name: "Add polar" })).toBeInTheDocument();
  });

  it("clears the chosen course row and leaves its marks on the chart (SCRUM-949)", async () => {
    const stored = {
      id: 11,
      leg_id: 5,
      version: 1,
      source_quote: null,
      created_at: "2026-12-07T10:00:00Z",
      marks: [
        { id: 110, name: "Start", latitude: 47.28, longitude: -122.44, position: 0, rounding: null },
        { id: 111, name: "Finish", latitude: 47.31, longitude: -122.51, position: 1, rounding: null },
      ],
    };
    mockApi((method, url, body) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored] }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    fireEvent.click(await screen.findByTestId("select-11"));
    await waitFor(() => expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart"));
    expect(screen.getByTestId("select-11")).toHaveAttribute("aria-checked", "true");

    // The second press clears the choice, and the marks stay as the crew's own course.
    fireEvent.click(screen.getByTestId("select-11"));
    await waitFor(() => expect(screen.getByTestId("select-11")).toHaveAttribute("aria-checked", "false"));
    expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart");
    expect(screen.getByTestId("course-11")).not.toHaveTextContent("in use");
  });

  it("restores a stored course's mark notes and prints them (SCRUM-758)", async () => {
    const print = vi.fn();
    vi.stubGlobal("print", print);
    const stored = {
      id: 11,
      leg_id: 5,
      version: 1,
      source_quote: null,
      created_at: "2026-12-07T10:00:00Z",
      marks: [
        {
          id: 110,
          name: "Start",
          latitude: 47.28,
          longitude: -122.44,
          position: 0,
          rounding: null,
          note: "start line, west end; leave to port",
        },
        { id: 111, name: "Finish", latitude: 47.31, longitude: -122.51, position: 1, rounding: null },
      ],
    };
    mockApi((method, url, body) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored] }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    fireEvent.click(await screen.findByTestId("select-11"));
    await waitFor(() =>
      expect(screen.getByTestId("select-11")).toHaveAttribute("aria-checked", "true"),
    );
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));
    await screen.findByTestId("schedule");

    // The stored note comes back with the course, and the printed mark table carries it.
    fireEvent.click(screen.getByTestId("print-plan"));
    fireEvent.click(screen.getByTestId("print-choice-screen"));
    const view = await screen.findByTestId("print-plan-view");
    expect(within(view).getByTestId("print-marks")).toHaveTextContent(
      "start line, west end; leave to port",
    );
  });

  it("draws the polar sets inside the boat card, and no introduction above the courses (SCRUM-955)", async () => {
    mockApi(ROUTES);
    render(
      <RunPage planningOpen drawerOpen>
        <span data-testid="polar-sentinel" />
      </RunPage>,
    );

    await openSection("boat");
    const card = await screen.findByRole("region", { name: /^boat$/i });
    fireEvent.click(within(card).getByTestId("boat-fold-polars"));
    expect(within(card).getByTestId("polar-sentinel")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /boat polar/i })).toBeNull();
    expect(screen.queryByText(/Import the course as a GPX file/)).toBeNull();
    expect(screen.getByText(/A GPX file is read in this browser/)).toBeInTheDocument();
  });

  it("tells the shell a plan came back, so it can close the modal and show the schedule", async () => {
    mockApi(ROUTES);
    const onPlanned = vi.fn();
    render(<RunPage planningOpen drawerOpen onPlanned={onPlanned} />);

    await drawAndPlan();

    expect(onPlanned).toHaveBeenCalledTimes(1);
  });

  it("shows Planning the route… while the plan runs and clears it on success (SCRUM-1232)", async () => {
    let release = () => {};
    const wait = new Promise<void>((resolve) => {
      release = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (method === "POST" && url === "/api/v1/legs/5/plans") {
          await wait;
        }
        const { status = 200, body = null } = ROUTES(method, url, null);
        return {
          ok: status < 400,
          status,
          json: async () => body,
          blob: async () => new Blob(),
        } as Response;
      }),
    );
    const onPlanned = vi.fn();
    render(<RunPage planningOpen drawerOpen onPlanned={onPlanned} />);

    await drawSampleCourse();
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));

    const status = await screen.findByTestId("plan-busy");
    expect(status).toHaveTextContent(/^Planning the route…\.\.\.$/);
    expect(status).toHaveAttribute("role", "status");
    const dots = within(status).getByTestId("plan-busy-dots");
    expect(dots).toHaveTextContent(/^\.\.\.$/);
    expect(dots).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByTestId("plan-leg")).toBeDisabled();
    expect(onPlanned).not.toHaveBeenCalled();
    expect(screen.queryByTestId("schedule")).not.toBeInTheDocument();

    act(() => release());
    await screen.findByTestId("schedule");
    expect(screen.queryByTestId("plan-busy")).not.toBeInTheDocument();
    expect(onPlanned).toHaveBeenCalledTimes(1);
  });

  it("clears Planning the route… when the plan is refused and shows the error (SCRUM-1232)", async () => {
    let release = () => {};
    const wait = new Promise<void>((resolve) => {
      release = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (method === "POST" && url === "/api/v1/legs/5/plans") {
          await wait;
          return {
            ok: false,
            status: 422,
            json: async () => ({ detail: "the plan was refused" }),
            blob: async () => new Blob(),
          } as Response;
        }
        const { status = 200, body = null } = ROUTES(method, url, null);
        return {
          ok: status < 400,
          status,
          json: async () => body,
          blob: async () => new Blob(),
        } as Response;
      }),
    );
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));
    expect(await screen.findByTestId("plan-busy")).toBeInTheDocument();
    expect(screen.getByTestId("plan-busy-dots")).toHaveAttribute("aria-hidden", "true");

    act(() => release());
    expect(await screen.findByRole("alert")).toHaveTextContent(/the plan was refused/i);
    expect(screen.queryByTestId("plan-busy")).not.toBeInTheDocument();
    expect(screen.queryByTestId("plan-busy-dots")).not.toBeInTheDocument();
    expect(screen.queryByTestId("schedule")).not.toBeInTheDocument();
  });

  it("posts the course marks in drawn order, then plans it", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    const course = posted.find((call) => call.url === "/api/v1/legs/5/courses");
    const body = course?.body as { marks: { name: string; position: number }[] };
    expect("kind" in body).toBe(false);
    expect(body.marks.map((mark) => mark.name)).toEqual(["Start", "Peapod Rocks", "Finish"]);
    expect(body.marks.map((mark) => mark.position)).toEqual([0, 1, 2]);

    const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
    const request = plan?.body as Record<string, unknown>;
    expect(request.course_id).toBe(11);
    expect(request.boat_id).toBe(1);
    expect(request.polar_set_id).toBe(7);
    expect(request).not.toHaveProperty("crossover");
  });

  it("sends the sail-change margin the person typed, as a fraction", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();
    fireEvent.change(screen.getByLabelText(/sail-change margin/i), { target: { value: "7.5" } });
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));

    const schedule = await screen.findByTestId("schedule");
    const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
    expect((plan?.body as { change_margin: number }).change_margin).toBeCloseTo(0.075, 6);
    // The margin is read on the boat card, not in the schedule (SCRUM-1043).
    expect(within(schedule).queryByText(/speed gain/i)).toBeNull();
    expect((screen.getByTestId("sail-change-margin") as HTMLInputElement).value).toBe("7.5");
  });

  it("names the plan in the Plan Results header and shows the usage sentence (SCRUM-1351)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    const drawer = screen.getByTestId("drawer");
    expect(within(drawer).getByRole("heading", { name: "Plan Results" })).toBeInTheDocument();
    const header = within(drawer).getByTestId("plan-inputs-summary");
    expect(header).toHaveTextContent(/^Puget Sound race, Day one — Planned with /);
    expect(header).toHaveTextContent(/J\/120/);
    expect(header).toContainElement(screen.getByTestId("plan-inputs-toggle"));
    // The usage sentence lives under the plan's basis (SCRUM-1480): hidden until Show inputs opens.
    expect(within(drawer).queryByTestId("plan-usage")).toBeNull();
    fireEvent.click(screen.getByTestId("plan-inputs-toggle"));
    expect(within(drawer).getByTestId("plan-usage")).toHaveTextContent(
      "This plan is based on user entered data that has not been validated and should not be used for navigation.",
    );
    // One expandable legend for every symbol on the chart (SCRUM-1480); no separate Leg legend.
    expect(screen.queryByTestId("leg-legend-toggle")).toBeNull();
    expect(within(drawer).getByTestId("map-legend")).toBeInTheDocument();
  });

  it("moves the separate weather provenance line into Show inputs (SCRUM-1351)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    expect(screen.queryByTestId("illustrative")).toBeNull();
    const schedule = screen.getByTestId("schedule");
    expect(within(schedule).queryByTestId("conditions-line")).toBeNull();
    expect(within(schedule).queryByText(/Wind and current/i)).toBeNull();
    expect(within(schedule).queryByText(/sampled from the series named above/i)).toBeNull();
    // The provenance is still readable in Show inputs.
    fireEvent.click(screen.getByTestId("plan-inputs-toggle"));
    expect(screen.getByTestId("plan-inputs-list")).toHaveTextContent("Wind, current, waves");
    // The polar and the confidence badge are read on the polar card (SCRUM-1040, SCRUM-1042).
    expect(within(schedule).queryByTestId("schedule-polar")).toBeNull();
    expect(screen.queryByText(/generic seed . not verified/i)).toBeNull();
  });

  it("shows the warning block only when the plan carries a warning (SCRUM-1351)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    const schedule = await drawAndPlan();
    expect(within(schedule).queryByTestId("plan-warning-block")).toBeNull();
  });

  it("shows a leg's warning under its own row", async () => {
    const tack =
      "leg 2 (Peapod Rocks -> Finish): no polar data at 37° TWA in 12.0 kn — " +
      "a boat cannot hold 37° TWA, so this leg needs a tack as drawn";
    const flagged: Plan = {
      ...PLAN,
      warnings: [tack],
      legs: [PLAN.legs[0], { ...PLAN.legs[1], outside_range: true, warnings: [tack] }],
    };
    mockApi((method, url) =>
      method === "POST" && url === "/api/v1/legs/5/plans" ? { body: flagged } : ROUTES(method, url, null),
    );
    render(<RunPage planningOpen drawerOpen />);

    const schedule = await drawAndPlan();

    expect(within(within(schedule).getByTestId("leg-2")).getByRole("note")).toHaveTextContent(
      /needs a tack/i,
    );
    expect(
      within(within(schedule).getByTestId("leg-1")).queryByRole("note"),
    ).not.toBeInTheDocument();
  });

  it("downloads the file from the same body that produced the schedule", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Planned route" }));

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans/gpx")).toBe(true),
    );
    const planBody = posted.find((call) => call.url === "/api/v1/legs/5/plans")?.body;
    const exportBody = posted.find((call) => call.url === "/api/v1/legs/5/plans/gpx")?.body;
    expect(exportBody).toEqual(planBody);
  });

  it("downloads the CSV from the route the API serves", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByTestId("download-csv"));

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans.csv")).toBe(true),
    );
  });

  it("downloads marks for a course in the page, with the information line when no mark names a side (SCRUM-1491)", async () => {
    const { posted } = mockApi(ROUTES);
    const create = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:marks");
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Marks for course" }));

    const link = click.mock.instances.at(-1) as HTMLAnchorElement;
    expect(link.download).toBe(`day-one-marks-${fileDate()}.gpx`);
    const text = await (create.mock.calls.at(-1)?.[0] as Blob).text();
    expect(text).toContain("<name>M01</name>");
    expect(text).not.toContain("<trk>");
    expect(screen.getByTestId("export-note")).toHaveTextContent(
      "No mark names a rounding side. The file continues as marks with no side.",
    );
    expect(posted.some((call) => call.url.endsWith("/plans/gpx"))).toBe(false);
  });

  it("stops Waypoints for track with a short message when the plan has none (SCRUM-1491)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Waypoints for track" }));

    expect(await screen.findByTestId("export-error")).toHaveTextContent(
      "This plan has no waypoints on the screen. Nothing was downloaded.",
    );
  });

  it("confirms Waypoints for track while marks are shown, then writes the waypoints only (SCRUM-1491)", async () => {
    const withWaypoints = {
      ...PLAN,
      waypoints: [
        { id: "WP02", latitude: 47.3, longitude: -122.5, kind: "tack", order: 2, user_moved: false },
      ],
    };
    mockApi((method, url, body) =>
      method === "POST" && url === "/api/v1/legs/5/plans"
        ? { body: withWaypoints }
        : ROUTES(method, url, body),
    );
    const create = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:waypoints");
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Waypoints for track" }));
    expect(screen.getByTestId("download-confirm")).toHaveTextContent(
      "Marks and waypoints currently shown. Only waypoints will be downloaded.",
    );
    fireEvent.click(screen.getByRole("button", { name: "Download" }));

    const link = click.mock.instances.at(-1) as HTMLAnchorElement;
    expect(link.download).toBe(`day-one-waypoints-${fileDate()}.gpx`);
    const text = await (create.mock.calls.at(-1)?.[0] as Blob).text();
    expect(text).toContain("<name>tack WP02</name>");
    expect(text).not.toContain("<wpt");
  });

  // SCRUM-1382: a gap refuses the exports, and the server's sentence shows in the drawer.
  it("shows the gap refusal sentence beside the export buttons when a download is refused", async () => {
    const refusal =
      'the plan has a gap on leg 1 (Start -> West mark): land. No file is written. These legs are estimated. Please update the segment marked "Gap" and replan.';
    mockApi((method, url, body) =>
      method === "POST" && /^\/api\/v1\/legs\/5\/plans(\/gpx|\.csv|\.pdf)$/.test(url)
        ? { status: 409, body: { detail: refusal } }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    const drawer = screen.getByTestId("drawer");
    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Planned route" }));

    expect(await within(drawer).findByTestId("export-error")).toHaveTextContent(refusal);
    expect(within(screen.getByTestId("plan-actions")).getByRole("alert")).toHaveTextContent(
      /No file is written/,
    );

    fireEvent.click(screen.getByRole("button", { name: "Download ▾" }));
    fireEvent.click(screen.getByTestId("download-csv"));
    await waitFor(() =>
      expect(within(drawer).getByTestId("export-error")).toHaveTextContent(refusal),
    );
  });

  it("keeps the GPX note with Upload GPX, and the hint to the click with stored courses (SCRUM-1016)", async () => {
    const stored = {
      id: 11,
      leg_id: 5,
      version: 1,
      source_quote: null,
      created_at: "2026-12-07T10:00:00Z",
      marks: [
        { id: 110, name: "Start", latitude: 47.28, longitude: -122.44, position: 0, rounding: null },
        { id: 111, name: "Finish", latitude: 47.31, longitude: -122.51, position: 1, rounding: null },
      ],
    };
    mockApi((method, url, body) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored] }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByTestId("select-11");

    // The line under the list names GPX marks and the click for a waypoint (SCRUM-1466).
    expect(screen.getByTestId("mark-hint")).toHaveTextContent(
      /^Upload a GPX course to add marks\. With a plan, click the water to add a waypoint\.$/,
    );
    // The note about the file sits in the row that chooses it.
    const note = screen.getByTestId("gpx-note");
    expect(note).toHaveTextContent("read in this browser and is never uploaded");
    expect(note.parentElement).toContainElement(screen.getByLabelText("Upload GPX"));
  });

  it("offers the print choice only once a plan exists", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByLabelText("Upload GPX");
    expect(screen.queryByTestId("print-plan")).not.toBeInTheDocument();

    await drawAndPlan();
    fireEvent.click(screen.getByRole("button", { name: "Print plan… ▾" }));
    // The two cards sit in the pinned bar's popup: the server PDF and the browser print.
    const menu = screen.getByRole("menu", { name: "Print plan choices" });
    expect(menu).toContainElement(screen.getByTestId("print-choice-summary"));
    expect(menu).toContainElement(screen.getByTestId("print-choice-screen"));
    expect(screen.getByTestId("drawer-actions")).toContainElement(menu);
  });

  it("posts the printable plan the same body that produced the schedule", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByTestId("print-plan"));
    fireEvent.click(screen.getByTestId("print-choice-summary"));

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans.pdf")).toBe(true),
    );
    const planBody = posted.find((call) => call.url === "/api/v1/legs/5/plans")?.body;
    const exportBody = posted.find((call) => call.url === "/api/v1/legs/5/plans.pdf")?.body;
    expect(exportBody).toEqual(planBody);
  });

  it("renders the API's refusal in the alert panel", async () => {
    mockApi((method, url) =>
      method === "POST" && url === "/api/v1/legs/5/plans"
        ? { status: 422, body: { detail: "leg 1 (Start -> Finish) is shorter than a metre" } }
        : ROUTES(method, url, null),
    );
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/shorter than a metre/i);
    expect(screen.queryByTestId("schedule")).not.toBeInTheDocument();
  });

  it("re-indexes the marks when a shorter file replaces the course", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();
    const twoMarks = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">',
      '<wpt lat="47.2805" lon="-122.4415"><name>Start</name></wpt>',
      '<wpt lat="47.3098" lon="-122.3872"><name>Finish</name></wpt>',
      "</gpx>",
    ].join("");
    fireEvent.change(screen.getByLabelText("Upload GPX"), {
      target: {
        files: [new File([twoMarks], "two-marks.gpx", { type: "application/gpx+xml" })],
      },
    });

    // The chart held the sample's three marks, so the file asked once before it replaced them
    // (SCRUM-892, note 6). The file's course is the course on screen: two marks, not three.
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));
    await waitFor(() =>
      expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart"),
    );
  });

  it("offers no seed control, and names the upload, when the boat has no polar (SCRUM-970)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    // SCRUM-960 removed the seed; SCRUM-970 took out the button it left behind.
    expect(await screen.findByTestId("polar-strip")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
    expect(screen.queryByTestId("seed-polar-run")).toBeNull();
    expect(screen.queryByTestId("show-polar-chart")).toBeNull();
  });

  it("says why the leg cannot be planned when the chosen boat's polar list fails (SCRUM-878)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") {
        return { status: 502, body: { detail: "the polar store is down" } };
      }
      return ROUTES(method, url, null);
    });
    render(<RunPage planningOpen drawerOpen />);

    await drawSampleCourse();
    const field = await screen.findByRole("combobox", { name: "Boat" });
    expect(screen.queryByTestId("plan-blocked")).toBeNull();

    fireEvent.focus(field);
    fireEvent.click(screen.getByRole("option", { name: "J/120 - Margaret II" }));

    // The failure is on screen, not an unhandled rejection behind a disabled button.
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("the polar store is down"),
    );
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
    // No Plan the route at all while the polar is missing (SCRUM-937): nothing to press, and
    // nothing grey to wonder about.
    expect(screen.queryByTestId("plan-leg")).toBeNull();
  });


const CONDITIONS = {
  latitude: 48.53,
  longitude: -122.95,
  start: "2026-11-07T10:00:00Z",
  end: "2026-11-07T16:00:00Z",
  wind: {
    source: "NOAA HRRR (3 km) via Open-Meteo",
    mode: "archived",
    detail: "an archived model forecast — a reconstruction, not an observation of the wind",
    resolution_km: 3,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    samples: [
      { at: "2026-11-07T10:00:00Z", from_deg: 212, knots: 15.4 },
      { at: "2026-11-07T12:00:00Z", from_deg: 212, knots: 15.4 },
    ],
  },
  current: {
    source: "Wasp Passage narrows, San Juan Channel, south entrance",
    mode: "prediction",
    detail: "harmonic current predictions from NOAA CO-OPS, not measurements",
    resolution_km: null,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    stations: ["Wasp Passage narrows"],
    samples: [
      { at: "2026-11-07T10:00:00Z", set_deg: 20, drift_knots: 0.82 },
      { at: "2026-11-07T12:00:00Z", set_deg: 20, drift_knots: 0.82 },
    ],
  },
  tide: {
    station: "9449880",
    station_name: "Friday Harbor",
    datum: "MLLW",
    provenance: {
      source: "NOAA CO-OPS tide predictions, Friday Harbor",
      mode: "prediction",
      detail: "harmonic tide predictions above mean lower low water, not a measured level",
      resolution_km: null,
      retrieved_at: "2026-12-05T21:30:00Z",
      model_run_at: null,
      age_hours: 0,
    },
    samples: [
      { at: "2026-11-07T10:00:00Z", height_m: 1.23, datum: "MLLW" },
      { at: "2026-11-07T11:00:00Z", height_m: 1.45, datum: "MLLW" },
    ],
  },
  waves: {
    source: "NOAA GFS Wave (0.25°) via Open-Meteo",
    mode: "archived",
    detail: "a model wave field on a 0.25° grid, not a measurement at this spot",
    resolution_km: 25,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    samples: [
      { at: "2026-11-07T10:00:00Z", height_m: 0.6, period_s: 7.2, direction_deg: 210 },
    ],
  },
  warnings: ["waves are shown for reference only: the plan does not use them"],
};

it("reads the start hour by itself and posts a start, not a wind (SCRUM-891)", async () => {
  const { posted } = mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: CONDITIONS } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();
  // No control takes a wind or current number, and no button asks for one.
  expect(screen.queryByTestId("fetch-conditions")).toBeNull();
  expect(screen.queryByLabelText(/wind, kn/i)).toBeNull();
  expect(screen.queryByLabelText(/current, kn/i)).toBeNull();

  // The card still says what that hour holds, without being asked.
  await waitFor(() =>
    expect(screen.getByTestId("conditions-provenance")).toHaveTextContent(/NOAA HRRR/),
  );

  fireEvent.click(screen.getByTestId("plan-leg"));
  await screen.findByTestId("schedule");

  const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
  const body = plan?.body as Record<string, unknown>;
  expect(body.starts_at).toBeTruthy();
  expect(body).not.toHaveProperty("conditions");
  expect(body).not.toHaveProperty("conditions_source");
  expect(body).not.toHaveProperty("conditions_series");
});

it("asks for the model the crew chose, and the plan records the choice", async () => {
  const asked: string[] = [];
  const { posted } = mockApi((method, url) => {
    if (url === "/api/v1/forecast-models") return { body: MODELS };
    if (url.startsWith("/api/v1/conditions")) {
      asked.push(url);
      return { body: CONDITIONS };
    }
    return ROUTES(method, url, null);
  });
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();
  const select = await screen.findByLabelText(/forecast model/i);
  await waitFor(() => expect(within(select).getAllByRole("option")).toHaveLength(3));

  fireEvent.change(select, { target: { value: "ncep_gfs_seamless" } });
  await waitFor(() =>
    expect(asked.some((url) => url.includes("model=ncep_gfs_seamless"))).toBe(true),
  );
  // What the chosen model covers is on the form, not only in its name.
  expect(screen.getByTestId("forecast-model-detail")).toHaveTextContent(/global/);
  expect(screen.getByTestId("forecast-model-detail")).toHaveTextContent(/every 6 h/);

  fireEvent.click(screen.getByTestId("plan-leg"));
  await screen.findByTestId("schedule");
  const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
  const body = plan?.body as { model?: string };
  expect(body.model).toBe("ncep_gfs_seamless");
});

it("says a failed reading inside the start card, not only at the top of the modal", async () => {
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions")
      ? { status: 502, body: { detail: "Open-Meteo answered 502; try again in a minute." } }
      : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  // The Start card owns the refusal: one alert, inside it, where the crew is looking. The chart's
  // own readout carries the same refusal beside its own values (SCRUM-738), so the count is the
  // card's, not the page's.
  const form = screen.getByTestId("start-card");
  expect(await within(form).findByRole("alert")).toHaveTextContent(/try again in a minute/);
  expect(within(form).getAllByRole("alert")).toHaveLength(1);
});

it("reports the live weather facts from the fetched conditions report (SCRUM-1496)", async () => {
  mockApi((method, url, body) => ROUTES(method, url, body));
  render(<FactsProbe />);

  await drawSampleCourse();

  await waitFor(() =>
    expect(screen.getByTestId("facts-probe")).toHaveTextContent(
      /^Wind model: NOAA HRRR \(3 km\) via Open-Meteo · Last update: Not available · Retrieved: /,
    ),
  );
});

it("shows the tide and the reference-only waves from the fetched report", async () => {
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: CONDITIONS } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  expect(within(panel).getByTestId("tide")).toHaveTextContent(/friday harbor/i);
  expect(within(panel).getByTestId("tide")).toHaveTextContent("1.23 m");
  expect(within(panel).getByTestId("waves")).toHaveTextContent(/reference only/i);
  expect(within(panel).getByTestId("waves")).toHaveTextContent("0.60 m");
  expect(within(panel).getByTestId("waves")).toHaveTextContent(/does not use them/i);
});

it("names the source and the reading's time, live and recorded (SCRUM-1018)", async () => {
  const live = {
    ...CONDITIONS,
    wind: { ...CONDITIONS.wind, mode: "forecast", source: "NOAA HRRR (3 km) via Open-Meteo" },
  };
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: live } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  const source = within(panel).getByTestId("conditions-source");
  expect(source).toHaveTextContent(/^Live forecast/);
  expect(source).toHaveTextContent("NOAA HRRR (3 km) via Open-Meteo");
  expect(source).toHaveTextContent(/read \d\d:\d\d/);
  expect(source).toHaveTextContent(/h old/);
});

it("names the recorded fixtures and their reading time (SCRUM-1018)", async () => {
  const recorded = {
    ...CONDITIONS,
    wind: { ...CONDITIONS.wind, source: "recorded weekend, 2026-11-07" },
  };
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: recorded } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  const source = within(panel).getByTestId("conditions-source");
  expect(source).toHaveTextContent(/^Recorded reading/);
  expect(source).toHaveTextContent("recorded weekend, 2026-11-07");
  expect(source).toHaveTextContent(/read \d\d:\d\d/);
});

it("names the model's data date on the plan's conditions (SCRUM-1106)", async () => {
  const dated = {
    ...CONDITIONS,
    wind: { ...CONDITIONS.wind, model_run_at: "2026-12-05T18:00:00Z" },
  };
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: dated } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  expect(within(panel).getByTestId("conditions-source")).toHaveTextContent(/^.*Data date/);
  expect(within(panel).getByTestId("conditions-source")).not.toHaveTextContent(/no data date/);
});

it("says the model gives no data date when it publishes none (SCRUM-1106)", async () => {
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: CONDITIONS } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  expect(within(panel).getByTestId("conditions-source")).toHaveTextContent(
    /The model gives no data date/,
  );
});

it("shows only the Race form before a race exists (SCRUM-1018, SCRUM-1364)", async () => {
  // No event yet, so only the Race section shows; the conditions note waits inside Start.
  mockApi((method, url) =>
    url === "/api/v1/events" ? { body: [] } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  expect(await screen.findByTestId("section-race")).toHaveAttribute("data-open", "true");
  expect(screen.queryByTestId("section-courses")).toBeNull();
  expect(screen.queryByTestId("section-boat")).toBeNull();
  expect(screen.queryByTestId("section-start")).toBeNull();
  expect(screen.queryByTestId("conditions-when")).toBeNull();
  expect(screen.queryByTestId("tide-waves")).toBeNull();
});

it("leaves the series to the API, and sends the price of every hour with the start", async () => {
  const { posted } = mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: CONDITIONS } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();
  await waitFor(() =>
    expect(screen.getByTestId("conditions-provenance")).toHaveTextContent(/NOAA HRRR/),
  );
  fireEvent.click(screen.getByTestId("plan-leg"));
  await screen.findByTestId("schedule");

  const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
  const body = plan?.body as Record<string, unknown>;
  expect(body).toHaveProperty("starts_at");
  expect(body).not.toHaveProperty("conditions_series");
  expect(body).not.toHaveProperty("conditions_source");
});

it("shows why there are no waves when the grid cell is land", async () => {
  const noWaves = {
    ...CONDITIONS,
    tide: null,
    waves: null,
    warnings: [
      "waves are not shown: the 0.25° wave model reports 0 m at every hour here — that is a land cell with no sea point, not calm water",
    ],
  };
  mockApi((method, url) =>
    url.startsWith("/api/v1/conditions") ? { body: noWaves } : ROUTES(method, url, null),
  );
  render(<RunPage planningOpen drawerOpen />);

  await drawSampleCourse();

  const panel = await screen.findByTestId("tide-waves");
  expect(within(panel).getByTestId("tide")).toHaveTextContent(/no tide series/i);
  expect(within(panel).getByTestId("waves")).toHaveTextContent(/no wave series/i);
  expect(within(panel).getByTestId("waves")).toHaveTextContent(/land cell/i);
});

  // "Will not plan a course with one mark" has no DOM path any more: an import needs two marks
  // (gpx.ts) and deleting down to one is the map's modal (SCRUM-819), which jsdom cannot drive. The
  // guard itself is checked in the browser pass (`docs/manual-checks.md`).

  // The SI/NOR flow that lived in this modal was removed in SCRUM-1344.

  it("stores an uploaded GPX as a course and plans with it, rather than storing a copy", async () => {
    const gpx = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">',
      '<wpt lat="47.2805" lon="-122.4415"><name>Start</name>',
      "<desc>leave the signal boat to port</desc></wpt>",
      '<wpt lat="47.3098" lon="-122.3872"><name>Finish</name></wpt>',
      "</gpx>",
    ].join("");
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByLabelText("Upload GPX");
    fireEvent.change(screen.getByLabelText("Upload GPX"), {
      target: { files: [new File([gpx], "round-whidbey.gpx", { type: "application/gpx+xml" })] },
    });

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/courses")).toBe(true),
    );
    const stored = posted.find((call) => call.url === "/api/v1/legs/5/courses")?.body as {
      source_quote: string;
      marks: { name: string; note: string | null }[];
    };
    expect("kind" in stored).toBe(false);
    expect(stored.source_quote).toBe("Imported from round-whidbey.gpx");
    expect(stored.marks.map((mark) => mark.name)).toEqual(["Start", "Finish"]);
    // The file's note is stored with its mark, and a mark with no note sends null (SCRUM-758).
    expect(stored.marks.map((mark) => mark.note)).toEqual(["leave the signal boat to port", null]);

    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));
    await screen.findByTestId("schedule");

    const plan = posted.filter((call) => call.url === "/api/v1/legs/5/plans").at(-1)?.body as {
      course_id: number;
    };
    expect(plan.course_id).toBe(11);
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/courses")).toHaveLength(1);
  });

  it("keeps the edits on Done and puts them back on Cancel", async () => {
    mockApi(ROUTES);
    render(<ModalHarness />);

    // A mark is added and removed on the chart now, which jsdom cannot drive, so the edit here is a
    // file: the modal's own way to change the course (SCRUM-892).
    const importGpx = (marks: string, name: string) => {
      const gpx = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">',
        marks,
        "</gpx>",
      ].join("");
      fireEvent.change(screen.getByLabelText("Upload GPX"), {
        target: { files: [new File([gpx], name, { type: "application/gpx+xml" })] },
      });
    };
    const two =
      '<wpt lat="47.2805" lon="-122.4415"><name>Start</name></wpt>' +
      '<wpt lat="47.3098" lon="-122.3872"><name>Finish</name></wpt>';

    await drawSampleCourse();
    importGpx(two, "two-marks.gpx");
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));
    await waitFor(() =>
      expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart"),
    );

    // Done leaves with the edit, as the × always has.
    fireEvent.click(screen.getByTestId("done-planning"));
    fireEvent.click(screen.getByRole("button", { name: "open planning" }));
    await openSection("courses");
    expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart");

    // Cancel puts back what the modal was opened with.
    importGpx(`${two}<wpt lat="47.3111" lon="-122.39"><name>Buoy</name></wpt>`, "three.gpx");
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));
    await waitFor(() =>
      expect(screen.getByTestId("chart-course")).toHaveTextContent("3 marks on the chart"),
    );
    fireEvent.click(screen.getByTestId("cancel-planning"));
    fireEvent.click(screen.getByRole("button", { name: "open planning" }));
    await openSection("courses");
    expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart");
  });
});

  // SCRUM-788: the file on disk is usually the file that was imported last time.
  describe("importing a course the leg already holds", () => {
    const read = parseCourseGpx(roundWhidbey);
    const STORED = {
      id: 11,
      leg_id: 5,
      version: 1,
      source_quote: "Imported from round-whidbey-2026-navionics-rte.gpx",
      created_at: "2026-12-04T09:15:00Z",
      marks: read.waypoints.map((waypoint, position) => ({
        ...waypoint,
        id: position + 1,
        position,
        rounding: null,
        source_quote: null,
      })),
    };

    const withStored: Handler = (method, url, body) => {
      if (method === "GET" && url === "/api/v1/legs/5/courses") {
        return { body: [STORED] };
      }
      return ROUTES(method, url, body);
    };

    const file = () =>
      new File([roundWhidbey], "round-whidbey-2026-navionics-rte.gpx", {
        type: "application/gpx+xml",
      });

    const pick = async () => {
      await screen.findByLabelText("Upload GPX");
      fireEvent.change(screen.getByLabelText("Upload GPX"), {
        target: { files: [file()] },
      });
    };

    const storedPosts = (posted: { url: string; body: unknown }[]) =>
      posted.filter((call) => call.url === "/api/v1/legs/5/courses");

    it("asks first, and Use the stored course stores nothing", async () => {
      const { posted } = mockApi(withStored);
      render(<RunPage planningOpen drawerOpen />);

      await pick();
      const question = await screen.findByLabelText("This course is already stored");
      expect(question.textContent).toContain("20 marks · v1");

      // Nothing was written while the question was open.
      expect(storedPosts(posted)).toHaveLength(0);

      fireEvent.click(screen.getByRole("button", { name: "Use the stored course" }));

      await waitFor(() =>
        expect(screen.queryByLabelText("This course is already stored")).toBeNull(),
      );
      expect(storedPosts(posted)).toHaveLength(0);
      // The stored course is the course on screen, all twenty marks of it.
      expect(screen.getByTestId("chart-course")).toHaveTextContent("20 marks on the chart");
    });

    it("drops the question when the stored course is deleted (SCRUM-846)", async () => {
      mockApi(withStored);
      render(<RunPage planningOpen drawerOpen />);

      await pick();
      await screen.findByLabelText("This course is already stored");

      // The list is redrawn when the stored courses arrive, so the row is waited for rather than
      // read: a `getByRole` here found no Delete button about one run in three (SCRUM-929).
      const library = screen.getByLabelText("Available courses");
      fireEvent.click(await within(library).findByRole("button", { name: "Delete" }));
      fireEvent.click(await screen.findByRole("button", { name: "Delete it" }));

      // The course the question named is gone, so the question goes with it: importing the same
      // file now stores it instead of asking about a course nobody holds.
      await waitFor(() =>
        expect(screen.queryByLabelText("This course is already stored")).toBeNull(),
      );
    });

    it("stores the file once when the crew says to import it again", async () => {
      const { posted } = mockApi(withStored);
      render(<RunPage planningOpen drawerOpen />);

      await pick();
      await screen.findByLabelText("This course is already stored");
      fireEvent.click(screen.getByRole("button", { name: "Upload it again" }));

      await waitFor(() => expect(storedPosts(posted)).toHaveLength(1));
      const body = storedPosts(posted)[0]?.body as { marks: unknown[] };
      expect("kind" in body).toBe(false);
      expect(body.marks).toHaveLength(20);
    });

    it("never asks for a file the leg does not hold", async () => {
      const { posted } = mockApi(ROUTES);
      render(<RunPage planningOpen drawerOpen />);

      await pick();
      await waitFor(() => expect(storedPosts(posted)).toHaveLength(1));
      expect(screen.queryByLabelText("This course is already stored")).toBeNull();
    });
  });

  // SCRUM-738: the chart reads the conditions where it is looking, with no leg planned.
  describe("the chart's conditions readout", () => {
    it("shows wind, current, waves and tide before any leg is planned", async () => {
      mockApi(ROUTES);
      // The recorded weekend's 10:00 report, read under the hour the time bar names.
      render(<RunPage planningOpen drawerOpen shownAt="2026-11-07T10:00:00.000Z" />);

      // A course is what the readout reads: without one the page shows no conditions (SCRUM-906).
      await drawSampleCourse();
      const readout = await screen.findByTestId("chart-readout");
      expect(within(readout).getByTestId("readout-place")).toHaveTextContent(/start mark/i);
      expect(await within(readout).findByTestId("readout-wind")).toHaveTextContent(
        "15.4 kn from 212°",
      );
      expect(within(readout).getByTestId("readout-current")).toHaveTextContent(
        "0.82 kn setting 020°",
      );
      // The source lines open from the i button beside the hour (SCRUM-1288).
      fireEvent.click(within(readout).getByTestId("readout-info"));
      expect(within(readout).getByTestId("readout-wind-source")).toHaveTextContent(
        /NOAA HRRR .* archived, 3 km .* 0 h old/,
      );
      expect(within(readout).getByTestId("readout-current-source")).toHaveTextContent(/prediction/);
      expect(within(readout).getByTestId("readout-waves")).toHaveTextContent("0.60 m ref. only");
      expect(within(readout).getByTestId("readout-tide")).toHaveTextContent(
        "1.23 m at Friday Harbor (MLLW)",
      );
      expect(within(readout).getByTestId("readout-waves-note")).toHaveTextContent(
        /reference only/i,
      );
    });

    it("asks for the hour the shell's time bar names, over a six-hour window", async () => {
      const { fetchMock } = mockApi(ROUTES);
      render(<RunPage planningOpen drawerOpen shownAt="2026-11-08T12:00:00.000Z" />);

      await drawSampleCourse();
      const readout = await screen.findByTestId("chart-readout");
      expect(await within(readout).findByTestId("readout-wind")).toBeInTheDocument();
      const asked = fetchMock.mock.calls
        .map(([input]) => String(input))
        .filter((url) => url.startsWith("/api/v1/conditions"));
      expect(asked.at(-1)).toContain("start=2026-11-08T12%3A00%3A00.000Z");
      expect(asked.at(-1)).toContain("end=2026-11-08T18%3A00%3A00.000Z");
    });

    it("reads the start mark once a course is drawn, not the centre", async () => {
      const { fetchMock } = mockApi(ROUTES);
      render(<RunPage planningOpen />);

      await drawSampleCourse();
      const first = sampleCourse()[0];
      if (first === undefined) {
        throw new Error("the sample course must have a first mark");
      }

      await waitFor(() => {
        const last = fetchMock.mock.calls
          .map(([input]) => String(input))
          .filter((url) => url.startsWith("/api/v1/conditions"))
          .at(-1);
        expect(last).toContain(`latitude=${first.latitude}`);
        expect(last).toContain(`longitude=${first.longitude}`);
      });
      const readout = screen.getByTestId("chart-readout");
      await waitFor(() =>
        expect(within(readout).getByTestId("readout-place")).toHaveTextContent(/start mark/i),
      );
    });

    it("says why the conditions could not be read, and asks again on Try again", async () => {
      let recovered = false;
      const { fetchMock } = mockApi((method, url) => {
        if (url.startsWith("/api/v1/conditions")) {
          return recovered
            ? { body: RECORDED_CONDITIONS }
            : { status: 503, body: { detail: "Open-Meteo is out of quota for today." } };
        }
        return ROUTES(method, url, null);
      });
      render(<RunPage planningOpen drawerOpen shownAt="2026-11-07T10:00:00.000Z" />);

      await drawSampleCourse();
      const readout = await screen.findByTestId("chart-readout");
      expect(await within(readout).findByRole("alert")).toHaveTextContent(/out of quota/i);
      expect(within(readout).queryByTestId("readout-wind")).toBeNull();

      const asked = () =>
        fetchMock.mock.calls
          .map(([input]) => String(input))
          .filter((url) => url.startsWith("/api/v1/conditions"));
      const before = asked().length;
      recovered = true;
      fireEvent.click(within(readout).getByTestId("readout-retry"));
      expect(await within(readout).findByTestId("readout-wind")).toHaveTextContent(
        "15.4 kn from 212°",
      );
      expect(asked()).toHaveLength(before + 1);
    });
  });

describe("a stored boat, edited and removed (SCRUM-966)", () => {
  it("adds a second boat of the same class from the card after a save", async () => {
    let boats = [BOAT];
    const { fetchMock } = mockApi((method, url, body) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: boats };
      if (url === "/api/v1/boats" && method === "POST") {
        const selkie = {
          id: 2,
          name: "Selkie",
          type: "J/120",
          loa_m: 12.09,
          beam_m: 3.65,
          draft_m: 2.13,
          created_at: "2026-12-10T10:00:00Z",
        };
        boats = [...boats, selkie];
        return { status: 201, body: selkie };
      }
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Selkie" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    // The new boat is in the list, and the card's own Add boat opens the form again.
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Boat" })).toHaveValue("J/120 - Selkie"),
    );
    fireEvent.click(screen.getByTestId("show-boat-form"));
    expect(await screen.findByTestId("new-boat-form")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });

  it("edits the chosen boat and the row follows the edit", async () => {
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: [BOAT] };
      if (url === "/api/v1/boats/1" && method === "PATCH") {
        return {
          body: {
            id: 1,
            name: "Margaret III",
            type: "J/120",
            loa_m: 12.09,
            beam_m: 3.65,
            draft_m: 2.13,
            created_at: "2026-12-01T10:00:00Z",
          },
        };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("edit-boat"));
    const form = await screen.findByTestId("edit-boat-form");
    // The form opens on the chosen boat's own name, so a correction starts from the truth.
    expect(within(form).getByLabelText("Name")).toHaveValue("J/120");
    fireEvent.change(within(form).getByLabelText("Name"), { target: { value: "Margaret III" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Boat" })).toHaveValue("J/120 - Margaret III"),
    );
    expect(screen.queryByTestId("edit-boat-form")).toBeNull();
  });

  it("sends a new boat's sail inventory as the crew typed it", async () => {
    const sent: unknown[] = [];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: [BOAT] };
      if (url === "/api/v1/boats" && method === "POST") {
        sent.push(body);
        return {
          status: 201,
          body: {
            id: 2,
            name: "Selkie",
            type: "J/120",
            loa_m: 12.09,
            beam_m: 3.65,
            draft_m: 2.13,
            created_at: "2026-12-10T10:00:00Z",
            sails: [
              { id: 1, name: "Mainsail", position: 0 },
              { id: 2, name: "J1", position: 1 },
              { id: 3, name: "J2", position: 2 },
              { id: 4, name: "Spinnaker medium", position: 3 },
            ],
          },
        };
      }
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Selkie" } });
    fireEvent.change(screen.getByTestId("boat-sails"), {
      target: { value: "Mainsail, J1, J2, Spinnaker medium" },
    });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toMatchObject({
      name: "Selkie",
      sails: ["Mainsail", "J1", "J2", "Spinnaker medium"],
    });
  });

  it("opens on the stored inventory and sends the change", async () => {
    const stored = {
      ...BOAT,
      type: "J/120",
      loa_m: 12.09,
      beam_m: 3.65,
      draft_m: 2.13,
      sails: [
        { id: 1, name: "Mainsail", position: 0 },
        { id: 2, name: "J1", position: 1 },
      ],
    };
    const sent: unknown[] = [];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: [stored] };
      if (url === "/api/v1/boats/1" && method === "PATCH") {
        sent.push(body);
        return { body: { ...stored, sails: stored.sails } };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("edit-boat"));
    const form = await screen.findByTestId("edit-boat-form");
    expect(within(form).getByTestId("boat-sails")).toHaveValue("Mainsail, J1");
    fireEvent.change(within(form).getByTestId("boat-sails"), {
      target: { value: "Mainsail, J1, J3" },
    });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toMatchObject({ sails: ["Mainsail", "J1", "J3"] });
  });

  it("suggests the table's sail names, and names a typed one the plan cannot choose (SCRUM-1030)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const field = screen.getByTestId("boat-sails");
    fireEvent.change(field, { target: { value: "Mainsail, J1" } });
    // The page lists the eight sails the crossover table holds, whatever the field holds
    // (SCRUM-1097): a browser's own suggestion list hid them once a name was typed.
    const offered = [...screen.getByTestId("sail-name-list").querySelectorAll("option")].map(
      (option) => (option as HTMLOptionElement).value,
    );
    expect(offered).toEqual([
      "Mainsail",
      "Genoa 1",
      "Genoa 2",
      "Genoa 3",
      "Genoa 4",
      "Spinnaker light",
      "Spinnaker medium",
      "Spinnaker heavy",
    ]);

    const note = await screen.findByTestId("sail-name-note");
    expect(note).toHaveTextContent("cannot choose J1");
    expect(note).toHaveTextContent(
      "It can choose Mainsail, Genoa 1, Genoa 2, Genoa 3, Genoa 4, Spinnaker light, Spinnaker medium, Spinnaker heavy.",
    );

    // One press takes the nearest name; the crew's own word is only replaced when they say so.
    fireEvent.click(screen.getByTestId("use-sail-J1"));
    expect(screen.getByTestId("boat-sails")).toHaveValue("Mainsail, Genoa 1");
    expect(screen.queryByTestId("sail-name-note")).toBeNull();
  });

  it("adds a sail from the plan's list, and never twice (SCRUM-1097)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    expect(screen.getByTestId("boat-sails")).toHaveValue("");
    fireEvent.change(screen.getByTestId("sail-name-list"), { target: { value: "Genoa 1" } });
    fireEvent.click(screen.getByTestId("add-sail"));
    expect(screen.getByTestId("boat-sails")).toHaveValue("Genoa 1");

    // The same name does not enter the list twice, and the page says why the button is off.
    expect(screen.getByTestId("add-sail")).toBeDisabled();
    expect(screen.getByText("The inventory already holds it.")).toBeInTheDocument();
  });

  it("asks before it deletes, and the question says saved plans keep their numbers", async () => {
    const calls: string[] = [];
    const { fetchMock } = mockApi((method, url, body) => {
      calls.push(`${method} ${url}`);
      if (url === "/api/v1/boats" && method === "GET") return { body: [BOAT] };
      if (url === "/api/v1/boats/1" && method === "DELETE") return { status: 204 };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);
    await openSection("boat");

    fireEvent.click(await screen.findByTestId("delete-boat"));
    const question = screen.getByRole("group", { name: "Delete the boat" });
    expect(question).toHaveTextContent("A saved plan keeps its own numbers.");
    // Nothing is removed until the crew answers.
    expect(calls).not.toContain("DELETE /api/v1/boats/1");

    fireEvent.click(screen.getByTestId("confirm-delete-boat"));
    await waitFor(() => expect(calls).toContain("DELETE /api/v1/boats/1"));
    // The store is empty now, so the card offers the form that makes the first boat.
    expect(await screen.findByTestId("new-boat-form")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });
});

describe("Plan Setup folds (SCRUM-1364)", () => {
  it("opens only Race with the race sentence when no race exists, then opens Available courses", async () => {
    const created = {
      id: 4,
      name: "Puget Sound race",
      starts_on: "2026-12-19",
      time_zone: "America/Los_Angeles",
      legs: [{ id: 5, number: 1, name: "Day one" }],
    };
    let saved = false;
    mockApi((method, url, body) => {
      if (url === "/api/v1/events" && method === "GET") return { body: saved ? [created] : [] };
      if (url === "/api/v1/events" && method === "POST") {
        saved = true;
        return { status: 201, body: created };
      }
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    const race = await screen.findByTestId("section-race");
    expect(race).toHaveAttribute("data-open", "true");
    expect(screen.queryByTestId("section-courses")).toBeNull();
    expect(screen.queryByTestId("section-boat")).toBeNull();
    expect(screen.queryByTestId("section-start")).toBeNull();
    expect(screen.getByTestId("tick-race")).toHaveTextContent(
      "Race is needed to plan the course. Please save the race.",
    );
    expect(screen.queryByTestId("plan-leg")).toBeNull();
    expect(screen.getByRole("textbox", { name: "Race" })).toBeInTheDocument();
    expect(screen.getByLabelText("Date")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Leg" })).toBeInTheDocument();
    expect(screen.getByTestId("create-race")).toHaveTextContent("Save the race");

    fireEvent.change(screen.getByRole("textbox", { name: "Race" }), {
      target: { value: "Puget Sound race" },
    });
    fireEvent.change(screen.getByLabelText("Date"), { target: { value: "2026-12-19" } });
    fireEvent.click(screen.getByTestId("create-race"));

    expect(await screen.findByTestId("section-courses")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("section-race")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-race-summary")).toHaveTextContent(
      "Puget Sound race · 12/19/2026 · Day one",
    );
    expect(await screen.findByTestId("no-courses")).toHaveTextContent(
      "No courses saved for Puget Sound race. Please upload a course GPX file or create a course using the map.",
    );
    expect(screen.queryByTestId("section-courses-close")).toBeNull();
    expect(screen.getByLabelText("Upload GPX")).toBeInTheDocument();
  });

  it("opens the first missing piece on arrival, shows summaries, and lets ticks open sections", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    expect(await screen.findByTestId("section-courses")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("section-race")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-race-summary")).toHaveTextContent(
      /^Puget Sound race · \d{1,2}\/\d{1,2}\/\d{4} · Day one$/,
    );
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-boat-summary")).toHaveTextContent(
      "J/120 - J/120 · J/120 · class seed",
    );
    expect(screen.getByTestId("section-start")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-start-summary")).toHaveTextContent(
      /^\d{1,2}\/\d{1,2}\/\d{4} 10:00 · Automatic$/,
    );
    expect(await screen.findByTestId("no-courses")).toHaveTextContent(
      "No courses saved for Puget Sound race. Please upload a course GPX file or create a course using the map.",
    );

    // A tick opens its section while the others stay as they are: more than one may be open.
    fireEvent.click(screen.getByTestId("open-boat"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("section-courses")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("boat-fold-boats")).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByTestId("section-boat-close"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "false");
    // A click on the folded row expands it too.
    fireEvent.click(screen.getByTestId("section-boat"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "true");

    fireEvent.click(screen.getByTestId("open-start"));
    expect(screen.getByTestId("section-start")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("section-courses")).toHaveAttribute("data-open", "true");
  });

  it("opens the missing boat tick and shows the no-polar message in Boats and the bar", async () => {
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [{ ...BOAT, type: "Olson 25" }] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<RunPage planningOpen drawerOpen />);

    expect(await screen.findByTestId("section-boat")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-boat-summary")).toHaveTextContent(
      "Olson 25 - J/120 · Olson 25 · no polar",
    );
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("tick-boat")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );

    fireEvent.click(screen.getByTestId("open-boat"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "true");
    // A boat of a type with no polar still shows in the selector.
    expect((await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement).toHaveValue(
      "Olson 25 - J/120",
    );
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      "Boat needs polar to plan course. Please assign a polar.",
    );
  });

  it("folds a chosen stored course to its line and caps the open list", async () => {
    const stored = {
      id: 11,
      leg_id: 5,
      version: 1,
      source_quote: "Course A",
      created_at: "2026-12-07T10:00:00Z",
      marks: [
        { id: 110, name: "Start", latitude: 47.28, longitude: -122.44, position: 0, rounding: null },
        { id: 111, name: "Finish", latitude: 47.31, longitude: -122.51, position: 1, rounding: null },
      ],
    };
    mockApi((method, url, body) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored] }
        : ROUTES(method, url, body),
    );
    render(<RunPage planningOpen drawerOpen />);

    const list = await screen.findByTestId("course-list");
    expect(list).toHaveClass("max-h-[15rem]", "overflow-y-auto");
    fireEvent.click(screen.getByTestId("select-11"));
    await waitFor(() =>
      expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart"),
    );

    fireEvent.click(screen.getByTestId("section-courses-close"));
    expect(screen.getByTestId("section-courses")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-courses-summary")).toHaveTextContent(
      /^Course A · 2 marks · .* nm$/,
    );
    fireEvent.click(screen.getByTestId("section-courses-change"));
    expect(screen.getByTestId("section-courses")).toHaveAttribute("data-open", "true");
  });

  it("scrolls an opened section into view and moves focus to its first field (SCRUM-1512)", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    // The section open on arrival does not take the focus; the modal heading keeps it.
    expect(await screen.findByTestId("section-courses")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("planning-heading")).toHaveFocus();

    // The tick opens Boat and polar with the focus on the boat field, not on a button.
    fireEvent.click(screen.getByTestId("open-boat"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "true");
    expect(screen.getByRole("combobox", { name: "Boat" })).toHaveFocus();

    // Close folds the section and puts the focus on its Change button.
    fireEvent.click(screen.getByTestId("section-boat-close"));
    expect(screen.getByTestId("section-boat")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-boat-change")).toHaveFocus();

    // Start is opened with Boat and polar open above it: the focus goes to the Start date field
    // (not the Forecast model list that comes before it) and the header scrolls into view.
    fireEvent.click(screen.getByTestId("open-boat"));
    const body = screen.getByTestId("planning-body");
    body.scrollTop = 120;
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (
      this: Element,
    ) {
      const start = screen.getByTestId("section-start");
      const top = this === start || start.contains(this) ? 420 : 60;
      return { top, bottom: top + 40, left: 0, right: 0, width: 0, height: 40, x: 0, y: top, toJSON: () => ({}) } as DOMRect;
    });
    fireEvent.click(screen.getByTestId("section-start-change"));
    const start = screen.getByTestId("section-start");
    expect(within(start).getByLabelText("Start date")).toHaveFocus();
    expect(within(start).getByTestId("forecast-model")).not.toHaveFocus();
    expect(body.scrollTop).toBe(480);

    fireEvent.click(screen.getByTestId("section-start-close"));
    expect(screen.getByTestId("section-start-change")).toHaveFocus();
  });

  it("keeps conditions in Start without the route toggle, and folds to No start time set", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    expect(await screen.findByTestId("section-start")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("section-start-summary")).toHaveTextContent(
      /^\d{1,2}\/\d{1,2}\/\d{4} 10:00 · Automatic$/,
    );
    expect(document.querySelector('[data-testid="section-conditions"]')).toBeNull();

    fireEvent.click(screen.getByTestId("open-start"));
    const start = screen.getByTestId("section-start");
    expect(within(start).getByTestId("forecast-model")).toBeInTheDocument();
    expect(within(start).getByLabelText("Start date")).toBeInTheDocument();
    expect(within(start).getByLabelText("Start time")).toBeInTheDocument();
    expect(within(start).queryByTestId("route-leg")).toBeNull();
    expect(within(start).getByTestId("conditions-when")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Conditions" })).toBeNull();

    fireEvent.change(within(start).getByLabelText("Start time"), { target: { value: "" } });
    expect(screen.getByTestId("tick-start")).toHaveAttribute("data-set", "false");
    fireEvent.click(screen.getByTestId("section-start-close"));
    expect(screen.getByTestId("section-start-summary")).toHaveTextContent("No start time set");
  });
});
