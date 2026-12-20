// The tide and the model waves from the fetched conditions, shown beside the form that produced
// them. Neither is walked through by the plan: the tide is a prediction at one station and the wave
// grid is too coarse to resolve a pass, so both are here to be read, with their provenance, and the
// plan gets only wind and current sampled at each leg.

import type { ConditionsReport } from "./api";
import { clock, dateOf } from "./format";
import { type Units, formatDepth } from "./units";

function Notices({ warnings, label }: { warnings: string[]; label: string }) {
  if (warnings.length === 0) {
    return null;
  }
  return (
    <ul
      // A notice is a sentence (SCRUM-1096): no tinted box and no marker, which read as red squares.
      className="m-0 flex list-none flex-col gap-[0.2rem] p-0 text-[0.8rem] text-ink"
      aria-label={label}
    >
      {warnings.map((warning) => (
        <li key={warning} role="note">
          {warning}
        </li>
      ))}
    </ul>
  );
}

export function ConditionsPanel({
  report,
  units,
}: {
  report: ConditionsReport;
  /** The unit tide and wave heights are read in (SCRUM-708). */
  units: Units;
}) {
  // The API says "waves are not shown: …" as a warning; it belongs beside the waves, not above them.
  const waveNotices = report.warnings.filter((warning) => warning.startsWith("waves"));
  const notices = report.warnings.filter((warning) => !warning.startsWith("waves"));

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5" aria-label="Tide and waves" data-testid="tide-waves">
      <div>
        <h2 className="m-0 text-xl font-bold">Tide and waves</h2>
        <p className="m-0 max-w-[60ch] text-sm text-muted">
          Fetched with the wind and current. The plan samples those two at each leg's start; the
          tide and waves are here to read, not to sail by.
        </p>
      </div>

      {/* What answered, and when it was read (SCRUM-1018): a live forecast names Open-Meteo, a
          recorded weekend names its fixtures, and both say the time of the reading. */}
      <p className="m-0 max-w-[70ch] text-sm text-ink" data-testid="conditions-source">
        {report.wind.mode === "forecast" ? "Live forecast" : "Recorded reading"} ·{" "}
        {report.wind.source} · read {clock(report.wind.retrieved_at)}{" "}
        {dateOf(report.wind.retrieved_at)} ({report.wind.age_hours} h old).{" "}
        {/* The model's own data date, or the words that say there is none (SCRUM-1106). */}
        {report.wind.model_run_at
          ? `Data date ${dateOf(report.wind.model_run_at)}. `
          : "The model gives no data date. "}
        Current: {report.current.source}.
      </p>

      <Notices warnings={notices} label="Conditions warnings" />

      {report.tide ? (
        <div data-testid="tide">
          <h3 className="mt-2 mb-1 text-base font-bold">
            Tide · {report.tide.station_name}{" "}
            <span className="block text-xs text-muted">{report.tide.station}</span>
          </h3>
          <p className="m-0 max-w-[60ch] text-sm text-muted">
            {report.tide.datum} · {report.tide.provenance.mode} ·{" "}
            {report.tide.provenance.source}, retrieved {report.tide.provenance.retrieved_at} (
            {report.tide.provenance.age_hours} h old). {report.tide.provenance.detail}.
          </p>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-[0.85rem] tabular-nums">
              <thead>
                <tr>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Hour</th>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Height</th>
                </tr>
              </thead>
              <tbody>
                {report.tide.samples.map((sample) => (
                  <tr key={sample.at}>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {clock(sample.at)} <span className="block text-xs text-muted">{dateOf(sample.at)}</span>
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{formatDepth(sample.height_m, units.depth)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="tide">
          No tide series came back for this window.
        </p>
      )}

      {report.waves ? (
        <div data-testid="waves">
          <h3 className="mt-2 mb-1 text-base font-bold">Waves · reference only</h3>
          <p className="m-0 max-w-[60ch] text-sm text-muted">
            {report.waves.mode} · {report.waves.source}
            {report.waves.resolution_km ? `, ${report.waves.resolution_km} km` : ""} · retrieved{" "}
            {report.waves.retrieved_at} ({report.waves.age_hours} h old). {report.waves.detail}.
          </p>
          <Notices warnings={waveNotices} label="Wave notices" />
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-[0.85rem] tabular-nums">
              <thead>
                <tr>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Hour</th>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Height</th>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Period</th>
                  <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">From</th>
                </tr>
              </thead>
              <tbody>
                {report.waves.samples.map((sample) => (
                  <tr key={sample.at}>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {clock(sample.at)} <span className="block text-xs text-muted">{dateOf(sample.at)}</span>
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{formatDepth(sample.height_m, units.depth)}</td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{sample.period_s === null ? "—" : `${sample.period_s.toFixed(1)} s`}</td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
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
          <h3 className="mt-2 mb-1 text-base font-bold">Waves</h3>
          <p className="m-0 max-w-[60ch] text-sm text-muted">No wave series was shown for this window.</p>
          <Notices warnings={waveNotices} label="Wave notices" />
        </div>
      )}
    </section>
  );
}
