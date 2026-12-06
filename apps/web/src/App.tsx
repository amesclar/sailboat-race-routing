import { PolarView } from "./PolarView";
import { RunPage } from "./RunPage";
import { feedbackLink } from "./feedback";
import { APP_VERSION } from "./version";

export default function App() {
  const feedback = feedbackLink(APP_VERSION);

  return (
    <main className="shell">
      <header className="masthead">
        <div className="masthead-top">
          <h1>Sailboat race routing</h1>
          {feedback ? (
            <a className="feedback" href={feedback}>
              Send feedback
            </a>
          ) : null}
        </div>
        <p className="tagline">
          Puget Sound — plan the class start, the marks and the route for one boat.
        </p>
      </header>

      <RunPage />

      <PolarView />

      <footer className="foot">
        <a href="/health">API health</a>
        <span className="build" data-testid="build-version" title="Build version">
          {APP_VERSION}
        </span>
      </footer>
    </main>
  );
}
