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

export type ChartBaseId =
  | "paper_chart"
  | "chs_chart"
  | "seamap"
  | "esri_satellite"
  | "google_satellite"
  | "no_chart";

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
  /**
   * False where the service's terms cover display and not a stored copy (SCRUM-830). A printed plan
   * is a copy, so the two imagery rows cannot be captured into it; absent means printable.
   */
  printable?: boolean;
  /** Why a row may be shown but not printed, in the service's own terms. */
  printReason?: string;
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
 * The two imagery rows (SCRUM-822). Satellite imagery is what a crew recognises a mark on, not what
 * it sails by: it is newer than any survey and dated by nobody, which is what the coverage line says.
 *
 * Esri answers a plain XYZ template, with its attribution in its own words. Google does not: its Map
 * Tiles API serves tiles only inside a session the server opens with a key, so that row carries no
 * URL of its own and MapLibre is handed the session's template (`chartStyle`'s third argument).
 */
export const ESRI_TILE_URL =
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
export const ESRI_ATTRIBUTION =
  "Tiles © Esri — Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, " +
  "IGP, UPR-EGP, and the GIS User Community";
export const GOOGLE_ATTRIBUTION = "© Google";

/** What a row says when its imagery cannot be drawn: named, never hidden. */
export const GOOGLE_UNAVAILABLE: Unavailable = {
  reason: "Google's imagery needs a Maps key this deployment has not been given.",
};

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
      // CHS answers only a latitude-longitude request, so the planner asks it and hands the
      // browser the PNG (SCRUM-712): the tile route builds the GetMap in the axis order the
      // service needs, which a MapLibre raster source cannot do.
      kind: "xyz",
      url: "/api/v1/chart/tiles/chs_chart/{z}/{x}/{y}.png",
      bounds: [-141, 47.9, -122, 56],
      maxzoom: 19,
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
    id: "esri_satellite",
    label: "Esri Satellite",
    credit: ESRI_ATTRIBUTION,
    coverage: "Imagery, not a survey: newer than the chart under it, with no edition or date.",
    source: { kind: "xyz", url: ESRI_TILE_URL, maxzoom: 19 },
    printable: false,
    printReason:
      "Esri's basemap terms cover a live display, not a stored or printed copy (SCRUM-830).",
  },
  {
    id: "google_satellite",
    label: "Google Satellite",
    credit: GOOGLE_ATTRIBUTION,
    coverage: "Imagery, not a survey: newer than the chart under it, with no edition or date.",
    // The template is the session's, not a constant: `chartStyle` takes it as an argument.
    source: { kind: "xyz", url: "", maxzoom: 21 },
    printable: false,
    printReason:
      "Google's terms do not allow its tiles to be stored or printed outside a live Google map (SCRUM-830).",
  },
  {
    id: "no_chart",
    label: "No chart",
    credit: "No chart source",
    coverage: "Only the water the course is drawn on.",
    source: null,
  },
];

/**
 * Whether a MapLibre error names an overlay's source rather than the base chart's (SCRUM-1392).
 * An overlay that fails must not be reported as the base chart's tiles missing.
 */
export function isOverlaySource(sourceId: string | undefined): boolean {
  return sourceId !== undefined && CHART_OVERLAYS.some((row) => row.id === sourceId);
}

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

export const DEFAULT_OVERLAYS: readonly ChartOverlayId[] = ["depth", "seamarks"];

/** Failed overlay tile requests before the chart says the overlay is not answering (SCRUM-1393). */
export const OVERLAY_FAILURES_BEFORE_NOTICE = 3;

/** Counts failed overlay tile requests per overlay, so one error is not yet a notice. */
export type OverlayFailures = {
  /** Records one failed tile request; returns the overlay id once it reaches the limit, once. */
  fail: (sourceId: string | undefined) => ChartOverlayId | null;
  /** Forgets every count, for a new style or a re-enabled overlay. */
  reset: () => void;
};

/**
 * Counts an overlay's failed tile requests (SCRUM-1393): the CHS NONNA depth service can answer
 * 503 again and again without a chart error, so the app says the overlay is not answering after
 * its third failed request. A base chart source and an unknown source are not counted.
 */
export function overlayFailures(limit = OVERLAY_FAILURES_BEFORE_NOTICE): OverlayFailures {
  const counts = new Map<ChartOverlayId, number>();
  const reported = new Set<ChartOverlayId>();
  return {
    fail(sourceId) {
      const row = CHART_OVERLAYS.find((entry) => entry.id === sourceId);
      if (row === undefined) {
        return null;
      }
      const count = (counts.get(row.id) ?? 0) + 1;
      counts.set(row.id, count);
      if (count >= limit && !reported.has(row.id)) {
        reported.add(row.id);
        return row.id;
      }
      return null;
    },
    reset() {
      counts.clear();
      reported.clear();
    },
  };
}

/** The sentence for an overlay whose tiles did not arrive (SCRUM-1393): the base still shows. */
export function overlayNotice(id: ChartOverlayId): string {
  const row = overlayRow(id);
  return (
    `The ${row.label} overlay is not answering. The base chart still shows. ` +
    `Turn ${row.label} off in Settings, or try again later.`
  );
}

/**
 * The picker's rows in table order, with the Google row disabled when the server reports no key
 * (SCRUM-822). A row that cannot draw says why rather than vanishing from the list.
 */
export function chartBases(googleEnabled: boolean): readonly ChartBase[] {
  return CHART_BASES.map((base) =>
    base.id === "google_satellite" && !googleEnabled ? { ...base, unavailable: GOOGLE_UNAVAILABLE } : base,
  );
}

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
 * substitutes — which is why a service that wants a latitude-longitude box (CHS) goes through the
 * planner's own tile route instead, as an `xyz` row (SCRUM-712).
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
  googleTileUrl?: string,
): StyleSpecification | string {
  const base = chartBase(id);
  // Google's row has no template of its own: it draws with the session the server opened, and until
  // that arrives the chart is water rather than somebody else's imagery (SCRUM-822).
  const source =
    base.id === "google_satellite" && base.source
      ? { ...base.source, url: googleTileUrl ?? "" }
      : base.source;
  if (source?.kind === "style") {
    return source.url;
  }
  const sources: Record<string, ReturnType<typeof rasterSourceFor>> = {};
  const layers: Exclude<StyleSpecification["layers"], undefined> = [
    { id: "water", type: "background", paint: { "background-color": SEA } },
  ];
  if (source && source.url !== "") {
    sources.chart = rasterSourceFor(source);
    layers.push({
      id: "chart",
      type: "raster",
      source: "chart",
      paint: rasterPaint(source),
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

/**
 * Whether the chosen chart may be captured into a printed plan (SCRUM-830).
 *
 * The print is a copy, not a display, so a row whose terms stop at display is refused by name rather
 * than printed and hoped over. Every row without `printable: false` is licensed for it: NOAA, CHS,
 * Seamap and the plain water.
 */
export function chartPrintable(id: ChartBaseId): { printable: boolean; reason: string | null } {
  const base = chartBase(id);
  if (base.printable === false) {
    return { printable: false, reason: base.printReason ?? `${base.label} may not be printed.` };
  }
  return { printable: true, reason: null };
}

/** Every credit the selection owes, each once, ending with the notice the licence asks for. */
export function chartCredits(id: ChartBaseId, overlays: readonly ChartOverlayId[]): string {
  const base = chartBase(id);
  const credits = [base.credit, ...overlays.map((overlay) => overlayRow(overlay).credit)];
  return [...new Set(credits), NOT_FOR_NAVIGATION].join(" · ");
}
