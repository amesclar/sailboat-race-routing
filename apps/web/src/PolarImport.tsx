// Importing a polar from a file the crew already has: a CSV or an Excel workbook. The mapping
// inputs exist because no two exports agree on where the table starts — one boat's sheet has a
// title in row 0 and the angles in column 2. The operator says which row and column hold the grid,
// the API applies it, and a refused cell comes back with its coordinates rather than a shrug.
// A CSV is previewed as a table; Excel files are read on the server only.

import { type ChangeEvent, type FormEvent, useState } from "react";

import type { Confidence, PolarSet } from "./PolarView";
import { PolarChart, type PolarPoint } from "./PolarChart";
import { DEFAULT_SETTINGS } from "./settings";
import type { Units } from "./units";

const CONFIDENCE_CHOICES: { value: Confidence; label: string }[] = [
  { value: "measured", label: "measured" },
  { value: "generic", label: "generic" },
  { value: "estimated", label: "estimated" },
];

/** How many CSV rows the preview shows (SCRUM-1367). */
const PREVIEW_LINES = 10;

/** A chosen file, read the way both polar forms send it. */
export type Upload = {
  fileName: string;
  format: "csv" | "xlsx";
  /** CSV text, or base64 for a workbook. */
  data: string;
  /** The first rows of a CSV table, as cells; empty for a workbook. */
  preview: string[][];
  /** How many data rows the whole CSV has, blank and comment lines skipped. */
  rowCount: number;
  /** How many columns the widest CSV row has. */
  columnCount: number;
};

function formatOf(fileName: string): "csv" | "xlsx" {
  return fileName.toLowerCase().endsWith(".xlsx") ? "xlsx" : "csv";
}

function toBase64(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary);
}

/** Split one CSV line as the API does: comma, semicolon or tab, with padding and quotes gone. */
function cellsOf(line: string): string[] {
  const delimiter = line.includes(";") ? ";" : line.includes("\t") ? "\t" : ",";
  return line
    .split(delimiter)
    .map((cell) => cell.trim().replace(/^["']+|["']+$/g, ""));
}

/** Read the CSV rows the preview shows, plus the table's true size for the range hints. */
function readRows(text: string): Pick<Upload, "preview" | "rowCount" | "columnCount"> {
  const rows = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0 && !line.startsWith("#"))
    .map(cellsOf);
  const columnCount = rows.reduce((widest, row) => Math.max(widest, row.length), 0);
  return { preview: rows.slice(0, PREVIEW_LINES), rowCount: rows.length, columnCount };
}

/** Read the speeds out of a CSV table with the chosen row and column (SCRUM-1367). */
function pointsOf(text: string, headerRow: number, twaColumn: number): PolarPoint[] {
  const rows = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0 && !line.startsWith("#"))
    .map(cellsOf);
  const header = rows[headerRow] ?? [];
  const twsList = header.slice(twaColumn + 1).map(Number);
  const points: PolarPoint[] = [];
  for (let r = headerRow + 1; r < rows.length; r += 1) {
    const row = rows[r];
    if (row[twaColumn] === undefined || row[twaColumn] === "") {
      continue;
    }
    const twa = Number(row[twaColumn]);
    if (!Number.isFinite(twa)) {
      continue;
    }
    for (let c = twaColumn + 1; c < row.length; c += 1) {
      const tws = twsList[c - (twaColumn + 1)];
      if (row[c] === undefined || row[c] === "") {
        continue;
      }
      const speed = Number(row[c]);
      if (Number.isFinite(tws) && Number.isFinite(speed)) {
        points.push({ twa_deg: twa, tws_knots: tws, speed_knots: speed });
      }
    }
  }
  return points;
}

export async function readUpload(file: File): Promise<Upload> {
  const format = formatOf(file.name);
  if (format === "xlsx") {
    const bytes = new Uint8Array(await file.arrayBuffer());
    return {
      fileName: file.name,
      format,
      data: toBase64(bytes),
      preview: [],
      rowCount: 0,
      columnCount: 0,
    };
  }
  const text = await file.text();
  return { fileName: file.name, format, data: text, ...readRows(text) };
}

/** POST a polar, keeping the API's `detail` when it refuses the file. */
async function importPolar(url: string, payload: unknown): Promise<PolarSet> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    let detail = `POST ${url} answered ${response.status}`;
    try {
      const body: unknown = await response.json();
      if (body && typeof body === "object" && "detail" in body) {
        const candidate = (body as { detail: unknown }).detail;
        if (typeof candidate === "string") {
          detail = candidate;
        }
      }
    } catch {
      // The refusal was not JSON; the status line is what is left to say.
    }
    throw new Error(detail);
  }
  return (await response.json()) as PolarSet;
}

const NOTE = "m-0 max-w-[60ch] text-sm text-muted";
const LABEL = "flex flex-col gap-1 text-sm text-muted";
const INPUT =
  "rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink";
const HINT = "m-0 text-xs text-muted";
const HINT_ALERT = "m-0 text-xs text-alert-ink";
const ACCENT_BUTTON =
  "cursor-pointer self-start rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] " +
  "py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50";

/**
 * The sample table, offered wherever the polar card is (SCRUM-1013).
 */
export function SampleDownload() {
  return (
    <p className={NOTE}>
      No table yet?{" "}
      <a
        className="text-accent"
        href="/api/v1/polar-sets/sample"
        download="polar-sample.csv"
        data-testid="download-polar-sample"
      >
        Download a sample
      </a>{" "}
      — a four-row CSV the importer accepts as it stands.
    </p>
  );
}

export function PolarImport({
  boatId,
  boatType,
  units = DEFAULT_SETTINGS.units,
  disabled = false,
  onImported,
  onError,
}: {
  boatId: number | null;
  /** The type that receives the table, named in the chosen-file line (SCRUM-1367). */
  boatType?: string | null;
  units?: Units;
  disabled?: boolean;
  onImported: (set: PolarSet, fileName?: string) => void | Promise<void>;
  onError: (message: string) => void;
}) {
  const [upload, setUpload] = useState<Upload | null>(null);
  const [name, setName] = useState("Boat polar");
  const [source, setSource] = useState("");
  const [confidence, setConfidence] = useState<Confidence>("generic");
  const [headerRow, setHeaderRow] = useState("0");
  const [twaColumn, setTwaColumn] = useState("0");
  const [chartOpen, setChartOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const choose = (event: ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0];
    if (!chosen) {
      return;
    }
    void (async () => {
      try {
        const loaded = await readUpload(chosen);
        setUpload(loaded);
        setChartOpen(false);
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      }
    })();
  };

  const useSample = () => {
    setBusy(true);
    void (async () => {
      try {
        const response = await fetch("/api/v1/polar-sets/sample");
        if (!response.ok) {
          throw new Error(`GET /api/v1/polar-sets/sample answered ${response.status}`);
        }
        const text = await response.text();
        setUpload({
          fileName: "polar-sample.csv",
          format: "csv",
          data: text,
          ...readRows(text),
        });
        setChartOpen(false);
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      } finally {
        setBusy(false);
      }
    })();
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (boatId === null || upload === null) {
      onError("Choose a CSV or Excel file first.");
      return;
    }
    setBusy(true);
    void (async () => {
      try {
        const created = await importPolar(`/api/v1/boats/${boatId}/polar-sets/import`, {
          name: name.trim() || "Boat polar",
          format: upload.format,
          data: upload.data,
          // Emptied on purpose: the card then says no source was given (SCRUM-1040).
          source: source.trim(),
          confidence,
          header_row: Number(headerRow),
          twa_column: Number(twaColumn),
        });
        await onImported(created, upload.fileName);
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      } finally {
        setBusy(false);
      }
    })();
  };

  const header = Number(headerRow);
  const angleColumn = Number(twaColumn);
  const csv = upload?.format === "csv" && upload.rowCount > 0;
  const headerBad =
    csv && (!Number.isInteger(header) || header < 0 || header >= upload.rowCount);
  const angleBad =
    csv && (!Number.isInteger(angleColumn) || angleColumn < 0 || angleColumn >= upload.columnCount);
  const headerHint = headerBad ? `Out of range (0–${upload.rowCount - 1})` : "Starts at 0";
  const angleHint = angleBad
    ? `Out of range (0–${upload.columnCount - 1})`
    : "Starts at 0";
  const uploadPoints =
    upload !== null && upload.format === "csv" && upload.rowCount > 0
      ? pointsOf(upload.data, header, angleColumn)
      : [];

  return (
    <form
      className="flex flex-col gap-4 rounded-[0.6rem] border border-dashed border-hairline p-[0.9rem]"
      onSubmit={submit}
      aria-label="Add polar"
    >
      <h3 className="m-0 text-base font-bold">Add polar</h3>
      <p className={NOTE}>
        Receiving boat type: <b>{boatType ?? "The current boat"}</b>. A polar belongs to the boat
        type, and a boat reads the polar of its type. Plans use data the crew provides; it is not
        verified and is for planning only.
      </p>

      <label className={LABEL}>
        File
        <input
          type="file"
          className={INPUT}
          id="polar-import-file"
          accept=".csv,.xlsx"
          onChange={choose}
          disabled={disabled || busy}
          aria-label="Polar file"
        />
      </label>
      <p className={HINT} data-testid="polar-file-hint">
        Select CSV or XLSX file or use sample
      </p>
      <button
        type="button"
        className={ACCENT_BUTTON}
        onClick={useSample}
        disabled={disabled || busy}
        data-testid="use-polar-sample"
      >
        Sample J/120 polar
      </button>

      {upload ? (
        <p className={NOTE} data-testid="polar-receives">
          {boatType ?? "The boat type"} receives polar {upload.fileName}
        </p>
      ) : null}

      {upload?.format === "xlsx" ? (
        <p className={HINT} data-testid="polar-preview-note">
          Preview is not shown for Excel files. The import reads the first sheet.
        </p>
      ) : null}

      {upload && upload.preview.length > 0 ? (
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-medium text-muted">Preview — top 10 lines</span>
            <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
              <span className="inline-flex items-center gap-1.5">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-sm border border-accent/60 bg-accent/15"
                  aria-hidden="true"
                />
                Wind-speed row
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-sm border border-good/60 bg-good/15"
                  aria-hidden="true"
                />
                Angle column
              </span>
            </div>
          </div>
          <div className="max-h-64 overflow-auto rounded-lg border border-hairline bg-chart px-3 py-2">
            <table className="border-collapse text-left text-xs" data-testid="polar-preview">
              <tbody>
                {upload.preview.map((row, rowIndex) => {
                  const isHeader = rowIndex === header;
                  return (
                    <tr key={rowIndex} data-testid={isHeader ? "polar-preview-head" : undefined}>
                      {row.map((cell, cellIndex) => {
                        const isAngle = cellIndex === angleColumn;
                        const highlight =
                          isHeader && isAngle
                            ? "border-accent bg-accent/25 font-semibold text-ink"
                            : isHeader
                              ? "border-accent/60 bg-accent/15 text-ink"
                              : isAngle
                                ? "border-good/60 bg-good/15 text-ink"
                                : "border-transparent text-muted";
                        return (
                          <td
                            key={cellIndex}
                            className={`whitespace-nowrap rounded border px-2 py-0.5 tabular-nums ${highlight}`}
                            data-angle-column={isAngle ? "true" : undefined}
                          >
                            {cell || "—"}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {upload ? (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              className={ACCENT_BUTTON}
              aria-expanded={chartOpen}
              data-testid="show-upload-chart"
              onClick={() => setChartOpen((open) => !open)}
            >
              {chartOpen ? "Hide chart" : "View chart"}
            </button>
            <span className={HINT}>The chart is drawn only when you press View chart.</span>
          </div>
          {chartOpen ? (
            upload.format === "xlsx" ? (
              <p className={HINT}>Chart is not shown for Excel files.</p>
            ) : uploadPoints.length > 0 ? (
              <PolarChart points={uploadPoints} units={units} />
            ) : (
              <p className={HINT}>No speeds could be read with these row and column numbers.</p>
            )
          ) : null}
        </div>
      ) : null}

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Name
          <input
            className={INPUT}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Boat polar"
          />
        </label>
        <label className={LABEL}>
          Source
          <input
            className={INPUT}
            value={source}
            onChange={(event) => setSource(event.target.value)}
            placeholder="Where does it come from?"
          />
          <span className={HINT}>Blank shows “NA”</span>
        </label>
      </div>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Table confidence level
          <select
            className={INPUT}
            value={confidence}
            onChange={(event) => setConfidence(event.target.value as Confidence)}
          >
            {CONFIDENCE_CHOICES.map((choice) => (
              <option key={choice.value} value={choice.value}>
                {choice.label}
              </option>
            ))}
          </select>
        </label>
        <label className={LABEL}>
          TWS row
          <input
            type="number"
            className={INPUT}
            min={0}
            value={headerRow}
            onChange={(event) => setHeaderRow(event.target.value)}
            aria-describedby="polar-wind-speed-row-hint"
          />
          <span id="polar-wind-speed-row-hint" className={headerBad ? HINT_ALERT : HINT}>
            {headerHint}
          </span>
        </label>
        <label className={LABEL}>
          TWA column
          <input
            type="number"
            className={INPUT}
            min={0}
            value={twaColumn}
            onChange={(event) => setTwaColumn(event.target.value)}
            aria-describedby="polar-angle-column-hint"
          />
          <span id="polar-angle-column-hint" className={angleBad ? HINT_ALERT : HINT}>
            {angleHint}
          </span>
        </label>
      </div>

      <button
        type="submit"
        className={ACCENT_BUTTON}
        disabled={disabled || busy || upload === null}
      >
        Save polar
      </button>
    </form>
  );
}
