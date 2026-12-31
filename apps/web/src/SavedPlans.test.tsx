// The saved-plan list: what it reads, what it posts, and what it asks before it deletes (SCRUM-839).

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { PlanRequest, SavedPlan, SavedPlanSummary } from "./api";
import { SavedPlans } from "./SavedPlans";
import { DEFAULT_SETTINGS } from "./settings";

const REQUEST: PlanRequest = {
  course_id: 3,
  boat_id: 1,
  polar_set_id: 2,
  starts_at: "2026-11-07T10:00:00Z",
  conditions: {
    wind_from_deg: 124,
    wind_knots: 12,
    current_set_deg: 15,
    current_drift_knots: 0.5,
  },
  change_margin: 0.02,
};

function summary(id: number, overrides: Partial<SavedPlanSummary> = {}): SavedPlanSummary {
  return {
    id,
    leg_id: 5,
    name: `Plan ${id}`,
    created_at: "2026-12-07T10:00:00Z",
    starts_at: "2026-11-07T10:00:00Z",
    legs: 1,
    distance_nm: 6.2,
    duration_seconds: 3750,
    arrived_at: "2026-11-07T11:02:30Z",
    warnings: 0,
    ...overrides,
  };
}

function saved(id: number, name = `Plan ${id}`): SavedPlan {
  return {
    id,
    leg_id: 5,
    name,
    created_at: "2026-12-07T10:00:00Z",
    plan: {
      legs: [
        {
          index: 1,
          from_waypoint: "WP01",
          to_waypoint: "WP02",
          from_mark: "Start",
          to_mark: "Finish",
          bearing_deg: 34,
          distance_nm: 6.2,
          twa_deg: 90,
          tws_knots: 12,
          wind_from_deg: 124,
          current_set_deg: 15,
          current_drift_knots: 0.5,
          boat_speed_knots: 6.4,
          ground_speed_knots: 6.1,
          sail: "Genoa 2",
          outside_range: false,
          started_at: "2026-11-07T10:00:00Z",
          arrived_at: "2026-11-07T11:02:30Z",
          warnings: [],
          points: [],
        },
      ],
      distance_nm: 6.2,
      duration_seconds: 3750,
      arrived_at: "2026-11-07T11:02:30Z",
      warnings: [],
    },
    inputs: {
      starts_at: "2026-11-07T10:00:00Z",
      conditions: {
        wind_from_deg: 90,
        wind_knots: 12,
        current_set_deg: 0,
        current_drift_knots: 0.5,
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
        { name: "Finish", latitude: 48.6, longitude: -122.8, rounding: "starboard" },
      ],
      request: REQUEST,
      pins: {
        boat: { name: "Margaret II" },
        polars: { name: "ORC certificate", source: "ORC", confidence: "measured" },
        course: { version: 1 },
      },
    },
  };
}

type Reply = { status?: number; body?: unknown };
type Handler = (method: string, url: string, body: unknown) => Reply;

function mockApi(handler: Handler) {
  const calls: { method: string; url: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      const url = String(input);
      const body: unknown = typeof init?.body === "string" ? JSON.parse(init.body) : null;
      calls.push({ method, url, body });
      const { status = 200, body: answered = null } = handler(method, url, body);
      return {
        ok: status < 400,
        status,
        json: async () => answered,
        blob: async () => new Blob(),
      } as Response;
    }),
  );
  return calls;
}

function show(props: Partial<Parameters<typeof SavedPlans>[0]> = {}) {
  const onOpen = vi.fn();
  render(
    <SavedPlans
      legId={5}
      planRequest={REQUEST}
      openId={null}
      units={DEFAULT_SETTINGS.units}
      onOpen={onOpen}
      {...props}
    />,
  );
  return { onOpen };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SavedPlans", () => {
  it("lists what the leg keeps and opens one by id", async () => {
    mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") {
        return { body: [summary(12, { name: "Sunday" }), summary(11)] };
      }
      if (method === "GET" && url === "/api/v1/saved-plans/12") return { body: saved(12, "Sunday") };
      return { status: 404, body: { detail: `no route for ${method} ${url}` } };
    });
    const { onOpen } = show();

    expect(await screen.findByText("Sunday")).toBeTruthy();
    expect(screen.getByTestId("saved-plan-11").textContent).toContain("6.2 nm");

    fireEvent.click(screen.getByTestId("open-12"));

    await waitFor(() => expect(onOpen).toHaveBeenCalledWith(saved(12, "Sunday")));
  });

  it("saves the plan on screen under the typed name and shows what came back", async () => {
    const calls = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") return { body: [] };
      if (method === "POST" && url === "/api/v1/legs/5/plans/saved") {
        return { status: 201, body: saved(13, "Saturday") };
      }
      return { status: 404, body: { detail: "no route" } };
    });
    const { onOpen } = show();

    fireEvent.change(await screen.findByTestId("saved-plan-name"), {
      target: { value: "  Saturday  " },
    });
    fireEvent.click(screen.getByTestId("save-plan"));

    await waitFor(() => expect(onOpen).toHaveBeenCalledWith(saved(13, "Saturday")));
    const posted = calls.find((call) => call.method === "POST");
    expect(posted?.body).toEqual({ name: "Saturday", request: REQUEST });
  });

  it("cannot save when nothing has been planned", async () => {
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/plans/saved"
        ? { body: [] }
        : { status: 404, body: { detail: "no route" } },
    );
    show({ planRequest: null });

    expect(await screen.findByText(/Plan the leg to have something to save/)).toBeTruthy();
    expect((screen.getByTestId("save-plan") as HTMLButtonElement).disabled).toBe(true);
  });

  it("renames a saved plan in place", async () => {
    const calls = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") return { body: [summary(11)] };
      if (method === "PATCH" && url === "/api/v1/saved-plans/11") {
        return { body: saved(11, "Saturday 2") };
      }
      return { status: 404, body: { detail: "no route" } };
    });
    show();

    fireEvent.click(await screen.findByTestId("rename-11"));
    fireEvent.change(screen.getByTestId("rename-input"), { target: { value: "Saturday 2" } });
    fireEvent.click(screen.getByTestId("rename-save"));

    expect(await screen.findByText("Saturday 2")).toBeTruthy();
    expect(calls.find((call) => call.method === "PATCH")?.body).toEqual({ name: "Saturday 2" });
  });

  it("asks before deleting, and only then deletes", async () => {
    const calls = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") return { body: [summary(11)] };
      if (method === "DELETE" && url === "/api/v1/saved-plans/11") return { status: 204 };
      return { status: 404, body: { detail: "no route" } };
    });
    show();

    fireEvent.click(await screen.findByTestId("delete-11"));
    expect(calls.some((call) => call.method === "DELETE")).toBe(false);
    expect(screen.getByText(/cannot be brought back/)).toBeTruthy();

    fireEvent.click(screen.getByTestId("delete-save"));

    await waitFor(() => expect(screen.queryByTestId("saved-plan-11")).toBeNull());
    expect(calls.filter((call) => call.method === "DELETE")).toHaveLength(1);
  });

  it("keeps the delete question and its buttons in their own row below the plan text (SCRUM-1486)", async () => {
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/plans/saved"
        ? { body: [summary(11, { name: "Sunday plan" })] }
        : { status: 404, body: { detail: "no route" } },
    );
    show();

    fireEvent.click(await screen.findByTestId("delete-11"));
    const row = screen.getByTestId("saved-plan-row-11");
    const confirm = screen.getByTestId("delete-confirm-11");
    const planText = screen.getByTestId("saved-plan-11");
    // The question is a separate row from the plan name and details, not inside their flex row.
    expect(row.children).toHaveLength(2);
    expect(confirm.contains(planText)).toBe(false);
    expect(planText.parentElement?.contains(confirm)).toBe(false);
    expect(confirm).toHaveClass("flex-wrap");
    expect(confirm.textContent).toContain("Delete this plan? It cannot be brought back.");
    expect(confirm.contains(screen.getByTestId("delete-save"))).toBe(true);
    expect(confirm.textContent).toContain("Cancel");

    // Cancel closes the question and leaves the plan in place.
    fireEvent.click(screen.getByTestId("delete-cancel"));
    expect(screen.queryByTestId("delete-confirm-11")).toBeNull();
    expect(screen.getByTestId("saved-plan-11")).toBeInTheDocument();
  });

  it("does not save a second copy when Save this plan is pressed twice (SCRUM-1486)", async () => {
    const calls = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") return { body: [] };
      if (method === "POST" && url === "/api/v1/legs/5/plans/saved") {
        return { status: 201, body: saved(13, "Saturday") };
      }
      return { status: 404, body: { detail: "no route" } };
    });
    show();

    const button = (await screen.findByTestId("save-plan")) as HTMLButtonElement;
    fireEvent.click(button);
    await waitFor(() =>
      expect(calls.filter((call) => call.method === "POST")).toHaveLength(1),
    );
    // The same plan and name are already saved: no second copy.
    expect(button.disabled).toBe(true);
    fireEvent.click(button);
    expect(calls.filter((call) => call.method === "POST")).toHaveLength(1);

    // A new name is a new save, so the button comes back.
    fireEvent.change(screen.getByTestId("saved-plan-name"), { target: { value: "Saturday 2" } });
    expect(button.disabled).toBe(false);
  });

  it("saves the plan on screen when the bottom bar's Save button asks (SCRUM-1480)", async () => {
    const calls = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/legs/5/plans/saved") return { body: [] };
      if (method === "POST" && url === "/api/v1/legs/5/plans/saved") {
        return { status: 201, body: saved(13) };
      }
      return { status: 404, body: { detail: "no route" } };
    });
    const { rerender } = render(
      <SavedPlans legId={5} planRequest={REQUEST} openId={null} units={DEFAULT_SETTINGS.units} saveToken={0} onOpen={() => undefined} />,
    );
    await screen.findByText(/No plans saved for this leg yet/);
    expect(calls.some((call) => call.method === "POST")).toBe(false);

    rerender(
      <SavedPlans legId={5} planRequest={REQUEST} openId={null} units={DEFAULT_SETTINGS.units} saveToken={1} onOpen={() => undefined} />,
    );
    await waitFor(() => expect(calls.filter((call) => call.method === "POST")).toHaveLength(1));
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ name: null, request: REQUEST });
  });

  it("uses the agreed sentence for saved plans (SCRUM-1352)", async () => {
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/plans/saved"
        ? { body: [] }
        : { status: 404, body: { detail: "no route" } },
    );
    show();

    const sentence = await screen.findByTestId("saved-plans-sentence");
    expect(sentence).toHaveTextContent(
      "Saved plans keeps its original inputs (boat, polars, weather, etc) and results. Editing the course and planning again creates a new plan in addition to the original plan.",
    );
  });

  it("says what the server refused", async () => {
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/plans/saved"
        ? { status: 500, body: { detail: "the database is not answering" } }
        : { status: 404, body: { detail: "no route" } },
    );
    show();

    expect(await screen.findByTestId("saved-plans-error")).toHaveProperty(
      "textContent",
      "the database is not answering",
    );
  });
});
