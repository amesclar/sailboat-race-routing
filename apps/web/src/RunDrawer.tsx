// The results drawer (SCRUM-997): the schedule the plan produces, its exports, and the leg's saved
// plans. It is closed without covering the chart for good, and it discards nothing when it hides
// (SCRUM-873). It is the wider Plan Results panel (SCRUM-1350): a drag handle on its left edge sets
// the width, a narrow window fills the space between the chrome, and the owner's close rule leaves
// a handle on the right edge when the panel closes. SCRUM-1351 gives it the Plan Results header,
// SCRUM-1352 pins the export and print bar at the bottom of the panel while the schedule and
// Saved plans scroll above it. SCRUM-1353 gives the panel its three states: no plan yet, no plan
// for the current inputs and no polar; each keeps the heading, the close control and Saved plans,
// and shows no action bar.

import { type KeyboardEvent, type MouseEvent, useState } from "react";

import type { Plan, PlanRequest, SavedPlan } from "./api";
import type { Bearings } from "./bearings";
import { MapLegend } from "./MapLegend";
import { PlanInputsBlock } from "./PlanInputsBlock";
import type { PlanInputs } from "./planInputs";
import { PANEL_MIN_WIDTH } from "./planPanel";
import type { ExportFormat } from "./Schedule";
import { offSheetSentence } from "./printing";
import { PlanActions, Schedule } from "./Schedule";
import { SavedPlans } from "./SavedPlans";
import type { Units } from "./units";

export function RunDrawer({
  open,
  onClose,
  width,
  narrow,
  onResizeStart,
  onResizeKey,
  showHandle = false,
  onOpen,
  plan,
  units,
  bearings = "degrees",
  busy,
  onExport,
  exportError = null,
  exportNote = null,
  markCount = 0,
  waypointCount = 0,
  onPrint,
  printable,
  legId,
  plannedWith,
  planInputs = null,
  raceName = null,
  legName = null,
  showSails,
  onShowSails,
  hasSailChanges,
  openSavedId,
  modelNote = null,
  onOpenSaved,
  atSeconds = null,
  noPolar = null,
  inputsChangedNote = null,
  offSheet = null,
  onShowAll,
}: {
  /** Whether the drawer is on screen; hidden, it is inert and keeps the plan. */
  open: boolean;
  onClose: () => void;
  /** The panel width in pixels; ignored in the full-width narrow layout. */
  width: number;
  /** Below 900 px the panel fills the space between the top bar and the footer. */
  narrow: boolean;
  /** Start a width drag from the panel's left handle. */
  onResizeStart: (event: MouseEvent<HTMLDivElement>) => void;
  /** Arrow keys change the width from the handle. */
  onResizeKey: (event: KeyboardEvent<HTMLDivElement>) => void;
  /** Show the right-edge handle after the width close rule closes the panel. */
  showHandle?: boolean;
  /** Reopen the panel from the handle left by the width close rule. */
  onOpen?: () => void;
  plan: Plan | null;
  units: Units;
  /** How a wind and a current direction read in the schedule (SCRUM-874, SCRUM-1272). */
  bearings?: Bearings;
  /** A call is in flight: the exports are disabled while it is. */
  busy: boolean;
  onExport: (format: ExportFormat) => void;
  /** The refusal of the last export, shown beside the export buttons (SCRUM-1382). */
  exportError?: string | null;
  /** An information line after a download (SCRUM-1491). */
  exportNote?: string | null;
  /** The marks and waypoints on screen, for the download question (SCRUM-1491). */
  markCount?: number;
  waypointCount?: number;
  onPrint: () => void;
  /** Whether the chart's licence lets it be printed; a licensed-for-display chart cannot. */
  printable: boolean;
  legId: number | null;
  plannedWith: PlanRequest | null;
  /** The inputs the plan on screen was made with (SCRUM-1262): saved inputs or the fresh snapshot. */
  planInputs?: PlanInputs | null;
  /** The race and the leg the header line names (SCRUM-1351). */
  raceName?: string | null;
  legName?: string | null;
  /** Whether the chart draws the plan's sail-change chips (SCRUM-1351): held by the page. */
  showSails?: boolean;
  onShowSails?: (show: boolean) => void;
  /** Whether the plan names a sail change; the tick box shows only then (SCRUM-840). */
  hasSailChanges?: boolean;
  openSavedId: number | null;
  /** The planning-model note of an opened older saved plan (SCRUM-1487), or null. */
  modelNote?: string | null;
  onOpenSaved: (saved: SavedPlan) => void;
  /** The minute the page's time bar names, so the schedule follows it (SCRUM-1024). */
  atSeconds?: number | null;
  /** Why this boat cannot be planned at all, when its type has no polar (SCRUM-1092). */
  noPolar?: string | null;
  /** The sentence for a plan the page's current inputs no longer fit, or null (SCRUM-1353). */
  inputsChangedNote?: string | null;
  /** Marks the camera has left off the chart, when the plan prints a picture (SCRUM-1332). */
  offSheet?: { off: number; total: number } | null;
  /** Fit the chart to the whole course, so every mark is in the picture (SCRUM-1332). */
  onShowAll?: () => void;
}) {
  // The bottom bar's Save button asks the Saved plans card to save the plan on screen (SCRUM-1480).
  const [saveToken, setSaveToken] = useState(0);
  // The plan no longer fits the page's inputs (SCRUM-1353): the sentence takes the plan's place.
  const changed = plan !== null && inputsChangedNote !== null;
  return (
    <>
      {open && !narrow ? (
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize Plan Results panel"
          aria-valuemin={PANEL_MIN_WIDTH}
          aria-valuenow={Math.round(width)}
          tabIndex={0}
          title="Drag to change the panel width"
          data-testid="panel-resize-handle"
          aria-description="Drag or use the arrow keys to change the width"
          className="fixed top-[3.05rem] bottom-[3.05rem] z-[4] flex w-4 cursor-col-resize items-center justify-center bg-transparent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent pointer-coarse:w-6 print:hidden"
          style={{ right: Math.max(0, width - 8) }}
          onMouseDown={onResizeStart}
          onKeyDown={onResizeKey}
        >
          <span aria-hidden="true" className="h-10 w-[2px] rounded-full bg-muted" />
        </div>
      ) : null}
      {!open && showHandle ? (
        <button
          type="button"
          aria-label="Show Plan Results"
          title="Show Plan Results"
          data-testid="panel-handle"
          onClick={onOpen}
          className="fixed top-1/2 right-0 z-[4] flex h-16 w-5 -translate-y-1/2 cursor-pointer items-center justify-center rounded-l-[0.45rem] border border-r-0 border-hairline bg-panel p-0 text-ink hover:border-accent hover:text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent print:hidden"
        >
          <span aria-hidden="true" className="h-8 border-x border-muted" />
        </button>
      ) : null}
      <aside
        id="route-panels"
        className={`fixed top-[3.05rem] right-0 bottom-[3.05rem] z-[3] flex flex-col bg-chart-drawer transition-[transform,visibility] duration-[140ms] print:hidden ${narrow ? "" : "border-l border-hairline"} ${open ? "visible translate-x-0" : "invisible translate-x-full"}`}
        style={{ width: narrow ? "100%" : `${Math.round(width)}px` }}
        aria-label="Plan Results"
        data-testid="drawer"
        inert={!open}
      >
        <div className="flex shrink-0 items-start gap-3 border-b border-hairline px-[1.1rem] pt-4 pb-3">
          <div className="min-w-0 flex-1">
            <h2 className="m-0 text-base font-bold">Plan Results</h2>
            {plan === null || planInputs === null ? null : (
              <PlanInputsBlock inputs={planInputs} raceName={raceName} legName={legName} />
            )}
          </div>
          {/* It hides the drawer; it discards nothing, and it says so (SCRUM-873). */}
          <button
            type="button"
            className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
            aria-label="Hide the results"
            title="Hides the results; the plan is kept"
            data-testid="close-drawer"
            onClick={onClose}
          >
            ×
          </button>
        </div>

        {/* One scrolling surface (SCRUM-1352): the schedule, then Saved plans below it. */}
        <div
          className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-[1.1rem] pt-4 pb-6"
          data-testid="drawer-body"
        >
        {/* An older saved plan says what changed in the planning model, inline at the top of the
            panel and above the schedule (SCRUM-1487); no modal blocks the plan. */}
        {plan !== null && modelNote !== null ? (
          <p
            role="note"
            className="m-0 max-w-[60ch] rounded-[0.6rem] border border-warn-edge bg-warn-bg px-[0.7rem] py-[0.5rem] text-sm text-warn-ink"
            data-testid="plan-model-note"
          >
            {modelNote}
          </p>
        ) : null}
        {plan !== null && !changed ? (
          <>
            {/* The Sail changes tick box moved here from the chart's top-left box (SCRUM-1351): it
                stays beside the chart it controls, at the top of the panel body, and it is offered
                only while the plan names a change (SCRUM-840). */}
            {hasSailChanges === true && onShowSails !== undefined ? (
              <div className="flex flex-wrap items-center gap-x-[0.45rem] gap-y-[0.15rem] text-[0.8rem]">
                <label className="flex items-center gap-[0.45rem]">
                  <input
                    type="checkbox"
                    checked={showSails === true}
                    onChange={(event) => onShowSails(event.target.checked)}
                    data-testid="toggle-sail-changes"
                  />
                  Sail changes
                </label>
                <span className="text-[0.75rem] text-muted" data-testid="sail-changes-hint">
                  Shows sail-change chips on the chart
                </span>
              </div>
            ) : null}
            {/* One expandable legend for every symbol the chart draws (SCRUM-1480). */}
            <MapLegend plan={plan} />
            <Schedule
              plan={plan}
              units={units}
              bearings={bearings}
              atSeconds={atSeconds}
              exporting={busy}
              onExport={onExport}
              exportError={exportError}
              exportNote={exportNote}
              markCount={markCount}
              waypointCount={waypointCount}
              onPrint={onPrint}
              printsMap={printable}
              actions={false}
            />
          </>
        ) : (
          <div className="flex flex-col gap-2">
            {changed ? (
              <p
                className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted"
                role="status"
                data-testid="plan-inputs-changed"
              >
                {inputsChangedNote}
              </p>
            ) : (
              <p
                className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted"
                data-testid="plan-empty"
              >
                No plan yet. Plan the route from Plan Setup: the schedule, its warnings and the
                exports and print appear here, and nothing is saved until then.
              </p>
            )}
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
            saveToken={saveToken}
          />
        )}
        </div>

        {/* The action bar stays pinned at the bottom while the panel scrolls (SCRUM-1352), and
            shows only while the plan fits the current inputs (SCRUM-1353). The off-sheet warning
            and Show all marks sit here beside export and print (SCRUM-1463): warning text left,
            button right. */}
        {plan !== null && !changed ? (
          <div
            className="flex shrink-0 flex-col gap-2 border-t border-hairline bg-chart-drawer px-[1.1rem] py-3"
            data-testid="drawer-actions"
          >
            {offSheet !== null && offSheet.off > 0 ? (
              <div
                className="flex flex-wrap items-center gap-3"
                data-testid="off-sheet-row"
              >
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
            <PlanActions
              onExport={onExport}
              exporting={busy}
              exportError={exportError}
              exportNote={exportNote}
              markCount={markCount}
              waypointCount={waypointCount}
              onPrint={onPrint}
              printsMap={printable}
              onSave={() => setSaveToken((count) => count + 1)}
              onClose={onClose}
            />
          </div>
        ) : null}
      </aside>
    </>
  );
}
