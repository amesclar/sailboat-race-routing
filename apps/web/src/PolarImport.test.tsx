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
        boatType="J/120"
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
    return {
      ok: status < 400,
      status,
      json: async () => reply,
      text: async () => (typeof reply === "string" ? reply : ""),
    } as Response;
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
    fireEvent.change(screen.getByLabelText(/tws row/i), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText(/twa column/i), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());

    const payload = sent as unknown as Record<string, unknown>;
    expect(payload.name).toBe("ORC certificate");
    expect(payload.format).toBe("csv");
    expect(payload.data).toBe(CSV);
    expect(payload.source).toBe("certificate US6172, 2025");
    expect(payload.confidence).toBe("generic");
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
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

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
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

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
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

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
    const submit = screen.getByRole("button", { name: /save polar/i });
    await waitFor(() => expect(submit).toBeEnabled());
    fireEvent.click(submit);

    await waitFor(() => expect(sent).not.toBeNull());
    const payload = sent as unknown as Record<string, unknown>;
    expect(payload.format).toBe("xlsx");
    expect(payload.data).toBe(btoa("PK\u0003\u0004"));
  });

  it("groups the fields and shows the short hints (SCRUM-1223)", () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    expect(screen.getByLabelText(/table confidence level/i)).toHaveValue("generic");
    expect(screen.getByText("Blank shows “NA”")).toBeInTheDocument();
    expect(screen.queryByText("Applies to this whole table")).toBeNull();
    expect(screen.getByLabelText(/^name$/i)).toHaveValue("Boat polar");
    expect(screen.getByText("Select CSV or XLSX file or use sample")).toBeInTheDocument();
    expect(screen.getAllByText("Starts at 0")).toHaveLength(2);
  });

  it("previews a CSV as a table and highlights the chosen row and column (SCRUM-1223)", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    chooseFile("j120.csv", CSV);

    const preview = await screen.findByTestId("polar-preview");
    const rows = preview.querySelectorAll("tbody tr");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toHaveTextContent("TWA/TWS");
    expect(rows[0]).toHaveTextContent("4");
    expect(rows[0]).not.toHaveTextContent("row 0");
    expect(preview.querySelector('[data-testid="polar-preview-head"]')).toBe(rows[0]);
    expect(preview.querySelectorAll('[data-angle-column="true"]')).toHaveLength(3);

    fireEvent.change(screen.getByLabelText(/tws row/i), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText(/twa column/i), { target: { value: "2" } });
    expect(preview.querySelector('[data-testid="polar-preview-head"]')).toBe(rows[1]);
    const marked = rows[1].querySelectorAll('[data-angle-column="true"]');
    expect(marked).toHaveLength(1);
    expect(marked[0]).toHaveTextContent("5.76");

    fireEvent.change(screen.getByLabelText(/tws row/i), { target: { value: "9" } });
    expect(screen.getByText("Out of range (0–2)")).toBeInTheDocument();
  });

  it("previews at most ten rows and skips blank and comment lines (SCRUM-1367)", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    const lines = ["# a comment", "", ...Array.from({ length: 20 }, (_, i) => `${i},1,2`)];
    chooseFile("long.csv", lines.join("\n"));

    const preview = await screen.findByTestId("polar-preview");
    expect(preview.querySelectorAll("tbody tr")).toHaveLength(10);
    expect(preview.querySelector("tbody tr")).toHaveTextContent("0");

    fireEvent.change(screen.getByLabelText(/tws row/i), { target: { value: "20" } });
    expect(screen.getByText("Out of range (0–19)")).toBeInTheDocument();
  });

  it("shows a note instead of a preview for an Excel workbook (SCRUM-1223)", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    chooseFile("polars.xlsx", new Uint8Array([0x50, 0x4b, 0x03, 0x04]));

    expect(
      await screen.findByText("Preview is not shown for Excel files. The import reads the first sheet."),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("polar-preview")).toBeNull();
    expect(screen.getAllByText("Starts at 0")).toHaveLength(2);
  });

  it("names the receiving boat type after a file is chosen (SCRUM-1367)", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    expect(screen.queryByTestId("polar-receives")).toBeNull();
    chooseFile("j120.csv", CSV);

    expect(await screen.findByTestId("polar-receives")).toHaveTextContent(
      "J/120 receives polar j120.csv",
    );
  });

  it("sends the default name Boat polar when the crew leaves it alone (SCRUM-1367)", async () => {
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
    fireEvent.click(screen.getByRole("button", { name: /save polar/i }));

    await waitFor(() => expect(sent).not.toBeNull());
    expect((sent as unknown as Record<string, unknown>).name).toBe("Boat polar");
  });

  it("loads the sample file from the sample button and shows the same choices (SCRUM-1367)", async () => {
    mockApi((_method, url) =>
      url === "/api/v1/polar-sets/sample" ? { body: CSV } : { status: 404 },
    );

    render(<Harness />);

    fireEvent.click(screen.getByTestId("use-polar-sample"));

    expect(await screen.findByTestId("polar-receives")).toHaveTextContent(
      "J/120 receives polar polar-sample.csv",
    );
    expect(screen.getByTestId("polar-preview")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /save polar/i })).toBeEnabled();
  });

  it("does not draw the chosen file's chart until View chart is pressed (SCRUM-1367)", async () => {
    mockApi(() => ({ status: 404 }));

    render(<Harness />);

    chooseFile("j120.csv", CSV);
    await screen.findByTestId("polar-preview");
    expect(screen.queryByTestId("polar-chart")).toBeNull();
    const button = screen.getByRole("button", { name: "View chart" });

    fireEvent.click(button);
    expect(screen.getByTestId("polar-chart")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hide chart" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Hide chart" }));
    expect(screen.queryByTestId("polar-chart")).toBeNull();
  });

  it("keeps the import disabled until a file is chosen", async () => {
    const fetchMock = mockApi(() => ({ status: 404 }));

    render(<Harness />);

    const submit = screen.getByRole("button", { name: /save polar/i });
    expect(submit).toBeDisabled();

    chooseFile("j120.csv", CSV);
    await waitFor(() => expect(submit).toBeEnabled());
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
