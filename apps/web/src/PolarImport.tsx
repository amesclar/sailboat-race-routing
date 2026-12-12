// Importing a polar from a file the crew already has: a CSV or an Excel workbook. The mapping
// inputs exist because no two exports agree on where the table starts — one boat's sheet has a
// title in row 0 and the angles in column 2. The operator says which row and column hold the grid,
// the API applies it, and a refused cell comes back with its coordinates rather than a shrug.

import { type ChangeEvent, type FormEvent, useState } from "react";

import type { Confidence, PolarSet } from "./PolarView";

const CONFIDENCE_CHOICES: { value: Confidence; label: string }[] = [
  { value: "measured", label: "measured" },
  { value: "generic", label: "generic" },
  { value: "estimated", label: "estimated" },
];

/** A chosen file, read the way both polar forms send it. */
export type Upload = {
  fileName: string;
  format: "csv" | "xlsx";
  /** CSV text, or base64 for a workbook. */
  data: string;
  preview: string[];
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

export async function readUpload(file: File): Promise<Upload> {
  const format = formatOf(file.name);
  if (format === "xlsx") {
    const bytes = new Uint8Array(await file.arrayBuffer());
    return { fileName: file.name, format, data: toBase64(bytes), preview: [] };
  }
  const text = await file.text();
  const preview = text
    .split(/\r?\n/)
    .filter((line) => line.trim().length > 0)
    .slice(0, 6);
  return { fileName: file.name, format, data: text, preview };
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
const ACCENT_BUTTON =
  "cursor-pointer self-start rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] " +
  "py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50";

/**
 * The sample table, offered wherever the polar card is (SCRUM-1013).
 *
 * It sits outside the import form on purpose: the form is closed while a boat already holds a
 * table, and a crew with no file of its own needs the sample before it opens the form.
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
  disabled = false,
  onImported,
  onError,
}: {
  boatId: number | null;
  disabled?: boolean;
  onImported: (set: PolarSet) => void | Promise<void>;
  onError: (message: string) => void;
}) {
  const [upload, setUpload] = useState<Upload | null>(null);
  const [name, setName] = useState("");
  const [source, setSource] = useState("");
  const [confidence, setConfidence] = useState<Confidence>("measured");
  const [headerRow, setHeaderRow] = useState("0");
  const [twaColumn, setTwaColumn] = useState("0");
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
        if (!name) {
          setName(chosen.name.replace(/\.(csv|xlsx)$/i, ""));
        }
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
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
          name: name.trim() || upload.fileName,
          format: upload.format,
          data: upload.data,
          // Emptied on purpose: the card then says no source was given (SCRUM-1040).
          source: source.trim(),
          confidence,
          header_row: Number(headerRow),
          twa_column: Number(twaColumn),
        });
        await onImported(created);
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      } finally {
        setBusy(false);
      }
    })();
  };

  const header = Number(headerRow);

  return (
    <form
      className="flex flex-col gap-3 rounded-[0.6rem] border border-dashed border-hairline p-[0.9rem]"
      onSubmit={submit}
      aria-label="Import a polar"
    >
      <h3 className="m-0 text-base font-bold">Import a polar</h3>
      <p className={NOTE}>
        A CSV or Excel table of boatspeed by true wind angle and true wind speed. Say which row holds
        the wind speeds and which column holds the angles; the rest of the grid is read from there.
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

      {upload?.preview.length ? (
        <ol
          className="m-0 list-none overflow-x-auto rounded-lg bg-chart px-3 py-2 text-xs"
          data-testid="polar-preview"
        >
          {upload.preview.map((line, index) => (
            <li
              key={`${index}-${line}`}
              className={index === header ? "whitespace-nowrap text-accent" : "whitespace-nowrap text-muted"}
              data-testid={index === header ? "polar-preview-head" : undefined}
            >
              <span className="inline-block w-[3.6rem] opacity-70">row {index}</span>{" "}
              <code>{line}</code>
            </li>
          ))}
        </ol>
      ) : null}

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Name
          <input
            className={INPUT}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="ORC certificate 2025"
          />
        </label>
        <label className={LABEL}>
          Source
          <input
            className={INPUT}
            value={source}
            onChange={(event) => setSource(event.target.value)}
            placeholder="a designer's table, a measurement run, a rating office"
          />
        </label>
        <label className={LABEL}>
          Confidence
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
          Header row
          <input
            type="number"
            className={INPUT}
            min={0}
            value={headerRow}
            onChange={(event) => setHeaderRow(event.target.value)}
          />
        </label>
        <label className={LABEL}>
          TWA column
          <input
            type="number"
            className={INPUT}
            min={0}
            value={twaColumn}
            onChange={(event) => setTwaColumn(event.target.value)}
          />
        </label>
      </div>

      <p className={NOTE}>
        Say in one line where the numbers come from. You can leave it empty: the card then reads
        “source not given” beside the day you loaded it. Row and column are counted from zero. Only
        the importer knows whether a table was measured, so the confidence you pick is stored as-is
        and shown with every speed.
      </p>

      <button
        type="submit"
        className={ACCENT_BUTTON}
        disabled={disabled || busy || upload === null}
      >
        Import polar
      </button>
    </form>
  );
}
