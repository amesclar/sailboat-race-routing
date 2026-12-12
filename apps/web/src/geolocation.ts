// Where the crew is, when the browser will say (SCRUM-739). The chart opens on a course mark or on
// Puget Sound today, which is the wrong water for anyone elsewhere; this asks for the crew's own
// position, and every way the answer can fail has a sentence rather than a silent fallback.
//
// Nothing here stores a position: the fix is used to move the view and is not sent anywhere.

/** Where the crew last agreed to be asked from, so a dismissal is not asked again. */
export const LOCATE_DISMISSED_KEY = "sailboat-race-routing.crew-location-dismissed";

/** How long a browser may take before the chart gives up and says so. */
export const POSITION_TIMEOUT_MS = 8_000;

export type CrewFix = { latitude: number; longitude: number };

export type LocateOutcome =
  | { kind: "position"; fix: CrewFix }
  | { kind: "denied" }
  | { kind: "unavailable" }
  | { kind: "timeout" };

/** The browser's three error codes, as the page's four outcomes. */
function outcomeOf(error: GeolocationPositionError | null): LocateOutcome {
  switch (error?.code) {
    case 1:
      return { kind: "denied" };
    case 3:
      return { kind: "timeout" };
    default:
      return { kind: "unavailable" };
  }
}

/**
 * Ask the browser once. It resolves with the fix or the reason there is none: a rejected promise
 * would leave the page with nothing to say, which is the fallback this ticket removes.
 */
export function readFix(
  geolocation: Geolocation | undefined,
  timeoutMs = POSITION_TIMEOUT_MS,
): Promise<LocateOutcome> {
  // A browser without the API has no position to give, which is one of the answers, not a crash.
  if (geolocation === undefined) {
    return Promise.resolve({ kind: "unavailable" });
  }
  return new Promise((resolve) => {
    geolocation.getCurrentPosition(
      (position) =>
        resolve({
          kind: "position",
          fix: {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
          },
        }),
      (error) => resolve(outcomeOf(error)),
      { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 300_000 },
    );
  });
}

/** What the notice says when the position was not used, and where the chart is instead. */
export function locateSentence(kind: "denied" | "unavailable" | "timeout"): string {
  const reason =
    kind === "denied"
      ? "the browser was not allowed to share it"
      : kind === "timeout"
        ? "the browser did not answer in time"
        : "the browser has no position to give";
  return `Your position was not used: ${reason}. The chart opens on Puget Sound; Locate me tries again.`;
}
