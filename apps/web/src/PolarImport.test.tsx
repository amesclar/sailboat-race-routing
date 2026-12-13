import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PolarImport, SampleDownload } from "./PolarImport";
import type { PolarSet } from "./PolarView";

const POINTS = [{ twa_deg: 60, tws_knots: 12, speed_knots: 7.87 }];

const IMPORTED: PolarSet = {
  id: 12,
  name: "ORC certificate 2025",
  source: "certificate US6172, 2025",
  confidence: "measured",
  points: POINTS,
};

type Reply = { status?: number; body?: unknown };
type Handler = (method: string, url: string, body: unknown) => Reply;

/** Prove the component's contract by rendering what the parent does with the result. */
function Harness() {
  const [imported, setImported] = useState<PolarSet[]>([]);
  const [error, setError] = useState<string | null>(null);
  return (
    <>
      <PolarImport
        boatId={1}
        onImported={(set) => setImported((current) => [...current, set])}
        onError={setError}
      />
      {error ? <p role="alert">{error}</p> : null}
      <ul data-testid="imported">
        {imported.map((set) => (
          <li key={set.id}>{set.name}</li>
        ))}
      </ul>
    </>
  );
}

it("offers the sample table to download (SCRUM-968)", () => {
  render(<SampleDownload />);

  const link = screen.getByTestId("download-polar-sample");
  expect(link).toHaveAttribute("href", "/api/v1/polar-sets/sample");
  expect(link).toHaveAttribute("download", "polar-sample.csv");
});

function mockApi(handler: Handler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    const { status = 200, body: reply = null } = handler(
      init?.method ?? "GET",
      String(input),
      body,
    );
    return { ok: status < 400, status, json: async () => reply } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function chooseFile(name: string, content: string | Uint8Array) {
  const file =
    typeof content === "string"
      ? new File([content], name, { type: "text/csv" })
      : new File([content.buffer as ArrayBuffer], name, { type: "application/octet-stream" });
  fireEvent.change(screen.getByLabelText(/polar file/i), { target: { files: [file] } });
  return file;
}

const CSV = "TWA/TWS,4,6,8\n52,4.16,5.76,6.83\n60,4.49,6.07,7.08\n";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("PolarImport", () => {
  it("posts the file, the provenance and the mapping the operator chose", async () => {
    let sent: Record<string, unknown> | null = null;
    const fetchMock = mockApi((method, url, body) => {
      if (method === "POST" && url === "/api/v1/boats/1/polar-sets/import") {
        sent = body as Record<string, unknown>;
        return { status: 201, body: IMPORTED };
      }
      return { status: 404 };
    });

    render(<Harness />);

    chooseFile("j120.csv", CSV);
    await screen.findByTestId("polar-preview");
    fireEvent.change(screen.getByLabelText(/^name$/i), { target: { value: "ORC certificate" } });
    fireEvent.change(screen.getByLabelText(/source/i), {
      target: { value: "certificate US6172, 2025" },
    });
    fireEvent.change(screen.getByLabelText(/header row/i), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText(/twa column/i), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: /import polar/i }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());

    const payload = sent as unknown as Record<string, unknown>;
    expect(payload.name).toBe("ORC certificate");
    expect(payload.format).toBe("csv");
    expect(payload.data).toBe(CSV);
    expect(payload.source).toBe("certificate US6172, 2025");
    expect(payload.confidence).toBe("measured");
    expect(payload.header_row).toBe(1);
    expect(payload.twa_column).toBe(2);
  });

  it("hands the imported set back so the panel can select it", async () => {
    mockApi((method, url) =>
      method === "POST" && url.endsWith("/import")
        ? { status: 201, body: IMPORTED }
        : { status: 404 },
    );

    render(<Harness />);

    chooseFile("j120.csv", CSV);
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /import polar/i }));

    expect(await screen.findByText("ORC certificate 2025", { selector: "li" })).toBeInTheDocument();
  });

  it("shows the API's detail verbatim when a cell is refused", async () => {
    mockApi((method, url) =>
      method === "POST" && url.endsWith("/import")
        ? { status: 400, body: { detail: "row 3, column 3: 'fast' is not a number" } }
        : { status: 404 },
    );

    render(<Harness />);

    chooseFile("j120.csv", CSV);
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /import polar/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "row 3, column 3: 'fast' is not a number",
    );
    expect(screen.getByTestId("imported")).toBeEmptyDOMElement();
  });

  it("sends row zero and column zero as numbers when the mapping is untouched", async () => {
    let sent: Record<string, unknown> | null = null;
    mockApi((method, url, body) => {
      if (method === "POST" && url.endsWith("/import")) {
        sent = body as Record<string, unknown>;
        return { status: 201, body: IMPORTED };
      }
      return { status: 404 };
    });

    render(<Harness />);

    chooseFile("j120.csv", CSV);
    await screen.findByTestId("polar-preview");
    fireEvent.click(screen.getByRole("button", { name: /import polar/i }));

    await waitFor(() => expect(sent).not.toBeNull());
    const payload = sent as unknown as Record<string, unknown>;
    expect(payload.header_row).toBe(0);
    expect(payload.twa_column).toBe(0);
    expect(typeof payload.header_row).toBe("number");
  });

  it("reads a workbook as base64 and sends it as the xlsx format", async () => {
    let sent: Record<string, unknown> | null = null;
    mockApi((method, url, body) => {
      if (method === "POST" && url.endsWith("/import")) {
        sent = body as Record<string, unknown>;
        return { status: 201, body: IMPORTED };
      }
      return { status: 404 };
    });

    render(<Harness />);

    chooseFile("polars.xlsx", new Uint8Array([0x50, 0x4b, 0x03, 0x04]));
    const submit = screen.getByRole("button", { name: /import polar/i });
    await waitFor(() => expect(submit).toBeEnabled());
    fireEvent.click(submit);

    await waitFor(() => expect(sent).not.toBeNull());
    const payload = sent as unknown as Record<string, unknown>;
    expect(payload.format).toBe("xlsx");
    expect(payload.data).toBe(btoa("PK\u0003\u0004"));
  });

  it("previews the first rows of a CSV and marks the chosen header row", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    chooseFile("j120.csv", CSV);

    const preview = await screen.findByTestId("polar-preview");
    expect(preview).toHaveTextContent("TWA/TWS,4,6,8");
    expect(preview.querySelectorAll("li")).toHaveLength(3);
    expect(preview.querySelector('[data-testid="polar-preview-head"]')).toHaveTextContent(
      "row 0",
    );

    fireEvent.change(screen.getByLabelText(/header row/i), { target: { value: "1" } });
    expect(preview.querySelector('[data-testid="polar-preview-head"]')).toHaveTextContent(
      "row 1",
    );
  });

  it("keeps the import disabled until a file is chosen", async () => {
    const fetchMock = mockApi(() => ({ status: 404 }));

    render(<Harness />);

    const submit = screen.getByRole("button", { name: /import polar/i });
    expect(submit).toBeDisabled();

    chooseFile("j120.csv", CSV);
    await waitFor(() => expect(submit).toBeEnabled());
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
