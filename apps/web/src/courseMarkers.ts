// The effects that keep the chart's DOM markers in step with the page: the course marks, the route
// check's findings, the weather glyphs, the sail changes and the boat cursor (SCRUM-992). Each is a
// marker over the map, not a layer, so a style change does not drop it. A hook owns its marker ref
// and takes callbacks, so nothing it is given is modified.

import maplibregl from "maplibre-gl";
import { type MutableRefObject, useEffect, useRef } from "react";

import {
  findingElement,
  markElement,
  sailChangeMarkerElement,
  waypointElement,
} from "./courseMarkDom";
import { type ManoeuvreMark, manoeuvreMarkElement } from "./manoeuvres";
import type { SailChange } from "./printing";
import type { Boat } from "./timeline";
import type { ValidationFinding } from "./validation";
import { glyphElement, type WeatherGlyph } from "./weatherGlyphs";
import { labels, nudgeOf, type PlanWaypoint, type Waypoint } from "./waypoints";

/**
 * Markers are cheap to rebuild and dragging one is rare, so the whole set is replaced whenever the
 * course changes. That also renumbers the labels after a delete, which is the requirement.
 */
export function useCourseMarkers({
  instance,
  container,
  course,
  selected,
  choose,
  move,
  openMark,
  noteMarkerClick,
  noteNudge,
  consumeNudge,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  container: MutableRefObject<HTMLDivElement | null>;
  course: Waypoint[];
  selected: number | null;
  choose: (index: number | null) => void;
  move: (index: number, latitude: number, longitude: number) => void;
  openMark: (index: number | null) => void;
  noteMarkerClick: () => void;
  noteNudge: () => void;
  consumeNudge: () => boolean;
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  const frames = labels(course.length);
  useEffect(() => {
    const map = instance.current;
    if (!map) {
      return;
    }
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = course.map((waypoint, index) => {
      // A button, because it is one: Enter and Space open the mark's modal, and a crew with a
      // keyboard can reach every mark on the chart without a list of them (SCRUM-819).
      const element = markElement(waypoint, frames[index], index === selected);
      element.dataset.markIndex = String(index);
      // A click selects; a drag moves; a right click opens the modal to edit (SCRUM-927, the owner's
      // first choice). MapLibre reports a drag as a `dragend` on the marker and the element's own
      // click only fires when the pointer went down and up on it.
      element.addEventListener("click", (event) => {
        event.stopPropagation();
        noteMarkerClick();
        choose(index);
      });
      element.addEventListener("contextmenu", (event) => {
        // The chart's own menu would cover the mark at the moment the crew asks to edit it.
        event.preventDefault();
        event.stopPropagation();
        noteMarkerClick();
        choose(index);
        openMark(index);
      });
      // The keyboard path (SCRUM-927): the mark has the focus when it is clicked, Tab reaches it
      // otherwise, the arrow keys nudge it, and Escape drops the selection.
      element.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
          choose(null);
          return;
        }
        const step = nudgeOf(event.key);
        if (step === null) {
          return;
        }
        event.preventDefault();
        choose(index);
        noteNudge();
        const latitude = Number((waypoint.latitude + step.latitude).toFixed(5));
        const longitude = Number((waypoint.longitude + step.longitude).toFixed(5));
        move(index, latitude, longitude);
      });
      const marker = new maplibregl.Marker({ element, draggable: true })
        .setLngLat([waypoint.longitude, waypoint.latitude])
        .addTo(map);
      marker.on("dragend", () => {
        const position = marker.getLngLat();
        move(index, position.lat, position.lng);
      });
      return marker;
    });
    // A nudge rebuilds every marker, so the focused one is gone; it is the one the key moved.
    if (selected !== null && consumeNudge()) {
      container.current
        ?.querySelector<HTMLElement>(`[data-mark-index="${selected}"]`)
        ?.focus();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [course, frames, selected]);
}

/** The findings are DOM markers, like the marks, so a chart change does not drop them. */
export function useFindingMarkers({
  instance,
  findings,
  selectedFinding,
  onSelectFinding,
  noteMarkerClick,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  findings: readonly ValidationFinding[];
  selectedFinding: number | null;
  onSelectFinding: ((index: number) => void) | undefined;
  noteMarkerClick: () => void;
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  useEffect(() => {
    const map = instance.current;
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = [];
    if (!map) {
      return;
    }
    markers.current = findings.map((finding, index) => {
      const element = findingElement(finding, index === selectedFinding);
      element.dataset.findingIndex = String(index);
      element.addEventListener("click", (event) => {
        event.stopPropagation();
        noteMarkerClick();
        onSelectFinding?.(index);
      });
      return new maplibregl.Marker({ element, anchor: "center" })
        .setLngLat([finding.longitude, finding.latitude])
        .addTo(map);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [findings, selectedFinding]);
}

/** The glyphs are DOM markers, like the marks, so a style change does not drop them. */
export function useGlyphMarkers({
  instance,
  glyphs,
  show,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  glyphs: readonly WeatherGlyph[];
  show: boolean;
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  useEffect(() => {
    const map = instance.current;
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = [];
    if (!map || !show) {
      return;
    }
    markers.current = glyphs.map((glyph) =>
      new maplibregl.Marker({ element: glyphElement(glyph), anchor: "center" })
        .setLngLat([glyph.longitude, glyph.latitude])
        .addTo(map),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [glyphs, show]);
}

/** The plan's waypoints are DOM markers (SCRUM-1423): circles with ids, stars for sail changes. */
export function useWaypointMarkers({
  instance,
  waypoints,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  waypoints: readonly PlanWaypoint[];
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  useEffect(() => {
    const map = instance.current;
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = [];
    if (!map) {
      return;
    }
    markers.current = waypoints.map((waypoint) =>
      new maplibregl.Marker({ element: waypointElement(waypoint), anchor: "center" })
        .setLngLat([waypoint.longitude, waypoint.latitude])
        .addTo(map),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [waypoints]);
}

/** The sail changes are DOM markers too (SCRUM-840): rebuilt with the plan, gone with it. */
export function useSailMarkers({
  instance,
  sailChanges,
  show,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  sailChanges: readonly SailChange[];
  show: boolean;
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  useEffect(() => {
    const map = instance.current;
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = [];
    if (!map || !show) {
      return;
    }
    // A sail change is a star with its id (SCRUM-1423), centred on the point it happens at.
    markers.current = sailChanges.map((change) =>
      new maplibregl.Marker({ element: sailChangeMarkerElement(change), anchor: "center" })
        .setLngLat([change.longitude, change.latitude])
        .addTo(map),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [sailChanges, show]);
}

/** The plan's tacks and gybes are DOM markers too (SCRUM-1124): rebuilt with the plan, gone with it. */
export function useManoeuvreMarkers({
  instance,
  manoeuvres,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  manoeuvres: readonly ManoeuvreMark[];
}) {
  const markers = useRef<maplibregl.Marker[]>([]);
  useEffect(() => {
    const map = instance.current;
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = [];
    if (!map) {
      return;
    }
    markers.current = manoeuvres.map((mark) =>
      new maplibregl.Marker({ element: manoeuvreMarkElement(mark), anchor: "center" })
        .setLngLat([mark.longitude, mark.latitude])
        .addTo(map),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [manoeuvres]);
}

/**
 * The boat is a marker like a mark, so a chart change does not drop it and only the cursor moves it.
 * The arrow turns to the track's own bearing, which is what makes a corner at a mark visible.
 */
export function useBoatMarker({
  instance,
  boat,
}: {
  instance: MutableRefObject<maplibregl.Map | null>;
  boat: Boat | null;
}) {
  const current = useRef<{ element: HTMLElement; arrow: HTMLElement; marker: maplibregl.Marker } | null>(
    null,
  );
  useEffect(() => {
    const map = instance.current;
    if (!map) {
      return;
    }
    if (boat === null) {
      current.current?.marker.remove();
      current.current = null;
      return;
    }
    if (current.current === null) {
      const element = document.createElement("div");
      element.className = "flex flex-col items-center";
      element.dataset.mapMarker = "1";
      element.dataset.boatCursor = "1";
      const arrow = document.createElement("span");
      arrow.className =
        "block h-0 w-0 border-x-[0.45rem] border-b-[1rem] border-x-transparent border-b-[#f4a259]";
      element.append(arrow);
      current.current = {
        element,
        arrow,
        marker: new maplibregl.Marker({ element, anchor: "center" })
          .setLngLat([boat.longitude, boat.latitude])
          .addTo(map),
      };
    }
    const { element, arrow, marker } = current.current;
    marker.setLngLat([boat.longitude, boat.latitude]);
    arrow.style.transform = `rotate(${boat.headingDeg}deg)`;
    element.title = `Boat heading ${Math.round(boat.headingDeg)}°`;
    element.setAttribute("aria-label", element.title);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the callbacks read the page's refs; rebuilding a marker on their identity would drop a drag.
  }, [boat]);
}
