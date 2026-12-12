import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Plan } from "./api";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import roundWhidbey from "./fixtures/gpx/round-whidbey-2026-navionics-rte.gpx?raw";
import { parseCourseGpx } from "./gpx";
import { printFileName } from "./printing";
import { RunPage } from "./RunPage";
import { sampleCourse } from "./waypoints";

import {
  BOAT,
  MARGARET,
  MODELS,
  PLAN,
  POLAR,
  RACE,
  ROUTES,
  VALIDATION,
  type Handler,
  mockApi,
} from "./runTestKit";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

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
  await screen.findByLabelText("Import a GPX course");
  const marks = sampleCourse()
    .map(
      (mark) =>
        `<wpt lat="${mark.latitude}" lon="${mark.longitude}"><name>${mark.name}</name></wpt>`,
    )
    .join("");
  const gpx = `<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">${marks}</gpx>`;
  fireEvent.change(screen.getByLabelText("Import a GPX course"), {
    target: { files: [new File([gpx], "sample-course.gpx", { type: "application/gpx+xml" })] },
  });
  await waitFor(() =>
    expect(screen.getByTestId("chart-course")).toHaveTextContent(
      `${sampleCourse().length} marks on the chart`,
    ),
  );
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
  it("routes the leg only when the box is ticked, and the same body is exported", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    const first = posted.find((call) => call.url === "/api/v1/legs/5/plans")?.body as
      | Record<string, unknown>
      | undefined;
    expect(first).not.toHaveProperty("route");

    fireEvent.click(screen.getByTestId("route-leg"));
    fireEvent.click(screen.getByRole("button", { name: /plan the route/i }));
    await screen.findByTestId("schedule");

    const plans = posted.filter((call) => call.url === "/api/v1/legs/5/plans");
    expect((plans[plans.length - 1]?.body as Record<string, unknown>).route).toBe(true);
    expect((screen.getByTestId("route-leg") as HTMLInputElement).checked).toBe(true);
  });

  it("plans a three-mark course into a schedule with a sail per leg", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    const schedule = await drawAndPlan();

    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("Spinnaker light");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("Genoa 2");
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("WP01");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("WP03");
    // Each leg shows the wind direction and current it was actually sampled on.
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("205°");
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("0.58 kn");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("212°");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("0.82 kn");
  });

  it("offers the sail-change toggle only while the plan names a change", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    // No plan, no change, no box: a toggle that would draw nothing is not offered (SCRUM-840).
    expect(screen.queryByTestId("toggle-sail-changes")).toBeNull();

    await drawAndPlan();

    const toggle = screen.getByTestId("toggle-sail-changes") as HTMLInputElement;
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

    fireEvent.change(slider, { target: { value: "60" } });
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Spinnaker light");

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
    // The event landed before the listener could have been added after print(): the copy still left.
    expect(screen.queryByTestId("print-plan-view")).toBeNull();

    fireEvent.click(screen.getByTestId("print-plan"));

    expect(print).toHaveBeenCalledTimes(2);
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
                kind: "verified",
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

  it("checks the route before it plans, and stops on what the check found (SCRUM-906)", async () => {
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
    // The refused route hands the crew the row to fix, selected (SCRUM-937).
    expect(within(panel).getByTestId("finding-0")).toHaveAttribute("aria-pressed", "true");

    // The check names the stored course and sends the marks that are drawn, in order.
    const check = posted.find((call) => call.url === "/api/v1/legs/5/validation");
    const body = check?.body as { course_id: number; positions: { latitude: number }[] };
    expect(body.course_id).toBe(11);
    expect(body.positions.map((position) => position.latitude)).toEqual(
      sampleCourse().map((mark) => mark.latitude),
    );
    // A route the check refuses is not planned: the findings are the answer for this press.
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/plans")).toHaveLength(0);
    expect(screen.queryByTestId("schedule")).toBeNull();
  });

  it("keeps the findings after a mark is added, and re-checks the edited course (SCRUM-885)", async () => {
    let stored = 0;
    const { posted } = mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/legs/5/courses") {
        stored += 1;
        return { status: 201, body: { id: 10 + stored, leg_id: 5, kind: "verified", marks: [] } };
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
    fireEvent.change(screen.getByLabelText("Import a GPX course"), {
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
      /at least two marks in Available courses/i,
    );
    // The start card names where the conditions come from (SCRUM-928).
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
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(/at least two marks/i);
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(/Choose the boat/i);

    await drawSampleCourse();
    expect(screen.getByTestId("tick-boat")).toHaveAttribute("data-set", "false");
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(
      /Choose the boat in Boat and polar/i,
    );
    expect(screen.queryByTestId("plan-blocked")).not.toHaveTextContent(/at least two marks/i);
    expect(screen.queryByTestId("plan-leg")).toBeNull();
  });

  it("clears the chosen course row and leaves its marks on the chart (SCRUM-949)", async () => {
    const stored = {
      id: 11,
      leg_id: 5,
      kind: "verified",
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

  it("draws the polar sets inside the boat card, and no introduction above the courses (SCRUM-955)", async () => {
    mockApi(ROUTES);
    render(
      <RunPage planningOpen drawerOpen>
        <span data-testid="polar-sentinel" />
      </RunPage>,
    );

    const card = await screen.findByRole("region", { name: /^boat$/i });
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

  it("posts the course as verified marks in drawn order, then plans it", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    const course = posted.find((call) => call.url === "/api/v1/legs/5/courses");
    const body = course?.body as { kind: string; marks: { name: string; position: number }[] };
    expect(body.kind).toBe("verified");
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
    expect(within(schedule).getByText(/7\.5 % speed gain/i)).toBeInTheDocument();
  });

  it("labels the numbers as illustrative and carries the polar's confidence", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();

    expect(screen.getByTestId("illustrative")).toBeInTheDocument();
    expect(screen.getByTestId("schedule-polar")).toHaveTextContent(/generic seed . not verified/i);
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
    fireEvent.click(screen.getByRole("button", { name: /download gpx/i }));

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
    fireEvent.click(screen.getByTestId("export-csv"));

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans.csv")).toBe(true),
    );
  });

  it("offers the printable plan only once a plan exists", async () => {
    mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByLabelText("Import a GPX course");
    expect(screen.queryByTestId("export-pdf")).not.toBeInTheDocument();

    await drawAndPlan();
    expect(screen.getByRole("button", { name: /printable plan \(pdf\)/i })).toBeEnabled();
  });

  it("posts the printable plan the same body that produced the schedule", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await drawAndPlan();
    fireEvent.click(screen.getByTestId("export-pdf"));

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
    fireEvent.change(screen.getByLabelText("Import a GPX course"), {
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

    // SCRUM-960 removed the seed; SCRUM-970 took out the button it left behind.
    expect(await screen.findByText(/upload its ORC or PHRF table/i)).toBeInTheDocument();
    expect(screen.queryByTestId("seed-polar-run")).toBeNull();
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
    const select = (await screen.findByTestId("select-boat")) as HTMLSelectElement;
    expect(screen.queryByTestId("plan-blocked")).toBeNull();

    fireEvent.change(select, { target: { value: "2" } });

    // The failure is on screen, not an unhandled rejection behind a disabled button.
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("the polar store is down"),
    );
    expect(screen.getByTestId("plan-blocked")).toHaveTextContent(/upload its ORC or PHRF table/i);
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

  // The SI/NOR flow that lived in this modal is out of it (SCRUM-892, note 8): the pane and its
  // tests stay in IntakePanel.test.tsx for the ticket that returns the feature.

  it("stores an uploaded GPX as a course and plans with it, rather than storing a copy", async () => {
    const gpx = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">',
      '<wpt lat="47.2805" lon="-122.4415"><name>Start</name></wpt>',
      '<wpt lat="47.3098" lon="-122.3872"><name>Finish</name></wpt>',
      "</gpx>",
    ].join("");
    const { posted } = mockApi(ROUTES);
    render(<RunPage planningOpen drawerOpen />);

    await screen.findByLabelText("Import a GPX course");
    fireEvent.change(screen.getByLabelText("Import a GPX course"), {
      target: { files: [new File([gpx], "round-whidbey.gpx", { type: "application/gpx+xml" })] },
    });

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/courses")).toBe(true),
    );
    const stored = posted.find((call) => call.url === "/api/v1/legs/5/courses")?.body as {
      kind: string;
      source_quote: string;
      marks: { name: string }[];
    };
    expect(stored.kind).toBe("verified");
    expect(stored.source_quote).toBe("Imported from round-whidbey.gpx");
    expect(stored.marks.map((mark) => mark.name)).toEqual(["Start", "Finish"]);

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
      fireEvent.change(screen.getByLabelText("Import a GPX course"), {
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
    expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart");

    // Cancel puts back what the modal was opened with.
    importGpx(`${two}<wpt lat="47.3111" lon="-122.39"><name>Buoy</name></wpt>`, "three.gpx");
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));
    await waitFor(() =>
      expect(screen.getByTestId("chart-course")).toHaveTextContent("3 marks on the chart"),
    );
    fireEvent.click(screen.getByTestId("cancel-planning"));
    fireEvent.click(screen.getByRole("button", { name: "open planning" }));
    expect(screen.getByTestId("chart-course")).toHaveTextContent("2 marks on the chart");
  });
});

  // SCRUM-788: the file on disk is usually the file that was imported last time.
  describe("importing a course the leg already holds", () => {
    const read = parseCourseGpx(roundWhidbey);
    const STORED = {
      id: 11,
      leg_id: 5,
      kind: "official",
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
      await screen.findByLabelText("Import a GPX course");
      fireEvent.change(screen.getByLabelText("Import a GPX course"), {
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
      expect(question.textContent).toContain("official course · 20 marks · v1");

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
      fireEvent.click(screen.getByRole("button", { name: "Import it again" }));

      await waitFor(() => expect(storedPosts(posted)).toHaveLength(1));
      const body = storedPosts(posted)[0]?.body as { marks: unknown[]; kind: string };
      expect(body.kind).toBe("verified");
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
      expect(within(readout).getByTestId("readout-wind-source")).toHaveTextContent(
        /NOAA HRRR .* archived, 3 km .* 0 h old/,
      );
      expect(within(readout).getByTestId("readout-current")).toHaveTextContent(
        "0.82 kn setting 020°",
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

