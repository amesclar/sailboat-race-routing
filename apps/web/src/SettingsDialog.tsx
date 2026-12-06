// The settings dialog: the gear in the top bar opens it, and its one setting is the group of units
// the page reads numbers in. A modal rather than a panel, because the choice is about the page.
//
// The dialog offers presets rather than four independent selects (SCRUM-708): choosing one sets
// lengths, speeds, distances and depths together, which is the whole point of the setting, and the
// line under the radios says which unit each of the four is currently read in.

import { useEffect } from "react";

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
}: {
  settings: Settings;
  onChange: (settings: Settings) => void;
  onClose: () => void;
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

  return (
    <div className="fixed inset-0 z-10 flex items-center justify-center bg-scrim p-6" data-testid="settings-backdrop" onClick={onClose}>
      <section
        className="flex w-[min(28rem,100%)] flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
        role="dialog"
        aria-modal="true"
        aria-label="Settings"
        onClick={(event) => event.stopPropagation()}
      >
        <div>
          <h2 className="m-0 text-xl font-bold">Settings</h2>
          <button type="button" className="border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline" onClick={onClose}>
            Close
          </button>
        </div>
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
      </section>
    </div>
  );
}
