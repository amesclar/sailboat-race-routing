// The GPX import, measured against the eleven committed fixtures and the refusals the contract names.
//
// The fixtures are imported verbatim (`?raw`), so a test parses exactly the bytes whose checksums
// are recorded in apps/web/src/fixtures/gpx/README.md.

import rtcDay1 from "./fixtures/gpx/2026-RTC-NOR-SI-course-day1.gpx?raw";
import rtcDay2 from "./fixtures/gpx/2026-RTC-NOR-SI-course-day2.gpx?raw";
import emptyTrack from "./fixtures/gpx/empty-track.gpx?raw";
import marksOnly from "./fixtures/gpx/marks-only-wpt.gpx?raw";
import plannerExport from "./fixtures/gpx/planner-export-sample-course.gpx?raw";
import plotterTrack from "./fixtures/gpx/plotter-track-multi-segment.gpx?raw";
import roundWhidbey from "./fixtures/gpx/round-whidbey-2026-navionics-rte.gpx?raw";
import sampleGpx from "./fixtures/gpx/sample-gpx-course.gpx?raw";
import smallClean from "./fixtures/gpx/small-clean-course.gpx?raw";
import smallLand from "./fixtures/gpx/small-land-crossing-course.gpx?raw";
import smallRounding from "./fixtures/gpx/small-rounding-course.gpx?raw";

import {
  GpxImportError,
  MAX_GPX_BYTES,
  MAX_IMPORT_MARKS,
  PLAN_EXPORT_MARKER,
  PLAN_EXPORT_REFUSAL,
  parseCourseGpx,
} from "./gpx";
import { sampleCourse } from "./waypoints";

const FIXTURES = {
  "2026-RTC-NOR-SI-course-day1.gpx": rtcDay1,
  "2026-RTC-NOR-SI-course-day2.gpx": rtcDay2,
  "round-whidbey-2026-navionics-rte.gpx": roundWhidbey,
  "sample-gpx-course.gpx": sampleGpx,
  "planner-export-sample-course.gpx": plannerExport,
  "plotter-track-multi-segment.gpx": plotterTrack,
  "marks-only-wpt.gpx": marksOnly,
  "empty-track.gpx": emptyTrack,
  "small-rounding-course.gpx": smallRounding,
  "small-clean-course.gpx": smallClean,
  "small-land-crossing-course.gpx": smallLand,
};

function fixture(name: keyof typeof FIXTURES): string {
  return FIXTURES[name];
}

/** A constructed file, for the cases no real file covers. */
function course(body: string, namespace = "http://www.topografix.com/GPX/1/1"): string {
  const declaration = namespace === "" ? "" : ` xmlns="${namespace}"`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n<gpx${declaration} version="1.1" creator="test">${body}</gpx>`;
}

function point(latitude: string | number, longitude: string | number, body = ""): string {
  return `<wpt lat="${latitude}" lon="${longitude}">${body}</wpt>`;
}

function refusal(text: string): string {
  try {
    parseCourseGpx(text);
  } catch (error) {
    if (error instanceof GpxImportError) {
      return error.message;
    }
    throw error;
  }
  throw new Error("the import accepted a file that should have been refused");
}

describe("the two small courses for a manual round (SCRUM-926)", () => {
  it("reads the clean course as five named marks with no rounding side", () => {
    const imported = parseCourseGpx(fixture("small-clean-course.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(5);
    expect(imported.waypoints.map((mark) => mark.name)).toEqual([
      "Start",
      "North mark",
      "East mark",
      "South mark",
      "Finish",
    ]);
    expect(imported.waypoints.every((mark) => mark.rounding === undefined)).toBe(true);
    expect(imported.summary).toBe("Read 5 marks from the route.");
  });

  it("reads the course across land as five named marks, with the note the import keeps", () => {
    const imported = parseCourseGpx(fixture("small-land-crossing-course.gpx"));

    expect(imported.waypoints).toHaveLength(5);
    expect(imported.waypoints[2]?.name).toBe("East mark");
    expect(imported.waypoints[2]?.note).toBe("the leg before this one crosses land");
  });
});

describe("the sample course offered for download (SCRUM-1201)", () => {
  it("reads five marks and takes each rounding side the notes state", () => {
    const imported = parseCourseGpx(fixture("sample-gpx-course.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(5);
    expect(imported.waypoints.map((mark) => mark.name)).toEqual([
      "Start - Lydia Shoal",
      "James Island",
      "Kellett Ledge",
      "Colville Island",
      "Finish - Mosquito Pass",
    ]);
    expect(imported.waypoints.map((mark) => mark.rounding)).toEqual([
      undefined,
      "port",
      "starboard",
      undefined,
      undefined,
    ]);
    expect(imported.waypoints.map((mark) => mark.note)).toEqual([
      "start line, west end; no rounding instruction",
      "leave the island to port",
      "keep to starboard",
      "the course chart names both sides: leave it to port or to starboard",
      "finish line, off Mosquito Pass",
    ]);
  });

  it("warns for the two sides taken from notes and for the mark that names both", () => {
    const imported = parseCourseGpx(fixture("sample-gpx-course.gpx"));

    expect(imported.summary).toBe("Read 5 marks from the route.");
    expect(imported.warnings).toEqual([
      "2 marks took their rounding side from their note; check them on the chart",
      "1 mark names both port and starboard, so no rounding side was set: WP04",
    ]);
  });
});

describe("the short course for the check (SCRUM-916)", () => {
  it("reads six named marks over 4.79 nm of recorded San Francisco Bay water", () => {
    const imported = parseCourseGpx(fixture("small-rounding-course.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(6);
    expect(imported.waypoints.map((mark) => mark.name)).toEqual([
      "Start",
      "Alcatraz West",
      "Alcatraz East",
      "North Bay",
      "West Mark",
      "Finish",
    ]);
    expect(imported.waypoints[0]?.latitude).toBeCloseTo(37.821, 6);
    expect(imported.waypoints[0]?.longitude).toBeCloseTo(-122.448, 6);
    expect(imported.waypoints[5]?.latitude).toBeCloseTo(37.834, 6);
    expect(imported.waypoints[5]?.longitude).toBeCloseTo(-122.438, 6);
    expect(imported.summary).toBe("Read 6 marks from the route.");
    expect(imported.warnings).toEqual([
      "2 marks took their rounding side from their note; check them on the chart",
    ]);
  });

  it("takes the two rounding sides the descriptions state, and keeps the words as notes", () => {
    const imported = parseCourseGpx(fixture("small-rounding-course.gpx"));

    expect(imported.waypoints[1]?.rounding).toBe("starboard");
    expect(imported.waypoints[2]?.rounding).toBe("port");
    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.waypoints[3]?.rounding).toBeUndefined();
    expect(imported.waypoints[1]?.note).toBe("leave the island to starboard");
    expect(imported.waypoints[3]?.note).toBeUndefined();
  });
});

describe("the crew's own file", () => {
  it("reads the route in file order, because the names are not in order", () => {
    const imported = parseCourseGpx(fixture("round-whidbey-2026-navionics-rte.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(20);
    // The suffix runs 001, 003, 002, 005 … — sorting by name would scramble the course.
    expect(imported.waypoints[0]?.name).toBe("WP1aba039c-001");
    expect(imported.waypoints[1]?.name).toBe("WP1aba039c-003");
    expect(imported.waypoints[19]?.name).toBe("WP1aba039c-008");
    expect(imported.waypoints[0]?.latitude).toBeCloseTo(48.400198, 6);
    expect(imported.waypoints[0]?.longitude).toBeCloseTo(-122.672493, 6);
    expect(imported.summary).toBe("Read 20 marks from the route.");
    expect(imported.warnings).toEqual([]);
  });

  it("takes no note from a file that carries none", () => {
    const imported = parseCourseGpx(fixture("round-whidbey-2026-navionics-rte.gpx"));

    expect(imported.waypoints.every((mark) => mark.note === undefined)).toBe(true);
  });
});

describe("the planner's own export", () => {
  it("comes back to the same marks, names and positions", () => {
    const course_ = sampleCourse();
    const imported = parseCourseGpx(fixture("planner-export-sample-course.gpx"));

    expect(imported.shape).toBe("waypoints");
    expect(imported.summary).toBe("Read 3 marks from the waypoints; the file's 3 track points were ignored.");
    expect(imported.waypoints.map((mark) => mark.name)).toEqual(
      course_.map((mark) => mark.name),
    );
    expect(imported.waypoints.map((mark) => [mark.latitude, mark.longitude])).toEqual(
      course_.map((mark) => [mark.latitude, mark.longitude]),
    );
  });
});

describe("a recorded track", () => {
  it("joins its segments into one course and says so", () => {
    const imported = parseCourseGpx(fixture("plotter-track-multi-segment.gpx"));

    expect(imported.shape).toBe("track");
    expect(imported.waypoints).toHaveLength(11);
    expect(imported.warnings).toContain(
      "2 track segments were joined in file order; each join is a straight line",
    );
    // The same fix written twice is one point, not a zero-length leg.
    expect(imported.warnings).toContain("1 repeated position in a row was dropped");
  });

  it("takes a name where there is one and the label where there is not", () => {
    const imported = parseCourseGpx(fixture("plotter-track-multi-segment.gpx"));
    const names = imported.waypoints.map((mark) => mark.name);

    expect(names[0]).toBe("Start");
    expect(names[1]).toBe("WP02");
    expect(names[3]).toBe("Bøje 3");
    expect(names[10]).toBe("Finish");
  });

  it("keeps a description on an unnamed track point as a note, not a name", () => {
    const imported = parseCourseGpx(fixture("plotter-track-multi-segment.gpx"));

    expect(imported.waypoints[0]?.note).toBe("leave the signal boat to port");
    expect(imported.waypoints[7]?.name).toBe("WP08");
    expect(imported.waypoints[7]?.note).toBe("leave Allen Shoal to starboard");
  });

  it("ignores elevation, timestamps and symbols", () => {
    const imported = parseCourseGpx(fixture("plotter-track-multi-segment.gpx"));

    expect(JSON.stringify(imported.waypoints)).not.toMatch(/ele|time|sym/i);
  });
});

describe("a mark list", () => {
  it("keeps the rounding instructions as notes", () => {
    const imported = parseCourseGpx(fixture("marks-only-wpt.gpx"));

    expect(imported.waypoints).toHaveLength(5);
    expect(imported.waypoints[0]?.note).toBe("start line, west end; leave to port");
    expect(imported.waypoints[2]?.note).toBe("limiting mark; leave to starboard");
    // A description beside a name is a note too, and the name stays the name.
    expect(imported.waypoints[3]?.name).toBe("Southern tip of Blake Island");
    expect(imported.waypoints[3]?.note).toBe("shortened-course finish");
    expect(imported.waypoints[1]?.note).toBeUndefined();
  });
});

describe("a rounding side the note names", () => {
  it("reads it from the Round the County course and leaves the line marks plain", () => {
    const imported = parseCourseGpx(fixture("2026-RTC-NOR-SI-course-day1.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(12);
    expect(imported.waypoints.filter((mark) => mark.rounding === "starboard")).toHaveLength(9);
    expect(imported.waypoints[0]?.name).toBe("Start - Lydia Shoal");
    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.waypoints[11]?.name).toBe("Finish - Mosquito Pass");
    expect(imported.waypoints[11]?.rounding).toBeUndefined();
    // The short-course line is a longitude to log a time at, not a mark to round: no side, note kept.
    expect(imported.waypoints[8]?.name).toBe("Iceberg Point");
    expect(imported.waypoints[8]?.rounding).toBeUndefined();
    expect(imported.waypoints[8]?.note).toContain("122 53.656 W");
    expect(imported.waypoints[9]?.name).toBe("Long Island");
    expect(imported.waypoints[9]?.rounding).toBe("starboard");
    expect(imported.warnings).toEqual([
      "9 marks took their rounding side from their note; check them on the chart",
    ]);
  });

  it("reads the day 2 course, whose finish keeps its side as prose", () => {
    const imported = parseCourseGpx(fixture("2026-RTC-NOR-SI-course-day2.gpx"));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints).toHaveLength(14);
    expect(imported.waypoints.filter((mark) => mark.rounding === "starboard")).toHaveLength(11);
    expect(imported.waypoints[0]?.name).toBe("Start - Battleship Island");
    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.waypoints[6]?.name).toBe("Patos Lighthouse");
    expect(imported.waypoints[6]?.rounding).toBeUndefined();
    expect(imported.waypoints[13]?.name).toBe("Finish - Lydia Shoal");
    expect(imported.waypoints[13]?.rounding).toBeUndefined();
    expect(imported.waypoints[13]?.note).toContain("starboard side");
    expect(imported.warnings).toEqual([
      "11 marks took their rounding side from their note; check them on the chart",
    ]);
  });

  it("reads port and starboard from a mark list, and says how many", () => {
    const imported = parseCourseGpx(fixture("marks-only-wpt.gpx"));

    expect(imported.waypoints[0]?.rounding).toBe("port");
    expect(imported.waypoints[1]?.rounding).toBeUndefined();
    expect(imported.waypoints[2]?.rounding).toBe("starboard");
    expect(imported.warnings).toContain(
      "2 marks took their rounding side from their note; check them on the chart",
    );
  });

  it("reads it from a track point's description too, and leaves a start mark unrounded", () => {
    const imported = parseCourseGpx(fixture("plotter-track-multi-segment.gpx"));

    expect(imported.waypoints[0]?.role).toBe("start");
    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.waypoints[7]?.rounding).toBe("starboard");
  });

  it("sets no side when the note names both, and names the mark", () => {
    const imported = parseCourseGpx(
      course(
        point(47.2, -122.4, "<name>A</name><cmt>leave it to port or to starboard</cmt>") +
          point(47.3, -122.5, "<name>B</name>"),
      ),
    );

    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.warnings).toContain(
      "1 mark names both port and starboard, so no rounding side was set: WP01",
    );
  });

  it("takes no side from a note that only mentions the word", () => {
    const imported = parseCourseGpx(
      course(
        point(47.2, -122.4, "<name>A</name><cmt>tide rips here; the starboard side is shallow</cmt>") +
          point(47.3, -122.5, "<name>B</name>"),
      ),
    );

    expect(imported.waypoints[0]?.rounding).toBeUndefined();
    expect(imported.warnings).toEqual([]);
  });
});

describe("a saved plan export (SCRUM-1424)", () => {
  it("refuses a marked file with the exact sentence", () => {
    const marked = course(
      `<metadata><desc>${PLAN_EXPORT_MARKER}</desc></metadata>` +
        point(47.2, -122.4, "<name>Start</name>") +
        point(47.3, -122.5, "<name>Finish</name>"),
    );

    expect(refusal(marked)).toBe(PLAN_EXPORT_REFUSAL);
    expect(PLAN_EXPORT_REFUSAL).toBe(
      "This file is a saved plan export. Importing saved plans is not supported at this time.",
    );
  });

  it("still imports an unmarked file as a course", () => {
    const imported = parseCourseGpx(
      course(
        point(47.2, -122.4, "<name>Start - Lydia</name><cmt>start line</cmt>") +
          point(47.3, -122.5, "<name>Log line</name><cmt>Log the time</cmt>") +
          point(47.4, -122.6, "<name>Finish - Pass</name><cmt>finish line</cmt>"),
      ),
    );

    expect(imported.waypoints.map((mark) => mark.role)).toEqual(["start", "log", "finish"]);
  });
});

describe("what is refused", () => {
  it("a file with no points in it", () => {
    expect(refusal(fixture("empty-track.gpx"))).toBe(
      "the file has no course in it: no route points, fewer than two waypoints and no track points",
    );
  });

  it("a malformed file, naming the line", () => {
    const broken = `<?xml version="1.0" encoding="UTF-8"?>
<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="test">
  <rte>
    <rtept lat="48.5" lon="-122.9">
  </rte>
</gpx>`;

    // The parser names the line it stopped on; which line that is belongs to the parser.
    expect(refusal(broken)).toMatch(/^this file is not readable as XML \(line \d+\): /);
  });

  it("a point outside the world, by its position", () => {
    const message = refusal(course(`${point(47.2, -122.4)}${point(91, -122.4)}`));

    expect(message).toContain("position 2 of the waypoints");
    expect(message).toContain("outside the world");
  });

  it("a position that is not a number", () => {
    const message = refusal(course(`${point(47.2, -122.4)}${point("north", -122.4)}`));

    expect(message).toContain('lat "north"');
  });

  it("a course of one mark, after the repeats collapse", () => {
    expect(refusal(course(`${point(47.2, -122.4)}${point(47.2, -122.4)}`))).toBe(
      "a course needs at least 2 marks and this file has 1",
    );
  });

  it("more than a hundred marks", () => {
    const many = Array.from({ length: MAX_IMPORT_MARKS + 1 }, (_, index) =>
      point(47 + index / 1000, -122),
    ).join("");

    expect(refusal(course(many))).toBe("a course carries at most 100 marks and this file has 101");
  });

  it("a file over the size limit, before it is parsed", () => {
    const huge = " ".repeat(MAX_GPX_BYTES + 1);

    expect(refusal(huge)).toBe(
      "a GPX import carries at most 2 MB and this file is 2.0 MB",
    );
  });

  it("a document whose root is not gpx", () => {
    expect(refusal('<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark/></kml>')).toBe(
      "the root element is <kml>, and a GPX file's root is <gpx>",
    );
  });

  it("a gpx root in another namespace", () => {
    expect(refusal(course(point(47.2, -122.4), "urn:not-gpx"))).toContain(
      "which is not a GPX namespace",
    );
  });
});

describe("precedence and tolerance", () => {
  it("reads the route and ignores a track and waypoints beside it", () => {
    const body =
      `<wpt lat="47.1" lon="-122.1"><name>One</name></wpt>` +
      `<wpt lat="47.2" lon="-122.2"><name>Two</name></wpt>` +
      `<rte><rtept lat="47.3" lon="-122.3"><name>First</name></rtept>` +
      `<rtept lat="47.4" lon="-122.4"><name>Second</name></rtept></rte>` +
      `<trk><trkseg><trkpt lat="47.5" lon="-122.5"/></trkseg></trk>`;

    const imported = parseCourseGpx(course(body));

    expect(imported.shape).toBe("route");
    expect(imported.waypoints.map((mark) => mark.name)).toEqual(["First", "Second"]);
    expect(imported.summary).toBe(
      "Read 2 marks from the route; the file's 2 waypoints and 1 track point were ignored.",
    );
  });

  it("reads GPX 1.0 and a document with no namespace", () => {
    const body = `${point(47.2, -122.4, "<name>A</name>")}${point(47.3, -122.5, "<name>B</name>")}`;

    for (const namespace of ["http://www.topografix.com/GPX/1/0", ""]) {
      const imported = parseCourseGpx(course(body, namespace));
      expect(imported.waypoints.map((mark) => mark.name)).toEqual(["A", "B"]);
    }
  });

  it("cuts a name to the column and a note to its limit, and warns", () => {
    const long = "x".repeat(130);
    const imported = parseCourseGpx(
      course(`${point(47.2, -122.4, `<name>${long}</name>`)}${point(47.3, -122.5, "<name>B</name>")}`),
    );

    expect(imported.waypoints[0]?.name).toHaveLength(120);
    expect(imported.warnings).toContain("1 mark name was cut to 120 characters");
  });
});
