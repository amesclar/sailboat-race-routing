import maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { useEffect, useRef } from "react";
import "maplibre-gl/dist/maplibre-gl.css";

// The reference water: Puget Sound, off Tacoma. A real course replaces this centre.
const PUGET_SOUND: [number, number] = [-122.44, 47.28];

// No tile source: the placeholder must render with the network unplugged, which is
// how the fixtures service lets the pipeline run offline.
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

export function MapCanvas() {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // jsdom has no WebGL, so tests render the page without instantiating the map.
    if (!container.current || import.meta.env.MODE === "test") {
      return;
    }
    const map = new maplibregl.Map({
      container: container.current,
      style: OFFLINE_STYLE,
      center: PUGET_SOUND,
      zoom: 8,
      attributionControl: false,
    });
    new maplibregl.Marker({ color: "#f4a259" }).setLngLat(PUGET_SOUND).addTo(map);
    return () => {
      map.remove();
    };
  }, []);

  return <div className="map" ref={container} data-testid="map-canvas" />;
}
