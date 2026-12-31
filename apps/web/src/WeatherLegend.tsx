// The weather grid legend shown in Settings (SCRUM-1269): the same tables the glyphs read, so the
// colours and the ranges cannot drift from what is drawn. The source sentence names where the
// grid's numbers came from, because a barbs layer without a source is a drawing, not a forecast.

import { CURRENT_TIERS, tierRangeLabel } from "./vendor/chart-render/currentTiers";
import { WAVE_TIERS, waveRangeLabel } from "./vendor/chart-render/waveTiers";
import { legendTicks, windColorCssGradient } from "./vendor/chart-render/windColorScale";

export function WeatherLegend({ source }: { source: string }) {
  const ticks = legendTicks("knots");

  return (
    <div className="flex flex-col gap-[0.35rem]" data-testid="weather-legend">
      <p className="m-0 text-[0.7rem] text-muted">Wind barbs, knots · colour follows the scale</p>
      <div
        className="h-[0.45rem] rounded-[0.2rem] border border-hairline"
        style={{ background: windColorCssGradient() }}
        aria-hidden="true"
      />
      <div className="flex justify-between text-[0.62rem] tabular-nums text-muted">
        {ticks.map((tick) => (
          <span key={tick}>{tick}</span>
        ))}
      </div>
      <p className="m-0 text-[0.7rem] text-muted">Current chevrons, knots</p>
      <ul className="m-0 flex list-none flex-wrap gap-x-3 gap-y-[0.15rem] p-0 text-[0.68rem]">
        {CURRENT_TIERS.map((tier) => (
          <li key={tier.id} className="flex items-center gap-[0.3rem]">
            <span
              className="inline-block h-[0.55rem] w-[0.55rem] rounded-[0.15rem] border border-[#0b1220]"
              style={{ background: tier.color }}
              aria-hidden="true"
            />
            {tier.label} {tierRangeLabel(tier, "knots")}
          </li>
        ))}
      </ul>
      <p className="m-0 text-[0.7rem] text-muted">Wave arrows, height</p>
      <ul className="m-0 flex list-none flex-wrap gap-x-3 gap-y-[0.15rem] p-0 text-[0.68rem]">
        {WAVE_TIERS.map((tier) => (
          <li key={tier.id} className="flex items-center gap-[0.3rem]">
            <span
              className="inline-block h-[0.55rem] w-[0.55rem] rounded-[0.15rem] border border-[#0b1220]"
              style={{ background: tier.color }}
              aria-hidden="true"
            />
            {waveRangeLabel(tier, "metric")}
          </li>
        ))}
      </ul>
      <p className="m-0 text-[0.65rem] text-muted">Wind, current and waves: {source}.</p>
    </div>
  );
}
