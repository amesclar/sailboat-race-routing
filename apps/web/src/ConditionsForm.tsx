// The conditions the plan is walked with: one wind vector, one current vector, a start, and the
// sail-change margin. A fetch fills the two vectors and leaves the provenance beside them; typing
// over a fetched number drops that provenance, because the number is no longer the source's.

import { type ConditionInputs } from "./conditions";

export function ConditionsForm({
  value,
  onChange,
  onPlan,
  onFetch,
  provenance = null,
  busy = false,
  canPlan = true,
  canFetch = false,
}: {
  value: ConditionInputs;
  onChange: (value: ConditionInputs) => void;
  onPlan: () => void;
  onFetch?: () => void;
  provenance?: string | null;
  busy?: boolean;
  canPlan?: boolean;
  canFetch?: boolean;
}) {
  const set = (change: Partial<ConditionInputs>) => onChange({ ...value, ...change });
  const margin = Number(value.marginPercent);

  return (
    <form
      className="conditions-form"
      aria-label="Conditions"
      onSubmit={(event) => {
        event.preventDefault();
        onPlan();
      }}
    >
      <div className="panel-head">
        <h2>Conditions</h2>
        <p className="panel-note">
          One wind and one current for the whole leg, the way a forecast is read at the start.
          Fetch them for the first mark, or type them.
        </p>
      </div>

      <div className="conditions-grid">
        <label>
          Wind from, °
          <input
            type="number"
            min={0}
            max={359}
            value={value.windFrom}
            onChange={(event) => set({ windFrom: event.target.value })}
          />
        </label>
        <label>
          Wind, kn
          <input
            type="number"
            min={1}
            step="0.5"
            value={value.windKnots}
            onChange={(event) => set({ windKnots: event.target.value })}
          />
        </label>
        <label>
          Current set, °
          <input
            type="number"
            min={0}
            max={359}
            value={value.currentSet}
            onChange={(event) => set({ currentSet: event.target.value })}
          />
        </label>
        <label>
          Current, kn
          <input
            type="number"
            min={0}
            step="0.1"
            value={value.currentDrift}
            onChange={(event) => set({ currentDrift: event.target.value })}
          />
        </label>
        <label>
          Start date
          <input
            type="date"
            value={value.startDate}
            onChange={(event) => set({ startDate: event.target.value })}
          />
        </label>
        <label>
          Start time
          <input
            type="time"
            value={value.startTime}
            onChange={(event) => set({ startTime: event.target.value })}
          />
        </label>
        <label className="margin-field">
          Sail-change margin, %
          <input
            type="number"
            min={0}
            max={99}
            step="0.5"
            value={value.marginPercent}
            onChange={(event) => set({ marginPercent: event.target.value })}
          />
        </label>
      </div>

      <p className="panel-note">
        A sail changes only when the candidate beats the one in force by more than this, so two rules
        a hundredth of a knot apart do not flap on every leg. {Number.isFinite(margin) ? margin : 0}
        % here is {(Number(value.marginPercent) / 100).toFixed(3)} in the request.
      </p>

      <div className="conditions-actions">
        <button
          type="button"
          data-testid="fetch-conditions"
          disabled={busy || !canFetch}
          onClick={() => onFetch?.()}
        >
          Fetch wind and current
        </button>
        <button type="submit" disabled={busy || !canPlan}>
          Plan the leg
        </button>
      </div>

      {provenance ? (
        <p className="panel-note" data-testid="conditions-provenance">
          {provenance}
        </p>
      ) : (
        <p className="panel-note" data-testid="conditions-provenance">
          Illustrative — hand-entered, with no source and no timestamp.
        </p>
      )}
    </form>
  );
}
