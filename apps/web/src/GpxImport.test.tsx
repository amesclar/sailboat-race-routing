// The control: what it hands the page, and what it refuses to hand over.

import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import roundWhidbey from "./fixtures/gpx/round-whidbey-2026-navionics-rte.gpx?raw";
import { GpxImport } from "./GpxImport";
import { MAX_GPX_BYTES } from "./gpx";

function chosen(text: string, name = "course.gpx"): File {
  return new File([text], name, { type: "application/gpx+xml" });
}

function pick(file: File): void {
  fireEvent.change(screen.getByLabelText("Import a GPX course"), {
    target: { files: [file] },
  });
}

describe("importing a course", () => {
  it("hands the page the file's marks, in order, replacing what is there", async () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    pick(chosen(roundWhidbey));

    await waitFor(() => expect(onImport).toHaveBeenCalledTimes(1));
    const [waypoints, mode] = onImport.mock.calls[0] as [unknown[], string];
    expect(mode).toBe("replace");
    expect(waypoints).toHaveLength(20);
    expect(waypoints[0]).toMatchObject({ name: "WP1aba039c-001" });
    expect((await screen.findByRole("status")).textContent).toBe("Read 20 marks from the route.");
  });

  it("appends when the crew says to add them after the marks on screen", async () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    fireEvent.change(screen.getByLabelText("With the marks on screen"), {
      target: { value: "append" },
    });
    pick(chosen(roundWhidbey));

    await waitFor(() => expect(onImport).toHaveBeenCalledTimes(1));
    expect((onImport.mock.calls[0] as [unknown[], string])[1]).toBe("append");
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

  it("does nothing when the chooser is dismissed", () => {
    const onImport = vi.fn();
    render(<GpxImport onImport={onImport} />);

    fireEvent.change(screen.getByLabelText("Import a GPX course"), { target: { files: [] } });

    expect(onImport).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
