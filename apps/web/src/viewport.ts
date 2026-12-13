// Route planning is not supported on a phone (owner decision, 2026-12-06). The shell asks this
// module instead of guessing from the touch screen: a viewport narrower than a tablet gets one
// notice, and nothing else in the page is built for a phone.

/** What counts as a phone: narrower than the tablet the planner is designed for. */
export const PHONE_QUERY = "(max-width: 767px)";

function query(): MediaQueryList | null {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return null;
  }
  return window.matchMedia(PHONE_QUERY);
}

/** Whether the viewport is a phone now. A browser without `matchMedia` is treated as a tablet. */
export function isPhoneViewport(): boolean {
  const list = query();
  return list?.matches ?? false;
}

/**
 * The viewport as a feedback report states it (SCRUM-1047): the window's inner size in CSS pixels,
 * its pixel ratio and the screen it sat on — `1491x1012 @1.25, screen 1920x1080`. A display problem
 * cannot be reproduced from the size alone, and the ratio against the screen says what the browser
 * was doing. Mouse zoom cannot be read reliably, so it is not invented. A browser that reports no
 * ratio gives `@1` rather than a gap, which is the default the report tool applies.
 */
export function viewportReport(): string {
  const ratio = window.devicePixelRatio || 1;
  const screen = window.screen;
  const size = screen ? `${screen.width}x${screen.height}` : "unknown";
  return `${window.innerWidth}x${window.innerHeight} @${ratio}, screen ${size}`;
}

/**
 * Calls `onChange` whenever the viewport crosses the phone boundary, and returns the unsubscribe.
 * A browser without `matchMedia` reports nothing and needs no cleanup, because the shell keeps the
 * answer it started with.
 */
export function watchPhoneViewport(onChange: (phone: boolean) => void): () => void {
  const list = query();
  if (!list || typeof list.addEventListener !== "function") {
    return () => undefined;
  }
  const handle = (event: MediaQueryListEvent) => onChange(event.matches);
  list.addEventListener("change", handle);
  return () => list.removeEventListener("change", handle);
}
