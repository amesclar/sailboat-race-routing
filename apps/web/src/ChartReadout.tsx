// The chart's conditions, before anything is planned (SCRUM-738). It answers "what is it doing
// here, at this hour" for the place on screen: wind, current, waves and tide, each with the source,
// the mode and the age of the copy behind it. It is a reading, not a control — the layer toggle
// that decides what the chart draws is SCRUM-709's.

import type { ReactNode } from "react";

import { type Bearings, barbFeathers, bearingText, spokenBearing } from "./bearings";
import {
  type ChartReading,
  coordinateLabel,
  provenanceLine,
  stepLine,
} from "./chartConditions";
import { clock, dateOf } from "./format";
import { missingDataLine, retryBusyLine, retryHelp, retryLabel } from "./missingData";
import { type Units, formatDepth, formatSpeed } from "./units";

/**
 * A wind barb for the readout's own row (SCRUM-874): a shaft turned to the side the wind comes
 * from, a pennant per 50 knots and a feather per 10, with a half feather for the last five. It is a
 * drawing, so the row keeps a spoken direction beside it.
 */
function WindBarb({ fromDeg, knots }: { fromDeg: number; knots: number }) {
  const { pennants, full, half, calm } = barbFeathers(knots);
  const marks: ReactNode[] = [];
  let at = 2.5;
  for (let index = 0; index < pennants; index += 1) {
    marks.push(
      <path key={`p${index}`} d={`M10 ${at} L4 ${at - 2} L10 ${at - 1.5} Z`} fill="currentColor" />,
    );
    at += 3.2;
  }
  for (let index = 0; index < full; index += 1) {
    marks.push(
      <line key={`f${index}`} x1="10" y1={at} x2="4" y2={at - 2} stroke="currentColor" strokeWidth="1.1" />,
    );
    at += 3.2;
  }
  if (half > 0) {
    marks.push(
      <line key="h" x1="10" y1={at} x2="7" y2={at - 1} stroke="currentColor" strokeWidth="1.1" />,
    );
  }
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 18 18"
      aria-hidden="true"
      data-testid="readout-wind-barb"
      className="shrink-0 text-ink"
      style={{ transform: `rotate(${Math.round(fromDeg)}deg)` }}
    >
      {calm ? (
        <circle cx="9" cy="9" r="2" fill="none" stroke="currentColor" strokeWidth="1.1" />
      ) : (
        <>
          <line x1="9" y1="9" x2="9" y2="1.5" stroke="currentColor" strokeWidth="1.1" />
          {marks}
        </>
      )}
    </svg>
  );
}

/** A current's set, drawn as a chevron pointing the way the water goes. */
function CurrentChevron({ setDeg }: { setDeg: number }) {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 14 14"
      aria-hidden="true"
      data-testid="readout-current-chevron"
      className="shrink-0 text-muted"
      style={{ transform: `rotate(${Math.round(setDeg)}deg)` }}
    >
      <path d="M7 1.5 L12 12 L7 9.5 L2 12 Z" fill="currentColor" />
    </svg>
  );
}

/** One value, the words for it, and the line that says where it came from. */
function Row({
  label,
  value,
  source,
  note = null,
  testId,
  glyph = null,
}: {
  label: string;
  value: ReactNode;
  source: string;
  note?: string | null;
  testId: string;
  /** The drawing beside the label, so a row reads at a glance as well as in words. */
  glyph?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-[0.1rem]">
      <div className="flex items-baseline justify-between gap-2">
        <dt className="flex items-center gap-[0.3rem] text-muted">
          {glyph}
          {label}
        </dt>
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
  bearings = "degrees",
  onRetry,
  retrying = false,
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
  /** How a direction reads: degrees, a compass point, or a barb (SCRUM-874). */
  bearings?: Bearings;
  onRetry?: () => void;
  /** Whether the page's retry for this hour is still out: the area says so while it runs (SCRUM-952). */
  retrying?: boolean;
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
          {retrying ? (
            <p className="m-0 text-[0.68rem] text-muted" role="status" data-testid="readout-retrying">
              {retryBusyLine("wind")}
            </p>
          ) : (
            <p className="m-0 max-w-[60ch] text-[0.68rem] text-muted" data-testid="readout-help">
              {retryHelp("wind")}
            </p>
          )}
          {onRetry === undefined ? null : (
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-accent bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-[0.7rem] text-accent"
              onClick={onRetry}
              disabled={retrying}
              data-testid="readout-retry"
            >
              {retryLabel("wind")}
            </button>
          )}
        </div>
      )}

      {reading === null ? (
        error === null ? (
          <p className="m-0 text-[0.72rem] text-muted" role="status" data-testid="readout-busy">
            {missingDataLine("wind")}
          </p>
        ) : null
      ) : (
        <dl className="m-0 flex flex-col gap-2">
          <Row
            label="Wind"
            glyph={<WindBarb fromDeg={reading.wind.fromDeg} knots={reading.wind.knots} />}
            value={
              bearings === "barbs" ? (
                <>
                  {formatSpeed(reading.wind.knots, units.speed, 1)} from{" "}
                  <span className="sr-only">{spokenBearing(reading.wind.fromDeg, bearings)}</span>
                </>
              ) : (
                `${formatSpeed(reading.wind.knots, units.speed, 1)} from ${bearingText(reading.wind.fromDeg, bearings)}`
              )
            }
            source={provenanceLine(reading.wind)}
            testId="readout-wind"
          />
          <Row
            label="Current"
            glyph={<CurrentChevron setDeg={reading.current.setDeg} />}
            value={
              bearings === "barbs" ? (
                <>
                  {formatSpeed(reading.current.driftKnots, units.speed, 2)} setting{" "}
                  <span className="sr-only">{spokenBearing(reading.current.setDeg, bearings)}</span>
                </>
              ) : (
                `${formatSpeed(reading.current.driftKnots, units.speed, 2)} setting ${bearingText(reading.current.setDeg, bearings)}`
              )
            }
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
