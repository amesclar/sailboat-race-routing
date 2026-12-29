// The paper chart's tiles come from NOAA over the internet, so a cold load can show plain water with
// nothing on it for a while, and nothing on the page said why (SCRUM-860). One short line over the
// water says so, and after twenty seconds — or the moment a tile request fails — it says what to do
// about it (SCRUM-890, SCRUM-907).
//
// It is not a control, and it is not on the printed sheet: the sheet's picture is taken from the
// canvas, and this text never reaches it.

import { useEffect, useState } from "react";

/** How long a chart may take before the line says what to do about it. */
const TILES_SLOW_AFTER_MS = 20_000;

function offlineWithCourse(source: string): string {
  return (
    `The chart's tiles come from ${source} over the internet, and they have not arrived. ` +
    "Choose No chart in the chart picker to draw the course without them."
  );
}

function offlineWithoutCourse(source: string): string {
  return (
    `The chart's tiles come from ${source} over the internet, and they have not arrived. ` +
    "Choose No chart in the chart picker: it needs no tiles, and has nothing to draw until a " +
    "course is open."
  );
}

export function ChartTilesNotice({
  drawn,
  failed = false,
  hasCourse = false,
  source = "NOAA",
}: {
  /** True when the map reports it has nothing left to draw, which on a cold load means the tiles. */
  drawn: boolean;
  /**
   * True when a tile request failed. The map then settles and reports `drawn` without tiles, so
   * without this the line would go and leave blank water with no explanation (SCRUM-907).
   */
  failed?: boolean;
  /** True when a course is on the chart, so the offline sentence knows what No chart would draw. */
  hasCourse?: boolean;
  /** The base chart's label, named in the offline sentence (SCRUM-1392). */
  source?: string;
}) {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (drawn || failed) {
      return;
    }
    const timer = setTimeout(() => setSlow(true), TILES_SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, [drawn, failed]);

  // A chart that drew its tiles has nothing to say here. A chart whose tiles failed keeps saying it,
  // even though the map says it is idle: the water is blank and the reader needs the sentence.
  if (drawn && !failed) {
    return null;
  }

  const offline = failed || slow;

  return (
    <p
      className="absolute top-1/2 left-1/2 z-[1] m-0 w-[min(26rem,80%)] -translate-x-1/2 -translate-y-1/2 rounded-lg border border-hairline bg-chart-list px-3 py-2 text-center text-sm text-muted print:hidden"
      aria-live="polite"
      data-testid="chart-tiles-notice"
    >
      {offline
        ? hasCourse
          ? offlineWithCourse(source)
          : offlineWithoutCourse(source)
        : "Loading chart tiles…"}
    </p>
  );
}

/**
 * The notice for an overlay whose tiles failed again and again (SCRUM-1393): the base chart still
 * shows, and the crew can turn the overlay off in the chart picker. It is not on the printed sheet.
 */
export function ChartOverlayNotice({ message }: { message: string }) {
  return (
    <p
      className="absolute bottom-[3.6rem] left-[0.9rem] z-[1] m-0 max-w-[min(26rem,60vw)] rounded-lg border border-warn-edge bg-warn-bg px-[0.6rem] py-[0.35rem] text-[0.75rem] text-warn-ink print:hidden"
      role="status"
      data-testid="chart-overlay-notice"
    >
      {message}
    </p>
  );
}
