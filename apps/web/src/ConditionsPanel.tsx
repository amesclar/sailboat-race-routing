// The tide and the model waves from the fetched conditions, shown beside the form that produced
// them. Neither is walked through by the plan: the tide is a prediction at one station and the wave
// grid is too coarse to resolve a pass, so both are here to be read, with their provenance, and the
// plan gets only wind and current sampled at each leg.

import type { ConditionsReport } from "./api";
import { clock, dateOf } from "./format";

function metres(value: number): string {
  return `${value.toFixed(2)} m`;
}

function Notices({ warnings, label }: { warnings: string[]; label: string }) {
  if (warnings.length === 0) {
    return null;
  }
  return (
    <ul className="course-warnings" aria-label={label}>
      {warnings.map((warning) => (
        <li key={warning} role="note">
          {warning}
        </li>
      ))}
    </ul>
  );
}

export function ConditionsPanel({ report }: { report: ConditionsReport }) {
  // The API says "waves are not shown: …" as a warning; it belongs beside the waves, not above them.
  const waveNotices = report.warnings.filter((warning) => warning.startsWith("waves"));
  const notices = report.warnings.filter((warning) => !warning.startsWith("waves"));

  return (
    <section className="water-panel" aria-label="Tide and waves" data-testid="tide-waves">
      <div className="panel-head">
        <h2>Tide and waves</h2>
        <p className="panel-note">
          Fetched with the wind and current. The plan samples those two at each leg's start; the
          tide and waves are here to read, not to sail by.
        </p>
      </div>

      <Notices warnings={notices} label="Conditions warnings" />

      {report.tide ? (
        <div data-testid="tide">
          <h3>
            Tide · {report.tide.station_name}{" "}
            <span className="mark-names">{report.tide.station}</span>
          </h3>
          <p className="panel-note">
            {report.tide.datum} · {report.tide.provenance.mode} ·{" "}
            {report.tide.provenance.source}, retrieved {report.tide.provenance.retrieved_at} (
            {report.tide.provenance.age_hours} h old). {report.tide.provenance.detail}.
          </p>
          <div className="schedule-scroll">
            <table className="schedule-table">
              <thead>
                <tr>
                  <th scope="col">Hour</th>
                  <th scope="col">Height</th>
                </tr>
              </thead>
              <tbody>
                {report.tide.samples.map((sample) => (
                  <tr key={sample.at}>
                    <td>
                      {clock(sample.at)} <span className="mark-names">{dateOf(sample.at)}</span>
                    </td>
                    <td>{metres(sample.height_m)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <p className="panel-note" data-testid="tide">
          No tide series came back for this window.
        </p>
      )}

      {report.waves ? (
        <div data-testid="waves">
          <h3>Waves · reference only</h3>
          <p className="panel-note">
            {report.waves.mode} · {report.waves.source}
            {report.waves.resolution_km ? `, ${report.waves.resolution_km} km` : ""} · retrieved{" "}
            {report.waves.retrieved_at} ({report.waves.age_hours} h old). {report.waves.detail}.
          </p>
          <Notices warnings={waveNotices} label="Wave notices" />
          <div className="schedule-scroll">
            <table className="schedule-table">
              <thead>
                <tr>
                  <th scope="col">Hour</th>
                  <th scope="col">Height</th>
                  <th scope="col">Period</th>
                  <th scope="col">From</th>
                </tr>
              </thead>
              <tbody>
                {report.waves.samples.map((sample) => (
                  <tr key={sample.at}>
                    <td>
                      {clock(sample.at)} <span className="mark-names">{dateOf(sample.at)}</span>
                    </td>
                    <td>{metres(sample.height_m)}</td>
                    <td>{sample.period_s === null ? "—" : `${sample.period_s.toFixed(1)} s`}</td>
                    <td>
                      {sample.direction_deg === null ? "—" : `${Math.round(sample.direction_deg)}°`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div data-testid="waves">
          <h3>Waves</h3>
          <p className="panel-note">No wave series was shown for this window.</p>
          <Notices warnings={waveNotices} label="Wave notices" />
        </div>
      )}
    </section>
  );
}
