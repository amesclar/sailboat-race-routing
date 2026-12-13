// The read path the browser suite uses (SCRUM-1062). MapLibre draws on a canvas, so a spec cannot
// read the drawn course, the selected mark or the hour from the page. With `?debug-map=1` in the
// URL the page publishes them on `window.__e2e`; without it nothing is published and the property
// is undefined, which `e2eMap.test.ts` asserts. It is read-only by construction: there is no setter
// in the page that takes a course, a view or an hour from it.

/** One point the chart holds, in the order the map draws it. */
export type E2EPoint = { latitude: number; longitude: number };

/** What a spec may read. Nothing here changes the page. */
export type E2EState = {
  /** The marks the chart draws, in course order. */
  course: readonly E2EPoint[];
  /** The mark the crew selected, if any. */
  selected: E2EPoint | null;
  /** The hour the chart is asking about, as the time bar names it. */
  hour: string | null;
};

/** The one parameter that opens the bridge. */
export const E2E_PARAMETER = "debug-map";

const EMPTY: E2EState = { course: [], selected: null, hour: null };

let state: E2EState = EMPTY;

/** Whether the page was asked for the bridge: `?debug-map=1`, or the flag with no value. */
export function bridgeOpen(search: string): boolean {
  return new URLSearchParams(search).has(E2E_PARAMETER);
}

/**
 * Merge what the page knows into the published state. Called on every course, selection and hour
 * change; a page without the flag keeps the state here and publishes nothing.
 */
export function publishE2E(
  next: Partial<E2EState>,
  search = typeof window === "undefined" ? "" : window.location.search,
): void {
  state = { ...state, ...next };
  if (!bridgeOpen(search)) {
    return;
  }
  window.__e2e = { ...state, course: [...state.course] };
}

/** Forget everything, so one test cannot read the state another test left. */
export function resetE2E(): void {
  state = EMPTY;
  if (typeof window !== "undefined") {
    delete window.__e2e;
  }
}

declare global {
  interface Window {
    __e2e?: E2EState;
  }
}
