// The page's state and the pieces it joins: the top bar, the run page, the footer and the feedback
// pane. Each of those holds its own markup and no state; the choices here are the page's, and they
// are what the bar and the footer act on (SCRUM-1002).

import { useCallback, useEffect, useRef, useState } from "react";

import { type ForecastModel, request } from "./api";
import { CHART_STEPS, stepHour } from "./chartConditions";
import { CrewLocation } from "./CrewLocation";
import { type ChartBaseId, type ChartOverlayId, DEFAULT_CHART } from "./chartSources";
import { FeedbackLayer } from "./FeedbackPanes";
import { type Copied, FooterBar } from "./FooterBar";
import { clock } from "./format";
import type { ModelFacts } from "./modelFacts";
import type { PlaceLookup } from "./places";
import { placeLookupLine } from "./places";
import { PolarView } from "./PolarView";
import { RunPage } from "./RunPage";
import { SettingsDialog } from "./SettingsDialog";
import { type Settings, loadSettings, presetOf, saveSettings } from "./settings";
import { FeedbackButton, SettingsButton, TopBar } from "./TopBar";
import { APP_VERSION, unnamedBuild } from "./version";
import { type CameraFacts, copyVersionBlock, type RunFacts, versionBlock } from "./versionInfo";
import { probeFeedback } from "./vendor/feedback/api.ts";
import { isPhoneViewport, watchPhoneViewport } from "./viewport";
import {
  type WeatherLayerId,
  chosenWeatherModel,
  weatherLayersLabel,
  weatherModelLabel,
} from "./weatherGrid";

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
  // The width close rule closed the panel and left its right-edge handle (SCRUM-1350).
  const [panelAutoClosed, setPanelAutoClosed] = useState(false);
  // What the chart is drawn on (SCRUM-698): a coastal race opens on the NOAA paper chart with the
  // seamarks over it, and the picker offers the rest of the table.
  const [chart, setChart] = useState<ChartBaseId>(DEFAULT_CHART);
  // The weather grid layers the chart shows (SCRUM-1269): Wind, Current and Waves, chosen in
  // Settings and kept across a reload. Depth and Seamarks live in the same settings record.
  // The shown model's data time and refresh cadence, reported by the run page (SCRUM-1457).
  const [modelFacts, setModelFacts] = useState<ModelFacts | null>(null);
  // The weather grid's models, read once for the top bar selector (SCRUM-1489), and the saved
  // plan's own model while one is open (null when none is; "" is the planner's default).
  const [forecastModels, setForecastModels] = useState<ForecastModel[]>([]);
  const [savedModel, setSavedModel] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    request<ForecastModel[]>("/api/v1/forecast-models")
      .then((body) => {
        if (live) {
          setForecastModels(body);
        }
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  const liveWeatherModel = chosenWeatherModel(forecastModels, settings.weatherModel);
  const shownWeatherModel =
    savedModel === null ? liveWeatherModel : chosenWeatherModel(forecastModels, savedModel);
  // The time bar's step (SCRUM-738): the hour the chart and its readout are asked about. The clock
  // is read once, so every step is measured from the same hour instead of from each click.
  const [openedAt] = useState(() => new Date());
  const [shownStep, setShownStep] = useState(0);
  // A plan moves the time bar to the plan's start (SCRUM-1464): the steps count from there, and
  // the readout reads the plan's own hour until the crew steps away from it.
  const [planStart, setPlanStart] = useState<string | null>(null);
  const planStartRef = useRef<string | null>(null);
  const onPlanHour = useCallback((startsAt: string | null) => {
    if (planStartRef.current === startsAt) {
      return;
    }
    planStartRef.current = startsAt;
    setPlanStart(startsAt);
    if (startsAt !== null) {
      setShownStep(0);
    }
  }, []);
  // The chart's settled camera, for the copied triage block (SCRUM-1091, SCRUM-680); `null` until
  // the map has settled once, so the block leaves zoom and centre out rather than guessing a view.
  const [camera, setCamera] = useState<CameraFacts | null>(null);
  // The race, course, boat and plan facts the run page reports for the triage block; read when a
  // copy button is pressed, so the block names the state at that moment.
  const triage = useRef<RunFacts>({});
  // The plan inputs text for the feedback report, kept as state so the layer sees it on render
  // without reading the ref (SCRUM-1516); set only when the text changes.
  const [planInputsForReport, setPlanInputsForReport] = useState<string | null>(null);
  // What the copied report's button says for the two seconds after a press.
  const [copied, setCopied] = useState<Copied>("idle");
  // The pending reset of that notice (SCRUM-1471): cleared on unmount so it never sets state after
  // the page is gone.
  const copiedTimer = useRef<number | null>(null);
  useEffect(
    () => () => {
      if (copiedTimer.current !== null) {
        window.clearTimeout(copiedTimer.current);
      }
    },
    [],
  );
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
  // Goes up on every clear, so the search field drops the words that named a place the chart no
  // longer marks (SCRUM-1095).
  const [placeReset, setPlaceReset] = useState(0);
  // How many marks the chart's course holds, so Locate me asks on load only with no course
  // (SCRUM-1480).
  const [markCount, setMarkCount] = useState(0);
  const parsedPlanStart = planStart === null ? null : new Date(planStart);
  const baseHour =
    parsedPlanStart === null || Number.isNaN(parsedPlanStart.getTime()) ? openedAt : parsedPlanStart;
  const shownAt = stepHour(baseHour, shownStep).toISOString();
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
  // A stamp is the way into the dialog (SCRUM-657) — the bar's Feedback link (SCRUM-863), now that
  // the bar carries no version of its own (SCRUM-1020) — so closing puts the focus back on it. The
  // effect runs after the children's, because the planning modal focuses its first control on every
  // render it sees; focusing in the click handler would lose to it.
  const feedbackLink = useRef<HTMLButtonElement | null>(null);
  const feedbackWasOpen = useRef(false);
  useEffect(() => {
    if (feedbackWasOpen.current && !feedbackOpen) {
      feedbackLink.current?.focus();
    }
    feedbackWasOpen.current = feedbackOpen;
  }, [feedbackOpen]);

  const choose = (next: Settings) => {
    setSettings(next);
    saveSettings(next);
  };
  // The Plan Results panel width is kept beside the units and bearings (SCRUM-1350).
  const choosePanelWidth = (panelWidth: number | null) => {
    choose({ ...settings, panelWidth });
  };

  // One surface at a time over the chart: opening either closes the other.
  const openPlanning = () => {
    setDrawerOpen(false);
    setPanelAutoClosed(false);
    setPlanningOpen(true);
  };
  const showResults = () => {
    setPlanningOpen(false);
    setPanelAutoClosed(false);
    setDrawerOpen(true);
  };
  const toggleResults = () => {
    if (drawerOpen) {
      setPanelAutoClosed(false);
      setDrawerOpen(false);
      return;
    }
    showResults();
  };
  const overlays = settings.overlays;
  const weatherLayers = settings.weatherLayers;
  // The overlays are one row per entry in the table, so the next overlay is a row, not a control.
  // They live in Settings with the weather layer ticks (SCRUM-1457, SCRUM-1269).
  const toggleOverlay = (id: ChartOverlayId) => {
    choose({
      ...settings,
      overlays: overlays.includes(id)
        ? overlays.filter((other) => other !== id)
        : [...overlays, id],
    });
  };
  const toggleWeatherLayer = (id: WeatherLayerId) => {
    choose({
      ...settings,
      weatherLayers: { ...weatherLayers, [id]: !weatherLayers[id] },
    });
  };

  const pickPlace = (place: PlaceLookup) =>
    setPlaceFocus((previous) => ({
      latitude: place.latitude,
      longitude: place.longitude,
      label: place.name,
      detail: placeLookupLine(place),
      token: (previous?.token ?? 0) + 1,
    }));

  // Opening resets the answer, so a second report starts at the form (SCRUM-657).
  const openFeedback = () => {
    setFeedbackFiled(false);
    setFeedbackOpen(true);
  };

  // One class for the dialog's copyable badge: a build that cannot name its commit is drawn as a
  // warning (SCRUM-713).
  const stampClass = `cursor-pointer rounded-[0.4rem] border bg-transparent px-2 py-[0.3rem] font-mono text-[0.8rem] ${
    unnamedBuild(build)
      ? "border-warn-edge text-warn-ink"
      : "border-hairline text-muted hover:border-accent hover:text-accent"
  }`;
  // Both copy buttons (the footer's and the Feedback bar's) build the same block here at press
  // time and share one acknowledgement (SCRUM-1091).
  const copyVersionInfo = () => {
    const facts = triage.current;
    const block = versionBlock(build, {
      ...facts,
      planInputs: facts.planInputs
        ? {
            ...facts.planInputs,
            units: presetOf(settings.units) ?? "custom",
            bearings: settings.bearings,
          }
        : null,
      chart: {
        zoom: camera?.zoom,
        latitude: camera?.latitude,
        longitude: camera?.longitude,
        base: chart,
        overlay: weatherLayersLabel(weatherLayers),
        step: CHART_STEPS[shownStep].label,
        hour: clock(shownAt),
      },
    });
    void copyVersionBlock(block).then((ok) => {
      setCopied(ok ? "done" : "failed");
      if (copiedTimer.current !== null) {
        window.clearTimeout(copiedTimer.current);
      }
      copiedTimer.current = window.setTimeout(() => {
        copiedTimer.current = null;
        setCopied("idle");
      }, COPIED_NOTICE_MS);
    });
  };

  return (
    <>
      {/* A phone gets the notice without unmounting the planner: the page stays behind it, so
          narrowing a window and widening it again keeps the planner state and what was typed
          (SCRUM-1302). */}
      {phone ? (
        <main className="fixed inset-0 flex flex-col items-center justify-center gap-4 bg-sea px-6 py-8 text-center">
          <h1 className="m-0 text-[1.4rem] font-bold tracking-[-0.01em]">Sailboat race routing</h1>
          <p className="m-0 max-w-[26rem] text-ink" role="status">
            This app does not support a phone. Please use a tablet or laptop.
          </p>
        </main>
      ) : null}

      <div
        hidden={phone}
        className="fixed inset-0 flex flex-col bg-sea print:static print:block print:h-auto print:overflow-visible print:bg-white"
      >
      <TopBar
        feedbackOpen={feedbackOpen}
        onFeedback={openFeedback}
        feedbackLinkRef={feedbackLink}
        onPickPlace={pickPlace}
        locate={
          <CrewLocation
            askOnLoad={markCount === 0}
            onLocate={(fix) =>
              setPlaceFocus({
                latitude: fix.latitude,
                longitude: fix.longitude,
                label: "Your position",
                detail: "Locate me",
                token: placeReset + markCount + Date.now(),
              })
            }
          />
        }
        placeName={placeFocus?.label ?? null}
        placeReset={placeReset}
        onClearPlace={() => {
          setPlaceFocus(null);
          setPlaceReset((count) => count + 1);
        }}
        googleEnabled={googleEnabled}
        chart={chart}
        onChart={setChart}
        models={forecastModels}
        model={shownWeatherModel}
        modelLocked={savedModel !== null}
        onModel={(id) => choose({ ...settings, weatherModel: id })}
        onOpenPlanning={openPlanning}
        planningOpen={planningOpen}
        drawerOpen={drawerOpen}
        onToggleResults={toggleResults}
        onOpenSettings={() => setShowSettings(true)}
        settingsOpen={showSettings}
      />

      <RunPage
        units={settings.units}
        bearings={settings.bearings}
        chart={chart}
        overlays={overlays}
        planningOpen={planningOpen}
        onClosePlanning={() => setPlanningOpen(false)}
        onPlanned={showResults}
        drawerOpen={drawerOpen}
        panelWidth={settings.panelWidth}
        onPanelWidthChange={choosePanelWidth}
        onOpenDrawer={showResults}
        showPanelHandle={!drawerOpen && panelAutoClosed}
        onPanelWidthClose={() => {
          setDrawerOpen(false);
          setPanelAutoClosed(true);
        }}
        shownAt={shownAt}
        // The readout says which step its hour comes from, and the hour it counts from (SCRUM-893).
        stepLabel={CHART_STEPS[shownStep].label}
        openedHour={stepHour(baseHour, 0).toISOString()}
        onCloseDrawer={() => setDrawerOpen(false)}
        onCamera={setCamera}
        onTriage={(next) => {
          triage.current = next;
          const nextText = next.planInputsText ?? null;
          setPlanInputsForReport((previous) => (previous === nextText ? previous : nextText));
        }}
        onModelFacts={setModelFacts}
        onPlanHour={onPlanHour}
        onSavedModel={setSavedModel}
        onMarks={setMarkCount}
        weatherModel={shownWeatherModel}
        weatherLayers={weatherLayers}
        placeFocus={placeFocus}
      >
        <PolarView units={settings.units} insideCard />
      </RunPage>

      <FooterBar
        shownStep={shownStep}
        onStep={setShownStep}
        shownAt={shownAt}
        build={build}
        copied={copied}
        onCopy={copyVersionInfo}
        modelFacts={modelFacts}
        savedPlanStart={savedModel !== null && planStart !== null ? planStart : null}
      />

      <FeedbackLayer
        open={feedbackOpen}
        filed={feedbackFiled}
        enabled={feedbackEnabled}
        build={build}
        stampClass={stampClass}
        planInputs={planInputsForReport}
        copied={copied}
        onCopy={copyVersionInfo}
        onClose={() => setFeedbackOpen(false)}
        onFiled={() => setFeedbackFiled(true)}
      />

      {/* The planner's backdrop covers the header's stacking context, so the feedback button and
          the gear are pinned above the modal while it is open and the planner stays underneath
          (SCRUM-1231, SCRUM-1242). */}
      {planningOpen ? (
        <div className="fixed top-2 right-[0.9rem] z-20 flex items-center gap-3">
          <FeedbackButton open={feedbackOpen} onOpen={openFeedback} buttonRef={feedbackLink} />
          <SettingsButton open={showSettings} onOpen={() => setShowSettings(true)} />
        </div>
      ) : null}

      {showSettings ? (
        <SettingsDialog
          settings={settings}
          onChange={choose}
          onClose={() => setShowSettings(false)}
          overlays={overlays}
          onToggleOverlay={toggleOverlay}
          weatherLayers={weatherLayers}
          onToggleWeatherLayer={toggleWeatherLayer}
          weatherModelLabel={
            shownWeatherModel === "" ? "" : weatherModelLabel(forecastModels, shownWeatherModel)
          }
        />
      ) : null}
      </div>
    </>
  );
}

