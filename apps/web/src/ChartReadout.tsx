// The chart's conditions, before anything is planned (SCRUM-738). It answers "what is it doing
// here, at this hour" for the place on screen: wind, current, waves and tide, each with the source,
// the mode and the age of the copy behind it. It is a reading, not a control — the layer toggle
// that decides what the chart draws is SCRUM-709's.

import {
  type ChartReading,
  coordinateLabel,
  directionLabel,
  provenanceLine,
  stepLine,
} from "./chartConditions";
import { clock, dateOf } from "./format";
import { type Units, formatDepth, formatSpeed } from "./units";

/** One value, the words for it, and the line that says where it came from. */
function Row({
  label,
  value,
  source,
  note = null,
  testId,
}: {
  label: string;
  value: string;
  source: string;
  note?: string | null;
  testId: string;
}) {
  return (
    <div className="flex flex-col gap-[0.1rem]">
      <div className="flex items-baseline justify-between gap-2">
        <dt className="text-muted">{label}</dt>
        <dd className="m-0 text-right tabular-nums" data-testid={testId}>
          {value}
        </dd>
      </div>
      <dd className="m-0 text-[0.66rem] text-muted" data-testid={`${testId}-source`}>
        {source}
      </dd>
      {note === null ? null : (
        <dd className="m-0 text-[0.66rem] text-warn-ink" data-testid={`${testId}-note`}>
          {note}
        </dd>
      )}
    </div>
  );
}

export function ChartReadout({
  reading,
  at,
  start,
  step,
  latitude,
  longitude,
  place,
  waveNote = null,
  error = null,
  units,
  onRetry,
}: {
  /** The four values for the hour shown, or none while the fetch is out or refused. */
  reading: ChartReading | null;
  /** The hour the time bar names, as an ISO timestamp. */
  at: string;
  /** The hour the page opened on, rounded down: the step line counts from it (SCRUM-893). */
  start: string;
  /** The footer's pressed step, as its button reads it: `Now`, `+2h`. */
  step: string;
  latitude: number;
  longitude: number;
  /** What the point is: the start mark when a course is drawn, the chart's centre otherwise. */
  place: string;
  /** The API's sentence about why the waves are missing, when it sent one. */
  waveNote?: string | null;
  /** Why the fetch failed, in the API's own words. */
  error?: string | null;
  units: Units;
  onRetry?: () => void;
}) {
  return (
    <section
      className="fixed top-[3.1rem] right-[0.9rem] z-[2] flex w-[min(21rem,calc(100vw-1.8rem))] flex-col gap-2 rounded-xl border border-hairline bg-chart-list px-3 py-2 text-[0.78rem] print:hidden"
      aria-label="Chart conditions"
      data-testid="chart-readout"
    >
      <div>
        <h2 className="m-0 text-sm font-bold">Conditions at {clock(at)}</h2>
        {/* Which step the hour comes from, and the hour it counts from (SCRUM-893). */}
        <p className="m-0 text-[0.68rem] text-muted" data-testid="readout-step">
          {stepLine(at, start, step)}
        </p>
        <p className="m-0 text-[0.68rem] text-muted" data-testid="readout-place">
          {place} · {coordinateLabel(latitude, longitude)} · {dateOf(at)}
        </p>
      </div>

      {error === null ? null : (
        <div className="flex flex-col items-start gap-1">
          <p
            className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-2 py-1 text-[0.72rem] text-alert-ink"
            role="alert"
            data-testid="readout-error"
          >
            {error}
          </p>
          {onRetry === undefined ? null : (
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-accent bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-[0.7rem] text-accent"
              onClick={onRetry}
              data-testid="readout-retry"
            >
              Try again
            </button>
          )}
        </div>
      )}

      {reading === null ? (
        error === null ? (
          <p className="m-0 text-[0.72rem] text-muted" data-testid="readout-busy">
            Reading the conditions for this hour…
          </p>
        ) : null
      ) : (
        <dl className="m-0 flex flex-col gap-2">
          <Row
            label="Wind"
            value={`${formatSpeed(reading.wind.knots, units.speed, 1)} from ${directionLabel(reading.wind.fromDeg)}`}
            source={provenanceLine(reading.wind)}
            testId="readout-wind"
          />
          <Row
            label="Current"
            value={`${formatSpeed(reading.current.driftKnots, units.speed, 2)} setting ${directionLabel(reading.current.setDeg)}`}
            source={provenanceLine(reading.current)}
            testId="readout-current"
          />
          <Row
            label="Waves"
            value={
              reading.waves === null
                ? "not in this report"
                : [
                    `${formatDepth(reading.waves.heightM, units.depth)} ref. only`,
                    reading.waves.periodS === null ? "" : `${reading.waves.periodS.toFixed(1)} s`,
                  ]
                    .filter(Boolean)
                    .join(" · ")
            }
            source={reading.waves === null ? "No wave series for this window" : provenanceLine(reading.waves)}
            note={waveNote}
            testId="readout-waves"
          />
          <Row
            label="Tide"
            value={
              reading.tide === null
                ? "not in this report"
                : `${formatDepth(reading.tide.heightM, units.depth)} at ${reading.tide.stationName} (${reading.tide.datum})`
            }
            source={reading.tide === null ? "No tide station answered" : provenanceLine(reading.tide)}
            testId="readout-tide"
          />
        </dl>
      )}
    </section>
  );
}
