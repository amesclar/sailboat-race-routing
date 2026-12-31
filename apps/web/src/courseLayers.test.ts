import { describe, expect, it } from "vitest";

import type maplibregl from "maplibre-gl";

import {
  drawCourse,
  drawLegStates,
  lineFeature,
  trackOfCourse,
  trailOf,
  updateCourseLine,
} from "./courseLayers";
import { LEG_STATES } from "./planStates";
import type { Boat } from "./timeline";
import type { Waypoint } from "./waypoints";

const first = { latitude: 48.5, longitude: -122.9 };
const second = { latitude: 48.6, longitude: -122.8 };

describe("trailOf", () => {
  it("leaves the sampled readings alone when there is no boat", () => {
    expect(trailOf(null, [first, second])).toEqual([first, second]);
  });

  it("puts the boat at the end of the line it just sailed", () => {
    const boat: Boat = {
      seconds: 3600,
      latitude: 48.55,
      longitude: -122.85,
      headingDeg: 90,
      reading: {} as Boat["reading"],
    };

    expect(trailOf(boat, [first])).toEqual([
      first,
      { latitude: boat.latitude, longitude: boat.longitude },
    ]);
  });
});

describe("trackOfCourse (SCRUM-1480)", () => {
  it("draws the course point to point when the plan has no routed points", () => {
    expect(trackOfCourse([first, second], [])).toEqual([first, second]);
    expect(trackOfCourse([first, second], [{ points: [] }])).toEqual([first, second]);
  });

  it("draws the routed track through its tacks and gybes when the plan has points", () => {
    const tack = { latitude: 48.55, longitude: -122.95 };
    const finish = { latitude: 48.6, longitude: -122.8 };
    expect(
      trackOfCourse([first, finish], [{ points: [{ latitude: first.latitude, longitude: first.longitude }, tack, finish] }]),
    ).toEqual([first, tack, finish]);
  });
});

describe("the chart draws no course-mark line when there is nothing to connect (SCRUM-1423)", () => {
  const chart = () => {
    const sources = new Map<string, { data: unknown; setData: (data: unknown) => void }>();
    const layers: string[] = [];
    const instance = {
      getSource: (id: string) => sources.get(id),
      addSource: (id: string, spec: { data: unknown }) => {
        sources.set(id, {
          data: spec.data,
          setData: (data: unknown) => {
            sources.set(id, { data, setData: () => undefined });
          },
        });
      },
      addLayer: (layer: { id: string }) => {
        layers.push(layer.id);
      },
      getLayer: () => undefined,
      isStyleLoaded: () => true,
    };
    return { instance: instance as unknown as maplibregl.Map, sources, layers };
  };

  it("draws no track line when there are fewer than two track points", () => {
    const { instance, layers } = chart();

    drawCourse(instance, []);
    drawCourse(instance, [first]);

    expect(layers).toEqual([]);
  });

  it("draws the plan's track when it has points", () => {
    const { instance, layers } = chart();

    drawCourse(instance, [first, second]);

    expect(layers).toEqual(["course-line"]);
  });

  it("clears the old track when the plan has no line", () => {
    const { instance, sources } = chart();
    drawCourse(instance, [first, second]);

    updateCourseLine(instance, [], [], []);

    expect(sources.get("course")?.data).toEqual({ type: "FeatureCollection", features: [] });
  });

  it("adds the track source and layer when a plan arrives after the chart loaded (SCRUM-1465)", () => {
    const { instance, layers, sources } = chart();

    updateCourseLine(instance, [], [first, second], []);

    expect(layers).toContain("course-line");
    expect(sources.get("course")?.data).toEqual(lineFeature([first, second]));
  });

  it("puts the late track below the plan states and the route check findings (SCRUM-1465)", () => {
    const sources = new Map<string, { data: unknown; setData: (data: unknown) => void }>();
    const added: { id: string; before: string | undefined }[] = [];
    const instance = {
      getSource: (id: string) => sources.get(id),
      addSource: (id: string, spec: { data: unknown }) => {
        sources.set(id, { data: spec.data, setData: () => undefined });
      },
      getLayer: (id: string) =>
        id === "plan-legs-planned" || id === "validation-warning-line" ? { id } : undefined,
      addLayer: (layer: { id: string }, before?: string) => {
        added.push({ id: layer.id, before });
      },
      isStyleLoaded: () => true,
    } as unknown as maplibregl.Map;

    updateCourseLine(instance, [], [first, second], []);

    expect(added[0]).toEqual({ id: "course-line", before: "validation-warning-line" });
  });

  it("waits for the style before adding the track (SCRUM-1465)", () => {
    const sources = new Map<string, { data: unknown; setData: (data: unknown) => void }>();
    const layers: string[] = [];
    const instance = {
      getSource: (id: string) => sources.get(id),
      addSource: (id: string, spec: { data: unknown }) => {
        sources.set(id, { data: spec.data, setData: () => undefined });
      },
      addLayer: (layer: { id: string }) => {
        layers.push(layer.id);
      },
      getLayer: () => undefined,
      isStyleLoaded: () => false,
    } as unknown as maplibregl.Map;

    updateCourseLine(instance, [], [first, second], []);
    expect(sources.has("course")).toBe(false);

    drawCourse(instance, [first, second], true);
    expect(layers).toEqual(["course-line"]);
  });
});

describe("drawLegStates", () => {
  /** A map that throws the way MapLibre does when a layer is added to a style still loading. */
  const chart = (loaded: boolean, sources: string[] = []) => {
    const made: string[] = [];
    const instance = {
      isStyleLoaded: () => loaded,
      getSource: (id: string) => (sources.includes(id) ? { setData: () => undefined } : undefined),
      getLayer: () => undefined,
      addSource: (id: string) => {
        if (!loaded) {
          throw new Error("Style is not done loading.");
        }
        made.push(id);
      },
      addLayer: () => {
        if (!loaded) {
          throw new Error("Style is not done loading.");
        }
      },
    };
    return { instance: instance as unknown as maplibregl.Map, made };
  };

  it("adds nothing and throws nothing before the style is loaded (SCRUM-1115)", () => {
    const { instance, made } = chart(false);

    expect(() => drawLegStates(instance, [], [])).not.toThrow();
    expect(made).toEqual([]);
  });

  it("adds one source per state once the style can take them", () => {
    // The chart adds these on each style load, so it asks for all three even with no plan yet.
    const { instance, made } = chart(true);

    drawLegStates(instance, [], []);

    expect(made).toEqual(LEG_STATES.map((state) => `plan-legs-${state}`));
  });

  it("draws the legs when a plan arrives while the chart still streams tiles (SCRUM-1465)", () => {
    const made: string[] = [];
    const instance = {
      isStyleLoaded: () => false,
      getSource: () => undefined,
      getLayer: () => undefined,
      addSource: (id: string) => {
        made.push(id);
      },
      addLayer: () => undefined,
    } as unknown as maplibregl.Map;

    drawLegStates(instance, [], [], true);

    expect(made).toEqual(LEG_STATES.map((state) => `plan-legs-${state}`));
  });

  it("draws only routed legs, never a chord between two course marks", () => {
    const added = new Map<string, unknown>();
    const instance = {
      isStyleLoaded: () => true,
      getSource: () => undefined,
      getLayer: () => undefined,
      addSource: (id: string, spec: { data: unknown }) => {
        added.set(id, spec.data);
      },
      addLayer: () => undefined,
    } as unknown as maplibregl.Map;
    const course: Waypoint[] = [
      { name: "Start", latitude: 48.5, longitude: -122.9 },
      { name: "Finish", latitude: 48.6, longitude: -122.8 },
    ];
    const routed = {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Finish",
      bearing_deg: 0,
      distance_nm: 6,
      twa_deg: 30,
      tws_knots: 12,
      wind_from_deg: 0,
      current_set_deg: 0,
      current_drift_knots: 0,
      boat_speed_knots: 6,
      ground_speed_knots: 6,
      sail: "Genoa",
      outside_range: false,
      started_at: "2026-11-07T16:00:00Z",
      arrived_at: "2026-11-07T17:00:00Z",
      points: [
        { ...first, arrived_at: "2026-11-07T16:30:00Z" },
        { ...second, arrived_at: "2026-11-07T17:00:00Z" },
      ],
    };
    const walked = { ...routed, index: 2, from_waypoint: "WP02", to_waypoint: "WP03", points: undefined };

    drawLegStates(instance, course, [routed, walked]);

    const planned = added.get("plan-legs-planned") as {
      features: { geometry: { coordinates: number[][] } }[];
    };
    expect(planned.features).toHaveLength(1);
    expect(planned.features[0].geometry.coordinates).toEqual([
      [first.longitude, first.latitude],
      [second.longitude, second.latitude],
    ]);
  });
});

describe("lineFeature", () => {
  it("writes every point as longitude then latitude, the order a source reads", () => {
    expect(lineFeature([first, second]).geometry.coordinates).toEqual([
      [first.longitude, first.latitude],
      [second.longitude, second.latitude],
    ]);
  });
});
