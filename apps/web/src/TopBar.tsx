// The top bar: the build stamp, the place search, the chart's controls and the two dialogs' ways
// in. It takes its values and callbacks as props and holds no state of its own (SCRUM-1002).

import type { RefObject } from "react";

import {
  CHART_OVERLAYS,
  type ChartBaseId,
  type ChartOverlayId,
  chartBases,
} from "./chartSources";
import { FeedbackIcon, GearIcon } from "./FeedbackPanes";
import type { PlaceLookup } from "./places";
import { PlaceSearch } from "./PlaceSearch";
import { VersionBadge } from "./vendor/copyable_version/VersionBadge.tsx";
import { buildTitle } from "./version";
import { WEATHER_LAYERS, type WeatherLayerId, weatherLayerOf } from "./weatherLayer";

/**
 * Said, not hidden: a control that does nothing names the ticket that will make it do something.
 * The forecast steps are wired (SCRUM-738); this one is still somebody else's work.
 */
const MODEL_NOT_WIRED =
  "The bar's weather layer is the one switch for the chart; a plan's model is chosen on the Start card";

export function TopBar({
  build,
  stampClass,
  feedbackEnabled,
  feedbackOpen,
  onFeedback,
  stampRef,
  feedbackLinkRef,
  onPickPlace,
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
  build: string;
  stampClass: string;
  feedbackEnabled: boolean;
  feedbackOpen: boolean;
  onFeedback: (from: "stamp" | "link") => void;
  stampRef: RefObject<HTMLButtonElement | null>;
  feedbackLinkRef: RefObject<HTMLButtonElement | null>;
  onPickPlace: (place: PlaceLookup) => void;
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
      {/* The stamp sits beside the title (SCRUM-772): it names the build the crew is testing, so it
          reads as part of the heading rather than at the far end of the bar. It is also the way into
          the feedback dialog (SCRUM-657) where the endpoint can file; where it cannot, it keeps its
          other job — copying the version report — rather than opening a form that cannot send. */}
      {feedbackEnabled ? (
        <button
          type="button"
          ref={stampRef}
          className={stampClass}
          aria-haspopup="dialog"
          aria-expanded={feedbackOpen}
          aria-label={`${build} Send feedback`}
          title="Send feedback: the report carries this build"
          data-testid="feedback-trigger"
          onClick={() => onFeedback("stamp")}
        >
          v{build}
        </button>
      ) : (
        <span data-testid="build-stamp" title={buildTitle(build)}>
          <VersionBadge appName="Sailboat race routing" version={build} className={stampClass} />
        </span>
      )}
      {/* Any place, looked up by name as the crew types (SCRUM-954). A picked place is what the
          chart flies to; nothing is stored, and the bar keeps no library of its own. */}
      <PlaceSearch onPick={onPickPlace} />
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
      <div className="ml-auto flex items-center gap-3">
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.6rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
          aria-haspopup="dialog"
          aria-expanded={planningOpen}
          data-testid="open-planning"
          onClick={onOpenPlanning}
        >
          Route planning
        </button>
        {/* The button names the state it opens or closes (SCRUM-873), so a crew that hid the
            schedule can see the way back rather than guessing that the plan went with it. */}
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.6rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
          aria-label={drawerOpen ? "Hide panels" : "Show panels"}
          title="The plan, the schedule and the saved plans stay"
          aria-expanded={drawerOpen}
          aria-controls="route-panels"
          data-testid="toggle-drawer"
          onClick={onToggleResults}
        >
          {drawerOpen ? "Hide panels" : "Show panels"}
        </button>
        {/* A named way in (SCRUM-863): the stamp beside the title opens the same pane, but a crew
            reading the bar for a way to report something needs a control of its own. It carries
            wind-map's mark, not the word, so the bar keeps one row (SCRUM-948); the name and the
            title still say what it does. */}
        <button
          type="button"
          ref={feedbackLinkRef}
          className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
          aria-label="Feedback"
          aria-haspopup="dialog"
          aria-expanded={feedbackOpen}
          title="Send feedback: the report carries this build"
          data-testid="feedback-link"
          onClick={() => onFeedback("link")}
        >
          <FeedbackIcon />
        </button>
        <button
          type="button"
          className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
          aria-label="Settings"
          aria-haspopup="dialog"
          aria-expanded={settingsOpen}
          data-testid="open-settings"
          onClick={onOpenSettings}
        >
          <GearIcon />
        </button>
      </div>
    </header>
  );
}
