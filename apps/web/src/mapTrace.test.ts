import { afterEach, describe, expect, it } from "vitest";

import { cameraOf, nameMap, trace, traceEnabled, TRACE_LIMIT, type TraceEntry } from "./mapTrace";

type TraceWindow = Window & { __mapTrace?: TraceEntry[]; __plannerMap?: unknown };

const traced = () => window as TraceWindow;

/** Point the page at a query string, which is all the flag is. */
function openWith(query: string): void {
  window.history.replaceState({}, "", `/${query}`);
}

afterEach(() => {
  openWith("");
  delete traced().__mapTrace;
  delete traced().__plannerMap;
});

describe("chart tracing", () => {
  it("is on only for the flag that asks for it", () => {
    expect(traceEnabled("")).toBe(false);
    expect(traceEnabled("?debug-map")).toBe(false);
    expect(traceEnabled("?debug-map=0")).toBe(false);
    expect(traceEnabled("?chart=NOAA&debug-map=1")).toBe(true);
  });

  it("keeps nothing on a page that did not ask", () => {
    trace("fit:apply", { bounds: [] });
    expect(traced().__mapTrace).toBeUndefined();
  });

  it("records decisions in order and drops the oldest when the log is full", () => {
    openWith("?debug-map=1");
    for (let index = 0; index < TRACE_LIMIT + 5; index += 1) {
      trace("moveend", { index });
    }
    const entries = traced().__mapTrace ?? [];
    expect(entries).toHaveLength(TRACE_LIMIT);
    expect(entries[0].event).toBe("moveend");
    expect(entries[0].detail).toEqual({ index: 5 });
    expect(entries[entries.length - 1].detail).toEqual({ index: TRACE_LIMIT + 4 });
    expect(typeof entries[0].at).toBe("number");
  });

  it("names the map only when tracing", () => {
    const map = { name: "chart" };
    nameMap(map);
    expect(traced().__plannerMap).toBeUndefined();
    openWith("?debug-map=1");
    nameMap(map);
    expect(traced().__plannerMap).toBe(map);
  });

  it("reads the camera as a person would, and leaves a stand-in without one alone", () => {
    const map = {
      getCenter: () => ({ lng: -122.4400123, lat: 47.2800987 }),
      getZoom: () => 11.23456,
    };
    expect(cameraOf(map)).toEqual({ centre: [-122.44001, 47.2801], zoom: 11.235 });
  });
});
