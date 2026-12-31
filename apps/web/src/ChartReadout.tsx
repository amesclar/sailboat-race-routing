// The chart's conditions, before anything is planned (SCRUM-738). It answers "what is it doing
// here, at this hour" for the place on screen: wind, current, waves and tide, each with the source,
// the mode and the age of the copy behind it. It is a reading, not a control — the layer toggle
// that decides what the chart draws is SCRUM-709's.

import { type ReactNode, useState } from "react";

import { type Bearings, bearingText, spokenBearing } from "./bearings";
import { CurrentChevron, WindBarb } from "./bearingGlyphs";
import {
  type ChartReading,
  READOUT_BELOW_REPLAN_TOP_REM,
  READOUT_TOP_REM,
  coordinateLabel,
  provenanceLine,
  stepLine,
} from "./chartConditions";
import { clock, dateOf } from "./format";
import { missingDataLine, retryBusyLine, retryHelp, retryLabel } from "./missingData";
import { type Units, formatDepth, formatSpeed } from "./units";

/** One value, the words for it, and the line that says where it came from. */
function Row({
  label,
  value,
  note = null,
  testId,
  glyph = null,
}: {
  label: string;
  value: ReactNode;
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
      {note === null ? null : (
        <dd className="m-0 text-[0.74rem] text-warn-ink" data-testid={`${testId}-note`}>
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
  panelOpen = false,
  panelWidth = 0,
  belowReplanBar = false,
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
  /** The open Plan Results panel's width, so the card stays on the visible map (SCRUM-1457). */
  panelOpen?: boolean;
  panelWidth?: number;
  /** True while the Replan bar shows: the readout moves down beneath the bar's row (SCRUM-1500). */
  belowReplanBar?: boolean;
}) {
  const [noteOpen, setNoteOpen] = useState(false);
  const sources =
    reading === null
      ? []
      : [
          { key: "wind", label: "Wind", text: provenanceLine(reading.wind) },
          { key: "current", label: "Current", text: provenanceLine(reading.current) },
          {
            key: "waves",
            label: "Waves",
            text:
              reading.waves === null
                ? "No wave series for this window"
                : provenanceLine(reading.waves),
          },
          {
            key: "tide",
            label: "Tide",
            text:
              reading.tide === null
                ? "No tide station answered"
                : provenanceLine(reading.tide),
          },
        ];
  return (
    <section
      className="fixed z-[2] flex w-[min(21rem,calc(100vw-1.8rem))] flex-col gap-2 rounded-xl border border-hairline bg-chart-list px-3 py-2 text-[0.86rem] print:hidden"
      style={{
        top: `${belowReplanBar ? READOUT_BELOW_REPLAN_TOP_REM : READOUT_TOP_REM}rem`,
        right: panelOpen ? `calc(${panelWidth}px + 0.9rem)` : "0.9rem",
      }}
      aria-label="Chart conditions"
      data-testid="chart-readout"
    >
      <div>
        <div className="flex items-center gap-2">
          <h2 className="m-0 text-base font-bold">Conditions at {clock(at)}</h2>
          {/* Where each value comes from, one press away beside the hour it is for. */}
          <button
            type="button"
            className="flex h-5 w-5 cursor-pointer items-center justify-center rounded-full border border-hairline bg-transparent p-0 font-[inherit] text-xs font-bold text-muted hover:border-accent hover:text-accent"
            aria-label="Where the conditions come from"
            aria-expanded={noteOpen}
            aria-controls="readout-source-note"
            data-testid="readout-info"
            onClick={() => setNoteOpen((open) => !open)}
          >
            i
          </button>
        </div>
        {/* Which step the hour comes from, and the hour it counts from (SCRUM-893). */}
        <p className="m-0 text-[0.76rem] text-muted" data-testid="readout-step">
          {stepLine(at, start, step)}
        </p>
        <p className="m-0 text-[0.76rem] text-muted" data-testid="readout-place">
          {place} · {coordinateLabel(latitude, longitude)} · {dateOf(at)}
        </p>
      </div>

      {error === null ? null : (
        <div className="flex flex-col items-start gap-1">
          <p
            className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-2 py-1 text-[0.8rem] text-alert-ink"
            role="alert"
            data-testid="readout-error"
          >
            {error}
          </p>
          {retrying ? (
            <p className="m-0 text-[0.76rem] text-muted" role="status" data-testid="readout-retrying">
              {retryBusyLine("wind")}
            </p>
          ) : (
            <p className="m-0 max-w-[60ch] text-[0.76rem] text-muted" data-testid="readout-help">
              {retryHelp("wind")}
            </p>
          )}
          {onRetry === undefined ? null : (
            <button
              type="button"
              className="cursor-pointer rounded-[0.35rem] border border-accent bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-[0.78rem] text-accent"
              onClick={onRetry}
              disabled={retrying}
              data-testid="readout-retry"
            >
              {retryLabel("wind")}
            </button>
          )}
        </div>
      )}

      {noteOpen && sources.length > 0 ? (
        <div
          id="readout-source-note"
          className="flex flex-col gap-1 rounded-lg border border-hairline bg-sea px-3 py-2 text-muted"
          data-testid="readout-source-note"
        >
          {sources.map((source) => (
            <p key={source.key} className="m-0" data-testid={`readout-${source.key}-source`}>
              {source.label}: {source.text}
            </p>
          ))}
        </div>
      ) : null}

      {reading === null ? (
        error === null ? (
          <p className="m-0 text-[0.8rem] text-muted" role="status" data-testid="readout-busy">
            {missingDataLine("wind")}
          </p>
        ) : null
      ) : (
        <dl className="m-0 flex flex-col gap-2">
          <Row
            label="Wind"
            glyph={<WindBarb fromDeg={reading.wind.fromDeg} knots={reading.wind.knots} testId="readout-wind-barb" />}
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
            testId="readout-wind"
          />
          <Row
            label="Current"
            glyph={<CurrentChevron setDeg={reading.current.setDeg} testId="readout-current-chevron" />}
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
            testId="readout-tide"
          />
        </dl>
      )}
    </section>
  );
}
