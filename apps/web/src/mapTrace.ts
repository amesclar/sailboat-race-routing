/**
 * Opt-in tracing for the chart, for a defect only the crew's own browser shows (SCRUM-815).
 *
 * A fit that does not happen is silent: nothing throws, the page looks the same, and the one
 * machine with the defect says nothing about which branch it took. With `?debug-map=1` the chart
 * records each decision it makes and the camera on either side of it, and `window.__plannerMap`
 * names the map itself, so one paste carries the whole story:
 *
 *     copy(JSON.stringify(window.__mapTrace, null, 2))
 *
 * The flag is read from the query string on every call, so a page without it keeps nothing and
 * pays one comparison.
 */

export const TRACE_FLAG = "debug-map";
/** A mount, a style load, an import and the moves around them — not an hour of panning. */
export const TRACE_LIMIT = 200;

export type TraceEntry = { at: number; event: string; detail?: unknown };
export type Camera = { centre: [number, number]; zoom: number };

/** The two reads a camera is described by, so a stand-in can be measured without MapLibre. */
type CameraSource = { getCenter(): { lng: number; lat: number }; getZoom(): number };
type TraceWindow = Window & { __mapTrace?: TraceEntry[]; __plannerMap?: unknown };

/** Whether this page was opened for tracing: `?debug-map=1`, and nothing else. */
export function traceEnabled(search: string): boolean {
  return new URLSearchParams(search).get(TRACE_FLAG) === "1";
}

/** Record one decision, keeping the most recent `TRACE_LIMIT` entries. */
export function trace(event: string, detail?: unknown): void {
  if (!traceEnabled(window.location.search)) {
    return;
  }
  const target = window as TraceWindow;
  const entries = (target.__mapTrace ??= []);
  entries.push({ at: Math.round(performance.now()), event, detail });
  if (entries.length > TRACE_LIMIT) {
    entries.splice(0, entries.length - TRACE_LIMIT);
  }
}

/** Name the map for the console, so a paste can ask it what the log does not answer. */
export function nameMap(instance: unknown): void {
  if (traceEnabled(window.location.search)) {
    (window as TraceWindow).__plannerMap = instance;
  }
}

/** The camera as a person reads it: five decimals is about a metre. */
export function cameraOf(instance: CameraSource): Camera {
  const centre = instance.getCenter();
  return {
    centre: [Number(centre.lng.toFixed(5)), Number(centre.lat.toFixed(5))],
    zoom: Number(instance.getZoom().toFixed(3)),
  };
}
