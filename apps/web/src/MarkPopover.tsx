// One mark, opened on the chart: its name, its position, the side to leave it on and the crew's own
// words about it (SCRUM-745).
//
// Two of these fields are different kinds of thing, and the difference is the point. `rounding` is a
// constraint the planner reads — port, starboard, or none — so the routing algorithm can tell a rule
// from a remark; `note` is the crew's annotation and nothing reads it but a person. The server has
// held `rounding` on every stored mark since the SI/NOR intake (SCRUM-621); this is the chart's way
// of setting it. The popover is a plain component with its own drafts so the edits are testable in
// jsdom, where the map itself is not.

import { type KeyboardEvent, useState } from "react";

import type { Waypoint } from "./waypoints";

const SIDES: { value: string; label: string }[] = [
  { value: "none", label: "Round it (no side)" },
  { value: "port", label: "Keep to port" },
  { value: "starboard", label: "Keep to starboard" },
];

/** The constraint as the algorithm reads it: a closed set, never free text. */
function sideOf(waypoint: Waypoint): string {
  return waypoint.rounding ?? "none";
}

export function MarkPopover({
  frame,
  waypoint,
  point,
  onEdit,
  onMove,
  onDelete,
  onClose,
}: {
  /** `WP03`: the mark's label on the chart, which is what the crew is pointing at. */
  frame: string;
  waypoint: Waypoint;
  /** Where the marker sits in the chart element, so the popover can be anchored to it. */
  point: { x: number; y: number };
  onEdit: (change: Partial<Waypoint>) => void;
  onMove: () => void;
  onDelete: () => void;
  onClose: () => void;
}) {
  // Drafts, so a half-typed coordinate is not written into the course on every keystroke.
  const [name, setName] = useState(waypoint.name);
  const [latitude, setLatitude] = useState(String(waypoint.latitude));
  const [longitude, setLongitude] = useState(String(waypoint.longitude));
  const [note, setNote] = useState(waypoint.note ?? "");

  // The same mark can change under the popover — a drag, a pick, another row in the table — so the
  // drafts are refilled when the page hands over a different mark or position. Adjusting state
  // during render is React's own answer here: an effect would render the stale draft first and then
  // write it back, which is exactly the flicker this avoids.
  const [seen, setSeen] = useState(waypoint);
  if (seen !== waypoint) {
    setSeen(waypoint);
    setName(waypoint.name);
    setLatitude(String(waypoint.latitude));
    setLongitude(String(waypoint.longitude));
    setNote(waypoint.note ?? "");
  }

  const commitText = () => {
    const trimmed = name.trim();
    if (trimmed !== "" && trimmed !== waypoint.name) {
      onEdit({ name: trimmed });
    }
  };

  const commitCoordinate = (which: "latitude" | "longitude", draft: string) => {
    const value = Number(draft);
    const limit = which === "latitude" ? 90 : 180;
    if (!Number.isFinite(value) || Math.abs(value) > limit) {
      // Not a coordinate: put the mark's own number back rather than writing nonsense.
      const current = which === "latitude" ? waypoint.latitude : waypoint.longitude;
      (which === "latitude" ? setLatitude : setLongitude)(String(current));
      return;
    }
    if (value !== waypoint[which]) {
      onEdit({ [which]: Number(value.toFixed(5)) } as Partial<Waypoint>);
    }
  };

  const commitNote = () => {
    const trimmed = note.trim();
    if (trimmed !== (waypoint.note ?? "")) {
      onEdit({ note: trimmed === "" ? undefined : trimmed });
    }
  };

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
    }
  };

  return (
    <section
      role="dialog"
      aria-label={`Edit ${frame}`}
      onKeyDown={onKeyDown}
      style={{ left: point.x, top: point.y }}
      className="absolute z-[2] flex w-[19rem] -translate-x-1/2 -translate-y-[calc(100%+1.25rem)] flex-col gap-2 rounded-lg border border-hairline bg-panel px-3 py-2 text-[0.8rem] shadow-lg"
      data-testid="mark-popover"
    >
      <header className="flex items-center justify-between gap-2">
        <strong className="tabular-nums text-accent">{frame}</strong>
        <button
          type="button"
          aria-label={`Close ${frame}`}
          className="cursor-pointer border-0 bg-transparent p-0 text-muted [font:inherit]"
          onClick={onClose}
        >
          Close
        </button>
      </header>

      <label className="flex flex-col gap-1 text-muted">
        Name
        <input
          aria-label={`Name of ${frame}`}
          className="rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
          value={name}
          onChange={(event) => setName(event.target.value)}
          onBlur={commitText}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              commitText();
            }
          }}
        />
      </label>

      <div className="flex gap-2">
        <label className="flex min-w-0 flex-1 flex-col gap-1 text-muted">
          Latitude
          <input
            aria-label={`Latitude of ${frame}`}
            type="number"
            step="0.0001"
            className="w-full min-w-0 rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] tabular-nums text-ink"
            value={latitude}
            onChange={(event) => setLatitude(event.target.value)}
            onBlur={() => commitCoordinate("latitude", latitude)}
          />
        </label>
        <label className="flex min-w-0 flex-1 flex-col gap-1 text-muted">
          Longitude
          <input
            aria-label={`Longitude of ${frame}`}
            type="number"
            step="0.0001"
            className="w-full min-w-0 rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] tabular-nums text-ink"
            value={longitude}
            onChange={(event) => setLongitude(event.target.value)}
            onBlur={() => commitCoordinate("longitude", longitude)}
          />
        </label>
      </div>

      <label className="flex flex-col gap-1 text-muted">
        Course routing constraint
        <select
          aria-label={`Course routing constraint for ${frame}`}
          className="rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
          value={sideOf(waypoint)}
          onChange={(event) =>
            onEdit({ rounding: event.target.value as Waypoint["rounding"] })
          }
        >
          {SIDES.map((side) => (
            <option key={side.value} value={side.value}>
              {side.label}
            </option>
          ))}
        </select>
      </label>

      <label className="flex flex-col gap-1 text-muted">
        Note (yours alone, not read by the planner)
        <textarea
          aria-label={`Note for ${frame}`}
          rows={2}
          className="resize-y rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
          value={note}
          onChange={(event) => setNote(event.target.value)}
          onBlur={commitNote}
        />
      </label>

      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-ink"
          onClick={onMove}
        >
          Move
        </button>
        <button
          type="button"
          className="cursor-pointer rounded-[0.35rem] border border-alert-edge bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-alert-ink"
          onClick={onDelete}
        >
          Delete {frame}
        </button>
      </div>
    </section>
  );
}
