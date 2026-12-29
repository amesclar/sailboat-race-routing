// Adding or editing a boat type, with the polar table assigned to it (SCRUM-951, SCRUM-1363,
// SCRUM-1366). A type links to one existing polar; Create a polar takes the crew to the Polars
// fold to upload a table first.

import { type FormEvent, useState } from "react";

import { type BoatType, postJson, putJson } from "./api";
import { lengthLabel, lengthValue, type LengthUnit, lengthInMetres, type Units } from "./units";

const NOTE = "m-0 max-w-[60ch] text-sm text-muted";
const LABEL = "flex flex-col gap-1 text-sm text-muted";
const INPUT =
  "rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink";
const ACCENT_BUTTON =
  "cursor-pointer self-start rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] " +
  "py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50";

/** One existing polar table the picker offers (id, name and the type that owns it). */
export type PolarChoice = {
  id: number;
  name: string;
  type?: string;
};

const POLAR_REFUSAL = "Please assign a boat polar or create a polar then assign.";

/** A typed measurement in metres for the API; blank or not positive reads as no measurement. */
function metresOf(text: string, unit: LengthUnit): number | null {
  const value = Number(text.trim());
  return text.trim() === "" || !Number.isFinite(value) || value <= 0
    ? null
    : lengthInMetres(value, unit);
}

/** A stored measurement as the form reads it, in the page's unit, or blank when none is stored. */
function shownLength(metres: number | null | undefined, unit: LengthUnit): string {
  return metres === null || metres === undefined ? "" : lengthValue(metres, unit).toFixed(2);
}

export function AddBoatType({
  disabled = false,
  units,
  editing = null,
  polars = [],
  onAdded,
  onError,
  onCancel,
  onCreatePolar,
}: {
  disabled?: boolean;
  units: Units;
  /** The type this form changes; null adds a new type (SCRUM-1366). */
  editing?: BoatType | null;
  /** The existing polar tables the Boat polar picker offers. */
  polars?: PolarChoice[];
  onAdded: (saved: BoatType) => void | Promise<void>;
  onError: (message: string) => void;
  onCancel?: () => void;
  /** Take the crew to the Polars fold with the Add polar form open (SCRUM-1366). */
  onCreatePolar?: () => void;
}) {
  const [name, setName] = useState(editing?.name ?? "");
  const [loa, setLoa] = useState(shownLength(editing?.loa_m, units.length));
  const [beam, setBeam] = useState(shownLength(editing?.beam_m, units.length));
  const [draft, setDraft] = useState(shownLength(editing?.draft_m, units.depth));
  const [polarId, setPolarId] = useState(
    editing?.polar_set_id === null || editing?.polar_set_id === undefined
      ? ""
      : String(editing.polar_set_id),
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (name.trim() === "") {
      setError("Name is required.");
      return;
    }
    if (polarId === "") {
      setError(POLAR_REFUSAL);
      return;
    }
    setBusy(true);
    void (async () => {
      try {
        // An untouched measurement keeps the stored metres exactly, so a switch to feet does not
        // round the other two numbers when only one field was edited.
        const shownLoa = shownLength(editing?.loa_m, units.length);
        const shownBeam = shownLength(editing?.beam_m, units.length);
        const shownDraft = shownLength(editing?.draft_m, units.depth);
        const body = {
          name: name.trim(),
          loa_m: editing !== null && loa === shownLoa ? editing.loa_m : metresOf(loa, units.length),
          beam_m: editing !== null && beam === shownBeam ? editing.beam_m : metresOf(beam, units.length),
          draft_m: editing !== null && draft === shownDraft ? editing.draft_m : metresOf(draft, units.depth),
          polar_set_id: Number(polarId),
        };
        const saved =
          editing === null
            ? await postJson<BoatType>("/api/v1/boat-types", body)
            : await putJson<BoatType>(`/api/v1/boat-types/${editing.id}`, body);
        await onAdded(saved);
      } catch (reason) {
        const message = reason instanceof Error ? reason.message : String(reason);
        setError(message);
        onError(message);
      } finally {
        setBusy(false);
      }
    })();
  };

  return (
    <form
      className="flex flex-col gap-3 rounded-[0.6rem] border border-dashed border-hairline p-[0.9rem]"
      onSubmit={submit}
      aria-label={editing === null ? "Add a type" : "Edit a type"}
      data-testid="add-boat-type-form"
    >
      <h3 className="m-0 text-base font-bold">{editing === null ? "Add a type" : "Edit type"}</h3>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <label className={LABEL}>
          Name
          <input
            className={INPUT}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Express 37"
            data-testid="boat-type-name"
          />
        </label>
        <label className={LABEL}>
          LOA, {lengthLabel(units.length)}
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
          Beam, {lengthLabel(units.length)}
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
          Draft, {lengthLabel(units.depth)}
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

      <p className={NOTE}>
        The units follow the settings value ({units.length === "ft" ? "ft" : "m"}). The measurements
        are optional: leave one blank and the boat form keeps the value it shows.
      </p>

      <div className="grid grid-cols-[minmax(12rem,1fr)_auto] items-end gap-3">
        <label className={LABEL}>
          Boat polar
          <select
            className={INPUT}
            value={polarId}
            onChange={(event) => setPolarId(event.target.value)}
            data-testid="type-polar"
          >
            <option value="">— choose a polar —</option>
            {polars.map((candidate) => (
              <option key={candidate.id} value={candidate.id}>
                {candidate.name}
                {candidate.type === undefined ? "" : ` (${candidate.type})`}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className={ACCENT_BUTTON}
          disabled={disabled || busy}
          data-testid="create-polar-for-type"
          onClick={() => onCreatePolar?.()}
        >
          Create a polar
        </button>
      </div>

      <p className={NOTE}>{POLAR_REFUSAL}</p>
      {error === null ? null : (
        <p
          className="m-0 rounded-[0.4rem] border border-alert-edge bg-alert-bg px-2 py-1 text-[0.78rem] text-alert-ink"
          role="alert"
          data-testid="type-error"
        >
          {error}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          className={ACCENT_BUTTON}
          disabled={disabled || busy || name.trim() === ""}
          data-testid="save-boat-type"
        >
          {editing === null ? "Add the type" : "Save the type"}
        </button>
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          disabled={busy}
          data-testid="cancel-boat-type"
          onClick={() => onCancel?.()}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
