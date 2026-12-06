// The settings dialog: the gear in the masthead opens it, and its first setting is the unit the
// page reads hull lengths in. A modal rather than a panel, because the choice is about the page.

import { useEffect } from "react";

import { type Settings, type Units, lengthUnit } from "./settings";

const UNITS: { value: Units; label: string }[] = [
  { value: "metric", label: "Metres" },
  { value: "imperial", label: "Feet" },
];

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

  return (
    <div className="modal-backdrop" data-testid="settings-backdrop" onClick={onClose}>
      <section
        className="settings-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Settings"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="panel-head">
          <h2>Settings</h2>
          <button type="button" className="link-button" onClick={onClose}>
            Close
          </button>
        </div>
        <fieldset className="settings-units">
          <legend>Units</legend>
          <p className="panel-note">
            The unit the boat's hull lengths are read in here. Distances in the course and the
            schedule stay in nautical miles.
          </p>
          {UNITS.map(({ value, label }) => (
            <label key={value}>
              <input
                type="radio"
                name="units"
                value={value}
                checked={settings.units === value}
                onChange={() => onChange({ ...settings, units: value })}
              />
              {label} ({lengthUnit(value)})
            </label>
          ))}
        </fieldset>
      </section>
    </div>
  );
}
