import { MapCanvas } from "./MapCanvas";
import { PolarView } from "./PolarView";

export default function App() {
  return (
    <main className="shell">
      <header className="masthead">
        <h1>Sailboat race routing</h1>
        <p className="tagline">
          Puget Sound — plan the class start, the marks and the route for one boat.
        </p>
      </header>

      <section className="map-panel" aria-label="Course map">
        <MapCanvas />
        <p className="map-note">
          Map placeholder. The course, the marks and the route arrive with the first slice
          (SCRUM-599); this page exists to prove the stack builds, serves and is gated.
        </p>
      </section>

      <PolarView />

      <footer className="foot">
        <a href="/health">API health</a>
      </footer>
    </main>
  );
}
