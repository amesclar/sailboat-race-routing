// The chart table is data, and data is what these tests hold (SCRUM-698). The map itself is not
// asserted here: jsdom has no WebGL, so the drawing is checked by a person in a browser, and what a
// unit test can do is keep the credits, the tiles' requests and the row set honest.

import type { StyleSpecification } from "maplibre-gl";
import { describe, expect, it } from "vitest";

import {
  CHART_BASES,
  CHART_OVERLAYS,
  type ChartBaseId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
  ESRI_TILE_URL,
  NOT_FOR_NAVIGATION,
  chartBase,
  chartBases,
  chartCredits,
  chartPrintable,
  chartStyle,
  isOverlaySource,
  overlayFailures,
  overlayNotice,
  overlayRow,
  tileUrl,
} from "./chartSources";

const spec = (style: StyleSpecification | string) => style as StyleSpecification;

describe("the chart source table", () => {
  // SCRUM-1392: a failed overlay tile is not the base chart's tile failure.
  it("tells an overlay source apart from the base chart source", () => {
    for (const overlay of CHART_OVERLAYS) {
      expect(isOverlaySource(overlay.id)).toBe(true);
    }
    expect(isOverlaySource("chart")).toBe(false);
    expect(isOverlaySource(undefined)).toBe(false);
  });

  it("names a credit, a coverage line and either a source or a reason on every row", () => {
    for (const base of CHART_BASES) {
      expect(base.label).not.toBe("");
      expect(base.credit).not.toBe("");
      expect(base.coverage).not.toBe("");
      if (base.source) {
        // A service the planner proxies is asked on the page's own origin, not on the service's. The
        // Google row is the exception: its template is the session's, so it carries none of its own.
        if (base.id === "google_satellite") {
          expect(base.source.url).toBe("");
        } else {
          expect(base.source.url).toMatch(/^(https:\/\/|\/api\/)/);
        }
      } else {
        expect(base.unavailable).toBeUndefined();
      }
      // A row that cannot be drawn says why, in a sentence, rather than failing silently.
      if (base.unavailable) {
        expect(base.unavailable.reason.length).toBeGreaterThan(40);
      }
    }
  });

  it("lands a coastal race on the NOAA paper chart", () => {
    expect(DEFAULT_CHART).toBe("paper_chart");
    expect(chartBase(DEFAULT_CHART).label).toBe("NOAA");
  });

  it("carries the same bases wind-map's radios carry, plus the two imagery rows", () => {
    expect(CHART_BASES.map((base) => base.id)).toEqual([
      "paper_chart",
      "chs_chart",
      "seamap",
      "esri_satellite",
      "google_satellite",
      "no_chart",
    ]);
  });

  it("asks NOAA for its chart layers in Web Mercator", () => {
    const source = chartBase("paper_chart").source;
    expect(source).not.toBeNull();
    const url = tileUrl(source!);
    expect(url).toContain("request=GetMap");
    expect(url).toContain("version=1.1.1");
    expect(url).toContain("srs=EPSG:3857");
    expect(url).toContain("layers=0,1,2,3,6");
    expect(url).toContain("bbox={bbox-epsg-3857}");
    expect(url).toContain("format=image/png");
  });

  it("asks the planner's tile route for the CHS chart (SCRUM-712)", () => {
    const base = chartBase("chs_chart");
    expect(base.unavailable).toBeUndefined();
    expect(tileUrl(base.source!)).toBe("/api/v1/chart/tiles/chs_chart/{z}/{x}/{y}.png");
    // The chart keeps its coverage box, so MapLibre does not ask for ink outside Canadian waters.
    expect(base.source?.bounds).toEqual([-141, 47.9, -122, 56]);
    const style = spec(chartStyle("chs_chart", []));
    const chart = (style.sources ?? {}).chart as { tiles: string[]; maxzoom: number };
    expect(chart.tiles).toEqual(["/api/v1/chart/tiles/chs_chart/{z}/{x}/{y}.png"]);
    expect(chart.maxzoom).toBe(19);
  });

  it("names the seamark overlay's own tile template", () => {
    expect(tileUrl(overlayRow("seamarks").source)).toBe(
      "https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png",
    );
    expect(tileUrl(overlayRow("depth").source)).toContain("crs=EPSG:3857");
    expect(tileUrl(overlayRow("depth").source)).toContain("layers=nonna:NONNA%2010");
  });

  it("refuses a chart it has no row for", () => {
    expect(() => chartBase("google" as ChartBaseId)).toThrow(/no chart source named google/);
    expect(() => chartStyle("google" as ChartBaseId, [])).toThrow(/no chart source named google/);
    expect(() => chartCredits("google" as ChartBaseId, [])).toThrow(/no chart source named google/);
  });
});

describe("the style the map is given", () => {
  it("draws the water, then the chosen base, then the overlays in table order", () => {
    const style = spec(chartStyle("paper_chart", ["depth", "seamarks"]));
    expect(style.layers?.map((layer) => layer.id)).toEqual([
      "water",
      "chart",
      "depth",
      "seamarks",
    ]);
    expect(Object.keys(style.sources ?? {})).toEqual(["chart", "depth", "seamarks"]);
    const chart = (style.sources ?? {}).chart as { tiles: string[]; maxzoom: number };
    expect(chart.tiles[0]).toContain("NOAAChartDisplay");
    expect(chart.maxzoom).toBe(19);
  });

  it("draws the depth shading at the opacity that keeps the chart legible", () => {
    const style = spec(chartStyle("paper_chart", ["depth"]));
    const depth = style.layers?.find((layer) => layer.id === "depth");
    expect(depth?.paint).toEqual({ "raster-opacity": 0.7 });
    // The chart itself is opaque: its layer carries no opacity, so it replaces the base.
    expect(style.layers?.find((layer) => layer.id === "chart")?.paint).toEqual({});
  });

  it("clips the depth shading to the zooms the service publishes", () => {
    const style = spec(chartStyle("no_chart", ["depth"]));
    const depth = (style.sources ?? {}).depth as { minzoom: number; maxzoom: number };
    expect(depth.minzoom).toBe(8);
    expect(depth.maxzoom).toBe(12);
  });

  it("hands MapLibre the Seamap style URL rather than a raster stack", () => {
    expect(chartStyle("seamap", DEFAULT_OVERLAYS)).toBe(
      "https://tiles.openwaters.io/seamap/style.json",
    );
  });

  it("leaves the water bare when no chart is chosen", () => {
    const style = spec(chartStyle("no_chart", []));
    expect(style.sources).toEqual({});
    expect(style.layers?.map((layer) => layer.id)).toEqual(["water"]);
    expect(style.layers?.[0].paint).toEqual({ "background-color": "#0b1f2f" });
  });
});

describe("the credits the chart owes", () => {
  it("credits the base and each overlay once, and always says not for navigation", () => {
    expect(chartCredits("paper_chart", ["seamarks"])).toBe(
      "© NOAA Office of Coast Survey · Seamarks © OpenSeaMap contributors · Not for navigation",
    );
  });

  it("does not repeat a credit two overlays share", () => {
    expect(chartCredits("seamap", ["seamarks", "seamarks"])).toBe(
      "© Open Waters: Seamap · © OpenStreetMap contributors · Seamarks © OpenSeaMap contributors · Not for navigation",
    );
  });

  it("still says the notice on a chart-less page", () => {
    expect(chartCredits("no_chart", [])).toBe(`No chart source · ${NOT_FOR_NAVIGATION}`);
  });

  it("credits every overlay in the table", () => {
    for (const row of CHART_OVERLAYS) {
      expect(chartCredits("no_chart", [row.id])).toContain(row.credit);
    }
  });
});

describe("the imagery rows (SCRUM-822)", () => {
  it("draws Esri's imagery from its own XYZ template", () => {
    const style = spec(chartStyle("esri_satellite", []));
    const chart = (style.sources ?? {}).chart as { tiles: string[]; maxzoom: number };
    expect(chart.tiles[0]).toBe(ESRI_TILE_URL);
    expect(chart.maxzoom).toBe(19);
  });

  it("draws Google's imagery from the session's template, and water before it arrives", () => {
    const drawn = spec(chartStyle("google_satellite", [], "https://tile.test/{z}/{x}/{y}?s=t"));
    expect((drawn.sources ?? {}).chart).toMatchObject({
      tiles: ["https://tile.test/{z}/{x}/{y}?s=t"],
    });
    // No session yet: the chart is water rather than somebody else's imagery.
    expect(spec(chartStyle("google_satellite", [])).sources).toEqual({});
  });

  it("disables the Google row when the deployment has no key, and says why", () => {
    const off = chartBases(false).find((row) => row.id === "google_satellite");
    const on = chartBases(true).find((row) => row.id === "google_satellite");
    expect(off?.unavailable?.reason).toContain("Maps key");
    expect(on?.unavailable).toBeUndefined();
  });

  it("credits each imagery row in the licence's own words", () => {
    expect(chartCredits("esri_satellite", [])).toContain("Tiles © Esri");
    expect(chartCredits("google_satellite", [])).toContain("© Google");
  });

  it("refuses to capture either imagery row into a printed copy, and names the terms", () => {
    expect(chartPrintable("esri_satellite")).toMatchObject({ printable: false });
    expect(chartPrintable("esri_satellite").reason).toMatch(/stored or printed/i);
    expect(chartPrintable("google_satellite")).toMatchObject({ printable: false });
    expect(chartPrintable("google_satellite").reason).toMatch(/live Google map/i);
  });

  it("prints the charts this app licenses, with no refusal to report", () => {
    for (const id of ["paper_chart", "chs_chart", "seamap", "no_chart"] as ChartBaseId[]) {
      expect(chartPrintable(id)).toEqual({ printable: true, reason: null });
    }
  });
});

describe("overlay failures (SCRUM-1393)", () => {
  it("names the depth overlay only after its third failed tile request", () => {
    const failures = overlayFailures();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("depth")).toBe("depth");
    // More failures after the notice do not report the same overlay twice.
    expect(failures.fail("depth")).toBeNull();
  });

  it("counts each overlay apart and ignores the base chart and an unknown source", () => {
    const failures = overlayFailures();
    expect(failures.fail("chart")).toBeNull();
    expect(failures.fail(undefined)).toBeNull();
    expect(failures.fail("nope")).toBeNull();
    expect(failures.fail("seamarks")).toBeNull();
    expect(failures.fail("seamarks")).toBeNull();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("seamarks")).toBe("seamarks");
    expect(failures.fail("depth")).toBe("depth");
  });

  it("reports again after a reset, as a new style gives the overlay fresh requests", () => {
    const failures = overlayFailures();
    failures.fail("depth");
    failures.fail("depth");
    expect(failures.fail("depth")).toBe("depth");
    failures.reset();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("depth")).toBeNull();
    expect(failures.fail("depth")).toBe("depth");
  });

  it("gives one plain sentence for an overlay that does not answer", () => {
    const line = overlayNotice("depth");
    expect(line).toBe(
      "The Depth overlay is not answering. The base chart still shows. " +
        "Turn Depth off in the chart picker, or try again later.",
    );
    expect(overlayNotice("seamarks")).toContain("The Seamarks overlay is not answering.");
  });
});
