// The settings dialog: the gear in the top bar opens it, and its first setting is the unit the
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
            The unit the boat's hull lengths are read in here. Distances in the course and the
            schedule stay in nautical miles.
          </p>
          {UNITS.map(({ value, label }) => (
            <label key={value} className="flex items-center gap-[0.45rem] text-sm">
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
