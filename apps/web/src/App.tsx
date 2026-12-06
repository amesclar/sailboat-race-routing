import { useEffect, useState } from "react";

import { PolarView } from "./PolarView";
import { RunPage } from "./RunPage";
import { SettingsDialog } from "./SettingsDialog";
import { feedbackLink } from "./feedback";
import { type Settings, loadSettings, saveSettings } from "./settings";
import { APP_VERSION } from "./version";
import { isPhoneViewport, watchPhoneViewport } from "./viewport";

/** The steps wind-map's time bar carries. Display-only until SCRUM-693 supplies the series. */
const STEPS = ["Now", "+2h", "+4h", "+6h", "+8h", "+10h"];

/** Said, not hidden: a control that does nothing should say why it does nothing. */
const NOT_WIRED = "Not wired yet: the shared weather series is SCRUM-693";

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

export default function App() {
  // The page's display choices are read once and kept in the browser, so a reload keeps them.
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const [showSettings, setShowSettings] = useState(false);
  // A phone gets one notice instead of the planner: route planning is not supported on one.
  const [phone, setPhone] = useState(isPhoneViewport);
  // The drawer opens with the panels, because the crew lands here to set a plan up and closing it
  // is how the chart gets the window. SCRUM-706 replaces this drawer with the redrawn one.
  const [drawerOpen, setDrawerOpen] = useState(true);
  // The page and `/health` name one build: the API reads the repository when it is asked, so a
  // refresh after a pull names the code being served even when this bundle was built before it. The
  // baked stamp is the first value, and the fallback when the API cannot be asked.
  const [build, setBuild] = useState(APP_VERSION);
  useEffect(() => {
    let mounted = true;
    fetch("/health")
      .then((response) => (response.ok ? response.json() : null))
      .then((body: { version?: string } | null) => {
        if (mounted && body && typeof body.version === "string") setBuild(body.version);
      })
      .catch(() => undefined);
    return () => {
      mounted = false;
    };
  }, []);
  // A tablet rotated into a phone's shape is told so without a reload, and the notice goes away the
  // same way when the window is widened again.
  useEffect(() => watchPhoneViewport(setPhone), []);
  const feedback = feedbackLink(build);
  const choose = (next: Settings) => {
    setSettings(next);
    saveSettings(next);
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

  return (
    <div className="fixed inset-0 flex flex-col bg-sea">
      <header className="fixed top-0 right-0 left-0 z-[4] flex items-center gap-3 border-b border-hairline bg-chart-fixed px-[0.9rem] py-2 backdrop-blur-[6px]">
        <h1 className="m-0 text-base font-bold tracking-[-0.01em] whitespace-nowrap">Sailboat race routing</h1>
        <input
          type="search"
          className="w-48 rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.3rem] font-[inherit] text-[0.85rem] text-ink"
          aria-label="Location search"
          placeholder="Search a place"
          title={NOT_WIRED}
          disabled
        />
        <div className="flex gap-1" role="group" aria-label="Weather layer">
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.6rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink aria-pressed:border-accent aria-pressed:text-accent disabled:cursor-default disabled:opacity-55"
            aria-pressed="true"
            title={NOT_WIRED}
            disabled
          >
            Wind
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.6rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink aria-pressed:border-accent aria-pressed:text-accent disabled:cursor-default disabled:opacity-55"
            aria-pressed="false"
            title={NOT_WIRED}
            disabled
          >
            Currents
          </button>
        </div>
        <label className="flex items-center gap-[0.4rem] text-[0.75rem] text-muted">
          Model
          <select
            className="rounded-[0.4rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
            aria-label="Model"
            title={NOT_WIRED}
            defaultValue="best_match"
            disabled
          >
            <option value="best_match">Open-Meteo (Best Match)</option>
          </select>
        </label>
        <div className="ml-auto flex items-center gap-3">
          {feedback ? (
            <a className="whitespace-nowrap text-sm text-accent" href={feedback}>
              Send feedback
            </a>
          ) : null}
          <span className="font-mono text-[0.8rem] text-muted" data-testid="build-version" title="Build version">
            {build}
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.6rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
            aria-label="Panels"
            aria-expanded={drawerOpen}
            aria-controls="route-panels"
            data-testid="toggle-drawer"
            onClick={() => setDrawerOpen((open) => !open)}
          >
            Panels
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
        drawerOpen={drawerOpen}
        onCloseDrawer={() => setDrawerOpen(false)}
      >
        <PolarView />
      </RunPage>

      <footer className="fixed right-0 bottom-0 left-0 z-[4] flex flex-wrap items-center gap-3 border-t border-hairline bg-chart-fixed px-[0.9rem] py-[0.4rem]" aria-label="Forecast time">
        <div className="flex gap-[0.3rem]" role="group" aria-label="Forecast steps">
          {STEPS.map((step) => (
            <button
              type="button"
              className="rounded-[0.4rem] border border-hairline bg-transparent px-[0.55rem] py-1 font-[inherit] text-[0.78rem] text-ink disabled:cursor-default disabled:opacity-55"
              key={step}
              title={NOT_WIRED}
              disabled
            >
              {step}
            </button>
          ))}
        </div>
        <p className="m-0 text-[0.75rem] text-muted">
          Model run and map time are not wired yet (SCRUM-693). Showing: now.
        </p>
      </footer>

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
