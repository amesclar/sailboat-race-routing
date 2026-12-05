import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Plan } from "./api";
import { RunPage } from "./RunPage";

const BOAT = { id: 1, name: "J/120" };
const POLAR = {
  id: 7,
  name: "J/120 generic",
  source: "class seed",
  confidence: "generic" as const,
  points: [{ twa_deg: 90, tws_knots: 12, speed_knots: 8.1 }],
};
const RACE = { id: 3, name: "Puget Sound race", legs: [{ id: 5, number: 1, name: "Day one" }] };

const PLAN: Plan = {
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

type Reply = { status?: number; body?: unknown };
type Handler = (method: string, url: string, body: unknown) => Reply;

/** Answer fetch from a route table, and keep the plan bodies the page posted. */
function mockApi(handler: Handler) {
  const posted: { url: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    const { status = 200, body: reply = null } = handler(init?.method ?? "GET", url, body);
    if (init?.method === "POST") {
      posted.push({ url, body });
    }
    return { ok: status < 400, status, json: async () => reply, blob: async () => new Blob() } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, posted };
}

const ROUTES: Handler = (method, url) => {
  if (url === "/api/v1/boats") return { body: [BOAT] };
  if (url === "/api/v1/events") return { body: [RACE] };
  if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
  if (method === "POST" && url === "/api/v1/legs/5/courses") {
    return { status: 201, body: { id: 11, leg_id: 5, kind: "verified", marks: [] } };
  }
  if (method === "POST" && url === "/api/v1/legs/5/plans") return { body: PLAN };
  return { status: 404, body: { detail: `no route for ${method} ${url}` } };
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function drawAndPlan() {
  fireEvent.click(await screen.findByTestId("sample-course"));
  fireEvent.click(screen.getByRole("button", { name: /plan the leg/i }));
  return screen.findByTestId("schedule");
}

describe("RunPage", () => {
  it("plans a three-mark course into a schedule with a sail per leg", async () => {
    mockApi(ROUTES);
    render(<RunPage />);

    const schedule = await drawAndPlan();

    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("Spinnaker light");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("Genoa 2");
    expect(within(schedule).getByTestId("leg-1")).toHaveTextContent("WP01");
    expect(within(schedule).getByTestId("leg-2")).toHaveTextContent("WP03");
  });

  it("posts the course as verified marks in drawn order, then plans it", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage />);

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
    render(<RunPage />);

    fireEvent.click(await screen.findByTestId("sample-course"));
    fireEvent.change(screen.getByLabelText(/sail-change margin/i), { target: { value: "7.5" } });
    fireEvent.click(screen.getByRole("button", { name: /plan the leg/i }));

    const schedule = await screen.findByTestId("schedule");
    const plan = posted.find((call) => call.url === "/api/v1/legs/5/plans");
    expect((plan?.body as { change_margin: number }).change_margin).toBeCloseTo(0.075, 6);
    expect(within(schedule).getByText(/7\.5 % speed gain/i)).toBeInTheDocument();
  });

  it("labels the numbers as illustrative and carries the polar's confidence", async () => {
    mockApi(ROUTES);
    render(<RunPage />);

    await drawAndPlan();

    expect(screen.getByTestId("illustrative")).toHaveTextContent(/hand-entered conditions/i);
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
    render(<RunPage />);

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
    render(<RunPage />);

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
    render(<RunPage />);

    await drawAndPlan();
    fireEvent.click(screen.getByTestId("export-csv"));

    await waitFor(() =>
      expect(posted.some((call) => call.url === "/api/v1/legs/5/plans.csv")).toBe(true),
    );
  });

  it("offers the printable plan only once a plan exists", async () => {
    mockApi(ROUTES);
    render(<RunPage />);

    await screen.findByTestId("sample-course");
    expect(screen.queryByTestId("export-pdf")).not.toBeInTheDocument();

    await drawAndPlan();
    expect(screen.getByRole("button", { name: /printable plan \(pdf\)/i })).toBeEnabled();
  });

  it("posts the printable plan the same body that produced the schedule", async () => {
    const { posted } = mockApi(ROUTES);
    render(<RunPage />);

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
    render(<RunPage />);

    fireEvent.click(await screen.findByTestId("sample-course"));
    fireEvent.click(screen.getByRole("button", { name: /plan the leg/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/shorter than a metre/i);
    expect(screen.queryByTestId("schedule")).not.toBeInTheDocument();
  });

  it("re-indexes the marks when one is deleted", async () => {
    mockApi(ROUTES);
    render(<RunPage />);

    fireEvent.click(await screen.findByTestId("sample-course"));
    fireEvent.click(screen.getByLabelText(/delete WP02/i));

    expect(screen.getByLabelText(/name of WP02/i)).toHaveValue("Finish");
    expect(screen.queryByLabelText(/name of WP03/i)).not.toBeInTheDocument();
  });

  it("will not plan a course with one mark", async () => {
    const { fetchMock } = mockApi(ROUTES);
    render(<RunPage />);

    fireEvent.click(await screen.findByTestId("sample-course"));
    fireEvent.click(screen.getByLabelText(/delete WP03/i));
    fireEvent.click(screen.getByLabelText(/delete WP02/i));

    expect(screen.getByRole("button", { name: /plan the leg/i })).toBeDisabled();
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false),
    );
  });
});
