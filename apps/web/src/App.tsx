import { useEffect, useState } from "react";

import { PolarView } from "./PolarView";
import { RunPage } from "./RunPage";
import { SettingsDialog } from "./SettingsDialog";
import { feedbackLink } from "./feedback";
import { type Settings, loadSettings, saveSettings } from "./settings";
import { APP_VERSION } from "./version";

/** The gear: a plain inline icon, so the masthead needs no image file or icon font. */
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
  const feedback = feedbackLink(build);
  const choose = (next: Settings) => {
    setSettings(next);
    saveSettings(next);
  };

  return (
    <main className="shell">
      <header className="masthead">
        <div className="masthead-top">
          <h1>Sailboat race routing</h1>
          <div className="masthead-actions">
            {feedback ? (
              <a className="feedback" href={feedback}>
                Send feedback
              </a>
            ) : null}
            <button
              type="button"
              className="icon-button"
              aria-label="Settings"
              aria-haspopup="dialog"
              aria-expanded={showSettings}
              data-testid="open-settings"
              onClick={() => setShowSettings(true)}
            >
              <GearIcon />
            </button>
          </div>
        </div>
        <p className="tagline">
          Puget Sound — plan the class start, the marks and the route for one boat.
        </p>
      </header>

      <RunPage units={settings.units} />

      <PolarView />

      <footer className="foot">
        <a href="/health">API health</a>
        <span className="build" data-testid="build-version" title="Build version">
          {build}
        </span>
      </footer>

      {showSettings ? (
        <SettingsDialog
          settings={settings}
          onChange={choose}
          onClose={() => setShowSettings(false)}
        />
      ) : null}
    </main>
  );
}
