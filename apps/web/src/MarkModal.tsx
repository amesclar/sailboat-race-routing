// One mark, opened from the chart (SCRUM-819): its name, its position, the side to leave it on and
// the crew's own words about it — as drafts the crew saves once.
//
// The popover this replaces (SCRUM-745) wrote each field as it was left, so a change could not be
// abandoned; the delete had no question asked of it in the dialog. Here every field is a draft:
// Save writes them together, Cancel and Escape throw them away, and Delete asks inside the dialog
// before anything is removed. Nothing in this file touches the course — it reports one change and
// the page applies it — which is what keeps Save-versus-Cancel testable in jsdom, where the chart
// itself is not.

import { type KeyboardEvent, useState } from "react";

import { markSymbol } from "./markSymbol";
import { SymbolKey } from "./SymbolKey";
import type { PlanWaypoint, Waypoint } from "./waypoints";

const SIDES: { value: string; label: string }[] = [
  { value: "none", label: "Rounding (either side)" },
  { value: "port", label: "Keep to port" },
  { value: "starboard", label: "Keep to starboard" },
];

/** Five decimals: the precision the page writes everywhere else, and what a round trip compares. */
function round5(value: number): number {
  return Number(value.toFixed(5));
}

export function MarkModal({
  frame,
  waypoint,
  onSave,
  onMove,
  onDelete,
  onCancel,
}: {
  /** `WP03`: the mark's label on the chart, which is what the crew is pointing at. */
  frame: string;
  waypoint: Waypoint;
  /** The whole staged change, written once when Save is pressed. */
  onSave: (change: Partial<Waypoint>) => void;
  /** Hands the next click on the water to this mark instead of adding one. */
  onMove: () => void;
  onDelete: () => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState(waypoint.name);
  const [latitude, setLatitude] = useState(String(waypoint.latitude));
  const [longitude, setLongitude] = useState(String(waypoint.longitude));
  const [side, setSide] = useState<string>(waypoint.rounding ?? "none");
  const [note, setNote] = useState(waypoint.note ?? "");
  const [problem, setProblem] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  // The symbol the drafts would give this mark, so the precedence rule is visible while it is set:
  // a crew that adds a note to a constrained mark sees it stay a diamond.
  const symbol = markSymbol({
    ...waypoint,
    rounding: side === "none" ? undefined : (side as Waypoint["rounding"]),
    note: note.trim() === "" ? undefined : note.trim(),
  });

  const save = () => {
    const trimmed = name.trim();
    if (trimmed === "") {
      setProblem("A mark needs a name.");
      return;
    }
    const lat = Number(latitude);
    const lon = Number(longitude);
    if (!Number.isFinite(lat) || Math.abs(lat) > 90) {
      setProblem("Latitude must be a number between -90 and 90.");
      return;
    }
    if (!Number.isFinite(lon) || Math.abs(lon) > 180) {
      setProblem("Longitude must be a number between -180 and 180.");
      return;
    }
    setProblem(null);
    onSave({
      name: trimmed,
      latitude: round5(lat),
      longitude: round5(lon),
      rounding: side === "none" ? undefined : (side as Waypoint["rounding"]),
      note: note.trim() === "" ? undefined : note.trim(),
    });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      onCancel();
    }
  };

  return (
    <div className="fixed inset-0 z-[3] flex items-center justify-center bg-scrim p-4">
      <section
        role="dialog"
        aria-modal="true"
        aria-label={`Edit ${frame}`}
        onKeyDown={onKeyDown}
        data-testid="mark-modal"
        className="flex w-[min(26rem,calc(100vw-2rem))] flex-col gap-3 rounded-xl border border-hairline bg-panel p-5 text-[0.85rem] shadow-lg"
      >
        <header className="flex items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-bold tabular-nums">
            <span className="text-accent">{frame}</span> · {waypoint.name}
          </h2>
          <p className="m-0 text-[0.72rem] text-muted" data-testid="mark-symbol-meaning">
            {symbol.meaning}
          </p>
        </header>

        {/* The three flavours, shown where one is chosen: this modal is what changes a mark's shape. */}
        <SymbolKey />

        <label className="flex flex-col gap-1 text-muted">
          Name
          <input
            aria-label={`Name of ${frame}`}
            className="rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-ink"
            value={name}
            autoFocus
            onChange={(event) => setName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                save();
              }
            }}
          />
        </label>

        {/* The two fields a crew changes most sit straight under the name (SCRUM-912): the
            constraint decides the mark's shape and the router's leg, so it comes before the
            comment. The position closes the form (SCRUM-847): it is read far more often than it is
            typed, so it does not push the two editable fields apart. */}
        <label className="flex flex-col gap-1 text-muted">
          Course routing constraint
          <select
            aria-label={`Course routing constraint for ${frame}`}
            className="rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-ink"
            value={side}
            onChange={(event) => setSide(event.target.value)}
          >
            {SIDES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 text-muted">
          Comments (yours alone, not read by the planner)
          <textarea
            aria-label={`Comments for ${frame}`}
            rows={3}
            className="resize-y rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-ink"
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
        </label>

        <div className="flex gap-2">
          <label className="flex min-w-0 flex-1 flex-col gap-1 text-muted">
            Latitude
            <input
              aria-label={`Latitude of ${frame}`}
              type="number"
              step="0.00001"
              className="w-full min-w-0 rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] tabular-nums text-ink"
              value={latitude}
              onChange={(event) => setLatitude(event.target.value)}
            />
          </label>
          <label className="flex min-w-0 flex-1 flex-col gap-1 text-muted">
            Longitude
            <input
              aria-label={`Longitude of ${frame}`}
              type="number"
              step="0.00001"
              className="w-full min-w-0 rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] tabular-nums text-ink"
              value={longitude}
              onChange={(event) => setLongitude(event.target.value)}
            />
          </label>
        </div>

        {problem === null ? null : (
          <p
            role="alert"
            className="m-0 rounded-[0.4rem] border border-alert-edge bg-alert-bg px-2 py-1 text-[0.78rem] text-alert-ink"
          >
            {problem}
          </p>
        )}

        {confirming ? (
          <div className="flex flex-col gap-2 rounded-[0.5rem] border border-alert-edge bg-alert-bg p-3">
            <p className="m-0 text-[0.82rem] text-alert-ink">
              Delete {frame} and everything written about it? This cannot be undone.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-ink"
                onClick={() => setConfirming(false)}
              >
                Keep {frame}
              </button>
              <button
                type="button"
                className="cursor-pointer rounded-[0.35rem] border border-alert-edge bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-alert-ink"
                onClick={onDelete}
              >
                Yes, delete {frame}
              </button>
            </div>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-3">
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-ink"
            onClick={onMove}
          >
            Move
          </button>
          <div className="flex flex-wrap items-center gap-2">
            {/* Disabled while its own question is open (SCRUM-1022): a second press would do
                nothing, and a control that does nothing must not look pressable. The question's own
                two answers are the ones that act. */}
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-alert-edge bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-alert-ink disabled:cursor-default disabled:opacity-40"
              disabled={confirming}
              onClick={() => setConfirming(true)}
            >
              Delete {frame}
            </button>
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-ink"
              onClick={onCancel}
            >
              Cancel
            </button>
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-accent bg-accent px-[0.9rem] py-[0.35rem] font-[inherit] font-bold text-sea"
              onClick={save}
            >
              Save
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

/**
 * One plan waypoint, opened by a right click on the chart (SCRUM-1422): its one fact is whether it
 * is a user-moved hard point. Save reports the checkbox; Cancel and Escape throw the draft away.
 */
export function WaypointDialog({
  waypoint,
  onSave,
  onCancel,
}: {
  waypoint: PlanWaypoint;
  /** The checkbox as saved: checked is a hard point the next Replan must pass through. */
  onSave: (userMoved: boolean) => void;
  onCancel: () => void;
}) {
  const [moved, setMoved] = useState(waypoint.user_moved);

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      onCancel();
    }
  };

  return (
    <div className="fixed inset-0 z-[3] flex items-center justify-center bg-scrim p-4">
      <section
        role="dialog"
        aria-modal="true"
        aria-label={`Waypoint ${waypoint.id}`}
        onKeyDown={onKeyDown}
        data-testid="waypoint-dialog"
        className="flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-3 rounded-xl border border-hairline bg-panel p-5 text-[0.85rem] text-ink shadow-lg"
      >
        <h2 className="m-0 text-lg font-bold tabular-nums">
          <span className="text-accent">{waypoint.id}</span> · Waypoint
        </h2>
        <label className="flex cursor-pointer items-center gap-2 text-ink">
          <input
            type="checkbox"
            checked={moved}
            data-testid="user-moved-waypoint"
            onChange={(event) => setMoved(event.target.checked)}
          />{" "}
          User moved waypoint
        </label>
        <p className="m-0 max-w-[60ch] text-[0.78rem] text-muted">
          Unchecked, the lock goes and the next Replan treats this as a free waypoint the planner
          may move.
        </p>
        <div className="flex justify-end gap-2 border-t border-hairline pt-3">
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-ink"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-accent bg-accent px-[0.9rem] py-[0.35rem] font-[inherit] font-bold text-sea"
            onClick={() => onSave(moved)}
          >
            Save
          </button>
        </div>
      </section>
    </div>
  );
}

/**
 * The question a mark drag asks (SCRUM-1422): moving a mark changes the course definition, so the
 * plan on screen no longer matches it. A waypoint drag and a track-line click never ask this.
 */
export function MarkMoveAlert({
  onSave,
  onSaveAs,
  onCancel,
}: {
  onSave: () => void;
  onSaveAs: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="fixed inset-0 z-[4] flex items-center justify-center bg-scrim p-4">
      <section
        role="alertdialog"
        aria-modal="true"
        aria-label="Changing the course"
        data-testid="mark-move-alert"
        className="flex w-[min(26rem,calc(100vw-2rem))] flex-col gap-3 rounded-xl border border-hairline bg-panel p-5 text-[0.85rem] text-ink shadow-lg"
      >
        <h2 className="m-0 text-lg font-bold">Changing the course</h2>
        <p className="m-0 max-w-[60ch] text-ink" data-testid="mark-move-message">
          You are changing the course. Your changes will be lost unless you save.
        </p>
        <p className="m-0 max-w-[60ch] text-[0.78rem] text-muted">
          Save solves the plan again for the changed course. Save as also saves it as a new saved
          plan. Cancel puts the mark back where it was.
        </p>
        <div className="flex flex-wrap justify-end gap-2 border-t border-hairline pt-3">
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.7rem] py-[0.35rem] font-[inherit] text-ink"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-accent bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-accent"
            onClick={onSaveAs}
          >
            Save as
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-accent bg-accent px-[0.9rem] py-[0.35rem] font-[inherit] font-bold text-sea"
            onClick={onSave}
          >
            Save
          </button>
        </div>
      </section>
    </div>
  );
}
