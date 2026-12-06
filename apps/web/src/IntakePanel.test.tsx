import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { IntakePanel } from "./IntakePanel";

const IMPORTED = {
  course: {
    id: 21,
    leg_id: 5,
    kind: "official",
    version: 1,
    marks: [],
  },
  marks: [
    {
      name: "Start",
      latitude: 47.28,
      longitude: -122.44,
      rounding: "port",
      source_quote: "SI 7.1.1.2: the start is between the committee boat and the pin.",
    },
    {
      name: "Allen Shoal",
      latitude: null,
      longitude: null,
      rounding: "starboard",
      source_quote: "SI 7.1.1.4: leave Allen Shoal to starboard.",
    },
  ],
  unplaced: ["Allen Shoal"],
  checks: ["1 mark(s) have no printed position and must be placed from the chart."],
};

const EXTRACTED = {
  document: { schema_version: "1.0", event: { name: "Winter Vashon" } },
  cached: false,
  tokens: 512,
  model: "small-model",
  document_hash: "a".repeat(64),
};

const CONFIRMED = {
  id: 22,
  leg_id: 5,
  kind: "verified",
  version: 2,
  marks: [],
};

const PLACE = {
  id: 7,
  venue: "Southern Sound Series",
  name: "Allen Shoal",
  code: "ALLENSHO",
  latitude: 47.4,
  longitude: -122.5,
  kind: "buoy",
  status: "captured",
  method: "coordinate",
  zoom: null,
  precision_m: 6.5,
  needs_review: false,
  captured_by: "crew",
  captured_at: "2026-12-05T00:00:00Z",
  aliases: ["Allen Shoal mark"],
  coordinate_decimal: "47.40000, -122.50000",
  coordinate_minutes: "47° 24.0000′ N 122° 30.0000′ W",
};

function confirmBody(fetchMock: ReturnType<typeof mockApi>): {
  marks: Record<string, unknown>[];
  unplaceable: Record<string, unknown>[];
} {
  const call = fetchMock.mock.calls.find(([url]) =>
    String(url).endsWith("/courses/21/confirm"),
  );
  return JSON.parse(String(call?.[1]?.body));
}

type Handler = (url: string, body: unknown) => { status?: number; body?: unknown };

function mockApi(handler: Handler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    const { status = 200, body: reply = null } = handler(url, body);
    return {
      ok: status < 400,
      status,
      json: async () => reply,
    } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const ROUTES: Handler = (url) => {
  if (url.endsWith("/legs/5/courses/import")) {
    return { status: 201, body: IMPORTED };
  }
  if (url.endsWith("/courses/21/confirm")) {
    return { status: 201, body: CONFIRMED };
  }
  return { status: 404, body: { detail: `no route for ${url}` } };
};

function renderPanel() {
  const onPlace = vi.fn();
  const onImported = vi.fn();
  const onConfirmed = vi.fn();
  const onCleared = vi.fn();
  render(
    <IntakePanel
      legId={5}
      onPlace={onPlace}
      onImported={onImported}
      onConfirmed={onConfirmed}
      onCleared={onCleared}
    />,
  );
  return { onPlace, onImported, onConfirmed, onCleared };
}

async function importWinterVashon() {
  fireEvent.change(screen.getByLabelText("SI/NOR JSON"), {
    target: { value: '{"schema_version":"1.0"}' },
  });
  fireEvent.click(screen.getByRole("button", { name: "Import course" }));
  await screen.findByText(/leave Allen Shoal to starboard/i);
}

function pdfFile() {
  return new File([new Uint8Array([37, 80, 68, 70])], "si.pdf", { type: "application/pdf" });
}

async function choosePdfs() {
  fireEvent.change(screen.getByLabelText("NOR and SI PDFs"), {
    target: { files: [pdfFile()] },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("IntakePanel", () => {
  it("imports, keeps each quote, and confirms only once every mark is placed", async () => {
    const fetchMock = mockApi(ROUTES);
    const { onPlace, onImported, onConfirmed } = renderPanel();

    await importWinterVashon();

    expect(screen.getByText(/SI 7.1.1.2/)).toBeInTheDocument();
    expect(screen.getByTestId("import-mark-1")).toHaveTextContent("not placed");
    expect(onImported).toHaveBeenCalledWith(21);
    expect(onPlace).toHaveBeenCalledWith([
      { name: "Start", latitude: 47.28, longitude: -122.44 },
    ]);
    expect(screen.getByRole("button", { name: "Confirm course" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Latitude of Allen Shoal"), {
      target: { value: "47.31" },
    });
    fireEvent.change(screen.getByLabelText("Longitude of Allen Shoal"), {
      target: { value: "-122.51" },
    });
    const confirm = screen.getByRole("button", { name: "Confirm course" });
    await waitFor(() => expect(confirm).toBeEnabled());
    fireEvent.click(confirm);

    await screen.findByTestId("intake-confirmed");
    expect(onConfirmed).toHaveBeenCalledWith(22);

    const confirmCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/courses/21/confirm"),
    );
    const body = JSON.parse(String(confirmCall?.[1]?.body));
    expect(body.marks).toEqual([
      { name: "Start", latitude: 47.28, longitude: -122.44, rounding: "port" },
      {
        name: "Allen Shoal",
        latitude: 47.31,
        longitude: -122.51,
        rounding: "starboard",
      },
    ]);
  });

  it("clears a confirmation when a mark is edited afterwards", async () => {
    mockApi(ROUTES);
    const { onCleared } = renderPanel();
    await importWinterVashon();

    fireEvent.change(screen.getByLabelText("Latitude of Allen Shoal"), {
      target: { value: "47.31" },
    });
    fireEvent.change(screen.getByLabelText("Longitude of Allen Shoal"), {
      target: { value: "-122.51" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm course" }));
    await screen.findByTestId("intake-confirmed");

    fireEvent.change(screen.getByLabelText("Name of imported mark 1"), {
      target: { value: "Start line" },
    });

    expect(onCleared).toHaveBeenCalled();
    expect(screen.queryByTestId("intake-confirmed")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm course" })).toBeEnabled();
  });

  it("says when the pasted text is not JSON and posts nothing", async () => {
    const fetchMock = mockApi(ROUTES);
    renderPanel();

    fireEvent.change(screen.getByLabelText("SI/NOR JSON"), {
      target: { value: "not json" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Import course" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("not JSON");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("cannot import before the race is saved", () => {
    mockApi(ROUTES);
    render(
      <IntakePanel
        legId={null}
        onPlace={vi.fn()}
        onImported={vi.fn()}
        onConfirmed={vi.fn()}
        onCleared={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("SI/NOR JSON"), {
      target: { value: "{}" },
    });
    expect(screen.getByRole("button", { name: "Import course" })).toBeDisabled();
  });

  it("fills the JSON box from the capped API path when the PDFs are chosen", async () => {
    const fetchMock = mockApi((url) =>
      url.endsWith("/documents/extract")
        ? { status: 201, body: EXTRACTED }
        : { status: 404, body: { detail: `no route for ${url}` } },
    );
    renderPanel();

    await choosePdfs();

    await waitFor(() =>
      expect(screen.getByLabelText("SI/NOR JSON")).toHaveValue(
        JSON.stringify(EXTRACTED.document, null, 2),
      ),
    );
    expect(screen.getByText(/512 tokens, one call/)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/documents/extract"),
    );
    const body = JSON.parse(String(call?.[1]?.body));
    expect(body.documents).toHaveLength(1);
    expect(atob(body.documents[0])).toBe("%PDF");
  });

  it("shows the refusal the API path gives, cap and all", async () => {
    mockApi((url) =>
      url.endsWith("/documents/extract")
        ? {
            status: 429,
            body: {
              detail:
                "the monthly extraction cap of 300000 tokens (EXTRACTION_MONTH_TOKENS) is reached",
            },
          }
        : { status: 404, body: { detail: `no route for ${url}` } },
    );
    renderPanel();

    await choosePdfs();

    expect(await screen.findByRole("alert")).toHaveTextContent("EXTRACTION_MONTH_TOKENS");
  });

  it("saves a captured place, shows both notations, and confirms the mark from it", async () => {
    const fetchMock = mockApi((url) => {
      if (url.endsWith("/legs/5/courses/import")) {
        return { status: 201, body: IMPORTED };
      }
      if (url.endsWith("/v1/places")) {
        return { status: 201, body: PLACE };
      }
      if (url.endsWith("/courses/21/confirm")) {
        return { status: 201, body: CONFIRMED };
      }
      return { status: 404, body: { detail: `no route for ${url}` } };
    });
    renderPanel();
    await importWinterVashon();

    fireEvent.change(screen.getByLabelText("Chart position of Allen Shoal"), {
      target: { value: "47 24.0 N 122 30.0 W" },
    });
    fireEvent.change(screen.getByLabelText("Kind of Allen Shoal"), {
      target: { value: "can" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: "Save as a place" })[1]);

    const saved = await screen.findByTestId("place-saved-ALLENSHO");
    expect(saved).toHaveTextContent("47° 24.0000′ N 122° 30.0000′ W");
    expect(saved).toHaveTextContent("47.40000, -122.50000");
    expect(saved).toHaveTextContent("captured");
    expect(saved).toHaveTextContent("The documents do not give this position");
    expect(screen.getByTestId("import-mark-1")).toHaveTextContent("placed");

    fireEvent.click(screen.getByRole("button", { name: "Confirm course" }));
    await screen.findByTestId("intake-confirmed");

    const posted = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/v1/places"));
    expect(JSON.parse(String(posted?.[1]?.body))).toEqual({
      venue: "Southern Sound Series",
      name: "Allen Shoal",
      position: "47 24.0 N 122 30.0 W",
      kind: "can",
    });
    expect(confirmBody(fetchMock).marks[1]).toEqual({
      name: "Allen Shoal",
      latitude: 47.4,
      longitude: -122.5,
      rounding: "starboard",
      place_id: 7,
    });
  });

  it("offers a place the library already holds and waits for the crew to click it", async () => {
    mockApi((url) => {
      if (url.endsWith("/legs/5/courses/import")) {
        return { status: 201, body: IMPORTED };
      }
      if (url.includes("/v1/places")) {
        return { status: 200, body: [PLACE] };
      }
      return { status: 404, body: { detail: `no route for ${url}` } };
    });
    const { onPlace } = renderPanel();
    await importWinterVashon();

    await screen.findByTestId("library-offer-1");
    // Offered, not applied: nothing is placed on the strength of a shared name.
    expect(screen.getByTestId("import-mark-1")).toHaveTextContent("not placed");
    expect(screen.getByRole("button", { name: "Confirm course" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Use this place" }));
    expect(screen.getByTestId("import-mark-1")).toHaveTextContent("placed");
    expect(onPlace).toHaveBeenLastCalledWith([
      { name: "Start", latitude: 47.28, longitude: -122.44 },
      { name: "Allen Shoal", latitude: 47.4, longitude: -122.5 },
    ]);
  });

  it("sends a mark the crew cannot place with its reason and keeps it out of the route", async () => {
    const fetchMock = mockApi(ROUTES);
    renderPanel();
    await importWinterVashon();

    fireEvent.click(screen.getByLabelText("Cannot place Allen Shoal"));
    expect(screen.getByRole("button", { name: "Confirm course" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Reason Allen Shoal is unplaceable"), {
      target: { value: "the mark is laid on the day and the SI gives no position" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm course" }));
    await screen.findByTestId("intake-confirmed");

    const body = confirmBody(fetchMock);
    expect(body.marks).toEqual([
      { name: "Start", latitude: 47.28, longitude: -122.44, rounding: "port" },
    ]);
    expect(body.unplaceable).toEqual([
      {
        name: "Allen Shoal",
        reason: "the mark is laid on the day and the SI gives no position",
      },
    ]);
  });

  it("fills the row that asked for a map click and asks the page to forget the point", async () => {
    mockApi(ROUTES);
    const onPlace = vi.fn();
    const onPicked = vi.fn();
    const props = {
      legId: 5,
      onPlace,
      onImported: vi.fn(),
      onConfirmed: vi.fn(),
      onCleared: vi.fn(),
      onPicked,
    };
    const { rerender } = render(<IntakePanel {...props} picked={null} />);
    await importWinterVashon();

    rerender(
      <IntakePanel {...props} picked={{ index: 1, latitude: 47.31004, longitude: -122.51004 }} />,
    );

    await waitFor(() =>
      expect(screen.getByLabelText("Latitude of Allen Shoal")).toHaveValue(47.31004),
    );
    expect(onPicked).toHaveBeenCalled();
    expect(onPlace).toHaveBeenLastCalledWith([
      { name: "Start", latitude: 47.28, longitude: -122.44 },
      { name: "Allen Shoal", latitude: 47.31004, longitude: -122.51004 },
    ]);
  });
});
