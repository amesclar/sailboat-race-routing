// Adding a hull, and the polar table every boat of it starts from (SCRUM-951).
//
// The table is read exactly as Import a table reads one — a CSV, or an Excel workbook with the row
// and column that hold the grid named — so a crew that has a file for one hull does not learn a
// second way to give it. The type is stored once; a boat of it copies the table when it is saved.

import { type ChangeEvent, type FormEvent, useState } from "react";

import { type BoatType, postJson } from "./api";
import { type Upload, readUpload } from "./PolarImport";

const NOTE = "m-0 max-w-[60ch] text-sm text-muted";
const LABEL = "flex flex-col gap-1 text-sm text-muted";
const INPUT =
  "rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink";
const ACCENT_BUTTON =
  "cursor-pointer self-start rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] " +
  "py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50";

/** A blank field is no measurement: the API stores null, and the form leaves the boat's value. */
function metresOf(text: string): number | null {
  const value = Number(text.trim());
  return text.trim() === "" || !Number.isFinite(value) || value <= 0 ? null : value;
}

export function AddBoatType({
  disabled = false,
  onAdded,
  onError,
}: {
  disabled?: boolean;
  onAdded: (created: BoatType) => void | Promise<void>;
  onError: (message: string) => void;
}) {
  const [name, setName] = useState("");
  const [loa, setLoa] = useState("");
  const [beam, setBeam] = useState("");
  const [draft, setDraft] = useState("");
  const [source, setSource] = useState("");
  const [headerRow, setHeaderRow] = useState("0");
  const [twaColumn, setTwaColumn] = useState("0");
  const [upload, setUpload] = useState<Upload | null>(null);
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
        if (!source) {
          setSource(chosen.name);
        }
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      }
    })();
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (upload === null) {
      onError("Choose a CSV or Excel file with the type's table first.");
      return;
    }
    setBusy(true);
    void (async () => {
      try {
        const created = await postJson<BoatType>("/api/v1/boat-types", {
          name: name.trim(),
          loa_m: metresOf(loa),
          beam_m: metresOf(beam),
          draft_m: metresOf(draft),
          format: upload.format,
          data: upload.data,
          source: source.trim() || upload.fileName,
          header_row: Number(headerRow),
          twa_column: Number(twaColumn),
        });
        await onAdded(created);
      } catch (reason) {
        onError(reason instanceof Error ? reason.message : String(reason));
      } finally {
        setBusy(false);
      }
    })();
  };

  return (
    <form
      className="flex flex-col gap-3 rounded-[0.6rem] border border-dashed border-hairline p-[0.9rem]"
      onSubmit={submit}
      aria-label="Add a type"
      data-testid="add-boat-type-form"
    >
      <h3 className="m-0 text-base font-bold">Add a type</h3>
      <p className={NOTE}>
        A hull that is not in the Class list. Its table is read exactly as <strong>Import a
        table</strong> reads one, and every boat of the type starts with a copy of it when the boat
        is saved.
      </p>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Type name
          <input
            className={INPUT}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Express 37"
            data-testid="boat-type-name"
          />
        </label>
        <label className={LABEL}>
          LOA, m
          <input
            className={INPUT}
            type="number"
            step="0.01"
            min={0}
            value={loa}
            onChange={(event) => setLoa(event.target.value)}
          />
        </label>
        <label className={LABEL}>
          Beam, m
          <input
            className={INPUT}
            type="number"
            step="0.01"
            min={0}
            value={beam}
            onChange={(event) => setBeam(event.target.value)}
          />
        </label>
        <label className={LABEL}>
          Draft, m
          <input
            className={INPUT}
            type="number"
            step="0.01"
            min={0}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
      </div>

      <label className={LABEL}>
        Table
        <input
          type="file"
          className={INPUT}
          accept=".csv,.xlsx"
          onChange={choose}
          disabled={disabled || busy}
          aria-label="Type polar file"
          data-testid="boat-type-file"
        />
      </label>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Source
          <input
            className={INPUT}
            value={source}
            onChange={(event) => setSource(event.target.value)}
            placeholder="express37.csv"
          />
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
        Row and column are counted from zero. The measurements are optional: leave one blank and
        the boat form keeps the value it shows.
      </p>

      <button
        type="submit"
        className={ACCENT_BUTTON}
        disabled={disabled || busy || name.trim() === "" || upload === null}
        data-testid="save-boat-type"
      >
        Add the type
      </button>
    </form>
  );
}
