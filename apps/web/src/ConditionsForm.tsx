// The start of the plan: the hour the leg begins, the model the forecast is asked for, and the wind
// and current the request carries. It holds no plan button (SCRUM-892, notes 19 and 20): the button
// sits in the readiness bar, which reads the whole modal, so one place decides when a leg can be
// planned.
//
// The four wind and current boxes stay until SCRUM-891 removes them with note 9. That change alters
// the request body and the tests that set those numbers, so it is not a layout change and is not
// done here.

import type { ForecastModel } from "./api";
import { type ConditionInputs } from "./conditions";

export function ConditionsForm({
  value,
  onChange,
  onFetch,
  models = [],
  model = "",
  onModel,
  error = null,
  provenance = null,
  busy = false,
  canFetch = false,
}: {
  value: ConditionInputs;
  onChange: (value: ConditionInputs) => void;
  onFetch?: () => void;
  /** The models the planner may be asked for, in the order it would try them itself (SCRUM-842). */
  models?: ForecastModel[];
  /** The model the crew chose, or an empty string for the planner's own chain. */
  model?: string;
  onModel?: (model: string) => void;
  /** Why the last fetch failed, drawn beside the button that asked for it (SCRUM-844). */
  error?: string | null;
  provenance?: string | null;
  busy?: boolean;
  canFetch?: boolean;
}) {
  const set = (change: Partial<ConditionInputs>) => onChange({ ...value, ...change });
  // What the chosen model covers, so the choice is made on its limits rather than on its name.
  const chosen = models.find((candidate) => candidate.id === model) ?? null;

  return (
    <form
      className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
      aria-label="Start"
      data-testid="start-card"
      onSubmit={(event) => event.preventDefault()}
    >
      <div>
        <h2 className="m-0 text-xl font-bold">Start</h2>
        <p className="m-0 max-w-[70ch] text-sm text-muted">
          The hour the leg begins, and the forecast it is read from. The plan keeps the time typed
          here, and the wind and current it sends are the ones read at that hour.
        </p>
      </div>

      <label className="flex max-w-[26rem] flex-col gap-1 text-[0.8rem] text-muted">
        Forecast model
        <select
          className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
          value={model}
          disabled={busy || models.length === 0}
          onChange={(event) => onModel?.(event.target.value)}
          data-testid="forecast-model"
        >
          <option value="">Automatic — HRRR, then GFS</option>
          {models.map((candidate) => (
            <option key={candidate.id} value={candidate.id}>
              {candidate.label}
            </option>
          ))}
        </select>
      </label>
      <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="forecast-model-detail">
        {chosen
          ? `${chosen.area}, ${chosen.resolution_km} km, a new run every ${chosen.update_hours} h, ` +
            `forecasting ${chosen.forecast_horizon_hours / 24} days ahead. A window it cannot ` +
            "reach is refused in its own name rather than answered by another model."
          : "Fetched wind comes from the first model that answers, HRRR then GFS. Choose one to ask " +
            "it alone, and the plan records which model it was."}
      </p>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Wind from, °
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="number"
            min={0}
            max={359}
            value={value.windFrom}
            onChange={(event) => set({ windFrom: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Wind, kn
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="number"
            min={1}
            step="0.5"
            value={value.windKnots}
            onChange={(event) => set({ windKnots: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Current set, °
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="number"
            min={0}
            max={359}
            value={value.currentSet}
            onChange={(event) => set({ currentSet: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Current, kn
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="number"
            min={0}
            step="0.1"
            value={value.currentDrift}
            onChange={(event) => set({ currentDrift: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Start date
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="date"
            value={value.startDate}
            onChange={(event) => set({ startDate: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Start time
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="time"
            value={value.startTime}
            onChange={(event) => set({ startTime: event.target.value })}
          />
        </label>
      </div>

      <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="model-line">
        Wind, current and waves are read at the start and at each point along the route — automatic
        model, HRRR then GFS.
      </p>

      <div>
        <button
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          type="button"
          data-testid="fetch-conditions"
          disabled={busy || !canFetch}
          onClick={() => onFetch?.()}
        >
          Fetch wind and current
        </button>
      </div>

      {error ? (
        <p
          className="m-0 max-w-[60ch] rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink"
          role="alert"
          data-testid="conditions-error"
        >
          {error}
        </p>
      ) : null}

      {provenance ? (
        <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="conditions-provenance">
          {provenance}
        </p>
      ) : (
        <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="conditions-provenance">
          Illustrative — hand-entered, with no source and no timestamp.
        </p>
      )}
    </form>
  );
}
