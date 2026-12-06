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
    <div className="place-capture">
      <label className="intake-field">
        Chart position
        <input
          aria-label={`Chart position of ${name}`}
          value={position}
          disabled={disabled || busy}
          placeholder="48 35.42 N 122 59.11 W"
          onChange={(event) => setPosition(event.target.value)}
        />
      </label>
      <label className="intake-field">
        Kind
        <select
          aria-label={`Kind of ${name}`}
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
        disabled={disabled || busy || position.trim() === ""}
        onClick={() => void save()}
      >
        Save as a place
      </button>
      {error ? (
        <p className="panel-error" role="alert">
          {error}
        </p>
      ) : null}
      {saved ? (
        <p className="place-saved" data-testid={`place-saved-${saved.code}`}>
          <strong>{saved.code}</strong> {saved.coordinate_minutes} · {saved.coordinate_decimal} —{" "}
          {saved.status}, {precisionLabel(saved)}
          {saved.needs_review ? " · captured too far out; check it" : ""}
          <span className="panel-note"> The documents do not give this position; the crew does.</span>
        </p>
      ) : null}
    </div>
  );
}
