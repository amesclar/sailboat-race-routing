// The top bar: the place search, the chart's controls and the two dialogs' ways in. It takes its
// values and callbacks as props and holds no state of its own (SCRUM-1002). The build is the
// footer's (SCRUM-1020): the bar names the page, not the build, so the version appears once.

import type { RefObject } from "react";

import {
  CHART_OVERLAYS,
  type ChartBaseId,
  type ChartOverlayId,
  chartBases,
} from "./chartSources";
import { FeedbackIcon, GearIcon, PlanSetupIcon, ResultsIcon } from "./FeedbackPanes";
import type { PlaceLookup } from "./places";
import { PlaceSearch } from "./PlaceSearch";
import { WEATHER_LAYERS, type WeatherLayerId, weatherLayerOf } from "./weatherLayer";

/**
 * Said, not hidden: a control that does nothing names the ticket that will make it do something.
 * The forecast steps are wired (SCRUM-738); this one is still somebody else's work.
 */
const MODEL_NOT_WIRED =
  "The bar's weather layer is the one switch for the chart; a plan's model is chosen on the Start card";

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

export function TopBar({
  feedbackOpen,
  onFeedback,
  feedbackLinkRef,
  onPickPlace,
  placeName,
  placeReset,
  onClearPlace,
  googleEnabled,
  chart,
  onChart,
  overlays,
  onToggleOverlay,
  weatherLayer,
  onWeatherLayer,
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
  overlays: readonly ChartOverlayId[];
  onToggleOverlay: (id: ChartOverlayId) => void;
  weatherLayer: WeatherLayerId;
  onWeatherLayer: (id: WeatherLayerId) => void;
  onOpenPlanning: () => void;
  planningOpen: boolean;
  drawerOpen: boolean;
  onToggleResults: () => void;
  onOpenSettings: () => void;
  settingsOpen: boolean;
}) {
  const layer = weatherLayerOf(weatherLayer);
  return (
    <header className="fixed top-0 right-0 left-0 z-[4] flex items-center gap-3 border-b border-hairline bg-chart-fixed px-[0.9rem] py-2 backdrop-blur-[6px] print:hidden">
      <h1 className="m-0 text-base font-bold tracking-[-0.01em] whitespace-nowrap">
        Sailboat race routing
      </h1>
      {/* Any place, looked up by name as the crew types (SCRUM-954). A picked place is what the
          chart flies to; nothing is stored, and the bar keeps no library of its own. */}
      <PlaceSearch key={placeReset} onPick={onPickPlace} />
      {/* A found place leaves a label on the chart, and nothing used to clear it (SCRUM-1023).
          The control names the place it removes, so a crew reads what a press will do. */}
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
      {/* One overlay control, in the place wind-map gives its layers (SCRUM-709). The active
          layer is the select's value, and the line under it says what the chart draws already and
          that this picker does not change it: a screen reader reads that line from
          `aria-describedby`, not only a hover title. */}
      <div className="flex items-center gap-[0.4rem]" role="group" aria-label="Weather layer">
        <label className="flex items-center gap-[0.4rem] text-[0.75rem] text-muted">
          Overlay
          <select
            className="rounded-[0.4rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
            aria-label="Weather overlay"
            aria-describedby="weather-overlay-note"
            title={layer.notWired}
            data-testid="weather-overlay"
            value={weatherLayer}
            onChange={(event) => onWeatherLayer(event.target.value as WeatherLayerId)}
          >
            {WEATHER_LAYERS.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.label}
              </option>
            ))}
          </select>
        </label>
        <p id="weather-overlay-note" className="sr-only" data-testid="weather-overlay-note">
          {layer.notWired}
        </p>
      </div>
      <label className="flex items-center gap-[0.4rem] text-[0.75rem] text-muted">
        Model
        <select
          className="rounded-[0.4rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
          aria-label="Model"
          title={MODEL_NOT_WIRED}
          defaultValue="best_match"
          disabled
        >
          <option value="best_match">Open-Meteo (Best Match)</option>
        </select>
      </label>
      <label className="flex items-center gap-[0.4rem] text-[0.75rem] text-muted">
        Chart
        <select
          className="rounded-[0.4rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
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
      <div className="flex gap-2" role="group" aria-label="Chart overlays">
        {CHART_OVERLAYS.map((row) => (
          <label
            key={row.id}
            className="flex items-center gap-[0.3rem] text-[0.75rem] text-muted"
            title={row.credit}
          >
            <input
              type="checkbox"
              data-testid={`overlay-${row.id}`}
              checked={overlays.includes(row.id)}
              onChange={() => onToggleOverlay(row.id)}
            />
            {row.label}
          </label>
        ))}
      </div>
      <div className="ml-auto flex items-center gap-3" role="group" aria-label="Top bar controls">
        {/* One control style for the row (SCRUM-1270): the word, a divider and the clipboard mark
            share the height, border and radius of the icon buttons. The name stays Plan Setup. */}
        <button
          type="button"
          className="inline-flex h-8 cursor-pointer items-center gap-[0.45rem] rounded-[0.45rem] border border-hairline bg-transparent px-[0.6rem] font-[inherit] text-[0.8rem] whitespace-nowrap text-ink hover:border-accent hover:text-accent"
          aria-haspopup="dialog"
          aria-expanded={planningOpen}
          title="Plan Setup: the race, course, boat, polar and start"
          data-testid="open-planning"
          onClick={onOpenPlanning}
        >
          Plan Setup
          <span aria-hidden="true" className="h-4 w-px bg-hairline" />
          <PlanSetupIcon />
        </button>
        {/* The glyph carries the name and `aria-expanded` says whether the results are forward
            (SCRUM-1035): a crew that hid the schedule still sees the way back, and the bar keeps one
            row of controls in one style. The plan, the schedule and the saved plans stay behind it.
            The sailboat and rising bars replaced the panel with lines (SCRUM-1270). */}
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
