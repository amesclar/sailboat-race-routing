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
});
