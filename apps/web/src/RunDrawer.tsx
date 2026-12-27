// The results drawer (SCRUM-997): the schedule the plan produces, its exports, and the leg's saved
// plans. It is closed without covering the chart for good, and it discards nothing when it hides
// (SCRUM-873).

import type { Plan, PlanRequest, SavedPlan } from "./api";
import type { Bearings } from "./bearings";
import { ManoeuvreKey } from "./ManoeuvreKey";
import { PlanInputsBlock } from "./PlanInputsBlock";
import type { PlanInputs } from "./planInputs";
import { PlanStateKey } from "./PlanStateKey";
import type { ExportFormat } from "./Schedule";
import { Schedule } from "./Schedule";
import { SavedPlans } from "./SavedPlans";
import type { Units } from "./units";

export function RunDrawer({
  open,
  onClose,
  plan,
  units,
  bearings = "degrees",
  conditionsNote,
  busy,
  onExport,
  onPrint,
  printable,
  legId,
  plannedWith,
  planInputs = null,
  openSavedId,
  onOpenSaved,
  atSeconds = null,
  noPolar = null,
  offSheet = null,
  onShowAll,
}: {
  /** Whether the drawer is on screen; hidden, it is inert and keeps the plan. */
  open: boolean;
  onClose: () => void;
  plan: Plan | null;
  units: Units;
  /** How a wind and a current direction read in the schedule (SCRUM-874, SCRUM-1272). */
  bearings?: Bearings;
  /** The sentence the plan's weather was fetched with, when the page fetched it. */
  conditionsNote: string | null;
  /** A call is in flight: the exports are disabled while it is. */
  busy: boolean;
  onExport: (format: ExportFormat) => void;
  onPrint: () => void;
  /** Whether the chart's licence lets it be printed; a licensed-for-display chart cannot. */
  printable: boolean;
  legId: number | null;
  plannedWith: PlanRequest | null;
  /** The inputs the plan on screen was made with (SCRUM-1262): saved inputs or the fresh snapshot. */
  planInputs?: PlanInputs | null;
  openSavedId: number | null;
  onOpenSaved: (saved: SavedPlan) => void;
  /** The minute the page's time bar names, so the schedule follows it (SCRUM-1024). */
  atSeconds?: number | null;
  /** Why this boat cannot be planned at all, when its type has no polar (SCRUM-1092). */
  noPolar?: string | null;
  /** Marks the camera has left off the chart, when the plan prints a picture (SCRUM-1332). */
  offSheet?: { off: number; total: number } | null;
  /** Fit the chart to the whole course, so every mark is in the picture (SCRUM-1332). */
  onShowAll?: () => void;
}) {
  return (
    <aside
      id="route-panels"
      className={`fixed top-[3.05rem] right-0 bottom-[3.05rem] z-[3] flex w-[min(30rem,46vw)] flex-col gap-4 overflow-y-auto border-l border-hairline bg-chart-drawer px-[1.1rem] pt-4 pb-6 transition-[transform,visibility] duration-[140ms] print:hidden ${open ? "visible translate-x-0" : "invisible translate-x-full"}`}
      aria-label="Schedule"
      data-testid="drawer"
      inert={!open}
    >
      <div className="flex items-center gap-3">
        <h2 className="m-0 text-base font-bold">Schedule</h2>
        {/* It hides the drawer; it discards nothing, and it says so (SCRUM-873). */}
        <button
          type="button"
          className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
          aria-label="Hide the schedule"
          title="Hides the schedule; the plan is kept"
          data-testid="close-drawer"
          onClick={onClose}
        >
          ×
        </button>
      </div>

      {plan ? (
        <>
          {planInputs === null ? null : <PlanInputsBlock inputs={planInputs} />}
          {/* What the chart's three line styles mean (SCRUM-1107), beside the plan they belong to. */}
          <PlanStateKey plan={plan} />
          {/* The counts and the two marks of the track's tacks and gybes (SCRUM-1124). */}
          <ManoeuvreKey plan={plan} />
          <Schedule
            plan={plan}
            units={units}
            bearings={bearings}
            conditionsNote={conditionsNote}
            atSeconds={atSeconds}
            exporting={busy}
            onExport={onExport}
            onPrint={onPrint}
            printsMap={printable}
            offSheet={offSheet}
            onShowAll={onShowAll}
          />
        </>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
            No plan yet. Plan the route from Plan Setup: the schedule, its warnings and the GPX,
            CSV and PDF exports appear here, and nothing is saved until then.
          </p>
          {/* The card says why there is nothing to plan (SCRUM-1092): a boat whose type has no
              polar is not a boat with a plan waiting, and the reason names the type. */}
          {noPolar === null ? null : (
            <p
              className="m-0 max-w-[60ch] rounded-[0.6rem] border border-warn-edge bg-warn-bg p-4 text-sm text-warn-ink"
              role="status"
              data-testid="plan-no-polar"
            >
              {noPolar}
            </p>
          )}
        </div>
      )}

      {legId === null ? null : (
        <SavedPlans
          legId={legId}
          planRequest={plannedWith}
          openId={openSavedId}
          units={units}
          disabled={busy}
          onOpen={onOpenSaved}
        />
      )}
    </aside>
  );
}
