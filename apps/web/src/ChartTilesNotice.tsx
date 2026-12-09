// The paper chart's tiles come from NOAA over the internet, so a cold load can show plain water with
// nothing on it for a while, and nothing on the page said why (SCRUM-860). One short line over the
// water says so, and after twenty seconds it says what to do about it (SCRUM-890).
//
// It is not a control, and it is not on the printed sheet: the sheet's picture is taken from the
// canvas, and this text never reaches it.

import { useEffect, useState } from "react";

/** How long a chart may take before the line says what to do about it. */
const TILES_SLOW_AFTER_MS = 20_000;

export function ChartTilesNotice({ drawn }: { drawn: boolean }) {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (drawn) {
      return;
    }
    const timer = setTimeout(() => setSlow(true), TILES_SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, [drawn]);

  // A chart that has drawn, or one chosen with no tiles at all, has nothing to say here.
  if (drawn) {
    return null;
  }

  return (
    <p
      className="absolute top-1/2 left-1/2 z-[1] m-0 w-[min(26rem,80%)] -translate-x-1/2 -translate-y-1/2 rounded-lg border border-hairline bg-chart-list px-3 py-2 text-center text-sm text-muted print:hidden"
      aria-live="polite"
      data-testid="chart-tiles-notice"
    >
      {slow
        ? "The chart's tiles come from NOAA over the internet, and they have not arrived yet. Choose No chart in the chart picker to draw the course without them."
        : "Loading chart tiles…"}
    </p>
  );
}
