// The bar the planning modal pins under its body (SCRUM-1008): what the plan still needs, and the
// one press that checks the route and plans it (SCRUM-906, SCRUM-937).

export function PlanBar({
  courseCount,
  courseSet,
  boatSet,
  startSet,
  ready,
  missing,
  busy,
  coverageNotice = null,
  onPlan,
}: {
  courseCount: number;
  courseSet: boolean;
  boatSet: boolean;
  startSet: boolean;
  /** Every piece the plan needs is set, so the one control is offered. */
  ready: boolean;
  /** Every piece the plan needs and has not got, in the words of its control. */
  missing: string[];
  busy: boolean;
  /** The Plan Setup notice shown when no water current station reaches the course (SCRUM-1373). */
  coverageNotice?: string | null;
  onPlan: () => void;
}) {
  return (
    <>
      {coverageNotice === null ? null : (
        <p
          className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink"
          role="alert"
          data-testid="water-coverage-notice"
        >
          {coverageNotice}
        </p>
      )}
      {/* The ticks wrap and the button keeps its width, so both stay on screen in a narrow window
          (SCRUM-1094). */}
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-3">
        <ul
          className="m-0 flex min-w-0 list-none flex-wrap items-center gap-4 p-0 text-sm"
          aria-label="What the plan needs"
        >
          <li data-testid="tick-course" data-set={courseSet}>
            <span aria-hidden="true">{courseSet ? "✓" : "○"}</span> Course chosen
            {courseCount > 0 ? ` · ${courseCount} mark${courseCount === 1 ? "" : "s"}` : ""}
          </li>
          <li data-testid="tick-boat" data-set={boatSet}>
            <span aria-hidden="true">{boatSet ? "✓" : "○"}</span> Boat and polar
          </li>
          <li data-testid="tick-start" data-set={startSet}>
            <span aria-hidden="true">{startSet ? "✓" : "○"}</span> Start time
          </li>
        </ul>
        {/* One press plans the route (SCRUM-906, decision in SCRUM-913): the check runs
            first and its findings stay on the chart; the plan follows and a leg the water
            blocks comes back as a gap (SCRUM-1284, SCRUM-1105). The one control is absent,
            not grey, until the three inputs are set (SCRUM-937), and the list below names
            each missing piece and the panel it is chosen in. */}
        {ready ? (
          <button
            type="button"
            className="shrink-0 cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] whitespace-nowrap text-accent disabled:cursor-default disabled:border-hairline disabled:text-muted disabled:opacity-50"
            disabled={busy}
            data-testid="plan-leg"
            onClick={onPlan}
          >
            Plan the route
          </button>
        ) : null}
      </div>
      {!busy && missing.length > 0 ? (
        <ul
          className="m-0 flex list-none flex-col gap-1 p-0 text-sm text-muted"
          data-testid="plan-blocked"
        >
          {missing.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      ) : null}
    </>
  );
}
