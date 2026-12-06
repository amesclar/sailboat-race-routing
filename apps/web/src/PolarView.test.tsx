import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DEFAULT_SETTINGS } from "./settings";
import { PolarView } from "./PolarView";

const BOAT = { id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13, version: 1, sails: [] };

const POINTS = [
  { twa_deg: 60, tws_knots: 12, speed_knots: 7.87 },
  { twa_deg: 90, tws_knots: 12, speed_knots: 8.12 },
  { twa_deg: 60, tws_knots: 16, speed_knots: 8.09 },
  { twa_deg: 90, tws_knots: 16, speed_knots: 8.62 },
];

const LEARNED = "WindRegatta J/120 page, imported 2026-12-05";

const GENERIC = {
  id: 7,
  name: "J/120 generic",
  source: LEARNED,
  confidence: "generic" as const,
  points: POINTS,
};

const MEASURED = {
  id: 9,
  name: "ORC certificate",
  source: "boat certificate, 2026",
  confidence: "measured" as const,
  points: POINTS,
};

type Reply = { status?: number; body?: unknown };
type Handler = (method: string, url: string) => Reply;

/** Answer fetch from a route table, so each test describes the API it expects. */
function mockApi(handler: Handler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const { status = 200, body = null } = handler(init?.method ?? "GET", String(input));
    return { ok: status < 400, status, json: async () => body } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("PolarView", () => {
  it("shows a generic seed as not verified beside its provenance", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-confidence")).toHaveTextContent(
      /generic seed . not verified/i,
    );
    expect(screen.getByTestId("polar-provenance")).toHaveTextContent(LEARNED);
    expect(screen.getByTestId("polar-chart")).toBeInTheDocument();
  });

  it("calls a measured set measured, without the warning", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const badge = await screen.findByTestId("polar-confidence");
    expect(badge).toHaveTextContent(/^measured$/);
    expect(badge).not.toHaveTextContent(/not verified/i);
  });

  it("offers the seed when the boat has no polar and shows it after seeding", async () => {
    let seeded = false;
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: seeded ? [GENERIC] : [] };
      if (method === "POST" && url === "/api/v1/boats/1/polar-sets/seed") {
        seeded = true;
        return { status: 201, body: GENERIC };
      }
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    fireEvent.click(await screen.findByTestId("seed-polar"));

    expect(await screen.findByTestId("polar-confidence")).toHaveTextContent(/not verified/i);
    expect(screen.queryByTestId("seed-polar")).not.toBeInTheDocument();
  });

  it("creates the boat when the deployment has none, then offers the seed", async () => {
    let created = false;
    mockApi((method, url) => {
      if (method === "POST" && url === "/api/v1/boats") {
        created = true;
        return { status: 201, body: BOAT };
      }
      if (url === "/api/v1/boats") return { body: created ? [BOAT] : [] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    fireEvent.click(await screen.findByTestId("create-boat"));

    expect(await screen.findByTestId("seed-polar")).toBeInTheDocument();
  });

  it("reports a predicted speed with its label and the out-of-range warning", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      if (url.startsWith("/api/v1/boats/1/polar-sets/7/speed")) {
        return {
          body: {
            speed_knots: 6.42,
            twa_deg: 90,
            tws_knots: 24,
            outside_range: true,
            confidence: "generic",
            source: LEARNED,
          },
        };
      }
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    await screen.findByTestId("polar-chart");
    fireEvent.change(screen.getByLabelText(/tws, kn/i), { target: { value: "24" } });
    fireEvent.click(screen.getByRole("button", { name: /predict speed/i }));

    const readout = await screen.findByTestId("polar-speed");
    expect(readout).toHaveTextContent("6.42");
    expect(readout).toHaveTextContent(/outside the table's range/i);
    expect(screen.getByTestId("polar-speed-confidence")).toHaveTextContent(/not verified/i);
  });

  it("lets the crew switch between the sets on the boat", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC, MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-confidence")).toHaveTextContent(/not verified/i);
    fireEvent.change(screen.getByLabelText(/polar set/i), { target: { value: "9" } });

    expect(screen.getByTestId("polar-confidence")).toHaveTextContent(/^measured$/);
    expect(screen.getByTestId("polar-provenance")).toHaveTextContent(/boat certificate/i);
  });

  it("shows an error instead of an empty chart when the API fails", async () => {
    mockApi(() => ({ status: 500 }));

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /GET \/api\/v1\/boats answered 500/i,
    );
    expect(screen.queryByTestId("polar-chart")).not.toBeInTheDocument();
  });

  it("surfaces a failure while seeding", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      if (method === "POST" && url.endsWith("/polar-sets/seed")) return { status: 400 };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    fireEvent.click(await screen.findByTestId("seed-polar"));

    expect(await screen.findByRole("alert")).toHaveTextContent(/POST .* answered 400/i);
  });
});
