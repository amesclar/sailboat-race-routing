// The schedule beside the track: one row per leg, the sail it is sailed with, a row for each sail
// change inside the leg (SCRUM-1122), and — under the row it belongs to — every reason not to trust
// the number. Warnings are not collected in a footer, because a reader who sees "leg 2 is past the
// polar's edge" at the bottom has already read leg 2.

import { useState } from "react";

import type { Plan } from "./api";
import { type Bearings, bearingText, spokenBearing } from "./bearings";
import { CurrentChevron } from "./bearingGlyphs";
import { clock, courseWarnings, dateOf, elapsed } from "./format";
import { legStateStyle } from "./planStates";
import { offSheetSentence } from "./printing";
import { tackOf } from "./tack";
import {
  type Units,
  distanceLabel,
  distanceValue,
  formatSpeed,
  speedLabel,
  speedValue,
} from "./units";
import { depthPlansOf } from "./waypoints";

/** The warning the results table carries while the alternate depth plan is the one shown. */
const ALTERNATE_WARNING = "This plan may cross areas not covered by existing reference data.";

/** The three files a plan leaves as. All take the body that produced this table. */
export type ExportFormat = "gpx" | "csv" | "pdf";

/** One sail change inside a leg, as its row reads (SCRUM-1122, SCRUM-1349 part 5, Option 2). */
function sailChangeText(
  leg: Plan["legs"][number],
  change: NonNullable<Plan["legs"][number]["sail_changes"]>[number],
  units: Units,
): string {
  const at = new Date(Date.parse(leg.started_at) + change.from_seconds * 1000).toISOString();
  const distance = distanceValue(change.distance_nm, units.distance).toFixed(1);
  return `Sail change to ${change.sail} on leg ${leg.from_waypoint}\u2192${leg.to_waypoint} \u2014 ${distance} ${distanceLabel(units.distance)}, ${elapsed(change.from_seconds)} after ${leg.from_waypoint}, at ${clock(at)}.`;
}

const EXPORTS: { format: ExportFormat; label: string; testId: string }[] = [
  { format: "gpx", label: "Download GPX", testId: "export-gpx" },
  { format: "csv", label: "Download CSV", testId: "export-csv" },
  { format: "pdf", label: "Printable plan (PDF)", testId: "export-pdf" },
];

export function Schedule({
  plan,
  units,
  conditionsNote = null,
  onExport,
  exporting = false,
  onPrint,
  printsMap = true,
  offSheet = null,
  onShowAll,
  atSeconds = null,
  bearings = "degrees",
}: {
  plan: Plan;
  /** The units the schedule's speeds and distances are read in (SCRUM-708). */
  units: Units;
  /** Where the plan's weather came from, as the page fetched it; left out, it was hand-entered. */
  conditionsNote?: string | null;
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
  /** Marks the camera has left off the chart (SCRUM-1332): the warning and its button show while
   * at least one mark is off, and go when every mark is in view. */
  offSheet?: { off: number; total: number } | null;
  /** Fit the chart to the whole course, so every mark is in the picture (SCRUM-1332). */
  onShowAll?: () => void;
  /**
   * The minute the page's time bar names, in seconds from the plan's start, or null when no bar is
   * on screen (SCRUM-1024). The row the boat is on — and the warnings under it — follow the bar, so
   * a scrub changes the schedule rather than only the bar's own readout.
   */
  atSeconds?: number | null;
  /** How a wind and a current direction read (SCRUM-874, SCRUM-1272): degrees, a compass point, or a barb. */
  bearings?: Bearings;
}) {
  // The baseline and alternate depth plans (SCRUM-1419): the baseline is shown by default, and the
  // alternate is offered when it finishes at least a minute sooner. With no baseline the alternate
  // is the only plan shown; either way the table warns while the alternate is the one shown.
  const depth = depthPlansOf(plan);
  const canToggle = depth.baseline !== null && depth.alternate !== null;
  // The choice is kept with the plan it was made on: a new plan answers for the baseline again.
  const [alternateChoice, setAlternateChoice] = useState<{ plan: Plan; alternate: boolean } | null>(
    null,
  );
  const alternateChosen = alternateChoice !== null && alternateChoice.plan === plan && alternateChoice.alternate;
  const chooseAlternate = (alternate: boolean) => setAlternateChoice({ plan, alternate });
  const showingAlternate =
    depth.shown === "alternate" || (canToggle && alternateChosen && depth.alternate !== null);
  const course = courseWarnings(plan);
  // A gap is a hole the crew must move a mark to close, and the legs after it are a guess
  // (SCRUM-1105). The sentence is the server's, so the page and the print cannot word it twice.
  const gaps = plan.gaps ?? [];
  const gapSentence =
    plan.warnings.find((warning) => warning.startsWith("These legs are estimated.")) ?? null;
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
  // The heading names the format the column reads in, so a card or a sheet is never ambiguous.
  const currentHeading =
    bearings === "degrees" ? "CUR" : bearings === "cardinal" ? "CUR (cardinal)" : "CUR (barb)";

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5" aria-label="Schedule" data-testid="schedule">
      <div>
        <h2 className="m-0 text-xl font-bold">Schedule</h2>
        {/* One plain line about the weather (SCRUM-1043): the source and the hour it was read.
            The polar and the margin are read on their own cards, not in a box here. */}
        <p className="m-0 text-[0.8rem] text-muted" data-testid="conditions-line">
          Wind and current:{" "}
          {conditionsNote
            ? /[.!?]$/.test(conditionsNote)
              ? conditionsNote
              : `${conditionsNote}.`
            : "entered by hand for this plan."}
        </p>
        {gaps.length === 0 ? null : (
          <p
            className="m-0 mt-1 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-[0.8rem] text-warn-ink"
            role="status"
            data-testid="plan-gap"
          >
            {gaps.map((gap) => (
              <span key={gap.index} className="block">
                Leg {gap.index} ({gap.from_waypoint} → {gap.to_waypoint}) is a gap: {gap.reason}.
              </span>
            ))}
            {gapSentence === null ? null : <span className="block">{gapSentence}</span>}
          </p>
        )}
        {atISO === null || currentLeg === null ? null : (
          <p className="m-0 text-[0.8rem] text-muted tabular-nums" data-testid="schedule-cursor">
            Reading at {clock(atISO)} — leg {currentLeg.index} of {plan.legs.length}:{" "}
            {currentLeg.from_waypoint} → {currentLeg.to_waypoint}.
          </p>
        )}
      </div>

      {/* The alternate depth plan (SCRUM-1419, SCRUM-1422): the message and its button while the
          baseline is shown, the Baseline | Alternate toggle while both exist, and the warning while
          the alternate is the plan shown. */}
      {canToggle && depth.alternate?.message && !showingAlternate ? (
        <div className="flex flex-wrap items-center gap-3" data-testid="alternate-offer">
          <p className="m-0 min-w-[12rem] flex-1 text-[0.8rem] text-ink" role="status">
            {depth.alternate.message}
          </p>
          <button
            className="shrink-0 cursor-pointer whitespace-nowrap rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
            type="button"
            data-testid="show-alternate-plan"
            onClick={() => chooseAlternate(true)}
          >
            Show alternate plan
          </button>
        </div>
      ) : null}
      {canToggle ? (
        <div
          className="flex items-center gap-2 text-[0.8rem]"
          role="group"
          aria-label="Depth plan"
          data-testid="depth-toggle"
        >
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-ink aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:font-bold aria-pressed:text-sea"
            aria-pressed={!showingAlternate}
            data-testid="depth-baseline"
            onClick={() => chooseAlternate(false)}
          >
            Baseline
          </button>
          <span aria-hidden="true" className="text-muted">
            |
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-ink aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:font-bold aria-pressed:text-sea"
            aria-pressed={showingAlternate}
            data-testid="depth-alternate"
            onClick={() => chooseAlternate(true)}
          >
            Alternate
          </button>
        </div>
      ) : null}
      {showingAlternate && depth.alternate !== null && depth.alternate.warning ? (
        <p
          className="m-0 rounded-[0.6rem] border border-warn-edge bg-warn-bg px-3 py-2 text-[0.8rem] text-warn-ink"
          role="note"
          data-testid="alternate-warning"
        >
          {ALTERNATE_WARNING}
        </p>
      ) : null}

      {/* A course warning is a sentence, not an item in a box (SCRUM-1096): no tinted panel and
          no marker, which read as red squares rather than as words. */}
      {course.length > 0 ? (
        <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0 text-[0.8rem] break-words whitespace-normal text-ink" aria-label="Course warnings">
          {course.map((warning) => (
            <li key={warning} role="note">
              {warning}
            </li>
          ))}
        </ul>
      ) : null}

      {/* The table scrolls sideways and the Leg column stays in view (SCRUM-1355): the agreed
          order is Leg, State, Sail, Tack, SOG, TWS, TWA, SOW, CUR, distance, ETA. The State column
          names Planned, Gap or Estimated in full (SCRUM-1383). SOG is the speed over the ground
          (what sets the arrival time); SOW is the speed through the water. */}
      <div
        className="overflow-x-auto"
        role="region"
        aria-label="Schedule table"
        tabIndex={0}
      >
        <table className="w-full border-collapse text-[0.85rem] tabular-nums">
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-[1] border-b border-hairline bg-panel px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Leg</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">State</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Sail</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Tack</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">SOG {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWS {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWA °</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">SOW {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{currentHeading}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{distanceLabel(units.distance)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">ETA</th>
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
                <th scope="row" className="sticky left-0 z-[1] border-b border-hairline bg-panel px-[0.4rem] py-[0.35rem] text-left align-top">
                  <span className="tabular-nums text-accent">{leg.from_waypoint}</span> →{" "}
                  <span className="tabular-nums text-accent">{leg.to_waypoint}</span>
                  <span className="block text-xs text-muted">
                    {leg.from_mark} → {leg.to_mark}
                  </span>
                </th>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-semibold" data-testid={`leg-state-${leg.index}`}>
                  {legStateStyle(leg.state).label}
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{leg.sail}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top" data-testid={`leg-${leg.index}-tack`}>
                  {tackOf(leg.bearing_deg, leg.wind_from_deg)}
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.ground_speed_knots, units.speed).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.tws_knots, units.speed).toFixed(1)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{leg.twa_deg.toFixed(1)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{speedValue(leg.boat_speed_knots, units.speed).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top" data-testid={`leg-${leg.index}-current`}>
                  {bearings === "barbs" ? (
                    <span className="inline-flex items-center gap-[0.25rem]">
                      <CurrentChevron setDeg={leg.current_set_deg} testId="schedule-current-chevron" />
                      <span className="sr-only">{spokenBearing(leg.current_set_deg, bearings)}</span>
                    </span>
                  ) : (
                    bearingText(leg.current_set_deg, bearings)
                  )}{" "}
                  <span className="block text-xs text-muted">{formatSpeed(leg.current_drift_knots, units.speed, 2)}</span>
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{distanceValue(leg.distance_nm, units.distance).toFixed(2)}</td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  {clock(leg.arrived_at)}
                  <span className="block text-xs text-muted">{dateOf(leg.arrived_at)}</span>
                </td>
              </tr>
              {[...(leg.sail_changes ?? [])]
                .sort((left, right) => left.from_seconds - right.from_seconds)
                .map((change, changeIndex) => (
                  <tr key={`change-${changeIndex}`} data-testid={`leg-${leg.index}-change-${changeIndex}`}>
                    <td
                      colSpan={10}
                      className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.78rem] break-words whitespace-normal text-accent"
                    >
                      {sailChangeText(leg, change, units)}
                    </td>
                  </tr>
                ))}
              {(leg.warnings ?? []).map((warning) => (
                <tr key={warning}>
                  <td colSpan={11} className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top pt-0">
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

      {/* No totals sentence under the table (SCRUM-1355): the agreed page keeps the reading line
          and the actions, not a repeat of the CSV's totals. */}
      <p className="m-0 text-[0.8rem] text-muted">
        {conditionsNote
          ? "Wind and current were sampled from the series named above at each leg's start time."
          : "Every number above comes from hand-entered wind and current."}
      </p>

      {/* The warning and its button share one row above the export and print buttons: the
          warning text on the left, the button on the right (SCRUM-1334). */}
      {offSheet !== null && offSheet.off > 0 ? (
        <div className="flex flex-wrap items-center gap-3" data-testid="off-sheet-row">
          <p
            className="m-0 min-w-[12rem] flex-1 rounded-[0.6rem] border border-warn-edge bg-warn-bg px-3 py-2 text-[0.8rem] text-warn-ink"
            role="status"
            data-testid="print-off-sheet"
          >
            {offSheetSentence(offSheet.off, offSheet.total)}
          </p>
          {onShowAll ? (
            <button
              className="shrink-0 cursor-pointer whitespace-nowrap rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
              type="button"
              data-testid="show-all-marks"
              onClick={onShowAll}
            >
              Show all marks
            </button>
          ) : null}
        </div>
      ) : null}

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
