// One mark's capture: the position typed the way the chart prints it, the kind of thing it is, and
// the honesty labels that come back from the library.
//
// The place saved here is the crew's, never the document's: it is stored as `captured`, with the
// method that found it and the precision that method implies. The server parses the text, so the
// screen cannot disagree with the library about what was typed.

import { useState } from "react";

import { type Place, type PlaceKind, describe, postJson } from "./api";
import { PLACE_KINDS, precisionLabel } from "./places";

export function PlaceCapture({
  venue,
  name,
  disabled = false,
  onSaved,
}: {
  venue: string;
  name: string;
  disabled?: boolean;
  onSaved: (place: Place) => void;
}) {
  const [position, setPosition] = useState("");
  const [kind, setKind] = useState<PlaceKind>("buoy");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<Place | null>(null);

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const place = await postJson<Place>("/api/v1/places", {
        venue,
        name,
        position,
        kind,
      });
      setSaved(place);
      onSaved(place);
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    /* `contents`: the two fields and the button take their place on the mark row’s own flow. */
    <div className="contents">
      <label className="flex flex-col gap-[0.35rem] text-[0.8rem] text-muted">
        Chart position
        <input
          aria-label={`Chart position of ${name}`}
          className="w-full rounded-[0.35rem] border border-hairline bg-sea px-[0.45rem] py-[0.35rem] text-ink"
          value={position}
          disabled={disabled || busy}
          placeholder="48 35.42 N 122 59.11 W"
          onChange={(event) => setPosition(event.target.value)}
        />
      </label>
      <label className="flex flex-col gap-[0.35rem] text-[0.8rem] text-muted">
        Kind
        <select
          aria-label={`Kind of ${name}`}
          className="w-full rounded-[0.35rem] border border-hairline bg-sea px-[0.45rem] py-[0.35rem] text-ink"
          value={kind}
          disabled={disabled || busy}
          onChange={(event) => setKind(event.target.value as PlaceKind)}
        >
          {PLACE_KINDS.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] text-accent disabled:cursor-default disabled:opacity-50"
        disabled={disabled || busy || position.trim() === ""}
        onClick={() => void save()}
      >
        Save as a place
      </button>
      {error ? (
        <p
          className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink"
          role="alert"
        >
          {error}
        </p>
      ) : null}
      {saved ? (
        <p className="m-0 text-[0.75rem] text-good" data-testid={`place-saved-${saved.code}`}>
          <strong>{saved.code}</strong> {saved.coordinate_minutes} · {saved.coordinate_decimal} —{" "}
          {saved.status}, {precisionLabel(saved)}
          {saved.needs_review ? " · captured too far out; check it" : ""}
          <span className="text-sm text-muted"> The documents do not give this position; the crew does.</span>
        </p>
      ) : null}
    </div>
  );
}
