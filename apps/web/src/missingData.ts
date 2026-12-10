// What a missing value says, and what its retry promises (SCRUM-952).
//
// A value the page cannot show is not an empty sky. The owner's words: say the required data is not
// available, say how long the fetch normally takes, and name the control after the source it asks
// again for — "Retry the wind", not "Try again", which says nothing about what is being fetched.

/** The sources the page can fetch for a crew, as the sentence and the control name them. */
export type MissingSource = "wind" | "current" | "depth";

/**
 * The measured median for a source, in seconds, when the repository holds one.
 *
 * The two weather series have no measurement yet, so they promise a minute. A depth box this size
 * was measured on 2026-12-10: 2,649 areas fetched in 88.6 s and the grid built in 8.6 s.
 */
export const MEASURED_SECONDS: Record<MissingSource, number | null> = {
  wind: null,
  current: null,
  depth: 97,
};

/** What a source with no measurement promises: a minute, which is the weather fetch's own bound. */
export const DEFAULT_SECONDS = 60;

/** How a source's wait reads: `a minute`, `40 seconds`, `2 minutes`. */
export function waitText(source: MissingSource): string {
  const measured = MEASURED_SECONDS[source];
  if (measured === null) {
    return "a minute";
  }
  const rounded = Math.max(10, Math.round(measured / 10) * 10);
  if (rounded >= 90) {
    return `${Math.round(rounded / 60)} minutes`;
  }
  return `${rounded} seconds`;
}

/** The sentence a missing value reads, with the wait its fetch normally takes. */
export function missingDataLine(source: MissingSource): string {
  return (
    "Required data not currently available. Retrieving data should take approximately " +
    `${waitText(source)}.`
  );
}

/** What the control says: the source it asks again for, not a bare "Try again". */
export function retryLabel(source: MissingSource): string {
  return `Retry the ${source}`;
}

/** What the area says while the retry runs: what it is doing, and how long it should take. */
export function retryBusyLine(source: MissingSource): string {
  return `Retrying the ${source}. Retrieving data should take approximately ${waitText(source)}.`;
}

/** What a reader is told to do when the source keeps refusing, in one sentence. */
export function retryHelp(source: MissingSource): string {
  return (
    `The ${source} is asked again for this hour. If it keeps failing, move the hour or the place ` +
    "and it will be read there."
  );
}
