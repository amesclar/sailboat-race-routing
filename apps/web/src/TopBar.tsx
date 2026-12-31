// The top bar: the place search, the chart's controls and the two dialogs' ways in. It takes its
// values and callbacks as props and holds no state of its own (SCRUM-1002). The build is the
// footer's (SCRUM-1020): the bar names the page, not the build, so the version appears once.
//
// The layout follows the agreed Map screen mock-up (SCRUM-1457): app glyph and Route Planner on the
// left, the map picker and the weather model picker centred with names only, and Plan Setup, Plan
// Results, Feedback and Settings on the right. Overlay, Depth, Seamarks and Weather glyphs moved to
// Settings. The model picker lists the weather grid's models and is locked to the saved plan's own
// model while one is open (SCRUM-1489).

import type { ReactNode, RefObject } from "react";

import type { ForecastModel } from "./api";
import { type ChartBaseId, chartBases } from "./chartSources";
import { FeedbackIcon, GearIcon, PlanSetupIcon, ResultsIcon } from "./FeedbackPanes";
import type { PlaceLookup } from "./places";
import { PlaceSearch } from "./PlaceSearch";

/** Why the model picker does not change a saved plan's weather (SCRUM-1489). */
const MODEL_LOCKED = "This saved plan keeps its own weather model; close the plan to change it";

/** The app's own mark (SCRUM-1457): two cyan pins joined by a dashed route, on a white tile. */
function AppGlyph() {
  return (
    <span
      aria-hidden="true"
      className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[0.4rem] border border-hairline bg-panel"
      data-testid="app-glyph"
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M6 15 C9 9 11 14 14 9 C16 6 17.5 7 18.5 6"
          stroke="#0891b2"
          strokeWidth="2"
          strokeLinecap="round"
          strokeDasharray="2.2 2"
        />
        <circle cx="6" cy="16" r="3" fill="#0891b2" />
        <circle cx="17.5" cy="7.5" r="2.6" stroke="#0891b2" strokeWidth="2" />
        <circle cx="17.5" cy="7.5" r="1" fill="#0891b2" />
      </svg>
    </span>
  );
}

/** The map picker's folded-paper mark (SCRUM-1457). */
function MapPickerIcon() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinejoin="round"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M14.1 5.6a2 2 0 0 0 1.8 0l3.6-1.8A1 1 0 0 1 21 4.6v12.8a1 1 0 0 1-.6.9l-4.5 2.3a2 2 0 0 1-1.8 0l-4.2-2.1a2 2 0 0 0-1.8 0l-3.7 1.8A1 1 0 0 1 3 19.4V6.6a1 1 0 0 1 .6-.9l4.5-2.3a2 2 0 0 1 1.8 0z" />
      <path d="M15 5.8v15" />
      <path d="M9 3.2v15" />
    </svg>
  );
}

/** The weather model picker's layers mark (SCRUM-1457). */
function ModelPickerIcon() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinejoin="round"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="m12.8 2.2a2 2 0 0 0-1.7 0L2.6 6.1a1 1 0 0 0 0 1.8l8.6 3.9a2 2 0 0 0 1.7 0l8.6-3.9a1 1 0 0 0 0-1.8z" />
      <path d="m22 17.7-9.2 4.2a2 2 0 0 1-1.7 0L2 17.7" />
      <path d="m22 12.7-9.2 4.2a2 2 0 0 1-1.7 0L2 12.7" />
    </svg>
  );
}

/**
 * The feedback button: a named way in (SCRUM-863). It carries wind-map's mark, not the word, so the
 * bar keeps one row (SCRUM-948); the name and the title still say what it does. Pinned above Plan
 * Setup while it is open (SCRUM-1242).
 */
export function FeedbackButton({
  open,
  onOpen,
  buttonRef,
}: {
  open: boolean;
  onOpen: () => void;
  buttonRef?: RefObject<HTMLButtonElement | null>;
}) {
  return (
    <button
      type="button"
      ref={buttonRef}
      className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
      aria-label="Feedback"
      aria-haspopup="dialog"
      aria-expanded={open}
      title="Send feedback: the report carries this build"
      data-testid="feedback-link"
      onClick={onOpen}
    >
      <FeedbackIcon />
    </button>
  );
}

/** The settings gear: the header's last control, and pinned above Plan Setup while it is open. */
export function SettingsButton({ open, onOpen }: { open: boolean; onOpen: () => void }) {
  return (
    <button
      type="button"
      className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
      aria-label="Settings"
      aria-haspopup="dialog"
      aria-expanded={open}
      title="Settings: units, bearings and display choices"
      data-testid="open-settings"
      onClick={onOpen}
    >
      <GearIcon />
    </button>
  );
}

const PICKER_CLASS =
  "flex items-center gap-[0.35rem] rounded-[0.4rem] border border-hairline bg-sea px-[0.45rem] py-[0.25rem] text-ink";

export function TopBar({
  feedbackOpen,
  onFeedback,
  feedbackLinkRef,
  onPickPlace,
  locate,
  placeName,
  placeReset,
  onClearPlace,
  googleEnabled,
  chart,
  onChart,
  models,
  model,
  modelLocked,
  onModel,
  onOpenPlanning,
  planningOpen,
  drawerOpen,
  onToggleResults,
  onOpenSettings,
  settingsOpen,
}: {
  feedbackOpen: boolean;
  onFeedback: () => void;
  feedbackLinkRef: RefObject<HTMLButtonElement | null>;
  onPickPlace: (place: PlaceLookup) => void;
  /** Locate me, beside the place search (SCRUM-1480). */
  locate?: ReactNode;
  /** The place the search picked, while the chart still marks it (SCRUM-1023), or null. */
  placeName: string | null;
  /** Goes up when the clear control is pressed: the search field is remounted on it, so the words
   * that found the place go with it (SCRUM-1095). */
  placeReset: number;
  /** Removes that place's label and marker; the course and the plan are untouched. */
  onClearPlace: () => void;
  googleEnabled: boolean;
  chart: ChartBaseId;
  onChart: (id: ChartBaseId) => void;
  /** The models the weather grid accepts, and the one the selector shows (SCRUM-1489). */
  models: ForecastModel[];
  model: string;
  /** True while a saved plan is open: the plan's own model stays in force. */
  modelLocked: boolean;
  onModel: (id: string) => void;
  onOpenPlanning: () => void;
  planningOpen: boolean;
  drawerOpen: boolean;
  onToggleResults: () => void;
  onOpenSettings: () => void;
  settingsOpen: boolean;
}) {
  return (
    <header className="fixed top-0 right-0 left-0 z-[4] flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-hairline bg-chart-fixed px-[0.9rem] py-2 backdrop-blur-[6px] print:hidden">
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex items-center gap-[0.45rem]">
          <AppGlyph />
          <h1 className="m-0 text-base font-bold tracking-[-0.01em] whitespace-nowrap">
            Route Planner
          </h1>
        </div>
        {/* Any place, looked up by name as the crew types (SCRUM-954). A picked place is what the
            chart flies to; nothing is stored, and the bar keeps no library of its own. */}
        <PlaceSearch key={placeReset} onPick={onPickPlace} />
        {locate}
        {/* A found place leaves a label on the chart, and nothing used to clear it (SCRUM-1023). */}
        {placeName === null ? null : (
          <button
            type="button"
            className="flex items-center gap-[0.3rem] rounded-[0.4rem] border border-hairline bg-transparent px-[0.45rem] py-[0.25rem] font-[inherit] text-[0.75rem] text-ink"
            aria-label={`Clear ${placeName}`}
            title="Removes the searched place from the chart; the course and the plan stay"
            data-testid="clear-place"
            onClick={onClearPlace}
          >
            <span aria-hidden="true">×</span>
            {placeName}
          </button>
        )}
      </div>

      {/* The map picker on the left and the weather model picker on the right, together centred
          (SCRUM-1457). Names only: the words Chart and Model leave the bar. On a narrow window the
          pair wraps to the second row. */}
      <div
        className="order-3 flex w-full items-center justify-center gap-2 min-[900px]:order-none min-[900px]:mx-auto min-[900px]:w-auto"
        role="group"
        aria-label="Map and weather model"
      >
        <label className={PICKER_CLASS} title="Map: the chart under the course">
          <MapPickerIcon />
          <select
            className="cursor-pointer border-0 bg-transparent px-[0.15rem] py-0 font-[inherit] text-[0.8rem] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            aria-label="Chart"
            data-testid="chart-source"
            value={chart}
            onChange={(event) => onChart(event.target.value as ChartBaseId)}
          >
            {chartBases(googleEnabled).map((base) => (
              <option
                key={base.id}
                value={base.id}
                disabled={base.unavailable !== undefined}
                title={base.unavailable?.reason ?? base.coverage}
              >
                {base.label}
              </option>
            ))}
          </select>
        </label>
        <label className={PICKER_CLASS} title={modelLocked ? MODEL_LOCKED : "Weather model: the grid and its forecast hours"}>
          <ModelPickerIcon />
          <select
            className="cursor-pointer border-0 bg-transparent px-[0.15rem] py-0 font-[inherit] text-[0.8rem] text-ink disabled:cursor-default disabled:text-muted"
            aria-label="Model"
            data-testid="weather-model"
            title={modelLocked ? MODEL_LOCKED : "Weather model: the grid and its forecast hours"}
            value={models.length === 0 && model === "" ? "" : model}
            disabled={modelLocked || models.length === 0}
            onChange={(event) => {
              if (!modelLocked) {
                onModel(event.target.value);
              }
            }}
          >
            {models.length === 0 ? (
              <option value="">Weather models unavailable</option>
            ) : (
              models.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.label}
                </option>
              ))
            )}
          </select>
        </label>
      </div>

      <div
        className="ml-auto flex items-center gap-3"
        role="group"
        aria-label="Top bar controls"
      >
        {/* One control style for the row (SCRUM-1270): the word and clipboard mark share the height,
            border and radius of the icon buttons. At 520 px the clipboard icon stands alone. */}
        <button
          type="button"
          className="inline-flex h-8 cursor-pointer items-center gap-[0.45rem] rounded-[0.45rem] border border-hairline bg-transparent px-[0.6rem] font-[inherit] text-[0.8rem] whitespace-nowrap text-ink hover:border-accent hover:text-accent max-[520px]:px-[0.45rem]"
          aria-label="Plan Setup"
          aria-haspopup="dialog"
          aria-expanded={planningOpen}
          title="Plan Setup: the race, course, boat, polar and start"
          data-testid="open-planning"
          onClick={onOpenPlanning}
        >
          <PlanSetupIcon />
          <span className="max-[520px]:hidden">Plan Setup</span>
        </button>
        {/* The glyph carries the name and `aria-expanded` says whether the results are forward
            (SCRUM-1035): a crew that hid the schedule still sees the way back. The sailboat and
            rising bars replaced the panel with lines (SCRUM-1270). */}
        <button
          type="button"
          className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
          aria-label="Plan Results"
          title="Plan Results: the plan, the schedule and the saved plans"
          aria-expanded={drawerOpen}
          aria-controls="route-panels"
          data-testid="toggle-drawer"
          onClick={onToggleResults}
        >
          <ResultsIcon />
        </button>
        {/* While Plan Setup is open its backdrop covers the header, so the page pins the feedback
            button and the gear above the modal instead (SCRUM-1231, SCRUM-1242). */}
        {planningOpen ? null : (
          <FeedbackButton open={feedbackOpen} onOpen={onFeedback} buttonRef={feedbackLinkRef} />
        )}
        {planningOpen ? null : <SettingsButton open={settingsOpen} onOpen={onOpenSettings} />}
      </div>
    </header>
  );
}
