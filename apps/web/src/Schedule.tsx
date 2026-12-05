// The schedule beside the track: one row per leg, the sail it is sailed with, and — under the row
// it belongs to — every reason not to trust the number. Warnings are not collected in a footer,
// because a reader who sees "leg 2 is past the polar's edge" at the bottom has already read leg 2.

import type { Plan, PolarSet } from "./api";
import { clock, courseWarnings, dateOf, elapsed } from "./format";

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
  conditionsNote = null,
  marginPercent,
  onExport,
  exporting = false,
}: {
  plan: Plan;
  polar: PolarSet | null;
  conditionsNote?: string | null;
  marginPercent: string;
  onExport: (format: ExportFormat) => void;
  exporting?: boolean;
}) {
  const course = courseWarnings(plan);

  return (
    <section className="schedule-panel" aria-label="Schedule" data-testid="schedule">
      <div className="panel-head">
        <h2>Schedule</h2>
        <p className="schedule-banner" data-testid="illustrative">
          {conditionsNote ? (
            <>Conditions: {conditionsNote} </>
          ) : (
            <>Illustrative — hand-entered conditions. </>
          )}
          {polar ? (
            <>
              {" "}
              Polar:{" "}
              <span className="polar-badge" data-testid="schedule-polar">
                {CONFIDENCE_NOTE[polar.confidence]}
              </span>{" "}
              · {polar.name}.
            </>
          ) : null}{" "}
          Sail changes need a {(Number(marginPercent) || 0).toFixed(1)} % speed gain to take effect.
        </p>
      </div>

      {course.length > 0 ? (
        <ul className="course-warnings" aria-label="Course warnings">
          {course.map((warning) => (
            <li key={warning} role="note">
              {warning}
            </li>
          ))}
        </ul>
      ) : null}

      <div className="schedule-scroll">
        <table className="schedule-table">
          <thead>
            <tr>
              <th scope="col">Leg</th>
              <th scope="col">Sail</th>
              <th scope="col">nm</th>
              <th scope="col">Wind °</th>
              <th scope="col">TWS kn</th>
              <th scope="col">TWA °</th>
              <th scope="col">Current</th>
              <th scope="col">Boat kn</th>
              <th scope="col">Ground kn</th>
              <th scope="col">Arrive</th>
            </tr>
          </thead>
          {plan.legs.map((leg) => (
            <tbody
              key={leg.index}
              data-testid={`leg-${leg.index}`}
              className={leg.outside_range ? "leg-flagged" : undefined}
            >
              <tr>
                <th scope="row">
                  <span className="waypoint-label">{leg.from_waypoint}</span> →{" "}
                  <span className="waypoint-label">{leg.to_waypoint}</span>
                  <span className="mark-names">
                    {leg.from_mark} → {leg.to_mark}
                  </span>
                </th>
                <td>{leg.sail}</td>
                <td>{leg.distance_nm.toFixed(2)}</td>
                <td>{Math.round(leg.wind_from_deg)}°</td>
                <td>{leg.tws_knots.toFixed(1)}</td>
                <td>{leg.twa_deg.toFixed(1)}</td>
                <td>
                  {String(Math.round(leg.current_set_deg)).padStart(3, "0")}°{" "}
                  <span className="mark-names">{leg.current_drift_knots.toFixed(2)} kn</span>
                </td>
                <td>{leg.boat_speed_knots.toFixed(2)}</td>
                <td>{leg.ground_speed_knots.toFixed(2)}</td>
                <td>
                  {clock(leg.arrived_at)}
                  <span className="mark-names">{dateOf(leg.arrived_at)}</span>
                </td>
              </tr>
              {(leg.warnings ?? []).map((warning) => (
                <tr key={warning} className="leg-warning">
                  <td colSpan={10}>
                    <p role="note">{warning}</p>
                  </td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>

      <p className="schedule-totals">
        {plan.distance_nm.toFixed(2)} nm · {elapsed(plan.duration_seconds)} · arrive{" "}
        {clock(plan.arrived_at)} on {dateOf(plan.arrived_at)}.{" "}
        {conditionsNote
          ? "Wind and current were sampled from the series named above at each leg's start time."
          : "Every number above comes from hand-entered wind and current."}
      </p>

      <div className="schedule-actions">
        {EXPORTS.map(({ format, label, testId }) => (
          <button
            key={format}
            type="button"
            disabled={exporting}
            data-testid={testId}
            onClick={() => onExport(format)}
          >
            {label}
          </button>
        ))}
      </div>
    </section>
  );
}
