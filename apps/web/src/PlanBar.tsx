// The bar the planning modal pins under its body (SCRUM-1008): what the plan still needs, and the
// one press that checks the route and plans it (SCRUM-906, SCRUM-937). A missing tick opens its
// section in the modal (SCRUM-1364).

import type { SectionKey } from "./planSections";

export function PlanBar({
  raceMissing,
  courseCount,
  courseSet,
  boat,
  boatSet,
  startSet,
  ready,
  missing,
  busy,
  coverageNotice = null,
  onOpenSection,
  onPlan,
}: {
  /** True until a race exists; the bar then shows only the race sentence. */
  raceMissing: boolean;
  courseCount: number;
  courseSet: boolean;
  /** The chosen boat's readiness text: `ok`, `none` or `polar`. */
  boat: "ok" | "none" | "polar";
  boatSet: boolean;
  startSet: boolean;
  /** Every piece the plan needs is set, so the one control is offered. */
  ready: boolean;
  /** Every piece the plan needs and has not got, in the words of its control. */
  missing: string[];
  busy: boolean;
  /** The Plan Setup notice shown when no water current station reaches the course (SCRUM-1373). */
  coverageNotice?: string | null;
  onOpenSection: (section: SectionKey) => void;
  onPlan: () => void;
}) {
  const tickClass =
    "cursor-pointer border-0 bg-transparent p-0 font-[inherit] text-left underline-offset-2 hover:underline";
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
          {raceMissing ? (
            <li data-testid="tick-race" data-set="false">
              <button
                type="button"
                className={tickClass}
                data-testid="open-race"
                onClick={() => onOpenSection("race")}
              >
                <span aria-hidden="true">○</span> Race is needed to plan the course. Please save the
                race.
              </button>
            </li>
          ) : (
            <>
              <li data-testid="tick-course" data-set={courseSet}>
                <button
                  type="button"
                  className={tickClass}
                  data-testid="open-courses"
                  onClick={() => onOpenSection("courses")}
                >
                  <span aria-hidden="true">{courseSet ? "✓" : "○"}</span>{" "}
                  {courseSet
                    ? `Course chosen${courseCount > 0 ? ` · ${courseCount} mark${courseCount === 1 ? "" : "s"}` : ""}`
                    : "Course chosen"}
                </button>
              </li>
              <li data-testid="tick-boat" data-set={boatSet}>
                <button
                  type="button"
                  className={tickClass}
                  data-testid="open-boat"
                  onClick={() => onOpenSection("boat")}
                >
                  <span aria-hidden="true">{boatSet ? "✓" : "○"}</span>{" "}
                  {boat === "polar"
                    ? "Boat needs polar to plan course. Please assign a polar."
                    : boat === "ok"
                      ? "Boat and polar chosen"
                      : "Boat and polar: No boat chosen"}
                </button>
              </li>
              <li data-testid="tick-start" data-set={startSet}>
                <button
                  type="button"
                  className={tickClass}
                  data-testid="open-start"
                  onClick={() => onOpenSection("start")}
                >
                  <span aria-hidden="true">{startSet ? "✓" : "○"}</span>{" "}
                  {startSet ? "Start time set" : "Start time: set the start date and time in Start"}
                </button>
              </li>
            </>
          )}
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
      {/* While the plan runs, the bar says so (SCRUM-1232): the button stays disabled and the status
          is announced, then clears when the request succeeds or fails. */}
      {busy ? (
        <p
          role="status"
          className="m-0 text-sm text-muted"
          data-testid="plan-busy"
        >
          Planning the route…
          {/* The dots move while the plan runs, one after the other (SCRUM-1502). A screen
              reader hears the message once: the dots are hidden from it. The index stylesheet
              stops their motion when the system asks for reduced motion. */}
          <span aria-hidden="true" data-testid="plan-busy-dots">
            <span className="animate-plan-dot">.</span>
            <span className="animate-plan-dot [animation-delay:200ms]">.</span>
            <span className="animate-plan-dot [animation-delay:400ms]">.</span>
          </span>
        </p>
      ) : null}
      {!busy && !raceMissing && missing.length > 0 ? (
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
