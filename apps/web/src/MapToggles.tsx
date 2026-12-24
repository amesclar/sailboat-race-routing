// The two marker toggles that float at the chart's top left, and the weather key they open
// (SCRUM-992). They own nothing: the map holds both switches and passes them down.

import { SAIL_CHIP_CLASS, sailChipText } from "./sailMarkers";
import { WeatherLegend } from "./WeatherLegend";
import type { WeatherGlyph } from "./weatherGlyphs";

/** The change the key draws: the chip's own words, at the chip's own size (SCRUM-1025). */
const KEY_CHANGE = {
  waypoint: "WP01",
  mark: "a mark",
  sail: "Genoa 2",
  from: 3_600,
  latitude: 0,
  longitude: 0,
};

export function MapToggles({
  showGlyphs,
  onShowGlyphs,
  showSails,
  onShowSails,
  hasSailChanges,
  glyphs,
  glyphSource,
}: {
  showGlyphs: boolean;
  onShowGlyphs: (show: boolean) => void;
  showSails: boolean;
  onShowSails: (show: boolean) => void;
  hasSailChanges: boolean;
  glyphs: readonly WeatherGlyph[];
  glyphSource: string;
}) {
  return (
    <div className="absolute top-[0.9rem] left-[0.9rem] z-[1] flex w-[min(18rem,calc(100vw-1.8rem))] flex-col gap-[0.35rem] rounded-lg border border-hairline bg-chart-list px-[0.6rem] py-[0.35rem] text-[0.8rem] text-muted">
      <label className="flex items-center gap-[0.45rem]">
        <input
          type="checkbox"
          checked={showGlyphs}
          onChange={(event) => onShowGlyphs(event.target.checked)}
          data-testid="toggle-weather-glyphs"
        />
        Weather glyphs
      </label>
      {hasSailChanges ? (
        <>
          <label className="flex items-center gap-[0.45rem]">
            <input
              type="checkbox"
              checked={showSails}
              onChange={(event) => onShowSails(event.target.checked)}
              data-testid="toggle-sail-changes"
            />
            Sail changes
          </label>
          {/* The key draws the chip the chart draws, and says where it sits (SCRUM-1025): above the
              point, so the track's line stays unbroken underneath it. The chip marks the change's
              own point, not a mark (SCRUM-1122). */}
          <p className="m-0 flex flex-wrap items-center gap-[0.35rem]" data-testid="sail-key">
            <span aria-hidden="true" className={SAIL_CHIP_CLASS}>
              {sailChipText(KEY_CHANGE)}
            </span>
            above the line, where the sail changes
          </p>
        </>
      ) : null}
      {showGlyphs ? (
        glyphs.length > 0 ? (
          <WeatherLegend source={glyphSource} />
        ) : (
          <p className="m-0 text-[0.72rem] text-muted">
            Plan a course to see the wind and current it sampled.
          </p>
        )
      ) : null}
      {/* The key lives in the mark's modal from SCRUM-883, where a crew changes what a mark is. */}
    </div>
  );
}
