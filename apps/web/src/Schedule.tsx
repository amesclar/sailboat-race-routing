// The schedule beside the track: one row per leg, the sail it is sailed with, and — under the row
// it belongs to — every reason not to trust the number. Warnings are not collected in a footer,
// because a reader who sees "leg 2 is past the polar's edge" at the bottom has already read leg 2.

import type { Plan, PolarSet } from "./api";
import { clock, courseWarnings, dateOf, elapsed } from "./format";
import { sourceNote } from "./polarCopy";
import {
  type Units,
  distanceLabel,
  distanceValue,
  formatDistance,
  formatSpeed,
  speedLabel,
  speedValue,
} from "./units";

const CONFIDENCE_NOTE: Record<PolarSet["confidence"], string> = {
  measured: "measured",
  generic: "generic seed — not verified",
  estimated: "estimate — not verified",
};

/** The three files a plan leaves as. All take the body that produced this table. */
export type ExportFormat = "gpx" | "csv" | "pdf";

const EXPORTS: { format: ExportFormat; label: string; testId: string }[] = [
  { format: "gpx", label: "Download GPX", testId: "export-gpx" },
  { format: "csv", label: "Download CSV", testId: "export-csv" },
  { format: "pdf", label: "Printable plan (PDF)", testId: "export-pdf" },
];

export function Schedule({
  plan,
  polar,
  units,
  conditionsNote = null,
  marginPercent,
  onExport,
  exporting = false,
  onPrint,
  printsMap = true,
  atSeconds = null,
}: {
  plan: Plan;
  polar: PolarSet | null;
  /** The units the schedule's speeds and distances are read in (SCRUM-708). */
  units: Units;
  conditionsNote?: string | null;
  marginPercent: string;
  onExport: (format: ExportFormat) => void;
  exporting?: boolean;
  /**
   * Print the plan, chart and tables together (SCRUM-830). Absent inside the print view itself, which
   * already is the copy, and in a test that only reads the table.
   */
  onPrint?: () => void;
  /**
   * Whether the printed sheet carries the chart's picture (SCRUM-872). A chart a licence lets the page
   * display but not copy prints the tables alone, and the button says so instead of promising a map.
   */
  printsMap?: boolean;
  /**
   * The minute the page's time bar names, in seconds from the plan's start, or null when no bar is
   * on screen (SCRUM-1024). The row the boat is on — and the warnings under it — follow the bar, so
   * a scrub changes the schedule rather than only the bar's own readout.
   */
  atSeconds?: number | null;
}) {
  const course = courseWarnings(plan);
  // A leg's span is its arrival minus the plan's start, which is the first leg's start.
  const startMs = plan.legs.length === 0 ? null : Date.parse(plan.legs[0].started_at);
  const atISO =
    atSeconds === null || startMs === null || Number.isNaN(startMs)
      ? null
      : new Date(startMs + atSeconds * 1000).toISOString();
  const within =
    atSeconds === null || startMs === null || Number.isNaN(startMs)
      ? -1
      : plan.legs.findIndex(
          // A leg's arrival is the next leg's first minute, so the boundary belongs to the leg
          // ahead: the boat leaves a mark the moment it reaches it.
          (leg) => atSeconds < (Date.parse(leg.arrived_at) - startMs) / 1000,
        );
  // Past the last arrival the boat is at the finish, which is the last leg's minute.
  const current = within === -1 && atSeconds !== null ? plan.legs.length - 1 : within;
  const currentLeg = current === -1 ? null : plan.legs[current];

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5" aria-label="Schedule" data-testid="schedule">
      <div>
        <h2 className="m-0 text-xl font-bold">Schedule</h2>
        <p className="m-0 rounded-lg border border-accent bg-warn-bg px-3 py-2 text-[0.8rem] text-ink" data-testid="illustrative">
          {conditionsNote ? (
            <>Conditions: {conditionsNote} </>
          ) : (
            <>Illustrative — hand-entered conditions. </>
          )}
          {polar ? (
            <>
              {" "}
              Polar:{" "}
              <span className="inline-block rounded-full border border-accent px-2 py-[0.1rem] text-xs tracking-[0.02em] text-accent" data-testid="schedule-polar">
                {CONFIDENCE_NOTE[polar.confidence]}
              </span>{" "}
              · {polar.name} · source: {sourceNote(polar.source)}.
            </>
          ) : null}{" "}
          Sail changes need a {(Number(marginPercent) || 0).toFixed(1)} % speed gain to take effect.
        </p>
        {atISO === null || currentLeg === null ? null : (
          <p className="m-0 text-[0.8rem] text-muted tabular-nums" data-testid="schedule-cursor">
            Reading at {clock(atISO)} — leg {currentLeg.index} of {plan.legs.length}:{" "}
            {currentLeg.from_waypoint} → {currentLeg.to_waypoint}.
          </p>
        )}
      </div>

      {course.length > 0 ? (
        <ul className="m-0 list-disc rounded-lg bg-warn-bg py-2 pr-3 pl-6 text-[0.8rem] break-words whitespace-normal text-warn-ink" aria-label="Course warnings">
          {course.map((warning) => (
            <li key={warning} role="note">
              {warning}
            </li>
          ))}
        </ul>
      ) : null}

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[0.85rem] tabular-nums">
          <thead>
            <tr>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Leg</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Sail</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{distanceLabel(units.distance)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Wind °</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWS {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWA °</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Current</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Boat {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Ground {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Arrive</th>
            </tr>
          </thead>
          {plan.legs.map((leg) => {
            const marked = currentLeg !== null && leg.index === currentLeg.index;
            return (
            <tbody
              key={leg.index}
              data-testid={`leg-${leg.index}`}
              aria-current={marked ? "step" : undefined}
              className={
                [
                  leg.outside_range ? "[&_th]:bg-leg-flagged [&_td]:bg-leg-flagged" : "",
                  marked ? "[&_th]:bg-sea [&_td]:bg-sea" : "",
                ]
                  .filter(Boolean)
                  .join(" ") || undefined
              }
            >
              <tr>
                <th scope="row" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  <span className="tabular-nums text-accent">{leg.from_waypoint}</span> →{" "}
                  <span className="tabular-nums text-accent">{leg.to_waypoint}</span>
                  <span className="block text-xs text-muted">
                    {leg.from_mark} → {leg.to_mark}
                  </span>
                </th>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{leg.sail}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{distanceValue(leg.distance_nm, units.distance).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{Math.round(leg.wind_from_deg)}°</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.tws_knots, units.speed).toFixed(1)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{leg.twa_deg.toFixed(1)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  {String(Math.round(leg.current_set_deg)).padStart(3, "0")}°{" "}
                  <span className="block text-xs text-muted">{formatSpeed(leg.current_drift_knots, units.speed, 2)}</span>
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.boat_speed_knots, units.speed).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.ground_speed_knots, units.speed).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  {clock(leg.arrived_at)}
                  <span className="block text-xs text-muted">{dateOf(leg.arrived_at)}</span>
                </td>
              </tr>
              {(leg.warnings ?? []).map((warning) => (
                <tr key={warning}>
                  <td colSpan={10} className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top pt-0">
                    {/* A leg's warning is a sentence, not a column: it wraps in its own row rather
                        than running off the drawer's edge (SCRUM-862). */}
                    <p role="note" className="m-0 mb-[0.35rem] border-l-[3px] border-warn-edge bg-warn-bg px-[0.6rem] py-[0.4rem] text-[0.78rem] break-words whitespace-normal text-warn-ink">{warning}</p>
                  </td>
                </tr>
              ))}
            </tbody>
            );
          })}
        </table>
      </div>

      <p className="m-0 text-[0.85rem] text-muted tabular-nums">
        {formatDistance(plan.distance_nm, units.distance)} · {elapsed(plan.duration_seconds)} · arrive{" "}
        {clock(plan.arrived_at)} on {dateOf(plan.arrived_at)}.{" "}
        {conditionsNote
          ? "Wind and current were sampled from the series named above at each leg's start time."
          : "Every number above comes from hand-entered wind and current."}
      </p>

      <div className="flex flex-wrap items-center gap-3">
        {EXPORTS.map(({ format, label, testId }) => (
          <button
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
            key={format}
            type="button"
            disabled={exporting}
            data-testid={testId}
            onClick={() => onExport(format)}
          >
            {label}
          </button>
        ))}
        {onPrint ? (
          <button
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
            type="button"
            data-testid="print-plan"
            onClick={onPrint}
          >
            {printsMap ? "Print the plan (map and tables)" : "Print the plan (tables)"}
          </button>
        ) : null}
      </div>
    </section>
  );
}
