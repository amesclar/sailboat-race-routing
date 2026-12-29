import { fireEvent, render, screen, within } from "@testing-library/react";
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
type Handler = (method: string, url: string, body?: unknown) => Reply;

/** Answer fetch from a route table, so each test describes the API it expects. */
function mockApi(handler: Handler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const sent: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    const { status = 200, body = null } = handler(init?.method ?? "GET", String(input), sent);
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
  it("carries the planning-only sentence and no confidence badge (SCRUM-1042)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-disclaimer")).toHaveTextContent(
      /planning purposes only and are not certified to be correct/i,
    );
    expect(screen.queryByTestId("polar-confidence")).toBeNull();
    expect(await screen.findByTestId("polar-sets")).toHaveTextContent(
      `J/120 generic - generic - ${LEARNED}`,
    );
    // The curve waits for a press (SCRUM-964): the card is short until the crew asks for it.
    expect(screen.queryByTestId("polar-chart")).toBeNull();
    expect(screen.getByTestId("show-polar-chart")).toHaveAttribute("aria-expanded", "false");
  });

  it("writes the row as name, confidence and source without the source label (SCRUM-1367)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets")
        return { body: [{ ...GENERIC, imported_at: "2026-12-05T21:30:00Z" }] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const row = await screen.findByTestId("polar-row-7");
    expect(row).toHaveTextContent(`J/120 generic - generic - ${LEARNED}`);
    expect(row).not.toHaveTextContent(/source:/i);
  });

  it("says source not given when the crew left the line empty (SCRUM-1040)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [{ ...GENERIC, source: "" }] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-row-7")).toHaveTextContent(
      "J/120 generic - generic - NA",
    );
  });

  it("says the same for a measured set, and calls it uncertified (SCRUM-1042)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-disclaimer")).toHaveTextContent(/not certified/i);
    expect(screen.getByTestId("polar-sets")).toHaveTextContent(/measured/);
  });

  it("offers the upload, and no seed, when the boat has no polar", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    // Nothing ships (SCRUM-960): the only way in is the upload form.
    expect(await screen.findByTestId("polar-missing")).toBeInTheDocument();
    expect(screen.queryByTestId("seed-polar")).toBeNull();
    expect(screen.getByLabelText(/polar file/i)).toBeInTheDocument();
  });

  it("creates the boat when the deployment has none, then offers the upload", async () => {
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

    expect(await screen.findByTestId("polar-missing")).toBeInTheDocument();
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

    fireEvent.click(await screen.findByTestId("show-polar-chart"));
    fireEvent.change(screen.getByLabelText(/tws, kn/i), { target: { value: "24" } });
    fireEvent.click(screen.getByRole("button", { name: /predict speed/i }));

    const readout = await screen.findByTestId("polar-speed");
    expect(readout).toHaveTextContent("6.42");
    expect(readout).toHaveTextContent(/outside the table's range/i);
    expect(screen.getByTestId("polar-speed-confidence")).toHaveTextContent(/generic/i);
  });

  it("shows the speed form only with the chart, above the curve (SCRUM-1236)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      if (url.startsWith("/api/v1/boats/1/polar-sets/7/speed")) {
        return {
          body: {
            speed_knots: 8.12,
            twa_deg: 90,
            tws_knots: 12,
            outside_range: false,
            confidence: "generic",
            source: LEARNED,
          },
        };
      }
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const button = await screen.findByTestId("show-polar-chart");
    // The form waits with the curve: neither shows until the crew asks for the chart.
    expect(screen.queryByLabelText(/tws, kn/i)).toBeNull();
    expect(screen.queryByRole("button", { name: /predict speed/i })).toBeNull();

    fireEvent.click(button);
    const block = document.getElementById("polar-chart");
    const curve = screen.getByTestId("polar-chart");
    const form = screen.getByRole("button", { name: /predict speed/i }).closest("form");
    expect(block).not.toBeNull();
    expect(block).toContainElement(form);
    expect(form!.compareDocumentPosition(curve) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /predict speed/i }));
    const readout = await screen.findByTestId("polar-speed");
    expect(block).toContainElement(readout);
    expect(readout.compareDocumentPosition(curve) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    // Hiding the chart takes the form and the reading with it.
    fireEvent.click(button);
    expect(screen.queryByLabelText(/tws, kn/i)).toBeNull();
    expect(screen.queryByRole("button", { name: /predict speed/i })).toBeNull();
    expect(screen.queryByTestId("polar-speed")).toBeNull();
  });

  it("lets the crew switch between the sets on the boat", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC, MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    fireEvent.click(await screen.findByTestId("polar-set-9"));

    expect(screen.getByTestId("polar-set-9")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("polar-set-7")).toHaveAttribute("aria-pressed", "false");
  });

  it("lists every set as a row, and Add polar opens the form until Cancel", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC, MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    // A boat with sets shows them, one row each, and starts with the import form closed.
    const rows = await screen.findByTestId("polar-sets");
    expect(rows).toHaveTextContent("J/120 generic");
    expect(rows).toHaveTextContent("ORC certificate");
    expect(rows).toHaveTextContent("ORC certificate - measured - boat certificate, 2026");
    expect(screen.getByTestId("polar-set-7")).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByLabelText(/polar file/i)).toBeNull();

    fireEvent.click(screen.getByTestId("show-polar-form"));
    expect(screen.getByLabelText(/polar file/i)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("cancel-polar"));
    expect(screen.queryByLabelText(/polar file/i)).toBeNull();
    expect(screen.getByTestId("show-polar-form")).toBeInTheDocument();
  });

  it("shows Add polar and the ownership line in the fold, with the sample in the form (SCRUM-1367)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    await screen.findByTestId("polar-sets");
    expect(
      screen.getByText("A polar belongs to the boat type, and a boat reads the polar of its type."),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/polar file/i)).toBeNull();
    fireEvent.click(screen.getByTestId("show-polar-form"));
    expect(screen.getByRole("button", { name: "Sample J/120 polar" })).toBeInTheDocument();
    expect(screen.getByText("Select CSV or XLSX file or use sample")).toBeInTheDocument();
  });

  it("draws the chosen hull's table, and titles the chart with the hull (SCRUM-1015)", async () => {
    const other = {
      id: 21,
      name: "Olson 25 generic",
      source: LEARNED,
      confidence: "generic" as const,
      points: [
        { twa_deg: 60, tws_knots: 8, speed_knots: 5.1 },
        { twa_deg: 90, tws_knots: 8, speed_knots: 5.6 },
      ],
    };
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT, { id: 2, name: "Olson 25" }] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [other] };
      return { status: 404 };
    });

    const { rerender } = render(
      <PolarView units={DEFAULT_SETTINGS.units} chosenBoatId={1} hull="J/120" />,
    );

    fireEvent.click(await screen.findByTestId("show-polar-chart"));
    expect(screen.getByTestId("polar-chart-title")).toHaveTextContent("J/120 · J/120 generic");
    expect(screen.getByTestId("polar-curve-12")).toBeInTheDocument();
    expect(screen.queryByTestId("polar-curve-8")).toBeNull();

    // The other hull's table is a different series, and the title names that hull.
    rerender(<PolarView units={DEFAULT_SETTINGS.units} chosenBoatId={2} hull="Olson 25" />);
    const row = await screen.findByTestId("polar-row-21");
    fireEvent.click(within(row).getByRole("button", { name: "View chart" }));
    expect(screen.getByTestId("polar-chart-title")).toHaveTextContent("Olson 25 · Olson 25 generic");
    expect(screen.getByTestId("polar-curve-8")).toBeInTheDocument();
    expect(screen.queryByTestId("polar-curve-12")).toBeNull();
  });

  it("opens the import form when the boat has no set", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByLabelText(/polar file/i)).toBeInTheDocument();
    expect(screen.getByTestId("show-polar-form")).toBeInTheDocument();
  });

  it("adds an imported set to the list and selects it", async () => {
    let imported = false;
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") {
        return { body: imported ? [GENERIC, MEASURED] : [GENERIC] };
      }
      if (method === "POST" && url === "/api/v1/boats/1/polar-sets/import") {
        imported = true;
        return { status: 201, body: MEASURED };
      }
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    fireEvent.click(await screen.findByTestId("show-polar-form"));
    const file = new File(["TWA/TWS,4,6\n60,4.49,6.07\n"], "j120.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText(/polar file/i), { target: { files: [file] } });
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

    // The row arrives selected, beside the one it was imported next to, and the form closes.
    expect(await screen.findByTestId("polar-set-9")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("polar-set-7")).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByLabelText(/polar file/i)).toBeNull();
  });

  it("says where a saved polar comes from, behind the i beside the heading", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    await screen.findByTestId("polar-row-7");
    const info = screen.getByTestId("polar-info");
    expect(info).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("polar-source-note")).toBeNull();

    fireEvent.click(info);

    expect(info).toHaveAttribute("aria-expanded", "true");
    const note = screen.getByTestId("polar-source-note");
    // Neutral words (SCRUM-1213): no ORC, PHRF or rating source, and no link out.
    expect(note).toHaveTextContent(/table the crew uploads/i);
    expect(note).toHaveTextContent(/reads no table from another site/i);
    expect(note).not.toHaveTextContent(/\b(ORC|PHRF)\b/i);
    expect(within(note).queryByRole("link")).toBeNull();

    fireEvent.click(info);
    expect(screen.queryByTestId("polar-source-note")).toBeNull();
  });

  it("draws the curve for the chosen table when the button is pressed", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const button = await screen.findByTestId("show-polar-chart");
    // Nothing is drawn on load: no SVG sits in the card until the press.
    expect(screen.queryAllByTestId("polar-chart")).toHaveLength(0);
    expect(document.querySelector("svg.polar-chart") ?? null).toBeNull();
    expect(button).toHaveTextContent("View chart");

    fireEvent.click(button);

    expect(screen.getByTestId("polar-chart")).toBeInTheDocument();
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveTextContent("Hide chart");
    // The picture is the table's: the chart's own SVG, drawn from the set it names.
    expect(screen.getByTestId("polar-chart").tagName.toLowerCase()).toBe("svg");

    fireEvent.click(button);
    expect(screen.queryByTestId("polar-chart")).toBeNull();
  });

  it("shows View chart and View table per row, with no Delete yet (SCRUM-1367)", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC, MEASURED] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const first = await screen.findByTestId("polar-row-7");
    expect(within(first).getByRole("button", { name: "View chart" })).toBeInTheDocument();
    expect(within(first).getByRole("button", { name: "View table" })).toBeInTheDocument();
    const second = screen.getByTestId("polar-row-9");
    expect(within(second).getByRole("button", { name: "View chart" })).toBeInTheDocument();
    expect(within(second).queryByRole("button", { name: /delete/i })).toBeNull();
    // Nothing is drawn until the row action is pressed.
    expect(screen.queryByTestId("polar-chart")).toBeNull();
    expect(screen.queryByTestId("polar-table")).toBeNull();
  });

  it("opens an editable table on View table and saves the speeds it changes (SCRUM-1367)", async () => {
    let sent: unknown = null;
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [GENERIC] };
      if (method === "PUT" && url === "/api/v1/polar-sets/7") {
        sent = body;
        const points = (body as { points: typeof POINTS }).points.map((point) =>
          point.twa_deg === 60 && point.tws_knots === 12
            ? { ...point, speed_knots: 7.95 }
            : point,
        );
        return { body: { ...GENERIC, points } };
      }
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    const row = await screen.findByTestId("polar-row-7");
    fireEvent.click(within(row).getByRole("button", { name: "View table" }));
    expect(within(row).getByRole("button", { name: "Hide table" })).toBeInTheDocument();
    const cell = screen.getByLabelText("Speed at 60° and 12 kn");
    expect(cell).toHaveValue(7.87);
    fireEvent.change(cell, { target: { value: "7.95" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the table" }));

    await screen.findByTestId("polar-table-message");
    expect(screen.getByTestId("polar-table-message")).toHaveTextContent(
      "Table saved for J/120 generic.",
    );
    const payload = sent as { points: { twa_deg: number; tws_knots: number; speed_knots: number }[] };
    expect(payload.points).toHaveLength(4);
    expect(
      payload.points.find((point) => point.twa_deg === 60 && point.tws_knots === 12)
        ?.speed_knots,
    ).toBe(7.95);
    expect(
      payload.points.find((point) => point.twa_deg === 90 && point.tws_knots === 12)
        ?.speed_knots,
    ).toBe(8.12);
    expect(screen.getByLabelText("Speed at 60° and 12 kn")).toHaveValue(7.95);
  });

  it("shows an error instead of an empty chart when the API fails", async () => {
    mockApi(() => ({ status: 500 }));

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /GET \/api\/v1\/boats answered 500/i,
    );
    expect(screen.queryByTestId("polar-chart")).not.toBeInTheDocument();
  });

});

describe("a type with no polar (SCRUM-1041)", () => {
  it("names the type, offers both ways out and draws no curve", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} chosenBoatId={1} hull="Olson 25" />);

    const missing = await screen.findByTestId("polar-missing");
    expect(missing).toHaveTextContent(/The type Olson 25 has no polar\./);
    expect(missing).toHaveTextContent(/Load a table below/);
    expect(missing).toHaveTextContent(/choose a boat of a type that has one/);
    // Nothing stands in for the missing table: no curve and no press that would draw one.
    expect(screen.queryByTestId("show-polar-chart")).toBeNull();
    expect(screen.queryByTestId("polar-chart")).toBeNull();
  });
});

describe("a boat with no polar (SCRUM-943)", () => {
  it("says what is missing and leaves the upload form open", async () => {
    mockApi((_method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      return { status: 404 };
    });

    render(<PolarView units={DEFAULT_SETTINGS.units} />);

    expect(await screen.findByTestId("polar-missing")).toHaveTextContent(
      /has no polar.*Load a table below.*no plan can be made/is,
    );
    // The form is the way out, so it is on screen beside the sentence.
    expect(screen.getByLabelText(/polar file/i)).toBeInTheDocument();
  });
});
