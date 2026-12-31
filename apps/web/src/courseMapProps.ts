// The props the course map takes (SCRUM-992): the course, the plan's readings, the route check's
// findings and every callback the page hands it. The type lives here so the component file stays a
// shell rather than a contract.

import type { MutableRefObject } from "react";

import type { PlannedLeg } from "./api";
import type { ChartBaseId, ChartOverlayId } from "./chartSources";
import type { CaptureChart, SailChange } from "./printing";
import type { Boat } from "./timeline";
import type { ValidationFinding } from "./validation";
import type { PlanWaypoint, Position, Waypoint } from "./waypoints";
import type { GridBox, WeatherGrid, WeatherLayers } from "./weatherGrid";

export type CourseMapProps = {

  course: Waypoint[];
  onMove: (index: number, latitude: number, longitude: number) => void;
  /** Any change the popover makes to the selected mark (SCRUM-745). */
  onEdit: (index: number, change: Partial<Waypoint>) => void;
  onDelete: (index: number) => void;
  /** The mark the crew picked, or none: it is ringed, and a drag or an arrow key moves it (SCRUM-927). */
  selected?: number | null;
  onSelect: (index: number | null) => void;
  /** The mark whose modal is open, or none: a right click opens it, and a save or cancel closes it. */
  editing?: number | null;
  onEditMark: (index: number | null) => void;
  /** True while the crew is placing one named mark: a click reports a point instead of adding. */
  picking?: boolean;
  onPick?: (latitude: number, longitude: number) => void;
  /** The chart under the course, and the overlays over it (SCRUM-698). */
  chart?: ChartBaseId;
  overlays?: readonly ChartOverlayId[];
  /** The plan's legs: their sampled wind and current are what the glyphs draw (SCRUM-697). */
  legs?: readonly PlannedLeg[];
  /** Where those readings came from, named in the legend. */
  glyphSource?: string;
  /**
   * Bumped by the page when it wants the chart to show the whole course (SCRUM-754). It is a count,
   * not a flag, so two imports in a row each fit: the second one is a fresh reason to move the view.
   */
  fitToken?: number;
  /**
   * The width, in pixels, of a panel over the chart's right edge, so a fit keeps every mark clear
   * of it (SCRUM-1039). Zero, the default, when nothing covers the chart.
   */
  panelInset?: number;
  /** Where the time cursor puts the boat on the drawn track (SCRUM-843), or nowhere. */
  boat?: Boat | null;
  /** The sampled readings just behind it, drawn faintly so the trend along the leg shows. */
  ribbon?: readonly Position[];
  /**
   * Set to the chart's capture while it is mounted, cleared after (SCRUM-830). The print asks for the
   * picture at the moment it prints, so the drawing is the one on screen.
   */
  captureRef?: MutableRefObject<CaptureChart | null>;
  /** Where the plan changes sail, marked on the printed picture (SCRUM-830). */
  sailChanges?: readonly SailChange[];
  /** The plan's waypoints (SCRUM-1423): circles with ids, stars for sail changes, lock for user moves. */
  waypoints?: readonly PlanWaypoint[];
  /**
   * Where the chart is looking, reported when the map settles (SCRUM-738). The conditions readout
   * asks about this point when no course is drawn, so a crew that pans the chart reads the weather
   * where they are looking rather than where the page opened.
   */
  onCentre?: (latitude: number, longitude: number, zoom: number) => void;
  /**
   * How many of the course's marks the camera has left off the chart, and how many marks the
   * course holds (SCRUM-1332). Reported when the map settles and when the marks change, so the
   * print warning beside the print button follows the view.
   */
  onOffView?: (off: number, total: number) => void;
  /** The route check's findings, blocking first, as `findingsOf` puts them (SCRUM-659). */
  findings?: readonly ValidationFinding[];
  /** The finding whose marker is ringed, or none: the page owns it so the list can move it. */
  selectedFinding?: number | null;
  /** True when the report describes marks that have changed since (SCRUM-885): the mark dialog then
   * shows no finding block (SCRUM-1408). */
  staleFindings?: boolean;
  /** A click on a finding's marker, so the list can follow it. */
  onSelectFinding?: (index: number) => void;
  /**
   * A point the page wants the chart to fly to, with a token so the same point can be asked twice.
   * A saved place carries its name and precision, and the chart rings it so the crew sees what the
   * search found rather than only a moved view (SCRUM-737).
   */
  focus?: {
    latitude: number;
    longitude: number;
    token: number;
    label?: string;
    detail?: string;
  } | null;
  /** Whether the results drawer covers the chart's right edge, so the controls step clear of it
   * (SCRUM-1021). */
  panelOpen?: boolean;
  /** The weather grid the chart draws (SCRUM-1269): null while it loads or has no answer. */
  weatherGrid?: WeatherGrid | null;
  /** Which weather layers the chart draws, set in Settings (SCRUM-1269). */
  weatherLayers?: WeatherLayers;
  /** The chart box when the map settles, so the page can fetch its grid (SCRUM-1269). */
  onBounds?: (box: GridBox) => void;
};
