// The plan's clock (SCRUM-843): one slider over the plan's own minutes, and the readings the boat is
// sailing in at the minute it names. Nothing here fetches. Wind, current, the sail and the ground
// speed are the leg's own sampled numbers, the same ones the schedule prints; the wave height is the
// fetched series walked to this minute, and is labelled reference-only because the plan does not use
// it.

import type { ConditionsReport, Plan } from "./api";
import { clock, elapsed } from "./format";
import { type Reading, instantOf, readingAt, waveHeightAt } from "./timeline";
import {
  type Units,
  formatDepth,
  formatSpeed,
  speedLabel,
  speedValue,
} from "./units";

/** One step of the two buttons, and the slider's own step: a minute is the plan's resolution. */
const STEP_SECONDS = 600;

export function PlanTimeline({
  plan,
  readings,
  seconds,
  onChange,
  report = null,
  units,
  hideWeather = false,
}: {
  plan: Plan;
  readings: readonly Reading[];
  seconds: number;
  onChange: (seconds: number) => void;
  report?: ConditionsReport | null;
  units: Units;
  /** True while a saved plan is open: the weather rows and note give way to the slider and its row
   * (SCRUM-1498). */
  hideWeather?: boolean;
}) {
  const duration = Math.max(0, Math.round(plan.duration_seconds));
  // A slider steps on whole minutes, so it cannot land on a duration that is not one: 4600 s
  // reaches 4560 s, and a comparison against 4600 never came true at the end of the track, which
  // left +10 min enabled at the finish (SCRUM-876). The cursor's end is the last whole minute it can
  // reach, and the clock there still reads the arrival minute.
  const last = Math.floor(duration / 60) * 60;
  const at = Math.min(seconds, last);
  const reading = readingAt(readings, at);
  const instant = instantOf(plan, at);
  if (reading === null || instant === null) {
    return null;
  }
  const wave = waveHeightAt(report, instant);
  const step = (delta: number) => onChange(Math.min(last, Math.max(0, at + delta)));

  return (
    <section
      className="fixed bottom-[3.2rem] left-[0.9rem] z-[2] flex w-[min(34rem,calc(100vw-1.8rem))] flex-col gap-[0.4rem] rounded-xl border border-hairline bg-chart-list px-4 py-3 text-[0.8rem] print:hidden"
      aria-label="Time cursor"
      data-testid="plan-timeline"
    >
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex min-w-[12rem] flex-1 items-center gap-2">
          <span className="text-muted">Time</span>
          <input
            className="min-w-0 flex-1 accent-accent"
            type="range"
            min={0}
            max={last}
            step={60}
            value={at}
            aria-label="Plan time"
            data-testid="time-cursor"
            onChange={(event) => onChange(Number(event.target.value))}
          />
        </label>
        <span className="tabular-nums" data-testid="cursor-clock">
          {clock(instant)}
        </span>
        <span className="text-xs text-muted" data-testid="cursor-elapsed">
          {at === 0 ? "start" : `+${elapsed(at)}`}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <button
          type="button"
          className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-40"
          disabled={at <= 0}
          aria-label="Ten minutes earlier"
          data-testid="cursor-back"
          onClick={() => step(-STEP_SECONDS)}
        >
          −10 min
        </button>
        <button
          type="button"
          className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-40"
          disabled={at >= last}
          aria-label="Ten minutes later"
          data-testid="cursor-forward"
          onClick={() => step(STEP_SECONDS)}
        >
          +10 min
        </button>
        <span className="text-muted" data-testid="cursor-leg">
          {reading.fromWaypoint} → {reading.toWaypoint}
        </span>
        <span className="text-muted">
          Sail{" "}
          <strong className="text-ink" data-testid="cursor-sail">
            {reading.sail}
          </strong>
        </span>
      </div>

      {hideWeather ? null : (
        <>
      <dl className="m-0 flex flex-wrap gap-x-4 gap-y-1 text-[0.78rem]">
        <div className="flex items-baseline gap-1">
          <dt className="text-muted">Wind</dt>
          <dd className="m-0 tabular-nums" data-testid="cursor-wind">
            {Math.round(reading.windFromDeg)}° at {speedValue(reading.windKnots, units.speed).toFixed(1)}{" "}
            {speedLabel(units.speed)}
          </dd>
        </div>
        <div className="flex items-baseline gap-1">
          <dt className="text-muted">Current</dt>
          <dd className="m-0 tabular-nums" data-testid="cursor-current">
            {String(Math.round(reading.currentSetDeg)).padStart(3, "0")}° at{" "}
            {formatSpeed(reading.currentDriftKnots, units.speed, 2)}
          </dd>
        </div>
        <div className="flex items-baseline gap-1">
          <dt className="text-muted">Waves</dt>
          <dd className="m-0 tabular-nums" data-testid="cursor-waves">
            {wave === null ? (
              <span className="text-muted">
                {report?.waves ? "—" : "not fetched"}
              </span>
            ) : (
              <>
                {formatDepth(wave, units.depth)} <span className="text-muted">ref. only</span>
              </>
            )}
          </dd>
        </div>
        <div className="flex items-baseline gap-1">
          <dt className="text-muted">Ground</dt>
          <dd className="m-0 tabular-nums" data-testid="cursor-ground">
            {formatSpeed(reading.groundSpeedKnots, units.speed, 2)}
          </dd>
        </div>
      </dl>

      <p className="m-0 text-[0.68rem] text-muted" data-testid="cursor-note">
        The card shows the wind and current the plan read at the start of the leg the boat is on; the
        planner itself reads the weather along the track. Dragging fetches nothing. Waves come from
        the conditions fetch, at the start mark.
      </p>
        </>
      )}
    </section>
  );
}
