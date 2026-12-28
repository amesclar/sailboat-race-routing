// The control: what it hands the page, and what it refuses to hand over.

import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import roundWhidbey from "./fixtures/gpx/round-whidbey-2026-navionics-rte.gpx?raw";
import sampleGpx from "./fixtures/gpx/sample-gpx-course.gpx?raw";
import { GpxImport, SampleGpxDownload } from "./GpxImport";
import { MAX_GPX_BYTES, PLAN_EXPORT_REFUSAL } from "./gpx";

function chosen(text: string, name = "course.gpx"): File {
  return new File([text], name, { type: "application/gpx+xml" });
}

function pick(file: File): void {
  fireEvent.change(screen.getByLabelText("Import a GPX course"), {
    target: { files: [file] },
  });
}

describe("importing a course", () => {
  it("hands the page the file's marks, in order, and the file's name", async () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    pick(chosen(roundWhidbey));

    await waitFor(() => expect(onImport).toHaveBeenCalledTimes(1));
    // The page decides what happens to the marks on screen (SCRUM-892, note 6); the control hands
    // over the file's marks and its name, which the stored course keeps as provenance.
    const [waypoints, fileName] = onImport.mock.calls[0] as [unknown[], string];
    expect(fileName).toBe("course.gpx");
    expect(waypoints).toHaveLength(20);
    expect(waypoints[0]).toMatchObject({ name: "WP1aba039c-001" });
    expect((await screen.findByRole("status")).textContent).toBe("Read 20 marks from the route.");
  });

  it("shows the parser's refusal and imports nothing", async () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    pick(chosen("not xml at all"));

    expect((await screen.findByRole("alert")).textContent).toMatch(
      /^this file is not readable as XML/,
    );
    expect(onImport).not.toHaveBeenCalled();
  });

  it("refuses a file over the limit before reading it", async () => {
    const onImport = vi.fn();
    const read = vi.fn();
    render(<GpxImport onImport={onImport} />);

    pick({ name: "huge.gpx", size: MAX_GPX_BYTES + 1, text: read } as unknown as File);

    expect((await screen.findByRole("alert")).textContent).toBe(
      "a GPX import carries at most 2 MB and this file is 2.0 MB",
    );
    expect(read).not.toHaveBeenCalled();
    expect(onImport).not.toHaveBeenCalled();
  });

  it("shows the exact refusal for a saved plan export and imports nothing", async () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);
    const marked = `<?xml version="1.0"?>
<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="test">
  <metadata><desc>plan export</desc></metadata>
  <wpt lat="47.2" lon="-122.4"><name>Start</name></wpt>
  <wpt lat="47.3" lon="-122.5"><name>Finish</name></wpt>
</gpx>`;

    pick(chosen(marked, "plan.gpx"));

    expect((await screen.findByRole("alert")).textContent).toBe(PLAN_EXPORT_REFUSAL);
    expect(onImport).not.toHaveBeenCalled();
  });

  it("does nothing when the chooser is dismissed", () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    fireEvent.change(screen.getByLabelText("Import a GPX course"), { target: { files: [] } });

    expect(onImport).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("the sample course download (SCRUM-1201)", () => {
  it("offers the sample file with its own name and the fixture's content", async () => {
    const create = vi.spyOn(URL, "createObjectURL");
    render(<SampleGpxDownload />);

    const link = screen.getByRole("link", { name: "Download sample GPX" });
    expect(link).toHaveAttribute("download", "sample-gpx-course.gpx");
    expect(link).toHaveAttribute("href", String(create.mock.results[0]?.value));

    const blob = create.mock.calls[0]?.[0] as Blob;
    expect(await blob.text()).toBe(sampleGpx);
    expect(sampleGpx).toContain("<name>Colville Island</name>");
  });
});
