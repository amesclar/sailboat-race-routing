// The route check's list, over the chart and beside it (SCRUM-659). One row per finding, blocking
// ones first, each naming its code and its message in the API's own words; a row selects the marker
// on the chart and centres it, which is the one thing here that needs the canvas.
//
// The panel is the reason a route is never called "clear" by omission: with `checked_against: null`
// it prints the API's sentence about land that was not checked, instead of an empty list of problems.

import {
  FINDING_STYLE,
  type ValidationFinding,
  type ValidationReport,
  findingsOf,
  gapsLine,
  uncheckedNote,
  verdictLine,
  verdictOf,
} from "./validation";

export function ValidationPanel({
  report,
  error = null,
  busy = false,
  blocked = null,
  stale = false,
  selected = null,
  missing = [],
  rounding = [],
  onCheck,
  onSelect,
}: {
  /** The last answer, or none before the first check. */
  report: ValidationReport | null;
  /** Why the check could not be made, in the API's own words. */
  error?: string | null;
  /** True while the request is out. */
  busy?: boolean;
  /** Why Check cannot be pressed, in the page's words; null when it can. */
  blocked?: string | null;
  /** True when the report describes marks that have changed since it was made (SCRUM-885). */
  stale?: boolean;
  /** The finding whose marker is selected, as an index into the panel's own order. */
  selected?: number | null;
  /**
   * Sources the page itself knows have no data for the tested hour, in words: wind, current, wave.
   * The check holds no series, so these come from what the page already fetched (SCRUM-944).
   */
  missing?: string[];
  /**
   * The marks whose rounding side the course states, in course order (SCRUM-965). The findings
   * only name the marks without one, so the page, which holds the course, says the others.
   */
  rounding?: { waypoint: string; side: string }[];
  onCheck: () => void;
  onSelect: (finding: ValidationFinding, index: number) => void;
}) {
  const findings = report === null ? [] : findingsOf(report);
  // One line for every mark whose side is not recorded, not one row each (SCRUM-965): a course of
  // twenty marks mostly carries no side, and twenty rows of the same sentence hide the real ones.
  const unstated = findings.filter((finding) => finding.code === "rounding_not_stated");
  const rest = findings.flatMap((finding, index) =>
    finding.code === "rounding_not_stated" ? [] : [{ finding, index }],
  );
  const note = report === null ? null : uncheckedNote(report);
  const verdict = report === null ? null : verdictOf(report);
  const gaps = report === null ? null : gapsLine(report);
  const missingLine = missing.length === 0 ? null : `No data for: ${missing.join(", ")}.`;

  return (
    <section
      className="fixed top-[9.5rem] left-[0.9rem] z-[2] flex max-h-[calc(100vh-16rem)] w-[min(22rem,calc(100vw-1.8rem))] flex-col gap-[0.45rem] overflow-y-auto rounded-xl border border-hairline bg-chart-list px-3 py-2 text-[0.78rem] print:hidden"
      aria-label="Route check"
      data-testid="route-check"
    >
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="m-0 text-sm font-bold">Route check</h2>
        <button
          type="button"
          className="cursor-pointer rounded-[0.35rem] border border-accent bg-transparent px-[0.5rem] py-[0.1rem] font-[inherit] text-[0.7rem] text-accent disabled:cursor-default disabled:opacity-50"
          disabled={blocked !== null || busy}
          onClick={onCheck}
          data-testid="check-route"
        >
          {report === null ? "Check" : "Check again"}
        </button>
      </div>

      {/* The check reads the marks that were on screen when it ran (SCRUM-908): a crew that moves a
          mark must press the button again, or the rows describe a course nobody is looking at. */}
      <p className="m-0 text-[0.7rem] text-muted" data-testid="route-check-on-screen">
        Checked on the marks on screen. A mark change needs Check again.
      </p>

      {blocked === null ? null : (
        <p className="m-0 text-[0.72rem] text-muted" data-testid="route-check-needed">
          {blocked}
        </p>
      )}

      {busy ? (
        <p className="m-0 text-[0.72rem] text-muted" data-testid="route-check-busy">
          Checking the route…
        </p>
      ) : null}

      {error === null ? null : (
        <p
          className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-2 py-1 text-[0.72rem] text-alert-ink"
          role="alert"
          data-testid="route-check-error"
        >
          {error}
        </p>
      )}

      {report === null || busy ? null : (
        <>
          <p
            className={
              verdict === "clear"
                ? "m-0 font-bold text-good"
                : verdict === "blocked"
                  ? "m-0 font-bold text-alert-ink"
                  : "m-0 font-bold text-warn-ink"
            }
            data-testid="route-check-verdict"
          >
            {verdictLine(report)}
          </p>

          {/*
            One live region for the pre-flight's gaps (SCRUM-944): the places the course had no data
            in, then any source the page itself knows is missing. A gap never stops the plan, so this
            is read as a warning and the route below is still offered.
          */}
          {gaps === null && missingLine === null ? null : (
            <p
              className="m-0 rounded-lg border border-warn-edge bg-warn-bg px-2 py-1 text-[0.72rem] text-warn-ink"
              role="status"
              data-testid="route-check-gaps"
            >
              {gaps === null ? null : <span>{gaps}</span>}
              {missingLine === null ? null : <span> {missingLine}</span>}
            </p>
          )}

          {/* A crew fixing a finding needs the list it came from, and needs to know it is old. */}
          {stale ? (
            <p className="m-0 text-[0.7rem] text-warn-ink" data-testid="route-check-stale">
              These findings describe the marks as they were checked. Press Check again to check the
              marks on screen.
            </p>
          ) : null}

          {note === null ? null : (
            <p className="m-0 text-[0.7rem] text-warn-ink" data-testid="route-check-not-checked">
              {note}
            </p>
          )}

          {report.checked_against === null ? null : (
            <p className="m-0 text-[0.68rem] text-muted" data-testid="route-check-against">
              Checked against {report.checked_against.source}.
            </p>
          )}

          {/* The marks whose side the course does say, in one sentence (SCRUM-965). Each one is
              named, so a crew reads at a glance which marks the check held to a side. */}
          {rounding.length === 0 ? null : (
            <p className="m-0 text-[0.7rem] text-muted" data-testid="rounding-recorded">
              Rounding recorded:{" "}
              {rounding.map((mark) => `${mark.waypoint} ${mark.side}`).join(", ")}.
            </p>
          )}

          {/* One row for the marks with no side, with the count of them, and the API's own
              sentence for each behind a press: nothing is hidden, and nothing repeats. */}
          {unstated.length === 0 ? null : (
            <div
              className="rounded-lg border border-warn-edge bg-sea px-2 py-[0.35rem]"
              data-testid="rounding-unstated"
            >
              <p className="m-0 text-[0.72rem] text-warn-ink">
                Rounding side not recorded for {unstated.map((finding) => finding.waypoint).join(", ")}
                {" — those marks were not checked."}
              </p>
              <details className="mt-[0.15rem] text-[0.66rem] text-muted">
                <summary className="cursor-pointer">
                  Show each sentence ({unstated.length})
                </summary>
                <ul className="mt-[0.15rem] mb-0 list-none p-0">
                  {unstated.map((finding) => (
                    <li key={finding.waypoint}>
                      {finding.waypoint} {finding.subject}: {finding.message}.
                    </li>
                  ))}
                </ul>
              </details>
            </div>
          )}

          {findings.length === 0 ? (
            // A report that did not look at land has nothing to list and is not clear either: the
            // sentence above is the whole answer, so no "no problems" line is added under it.
            note === null ? (
              <p className="m-0 text-[0.72rem] text-muted" data-testid="route-check-clear">
                No blocking findings and no warnings.
              </p>
            ) : null
          ) : null}

          {rest.length === 0 ? null : (
            <ol className="m-0 flex list-none flex-col gap-[0.3rem] p-0">
              {rest.map(({ finding, index }) => {
                const style = FINDING_STYLE[finding.level];
                return (
                  <li key={`${finding.code}-${index}`}>
                    <div
                      className={`rounded-lg border bg-sea ${
                        index === selected ? "ring-2 ring-accent" : ""
                      } ${finding.level === "blocking" ? "border-alert-edge" : "border-warn-edge"}`}
                    >
                      <button
                        type="button"
                        className="flex w-full cursor-pointer flex-col items-start gap-[0.1rem] rounded-lg bg-transparent px-2 pt-[0.35rem] pb-[0.2rem] text-left font-[inherit] text-ink"
                        aria-pressed={index === selected}
                        onClick={() => onSelect(finding, index)}
                        data-testid={`finding-${index}`}
                      >
                        <span className="flex flex-wrap items-center gap-[0.35rem]">
                          {/* The waypoint first: five rows of the same sentence are told apart by
                              the mark they are about (SCRUM-908). */}
                          <span className="font-bold tabular-nums text-accent">
                            {finding.waypoint}
                          </span>
                          <span className={`border px-[0.3rem] text-[0.62rem] font-bold ${style.marker}`}>
                            {style.label}
                          </span>
                          <code className="text-[0.66rem] text-muted">{finding.code}</code>
                          <span className="text-[0.66rem] text-muted">{finding.subject}</span>
                        </span>
                        <span className="text-[0.72rem]">{finding.message}</span>
                      </button>
                      {/* The evidence is one click away, so the row stays one sentence. */}
                      <details className="px-2 pb-[0.3rem] text-[0.66rem] text-muted">
                        <summary className="cursor-pointer">Why</summary>
                        {finding.evidence === "" ? null : (
                          <p className="mt-[0.15rem] mb-0">{finding.evidence}.</p>
                        )}
                        <p className="m-0">
                          {finding.waypoint} at {finding.latitude.toFixed(5)},{" "}
                          {finding.longitude.toFixed(5)}. Code {finding.code}.
                        </p>
                      </details>
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
