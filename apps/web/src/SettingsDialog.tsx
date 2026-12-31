// The settings dialog: the gear in the top bar opens it, and its one setting is the group of units
// the page reads numbers in. A modal rather than a panel, because the choice is about the page.
//
// The dialog offers presets rather than four independent selects (SCRUM-708): choosing one sets
// lengths, speeds, distances and depths together, which is the whole point of the setting, and the
// line under the radios says which unit each of the four is currently read in.

import { useEffect } from "react";

import { BEARING_CHOICES } from "./bearings";
import type { ChartOverlayId } from "./chartSources";
import { WEATHER_LAYERS, type WeatherLayerId, weatherLayerOf } from "./weatherLayer";
import {
  type Settings,
  PRESET_LABELS,
  PRESET_UNITS,
  type UnitPreset,
  presetOf,
} from "./settings";

const PRESETS: UnitPreset[] = ["nautical", "metric", "imperial"];

export function SettingsDialog({
  settings,
  onChange,
  onClose,
  weatherLayer,
  onWeatherLayer,
  overlays,
  onToggleOverlay,
  showGlyphs,
  onShowGlyphs,
  weatherModelLabel,
}: {
  settings: Settings;
  onChange: (settings: Settings) => void;
  onClose: () => void;
  /** The weather overlay the chart reads (SCRUM-1457): moved here from the top bar. */
  weatherLayer: WeatherLayerId;
  onWeatherLayer: (id: WeatherLayerId) => void;
  /** Depth and Seamarks, on by default (SCRUM-1457). */
  overlays: readonly ChartOverlayId[];
  onToggleOverlay: (id: ChartOverlayId) => void;
  /** The chart's Weather glyphs tick, moved here from the chart's top-left box (SCRUM-1457). */
  showGlyphs: boolean;
  onShowGlyphs: (show: boolean) => void;
  /** The weather grid model in force, for the source line (SCRUM-1489); empty before the list loads. */
  weatherModelLabel: string;
}) {
  // Escape is the key a dialog is expected to answer to, wherever the focus is inside it.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const chosen = presetOf(settings.units);
  const { length, speed, distance, depth } = settings.units;
  const layer = weatherLayerOf(weatherLayer);

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-scrim p-6" data-testid="settings-backdrop" onClick={onClose}>
      <section
        className="flex w-[min(28rem,100%)] flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
        role="dialog"
        aria-modal="true"
        aria-label="Settings"
        onClick={(event) => event.stopPropagation()}
      >
        {/* The dialog closes from inside itself (SCRUM-679): the × in its corner and **Done** at its
            foot do what Escape and the backdrop do, so a crew that changed the units needs no trick
            to get back to the run page. */}
        <div className="flex items-center gap-3">
          <h2 className="m-0 text-xl font-bold">Settings</h2>
          <button
            type="button"
            className="ml-auto inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            aria-label="Close settings"
            data-testid="settings-close"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <fieldset className="m-0 flex flex-col gap-2 rounded-[0.6rem] border border-hairline p-[0.9rem]">
          <legend className="px-[0.35rem] py-0 text-[0.85rem] text-muted">Map layers</legend>
          <div className="flex items-center gap-2 text-sm">
            <label htmlFor="settings-weather-overlay" className="text-muted">
              Weather overlay
            </label>
            <select
              id="settings-weather-overlay"
              className="rounded-[0.4rem] border border-hairline bg-sea px-[0.4rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-ink"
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
          </div>
          <p id="weather-overlay-note" className="m-0 text-xs text-muted" data-testid="weather-overlay-note">
            {layer.notWired}
          </p>
          <label className="flex items-center gap-[0.45rem] text-sm">
            <input
              type="checkbox"
              data-testid="overlay-depth"
              checked={overlays.includes("depth")}
              onChange={() => onToggleOverlay("depth")}
            />
            Depth (CHS bathymetry shading)
          </label>
          <label className="flex items-center gap-[0.45rem] text-sm">
            <input
              type="checkbox"
              data-testid="overlay-seamarks"
              checked={overlays.includes("seamarks")}
              onChange={() => onToggleOverlay("seamarks")}
            />
            Seamarks (OpenSeaMap)
          </label>
          <label className="flex items-center gap-[0.45rem] text-sm">
            <input
              type="checkbox"
              data-testid="toggle-weather-glyphs"
              checked={showGlyphs}
              onChange={(event) => onShowGlyphs(event.target.checked)}
            />
            Weather glyphs
          </label>
          <p className="m-0 text-xs text-muted" data-testid="weather-source">
            Weather grid source: {weatherModelLabel === "" ? "planner default" : weatherModelLabel}.
          </p>
          <p className="m-0 text-xs text-muted" data-testid="map-layers-note">
            Small numbers printed on the NOAA chart are the chart&apos;s own soundings and stay with
            it. Depth adds the shaded CHS depth layer for the boat&apos;s draft; it does not remove
            those numbers.
          </p>
        </fieldset>
        <fieldset className="m-0 flex flex-col gap-2 rounded-[0.6rem] border border-hairline p-[0.9rem]">
          <legend className="px-[0.35rem] py-0 text-[0.85rem] text-muted">Units</legend>
          <p className="m-0 max-w-[60ch] text-sm text-muted">
            Lengths, speeds, distances and depths are read in one system here, so a hull in feet
            comes with the numbers beside it in the units that go with it. The plan is sent in
            metres, knots and nautical miles whichever you choose.
          </p>
          {PRESETS.map((preset) => (
            <label key={preset} className="flex items-center gap-[0.45rem] text-sm">
              <input
                type="radio"
                name="units"
                value={preset}
                checked={chosen === preset}
                onChange={() => onChange({ ...settings, units: PRESET_UNITS[preset] })}
              />
              {PRESET_LABELS[preset]}
            </label>
          ))}
          <p className="m-0 text-xs text-muted" data-testid="units-in-force">
            In force: lengths {length}, speeds {speed}, distances {distance}, depths {depth}.
          </p>
        </fieldset>
        {/* How a direction reads (SCRUM-874): the number, the compass point, or the barb itself.
            The setting changes the words, not the value the plan was computed from. */}
        <fieldset className="m-0 flex flex-col gap-2 rounded-[0.6rem] border border-hairline p-[0.9rem]">
          <legend className="px-[0.35rem] py-0 text-[0.85rem] text-muted">Bearings</legend>
          <p className="m-0 max-w-[60ch] text-sm text-muted">
            Wind and current directions on the chart readout and in the schedule, on screen and on
            paper, read as whole degrees, as the nearest compass point, or as a wind barb. The
            plan's values stay the same whichever you choose.
          </p>
          {BEARING_CHOICES.map((choice) => (
            <label key={choice.id} className="flex items-center gap-[0.45rem] text-sm">
              <input
                type="radio"
                name="bearings"
                value={choice.id}
                checked={settings.bearings === choice.id}
                onChange={() => onChange({ ...settings, bearings: choice.id })}
              />
              {choice.label}
            </label>
          ))}
        </fieldset>
        <div className="flex justify-end">
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-[0.9rem] text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            data-testid="settings-done"
            onClick={onClose}
          >
            Done
          </button>
        </div>
      </section>
    </div>
  );
}
