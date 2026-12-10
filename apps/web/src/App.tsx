import { useEffect, useRef, useState } from "react";

import { CHART_STEPS, stepHour } from "./chartConditions";
import { clock } from "./format";
import { PolarView } from "./PolarView";
import { PlaceSearch } from "./PlaceSearch";
import { placeLookupLine } from "./places";
import { RunPage } from "./RunPage";
import { SettingsDialog } from "./SettingsDialog";
import {
  chartBases,
  CHART_OVERLAYS,
  type ChartBaseId,
  type ChartOverlayId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
} from "./chartSources";
import { type Settings, loadSettings, saveSettings } from "./settings";
import {
  WEATHER_LAYERS,
  type WeatherLayerId,
  loadWeatherLayer,
  saveWeatherLayer,
  weatherLayerOf,
} from "./weatherLayer";
import { VersionBadge } from "./vendor/copyable_version/VersionBadge.tsx";
import { FeedbackDialog } from "./vendor/feedback/FeedbackDialog.tsx";
import { probeFeedback } from "./vendor/feedback/api.ts";
import { APP_VERSION, buildTitle, unnamedBuild } from "./version";
import { copyVersionBlock, versionBlock } from "./versionInfo";
import { isPhoneViewport, watchPhoneViewport } from "./viewport";

/**
 * Said, not hidden: a control that does nothing names the ticket that will make it do something.
 * The forecast steps are wired (SCRUM-738); this one is still somebody else's work.
 */
const MODEL_NOT_WIRED =
  "The bar's weather layer is the one switch for the chart; a plan's model is chosen on the Start card";

/**
 * The copied feedback dialog carries no styling — it is copied whole, not restyled — so the pane
 * around it is where this app dresses it: the scrim and the panel on the dialog's own root, and the
 * field, button and text utilities mapped onto the plain controls it renders. Arbitrary variants on
 * this one element keep every rule inside the app, and the copy stays the tagged bytes (SCRUM-650).
 */
const FEEDBACK_PANE = [
  "fixed inset-0 z-10 flex items-center justify-center bg-scrim p-6 print:hidden",
  "[&>[role=dialog]]:flex [&>[role=dialog]]:max-h-full [&>[role=dialog]]:w-[min(32rem,100%)] [&>[role=dialog]]:flex-col [&>[role=dialog]]:gap-3 [&>[role=dialog]]:overflow-y-auto [&>[role=dialog]]:rounded-xl [&>[role=dialog]]:border [&>[role=dialog]]:border-hairline [&>[role=dialog]]:bg-panel [&>[role=dialog]]:p-5",
  "[&_h2]:m-0 [&_h2]:text-xl [&_h2]:font-bold",
  "[&_form]:flex [&_form]:flex-col [&_form]:gap-3",
  "[&_label]:flex [&_label]:flex-col [&_label]:gap-1 [&_label]:text-sm [&_label]:text-muted",
  "[&_input]:rounded-[0.4rem] [&_input]:border [&_input]:border-hairline [&_input]:bg-sea [&_input]:px-2 [&_input]:py-[0.35rem] [&_input]:text-ink",
  "[&_select]:rounded-[0.4rem] [&_select]:border [&_select]:border-hairline [&_select]:bg-sea [&_select]:px-2 [&_select]:py-[0.35rem] [&_select]:text-ink",
  "[&_textarea]:rounded-[0.4rem] [&_textarea]:border [&_textarea]:border-hairline [&_textarea]:bg-sea [&_textarea]:px-2 [&_textarea]:py-[0.35rem] [&_textarea]:text-ink",
  "[&_button]:cursor-pointer [&_button]:rounded-[0.4rem] [&_button]:border [&_button]:border-accent [&_button]:bg-transparent [&_button]:px-[0.9rem] [&_button]:py-[0.45rem] [&_button]:text-accent [&_button]:disabled:cursor-default [&_button]:disabled:opacity-50",
  "[&_p]:m-0 [&_p]:text-sm",
  "[&_ul]:m-0 [&_ul]:flex [&_ul]:list-none [&_ul]:flex-col [&_ul]:gap-1 [&_ul]:p-0 [&_ul]:text-sm",
].join(" ");

/** The copy of the build sitting under the panel, in the scrim, where the report is being written. */
const FEEDBACK_COPY =
  "absolute bottom-4 left-1/2 flex -translate-x-1/2 items-center gap-2 rounded-[0.4rem] border border-hairline bg-panel px-3 py-2 text-[0.75rem] text-muted";

/**
 * The feedback mark, the one wind-map's bar carries (SCRUM-948): a message square with lines. Plain
 * inline SVG, like the gear, so the bar needs no image file or icon font. The words leave the bar;
 * the button's name and title still say what it does.
 */
function FeedbackIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z M7 11h10 M7 15h6 M7 7h8"
      />
    </svg>
  );
}

/** The gear: a plain inline icon, so the top bar needs no image file or icon font. */
function GearIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"
      />
    </svg>
  );
}

/**
 * The answer to a sent report (SCRUM-777). The copied dialog prints a muted `role="status"` line of
 * its own, which a sender reads as an unchanged panel; this app instead replaces the form with a
 * panel that says the report arrived in words a sailor uses. It names no issue key and links to
 * nothing: the tracker is not the sender's surface.
 */
function FeedbackFiled({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="feedback-filed-title"
      data-testid="feedback-filed"
    >
      <h2 id="feedback-filed-title">Thank you</h2>
      <p>Your feedback has been logged.</p>
      <div>
        <button type="button" autoFocus onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}

/**
 * Where the build cannot file a report, the top bar's Feedback link still opens, and says what it
 * can do instead of offering a form that cannot send (SCRUM-863). This is the reporter's own
 * case: a local build with no tracker credentials had no visible way in at all.
 */
function FeedbackUnavailable({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="feedback-unavailable-title"
      data-testid="feedback-unavailable"
    >
      <h2 id="feedback-unavailable-title">Feedback</h2>
      <p>This build cannot file a report: the feedback endpoint is not configured here.</p>
      <p>Copy the block below into chat or a ticket.</p>
      <div>
        <button type="button" autoFocus onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}

/** How long the footer's version button says what it copied (SCRUM-680). */
const COPIED_NOTICE_MS = 2000;

export default function App() {
  // The page's display choices are read once and kept in the browser, so a reload keeps them.
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const [showSettings, setShowSettings] = useState(false);
  // A phone gets one notice instead of the planner: route planning is not supported on one.
  const [phone, setPhone] = useState(isPhoneViewport);
  // The chart greets the crew: the map with its wind, current and waves, and nothing over it. Route
  // planning and Panels are the two ways in from there, and they are never open together — each
  // closes the other. Plan opens the results drawer as it closes the modal (SCRUM-706).
  const [planningOpen, setPlanningOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  // What the chart is drawn on (SCRUM-698): a coastal race opens on the NOAA paper chart with the
  // seamarks over it, and the picker offers the rest of the table.
  const [chart, setChart] = useState<ChartBaseId>(DEFAULT_CHART);
  const [overlays, setOverlays] = useState<readonly ChartOverlayId[]>(DEFAULT_OVERLAYS);
  // The one weather layer the chart shows (SCRUM-709): chosen here and kept across a reload, so the
  // bar has one overlay control instead of a Wind/Currents pair.
  const [weatherLayer, setWeatherLayer] = useState<WeatherLayerId>(loadWeatherLayer);
  const layer = weatherLayerOf(weatherLayer);
  // The time bar's step (SCRUM-738): the hour the chart and its readout are asked about. The clock
  // is read once, so every step is measured from the same hour instead of from each click.
  const [openedAt] = useState(() => new Date());
  const [shownStep, setShownStep] = useState(0);
  // The chart's settled zoom, for the footer's copied report (SCRUM-680); `null` until the map has
  // settled once, so the block leaves the line out rather than guessing a view.
  const [mapZoom, setMapZoom] = useState<number | null>(null);
  // What the copied report's button says for the two seconds after a press.
  const [copied, setCopied] = useState<"idle" | "done" | "failed">("idle");
  // The place the top bar's search picked: the chart flies to it and names it (SCRUM-737). Nothing
  // is saved: the bar looks a place up, and the library keeps only what a course captured
  // (SCRUM-954). The token is a count, so picking the same place twice is a fresh reason to move.
  const [placeFocus, setPlaceFocus] = useState<{
    latitude: number;
    longitude: number;
    label: string;
    detail: string;
    token: number;
  } | null>(null);
  const shownAt = stepHour(openedAt, shownStep).toISOString();
  // The page and `/health` name one build: the API reads the repository when it is asked, so a
  // refresh after a pull names the code being served even when this bundle was built before it. The
  // baked stamp is the first value, and the fallback when the API cannot be asked.
  const [build, setBuild] = useState(APP_VERSION);
  // Whether the server holds a Google Maps key (SCRUM-822). Off until it says so, so a deployment
  // without one shows the row disabled with its reason instead of a chart that draws nothing.
  const [googleEnabled, setGoogleEnabled] = useState(false);
  useEffect(() => {
    let mounted = true;
    fetch("/health")
      .then((response) => (response.ok ? response.json() : null))
      .then((body: { version?: string; google_satellite_enabled?: boolean } | null) => {
        if (!mounted || !body) {
          return;
        }
        if (typeof body.version === "string") {
          setBuild(body.version);
        }
        if (typeof body.google_satellite_enabled === "boolean") {
          setGoogleEnabled(body.google_satellite_enabled);
        }
      })
      .catch(() => undefined);
    return () => {
      mounted = false;
    };
  }, []);
  // A tablet rotated into a phone's shape is told so without a reload, and the notice goes away the
  // same way when the window is widened again.
  useEffect(() => watchPhoneViewport(setPhone), []);
  // The dialog is offered only where the deployment can file: `GET /api/feedback` answers
  // `{enabled, missing}`, so an API without tracker credentials hides the control rather than
  // offering a form that cannot send (SCRUM-650).
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [feedbackEnabled, setFeedbackEnabled] = useState(false);
  // True once the endpoint has taken the report, so the pane shows the acknowledgement instead of
  // the form (SCRUM-777). Reset on open, so the next report starts at the form again.
  const [feedbackFiled, setFeedbackFiled] = useState(false);
  useEffect(() => {
    let mounted = true;
    probeFeedback()
      .then((capability) => {
        if (mounted) setFeedbackEnabled(capability.enabled);
      })
      .catch(() => undefined);
    return () => {
      mounted = false;
    };
  }, []);
  // The stamp is the way into the dialog (SCRUM-657), so closing puts the focus back on it. The
  // effect runs after the children's, because the planning modal focuses its first control on every
  // render it sees; focusing in the click handler would lose to it.
  const stamp = useRef<HTMLButtonElement | null>(null);
  // The top bar's own Feedback link (SCRUM-863), for the crew that never thinks to press a version
  // stamp. Closing the pane returns the focus to whichever control opened it.
  const feedbackLink = useRef<HTMLButtonElement | null>(null);
  const [feedbackFrom, setFeedbackFrom] = useState<"stamp" | "link">("link");
  const feedbackWasOpen = useRef(false);
  useEffect(() => {
    if (feedbackWasOpen.current && !feedbackOpen) {
      (feedbackFrom === "stamp" ? stamp.current : feedbackLink.current)?.focus();
    }
    feedbackWasOpen.current = feedbackOpen;
  }, [feedbackOpen, feedbackFrom]);

  const choose = (next: Settings) => {
    setSettings(next);
    saveSettings(next);
  };

  // One surface at a time over the chart: opening either closes the other.
  const openPlanning = () => {
    setDrawerOpen(false);
    setPlanningOpen(true);
  };
  const showResults = () => {
    setPlanningOpen(false);
    setDrawerOpen(true);
  };
  const toggleResults = () => {
    if (drawerOpen) {
      setDrawerOpen(false);
      return;
    }
    showResults();
  };
  // The overlays are one row per entry in the table, so the next overlay is a row, not a control.
  const toggleOverlay = (id: ChartOverlayId) => {
    setOverlays((current) =>
      current.includes(id) ? current.filter((other) => other !== id) : [...current, id],
    );
  };

  if (phone) {
    return (
      <main className="fixed inset-0 flex flex-col items-center justify-center gap-4 bg-sea px-6 py-8 text-center">
        <h1 className="m-0 text-[1.4rem] font-bold tracking-[-0.01em]">Sailboat race routing</h1>
        <p className="m-0 max-w-[26rem] text-ink" role="status">
          Route planning on phones is not currently supported. Please use a tablet or laptop.
        </p>
      </main>
    );
  }

  // One class for both shapes of the stamp: the trigger and the copyable badge look the same, and
  // a build that cannot name its commit is drawn as a warning in either (SCRUM-713).
  const stampClass = `cursor-pointer rounded-[0.4rem] border bg-transparent px-2 py-[0.3rem] font-mono text-[0.8rem] ${
    unnamedBuild(build)
      ? "border-warn-edge text-warn-ink"
      : "border-hairline text-muted hover:border-accent hover:text-accent"
  }`;

  // The footer's version copy (SCRUM-680): the block names the build, the page, the chart's zoom and
  // the browser, so a report can be read without a screenshot. The button says so while it is up.
  const copyVersionInfo = () => {
    void copyVersionBlock(versionBlock(build, { page: "the run page", zoom: mapZoom })).then(
      (ok) => {
        setCopied(ok ? "done" : "failed");
        window.setTimeout(() => setCopied("idle"), COPIED_NOTICE_MS);
      },
    );
  };

  return (
    <div className="fixed inset-0 flex flex-col bg-sea print:static print:block print:h-auto print:overflow-visible print:bg-white">
      <header className="fixed top-0 right-0 left-0 z-[4] flex items-center gap-3 border-b border-hairline bg-chart-fixed px-[0.9rem] py-2 backdrop-blur-[6px] print:hidden">
        <h1 className="m-0 text-base font-bold tracking-[-0.01em] whitespace-nowrap">Sailboat race routing</h1>
        {/* The stamp sits beside the title (SCRUM-772): it names the build the crew is testing, so it
            reads as part of the heading rather than at the far end of the bar. It is also the way into
            the feedback dialog (SCRUM-657) where the endpoint can file; where it cannot, it keeps its
            other job — copying the version report — rather than opening a form that cannot send. */}
        {feedbackEnabled ? (
          <button
            type="button"
            ref={stamp}
            className={stampClass}
            aria-haspopup="dialog"
            aria-expanded={feedbackOpen}
            aria-label={`${build} Send feedback`}
            title="Send feedback: the report carries this build"
            data-testid="feedback-trigger"
            onClick={() => {
              setFeedbackFiled(false);
              setFeedbackFrom("stamp");
              setFeedbackOpen(true);
            }}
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
        <PlaceSearch
          onPick={(place) =>
            setPlaceFocus((previous) => ({
              latitude: place.latitude,
              longitude: place.longitude,
              label: place.name,
              detail: placeLookupLine(place),
              token: (previous?.token ?? 0) + 1,
            }))
          }
        />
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
              onChange={(event) => {
                const next = event.target.value as WeatherLayerId;
                setWeatherLayer(next);
                saveWeatherLayer(next);
              }}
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
            onChange={(event) => setChart(event.target.value as ChartBaseId)}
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
                onChange={() => toggleOverlay(row.id)}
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
            onClick={openPlanning}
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
            onClick={toggleResults}
          >
            {drawerOpen ? "Hide panels" : "Show panels"}
          </button>
          {/* A named way in (SCRUM-863): the stamp beside the title opens the same pane, but a crew
              reading the bar for a way to report something needs a control of its own. It carries
              wind-map's mark, not the word, so the bar keeps one row (SCRUM-948); the name and the
              title still say what it does. */}
          <button
            type="button"
            ref={feedbackLink}
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
            aria-label="Feedback"
            aria-haspopup="dialog"
            aria-expanded={feedbackOpen}
            title="Send feedback: the report carries this build"
            data-testid="feedback-link"
            onClick={() => {
              setFeedbackFiled(false);
              setFeedbackFrom("link");
              setFeedbackOpen(true);
            }}
          >
            <FeedbackIcon />
          </button>
          <button
            type="button"
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
            aria-label="Settings"
            aria-haspopup="dialog"
            aria-expanded={showSettings}
            data-testid="open-settings"
            onClick={() => setShowSettings(true)}
          >
            <GearIcon />
          </button>
        </div>
      </header>

      <RunPage
        units={settings.units}
        bearings={settings.bearings}
        chart={chart}
        overlays={overlays}
        planningOpen={planningOpen}
        onClosePlanning={() => setPlanningOpen(false)}
        onPlanned={showResults}
        drawerOpen={drawerOpen}
        shownAt={shownAt}
        // The readout says which step its hour comes from, and the hour it counts from (SCRUM-893).
        stepLabel={CHART_STEPS[shownStep].label}
        openedHour={stepHour(openedAt, 0).toISOString()}
        onCloseDrawer={() => setDrawerOpen(false)}
        onCamera={setMapZoom}
        placeFocus={placeFocus}
      >
        <PolarView units={settings.units} insideCard />
      </RunPage>

      <footer className="fixed right-0 bottom-0 left-0 z-[4] flex flex-wrap items-center gap-3 border-t border-hairline bg-chart-fixed px-[0.9rem] py-[0.4rem] print:hidden" aria-label="Forecast time">
        <div className="flex gap-[0.3rem]" role="group" aria-label="Forecast steps">
          {CHART_STEPS.map((step, index) => (
            <button
              type="button"
              className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.55rem] py-1 font-[inherit] text-[0.78rem] text-ink aria-pressed:border-accent aria-pressed:text-accent"
              key={step.label}
              aria-pressed={index === shownStep}
              data-testid={`time-step-${index}`}
              onClick={() => setShownStep(index)}
            >
              {step.label}
            </button>
          ))}
        </div>
        {/* The hour, not only the step: a crew reading 10:00 on the chart and 14:00 in the readout
            would otherwise have to work out which one the buttons moved (SCRUM-738). */}
        <p className="m-0 text-[0.75rem] text-muted" data-testid="shown-hour">
          Showing {shownStep === 0 ? "now" : CHART_STEPS[shownStep].label} — {clock(shownAt)} local, at
          the chart's centre.
        </p>
        {/* The version the crew copies into a report (SCRUM-680). It sits in the footer with the
            other page-wide facts, and says what it copied for the two seconds it is up. */}
        <button
          type="button"
          className="ml-auto cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.55rem] py-1 font-mono text-[0.75rem] text-muted hover:border-accent hover:text-accent"
          title="Copy the version and the details a report needs"
          data-testid="copy-version"
          onClick={copyVersionInfo}
        >
          {copied === "done"
            ? "version info copied to clipboard"
            : copied === "failed"
              ? "nothing was copied: the clipboard is blocked"
              : `v${build}`}
        </button>
        {/* Announced as well as shown, so a crew that copied the block is told so either way. It
            exists only while the acknowledgement does, so a quiet page carries no live region. */}
        {copied === "done" ? (
          <span
            role="status"
            aria-live="polite"
            className="sr-only"
            data-testid="copy-version-status"
          >
            version info copied to clipboard
          </span>
        ) : null}
      </footer>

      {feedbackOpen ? (
        <div className={FEEDBACK_PANE}>
          {feedbackFiled ? (
            <FeedbackFiled onClose={() => setFeedbackOpen(false)} />
          ) : feedbackEnabled ? (
            <FeedbackDialog
              open
              onClose={() => setFeedbackOpen(false)}
              appVersion={build}
              // The endpoint took the report: the pane answers it in the app's own words (SCRUM-777).
              onFiled={() => setFeedbackFiled(true)}
              // The breadcrumbs the pinned copy does not gather itself (SCRUM-657): where the crew
              // was, in what browser, at what size. The keys stay lower-case words for the endpoint.
              extra={{
                page: window.location.href,
                timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
                useragent: navigator.userAgent.slice(0, 200),
                viewport: `${window.innerWidth}x${window.innerHeight}`,
              }}
            />
          ) : (
            <FeedbackUnavailable onClose={() => setFeedbackOpen(false)} />
          )}
          {/* The report and the facts that name the build, one glance apart (SCRUM-817): where
              feedback can file, the header stamp is behind the scrim and only opens this. It goes
              with the form, not with the acknowledgement, which stands alone (SCRUM-791). */}
          {feedbackFiled ? null : (
            <div className={FEEDBACK_COPY}>
              <span>Copy for chat or a ticket:</span>
              <VersionBadge
                appName="Sailboat race routing"
                version={build}
                className={stampClass}
                extra={{
                  page: window.location.href,
                  viewport: `${window.innerWidth}x${window.innerHeight}`,
                }}
              />
            </div>
          )}
        </div>
      ) : null}

      {showSettings ? (
        <SettingsDialog
          settings={settings}
          onChange={choose}
          onClose={() => setShowSettings(false)}
        />
      ) : null}
    </div>
  );
}
