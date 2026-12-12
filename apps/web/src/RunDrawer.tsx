// The results drawer (SCRUM-997): the schedule the plan produces, its exports, and the leg's saved
// plans. It is closed without covering the chart for good, and it discards nothing when it hides
// (SCRUM-873).

import type { Plan, PlanRequest, PolarSet, SavedPlan } from "./api";
import type { ExportFormat } from "./Schedule";
import { Schedule } from "./Schedule";
import { SavedPlans } from "./SavedPlans";
import type { Units } from "./units";

export function RunDrawer({
  open,
  onClose,
  plan,
  polar,
  units,
  conditionsNote,
  marginPercent,
  busy,
  onExport,
  onPrint,
  printable,
  legId,
  plannedWith,
  openSavedId,
  onOpenSaved,
  atSeconds = null,
}: {
  /** Whether the drawer is on screen; hidden, it is inert and keeps the plan. */
  open: boolean;
  onClose: () => void;
  plan: Plan | null;
  polar: PolarSet | null;
  units: Units;
  /** The sentence the plan's weather was fetched with, when the page fetched it. */
  conditionsNote: string | null;
  marginPercent: string;
  /** A call is in flight: the exports are disabled while it is. */
  busy: boolean;
  onExport: (format: ExportFormat) => void;
  onPrint: () => void;
  /** Whether the chart's licence lets it be printed; a licensed-for-display chart cannot. */
  printable: boolean;
  legId: number | null;
  plannedWith: PlanRequest | null;
  openSavedId: number | null;
  onOpenSaved: (saved: SavedPlan) => void;
  /** The minute the page's time bar names, so the schedule follows it (SCRUM-1024). */
  atSeconds?: number | null;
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
        <Schedule
          plan={plan}
          polar={polar}
          units={units}
          conditionsNote={conditionsNote}
          marginPercent={marginPercent}
          atSeconds={atSeconds}
          exporting={busy}
          onExport={onExport}
          onPrint={onPrint}
          printsMap={printable}
        />
      ) : (
        <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
          No plan yet. Plan the route from Route planning: the schedule, its warnings and the GPX,
          CSV and PDF exports appear here, and nothing is saved until then.
        </p>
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
