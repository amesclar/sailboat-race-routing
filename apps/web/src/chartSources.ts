/**
 * The chart under the course (SCRUM-698): wind-map's nautical layer tables, rewritten as MapLibre
 * style fragments rather than ported Leaflet layers.
 *
 * Every remote service is one row — what to request, who to credit, where its coverage ends and why
 * a row may be unselectable — so adding the next chart is a row, not a component. The credits and
 * the "Not for navigation" wording are wind-map's own, because the same service asked by two apps
 * has one licence text; the numbers and bounds are the ones wind-map measured.
 */

import type { StyleSpecification } from "maplibre-gl";

/** The water the course is drawn on when no chart is chosen. */
export const SEA = "#0b1f2f";

/** A row that cannot be drawn yet says why, instead of being hidden. */
export interface Unavailable {
  reason: string;
}

/** A WMS service asked for 256 px tiles, an XYZ template, or a whole vector style. */
export interface ChartSource {
  kind: "wms" | "xyz" | "style";
  url: string;
  /** WMS layers, in the order the service wants them. */
  layers?: string;
  /** WMS version: NOAA answers 1.1.1, the CHS services 1.3.0. */
  version?: string;
  /** `[west, south, east, north]`, where the service actually has ink (SCRUM-342). */
  bounds?: [number, number, number, number];
  /** Below this the service carries nothing, above it it overzooms. */
  minzoom?: number;
  maxzoom?: number;
  opacity?: number;
  /** `CRS=`/`SRS=` value: 3857 is the box a MapLibre raster source can ask for. */
  crs?: string;
}

export type ChartBaseId = "paper_chart" | "chs_chart" | "seamap" | "no_chart";

export type ChartOverlayId = "seamarks" | "depth";

export interface ChartBase {
  id: ChartBaseId;
  /** The picker's text: the service's short name, as wind-map's radios read it. */
  label: string;
  /** The plain-text credit the bar carries. The licence asks for it to be visible. */
  credit: string;
  /** What the chart stops at, said before a crew wonders why the ink runs out. */
  coverage: string;
  source: ChartSource | null;
  /** Set where a row exists but MapLibre cannot request it yet (SCRUM-712). */
  unavailable?: Unavailable;
}

export interface ChartOverlayRow {
  id: ChartOverlayId;
  label: string;
  credit: string;
  source: ChartSource;
}

/** Said on every chart and every credit line: these are the services' own words. */
export const NOT_FOR_NAVIGATION = "Not for navigation";

const NOAA_URL =
  "https://gis.charttools.noaa.gov/arcgis/rest/services/MCS/NOAAChartDisplay/MapServer/exts/MaritimeChartService/WMSServer";

/**
 * The paper chart is opaque, so it replaces the base instead of overlaying it; CHS is its Canadian
 * counterpart and Open Waters Seamap a vector base under the course.
 */
export const CHART_BASES: readonly ChartBase[] = [
  {
    id: "paper_chart",
    label: "NOAA",
    credit: "© NOAA Office of Coast Survey",
    coverage: "NOAA chart coverage stops at the Canadian border.",
    source: {
      kind: "wms",
      url: NOAA_URL,
      // Chart information, features, soundings, obstructions and aids to navigation (SCRUM-202).
      layers: "0,1,2,3,6",
      version: "1.1.1",
      crs: "EPSG:3857",
      maxzoom: 19,
    },
  },
  {
    id: "chs_chart",
    label: "CHS",
    credit: "© CHS — Open Government Licence – Canada",
    coverage: "CHS coverage follows Canadian waters.",
    source: {
      kind: "wms",
      url: "https://egisp.dfo-mpo.gc.ca/arcgis/rest/services/chs/ENC_MaritimeChartService/MapServer/exts/MaritimeChartService/WMSServer",
      layers: "0,1,2,3,4,5,6,7,8,9,10,11,12",
      version: "1.3.0",
      crs: "EPSG:4326",
      bounds: [-141, 47.9, -122, 56],
      maxzoom: 19,
    },
    unavailable: {
      reason:
        "CHS answers only a latitude-longitude request, and a MapLibre raster source asks every WMS for a Web Mercator box. SCRUM-712 adds the tile route that fixes the axis order.",
    },
  },
  {
    id: "seamap",
    label: "OpenWater",
    credit: "© Open Waters: Seamap · © OpenStreetMap contributors",
    coverage: "Seamap tiles stop at zoom 14 and overzoom past it.",
    source: { kind: "style", url: "https://tiles.openwaters.io/seamap/style.json", maxzoom: 14 },
  },
  {
    id: "no_chart",
    label: "No chart",
    credit: "No chart source",
    coverage: "Only the water the course is drawn on.",
    source: null,
  },
];

export const DEFAULT_CHART: ChartBaseId = "paper_chart";

/** The overlays, in draw order: depth under the aids, as wind-map's panes order them. */
export const CHART_OVERLAYS: readonly ChartOverlayRow[] = [
  {
    id: "depth",
    label: "Depth",
    credit: "Bathymetry © CHS NONNA",
    source: {
      kind: "wms",
      url: "https://nonna-geoserver.data.chs-shc.ca/geoserver/wms",
      layers: "nonna:NONNA 10",
      version: "1.3.0",
      crs: "EPSG:3857",
      minzoom: 8,
      maxzoom: 12,
      opacity: 0.7,
    },
  },
  {
    id: "seamarks",
    label: "Seamarks",
    credit: "Seamarks © OpenSeaMap contributors",
    source: { kind: "xyz", url: "https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png", maxzoom: 19 },
  },
];

export const DEFAULT_OVERLAYS: readonly ChartOverlayId[] = ["seamarks"];

export function chartBase(id: ChartBaseId): ChartBase {
  const found = CHART_BASES.find((base) => base.id === id);
  if (!found) {
    throw new Error(`no chart source named ${id}`);
  }
  return found;
}

export function overlayRow(id: ChartOverlayId): ChartOverlayRow {
  const found = CHART_OVERLAYS.find((row) => row.id === id);
  if (!found) {
    throw new Error(`no chart overlay named ${id}`);
  }
  return found;
}

/**
 * The tile template MapLibre fills in. `{bbox-epsg-3857}` is the one box placeholder a raster source
 * substitutes — which is why the CHS row is unselectable until SCRUM-712.
 */
export function tileUrl(source: ChartSource): string {
  if (source.kind !== "wms") {
    return source.url;
  }
  const version = source.version ?? "1.1.1";
  const requests = [
    "service=WMS",
    `version=${version}`,
    "request=GetMap",
    // 1.3.0 names its coordinate system in `CRS`, 1.1.1 in `SRS`.
    `${version === "1.3.0" ? "crs" : "srs"}=${source.crs ?? "EPSG:3857"}`,
    "format=image/png",
    "transparent=true",
    "width=256",
    "height=256",
    "bbox={bbox-epsg-3857}",
  ];
  if (source.layers) {
    requests.push(`layers=${source.layers.replace(/ /g, "%20")}`);
  }
  return `${source.url}?${requests.join("&")}`;
}

/** MapLibre's raster source for one row. The map adds overlays with this after a vector base. */
export function rasterSourceFor(source: ChartSource) {
  return {
    type: "raster" as const,
    tiles: [tileUrl(source)],
    tileSize: 256,
    ...(source.bounds ? { bounds: source.bounds } : {}),
    ...(source.minzoom === undefined ? {} : { minzoom: source.minzoom }),
    ...(source.maxzoom === undefined ? {} : { maxzoom: source.maxzoom }),
  };
}

/** The paint a raster layer needs, which is only an opacity when the service is translucent. */
function rasterPaint(source: ChartSource) {
  return source.opacity === undefined ? {} : { "raster-opacity": source.opacity };
}

/**
 * The style the map is given: the water underneath, the chosen base, then the overlays in table
 * order. A vector base is its own style URL, so its overlays and the course are added after it
 * loads — `CourseMap` does that once per style, whichever base is chosen.
 */
export function chartStyle(
  id: ChartBaseId,
  overlays: readonly ChartOverlayId[],
): StyleSpecification | string {
  const base = chartBase(id);
  if (base.source?.kind === "style") {
    return base.source.url;
  }
  const sources: Record<string, ReturnType<typeof rasterSourceFor>> = {};
  const layers: Exclude<StyleSpecification["layers"], undefined> = [
    { id: "water", type: "background", paint: { "background-color": SEA } },
  ];
  if (base.source) {
    sources.chart = rasterSourceFor(base.source);
    layers.push({
      id: "chart",
      type: "raster",
      source: "chart",
      paint: rasterPaint(base.source),
    } as (typeof layers)[number]);
  }
  for (const overlay of overlays) {
    const row = overlayRow(overlay);
    sources[overlay] = rasterSourceFor(row.source);
    layers.push({
      id: overlay,
      type: "raster",
      source: overlay,
      paint: rasterPaint(row.source),
    } as (typeof layers)[number]);
  }
  return { version: 8, sources, layers } as unknown as StyleSpecification;
}

/** Every credit the selection owes, each once, ending with the notice the licence asks for. */
export function chartCredits(id: ChartBaseId, overlays: readonly ChartOverlayId[]): string {
  const base = chartBase(id);
  const credits = [base.credit, ...overlays.map((overlay) => overlayRow(overlay).credit)];
  return [...new Set(credits), NOT_FOR_NAVIGATION].join(" · ");
}
