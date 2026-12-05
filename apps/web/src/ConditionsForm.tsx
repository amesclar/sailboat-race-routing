// The conditions the plan is walked with: one wind vector, one current vector, a start, and the
// sail-change margin. Every number here is typed by a person, which is why the schedule that follows
// carries it as illustrative.

import { type ConditionInputs } from "./conditions";

export function ConditionsForm({
  value,
  onChange,
  onPlan,
  busy = false,
  canPlan = true,
}: {
  value: ConditionInputs;
  onChange: (value: ConditionInputs) => void;
  onPlan: () => void;
  busy?: boolean;
  canPlan?: boolean;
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
          Illustrative — hand-entered. One wind and one current for the whole leg, the way a
          forecast is read at the start.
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

      <button type="submit" disabled={busy || !canPlan}>
        Plan the leg
      </button>
    </form>
  );
}
