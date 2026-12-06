// The working map: the drawn track as a line, one draggable marker per mark, and a click on the
// water to append a mark. The interaction is the point of the ticket, and it is the one part no
// unit test can hold: jsdom has no WebGL, so the map is not instantiated under test and click, drag
// and delete are checked by a person in a browser. The editor beside it performs the same three
// edits from numbers, and those *are* tested.

import maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { useEffect, useRef } from "react";
import "maplibre-gl/dist/maplibre-gl.css";

import { labels, type Waypoint } from "./waypoints";

// No tile source yet: the base map — land, chart and seamarks — is not built (SCRUM-658), so the
// canvas is the water, the course and its marks. Planning is pre-race and assumes a connection; only
// the conditions can be read from a recording instead of the network.
const OFFLINE_STYLE = {
  version: 8,
  sources: {},
  layers: [
    {
      id: "water",
      type: "background",
      paint: { "background-color": "#0b1f2f" },
    },
  ],
} as unknown as StyleSpecification;

const START_CENTRE: [number, number] = [-122.44, 47.28];
const LINE_SOURCE = "course";

function lineFeature(course: Waypoint[]) {
  return {
    type: "Feature" as const,
    properties: {},
    geometry: {
      type: "LineString" as const,
      coordinates: course.map((mark) => [mark.longitude, mark.latitude]),
    },
  };
}

export function CourseMap({
  course,
  onAdd,
  onMove,
  picking = false,
  onPick,
}: {
  course: Waypoint[];
  onAdd: (latitude: number, longitude: number) => void;
  onMove: (index: number, latitude: number, longitude: number) => void;
  /** True while the crew is placing one named mark: a click reports a point instead of adding. */
  picking?: boolean;
  onPick?: (latitude: number, longitude: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const markers = useRef<maplibregl.Marker[]>([]);
  // The click handler is registered once; this keeps it pointing at the current course without
  // tearing the map down on every edit.
  const add = useRef(onAdd);
  const move = useRef(onMove);
  const pick = useRef(onPick);
  const placing = useRef(picking);
  const frames = labels(course.length);

  useEffect(() => {
    add.current = onAdd;
    move.current = onMove;
    pick.current = onPick;
    placing.current = picking;
  });

  useEffect(() => {
    if (!container.current || import.meta.env.MODE === "test") {
      return;
    }
    const centre: [number, number] = course[0]
      ? [course[0].longitude, course[0].latitude]
      : START_CENTRE;
    const instance = new maplibregl.Map({
      container: container.current,
      style: OFFLINE_STYLE,
      center: centre,
      zoom: 11,
      attributionControl: false,
    });
    map.current = instance;

    instance.on("load", () => {
      instance.addSource(LINE_SOURCE, {
        type: "geojson",
        data: lineFeature(course),
      });
      instance.addLayer({
        id: "course-line",
        type: "line",
        source: LINE_SOURCE,
        paint: { "line-color": "#f4a259", "line-width": 2 },
      });
    });

    instance.on("click", (event) => {
      if (placing.current) {
        pick.current?.(event.lngLat.lat, event.lngLat.lng);
        return;
      }
      add.current(event.lngLat.lat, event.lngLat.lng);
    });

    return () => {
      instance.remove();
      map.current = null;
      markers.current = [];
    };
    // The map is built once; later edits are drawn by the effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Markers are cheap to rebuild and dragging one is rare, so the whole set is replaced whenever
  // the course changes. That also renumbers the labels after a delete, which is the requirement.
  useEffect(() => {
    const instance = map.current;
    if (!instance) {
      return;
    }
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = course.map((waypoint, index) => {
      const element = document.createElement("span");
      // The marker label is a DOM node MapLibre owns, so its styling is a class string here rather
      // than JSX; the utilities are the ones the old `.course-marker` rule spelled out.
      element.className =
        "inline-block cursor-grab rounded-full border border-accent bg-sea px-[0.4rem] py-[0.15rem] text-[0.7rem] text-accent";
      element.textContent = frames[index];
      const marker = new maplibregl.Marker({ element, draggable: true })
        .setLngLat([waypoint.longitude, waypoint.latitude])
        .addTo(instance);
      marker.on("dragend", () => {
        const position = marker.getLngLat();
        move.current(index, position.lat, position.lng);
      });
      return marker;
    });
  }, [course, frames]);

  useEffect(() => {
    const instance = map.current;
    const source = instance?.getSource(LINE_SOURCE);
    if (source && "setData" in source) {
      (source as maplibregl.GeoJSONSource).setData(lineFeature(course));
    }
  }, [course]);

  // The map only ever renders inside `RunPage`'s fixed chart layer, so the height that layer used
  // to force through a descendant selector is the height written here.
  return (
    <div className="flex h-full flex-col gap-2">
      <div
        className={
          picking
            ? "h-full min-h-0 cursor-crosshair overflow-hidden outline-2 outline-accent"
            : "h-full min-h-0 overflow-hidden"
        }
        ref={container}
        data-testid="course-map"
      />
      {picking ? (
        <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="map-picking">
          Click the chart position of the selected mark.
        </p>
      ) : null}
      <ol
        className="absolute bottom-[3.6rem] left-[0.9rem] z-[1] m-0 flex max-w-[40vw] list-none flex-wrap gap-x-4 gap-y-2 rounded-lg border border-hairline bg-chart-list px-[0.6rem] py-[0.35rem] text-[0.8rem] text-muted"
        aria-label="Marks on the map"
      >
        {course.map((waypoint, index) => (
          <li key={`${index}-${waypoint.name}`}>
            <span className="tabular-nums text-accent">{frames[index]}</span> {waypoint.name}
          </li>
        ))}
      </ol>
    </div>
  );
}
