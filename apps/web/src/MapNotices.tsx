// The short sentences the chart shows under its controls: the picking prompt, the moving prompt and
// the chart's credit (SCRUM-992). Each is a function of one prop, so the map passes a value and
// nothing else.

export function MapPicking({ picking }: { picking: boolean }) {
  if (!picking) {
    return null;
  }
  return (
    <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="map-picking">
      Click the chart position of the selected mark.
    </p>
  );
}

export function MapMoving({ frame }: { frame: string | null }) {
  if (frame === null) {
    return null;
  }
  return (
    <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="map-moving">
      Click the chart position of {frame}.
    </p>
  );
}

export function ChartCredit({
  credits,
  panelOpen = false,
  panelWidth = 0,
}: {
  credits: string;
  /** The open Plan Results panel's width, so the credit stays on the visible map (SCRUM-1457). */
  panelOpen?: boolean;
  panelWidth?: number;
}) {
  return (
    <p
      className="absolute bottom-[2.8rem] z-[1] m-0 max-w-[min(45vw,calc(100vw-1.8rem))] rounded-lg border border-hairline bg-chart-list px-[0.6rem] py-[0.35rem] text-[0.75rem] text-muted"
      style={{ right: panelOpen ? `calc(${panelWidth}px + 0.9rem)` : "0.9rem" }}
      data-testid="chart-attribution"
    >
      {credits}
    </p>
  );
}
