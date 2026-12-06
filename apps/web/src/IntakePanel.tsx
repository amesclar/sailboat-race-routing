// The SI/NOR verification workspace: paste the prompt and the JSON a chat returned, see every mark
// beside the words that named it, place what the documents left blank, and confirm. Until Confirm,
// the imported course is `official` and the server refuses to plan from it; this panel is where the
// crew's placed, rounded marks become the `verified` course the schedule uses.

import { useState } from "react";

import { type Course, type CourseImport, type ExtractionResult, describe, postJson } from "./api";
import type { Waypoint } from "./waypoints";

/**
 * The prompt from `docs/si-nor-intake.md`, verbatim.
 *
 * It is duplicated here because the page cannot read the docs at runtime; change the contract page
 * and this string in the same commit, or the pane starts asking for a different object.
 */
export const SI_NOR_PROMPT = `You are extracting race course data from a Notice of Race (NOR) and Sailing Instructions (SI) for a
sailboat race, for a route planner that cannot read prose.

Rules for your answer:
- Use only the attached documents. Do not use general knowledge of the venue or the race.
- Answer all ten questions. If a document does not say, use null and add that question number to
  "unanswered". Never guess a coordinate, a rounding side or a time.
- For every answer, name the document and the section it came from in "source".
- Copy coordinates exactly as printed into "coordinate_as_written", and also give decimal degrees in
  WGS84. If the printed value is degrees and decimal minutes, convert it and keep the original
  string. Latitude is negative south of the equator, longitude negative west of Greenwich.
- Give times as 24-hour local time with the event's time zone named separately.
- If the documents describe more than one course, return every course and say which divisions sail
  which one. Do not merge them.
- Return one JSON object only. No prose before or after it, no Markdown code fence, no comments.

The ten questions:
1. Event: name, organizing club, venue, race date or dates, and time zone.
2. Divisions: which classes, rating systems (ORC, PHRF, one design) or fleets race, and the warning
   or start time of each.
3. Starting line: location, the marks or boats at each end, and the start procedure.
4. Course: the ordered list of marks for each course, with each mark's name, position and rounding
   side (leave to port or starboard). Say whether the course is fixed or chosen by signal on the
   day, and which divisions sail which course.
5. Finish line: location and the marks or boats at each end.
6. Changes: shortened-course rules, alternate courses and how a change is signalled.
7. Restricted areas: prohibited zones, traffic separation schemes, shoals, obstructions and any area
   the fleet must avoid, with a boundary where one is given.
8. Time limits: finish deadline, mark-rounding time limits and the scoring method.
9. Rules that affect routing: engine use, tide or current gates, mandatory waypoints and anything
   that limits where boats may sail.
10. Conflicts: amendments, addenda, and any place where the NOR and SI disagree, with which takes
    precedence.

Return the object documented in docs/si-nor-intake.md, with every key present: schema_version,
event, divisions, start_line, courses (each with legs, rounding and source), finish_line,
restricted_areas, time_limits, routing_rules, conflicts, unanswered.`;

type Row = {
  name: string;
  latitude: string;
  longitude: string;
  rounding: string;
  source: string;
};

type Placed = { name: string; latitude: number; longitude: number };

/** One PDF as base64, the way the extract route takes it: a data URL with the header removed. */
function readAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(`Could not read ${file.name}.`));
    reader.onload = () => {
      const result = String(reader.result ?? "");
      const comma = result.indexOf(",");
      resolve(comma === -1 ? result : result.slice(comma + 1));
    };
    reader.readAsDataURL(file);
  });
}

function rowsFrom(imported: CourseImport): Row[] {
  return imported.marks.map((mark) => ({
    name: mark.name,
    latitude: mark.latitude === null ? "" : String(mark.latitude),
    longitude: mark.longitude === null ? "" : String(mark.longitude),
    rounding: mark.rounding ?? "",
    source: mark.source_quote,
  }));
}

function placed(row: Row): Placed | null {
  const latitude = Number(row.latitude);
  const longitude = Number(row.longitude);
  if (row.latitude.trim() === "" || row.longitude.trim() === "") {
    return null;
  }
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    return null;
  }
  return { name: row.name, latitude, longitude };
}

function placedRows(rows: Row[]): Waypoint[] {
  return rows.flatMap((row) => {
    const mark = placed(row);
    return mark === null ? [] : [mark];
  });
}

export function IntakePanel({
  legId,
  onPlace,
  onImported,
  onConfirmed,
  onCleared,
  disabled = false,
}: {
  legId: number | null;
  onPlace: (course: Waypoint[]) => void;
  onImported: (courseId: number) => void;
  onConfirmed: (courseId: number) => void;
  onCleared: () => void;
  disabled?: boolean;
}) {
  const [documentText, setDocumentText] = useState("");
  const [courseRef, setCourseRef] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [checks, setChecks] = useState<string[]>([]);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [confirmedId, setConfirmedId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const edit = (index: number, change: Partial<Row>) => {
    const next = rows.map((row, position) =>
      position === index ? { ...row, ...change } : row,
    );
    setRows(next);
    onPlace(placedRows(next));
    if (confirmedId !== null) {
      setConfirmedId(null);
      onCleared();
    }
  };

  const extractFromPdfs = async (files: FileList | null) => {
    if (files === null || files.length === 0) {
      return;
    }
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      const documents = await Promise.all(Array.from(files).map(readAsBase64));
      const result = await postJson<ExtractionResult>("/api/v1/documents/extract", {
        documents,
      });
      setDocumentText(JSON.stringify(result.document, null, 2));
      setNote(
        `Read ${documents.length} PDF(s) with ${result.model}: ${result.tokens} tokens, ` +
          `${result.cached ? "from the cache" : "one call"}. Check the object below, then import it.`,
      );
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  };

  const importCourse = async () => {
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      if (legId === null) {
        throw new Error("Save the race before importing a course.");
      }
      let document: unknown;
      try {
        document = JSON.parse(documentText);
      } catch {
        throw new Error("The pasted text is not JSON.");
      }
      const body = courseRef.trim()
        ? { document, course_id: courseRef.trim() }
        : { document };
      const imported = await postJson<CourseImport>(
        `/api/v1/legs/${legId}/courses/import`,
        body,
      );
      const next = rowsFrom(imported);
      setRows(next);
      setChecks(imported.checks);
      setCourseId(imported.course.id);
      setConfirmedId(null);
      onImported(imported.course.id);
      onPlace(placedRows(next));
      setNote(
        `Imported ${imported.marks.length} mark(s) into course ${imported.course.id}; ` +
          `${imported.unplaced.length} unplaced.`,
      );
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  };

  const confirm = async () => {
    if (courseId === null) {
      return;
    }
    const missing = rows.filter(
      (row) => placed(row) === null || row.rounding === "",
    );
    if (missing.length > 0) {
      setError(
        `Place every mark and set its rounding side first: ${missing
          .map((row) => row.name)
          .join(", ")}.`,
      );
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const confirmed = await postJson<Course>(
        `/api/v1/courses/${courseId}/confirm`,
        {
          marks: rows.map((row) => ({
            name: row.name.trim(),
            latitude: Number(row.latitude),
            longitude: Number(row.longitude),
            rounding: row.rounding,
          })),
        },
      );
      setConfirmedId(confirmed.id);
      onConfirmed(confirmed.id);
      setNote(`Confirmed course ${confirmed.id} at version ${confirmed.version}.`);
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  };

  const ready = rows.every((row) => placed(row) !== null && row.rounding !== "");

  return (
    <section className="course-panel intake-panel" aria-label="SI/NOR import">
      <div className="panel-head">
        <h2>SI/NOR import</h2>
        <p className="panel-note">
          Paste the prompt and the JSON a chat returned from the race documents. Every mark keeps
          its quoted source; place what the documents left blank and confirm before planning.
        </p>
      </div>

      <details className="intake-prompt-wrap">
        <summary>Prompt to paste into the chat</summary>
        <pre className="intake-prompt">{SI_NOR_PROMPT}</pre>
      </details>

      <label className="intake-field">
        Course id (optional, when the document describes several)
        <input
          value={courseRef}
          disabled={disabled || busy}
          onChange={(event) => setCourseRef(event.target.value)}
          placeholder="winter-vashon"
        />
      </label>

      <label className="intake-field">
        SI/NOR JSON
        <textarea
          aria-label="SI/NOR JSON"
          value={documentText}
          disabled={disabled || busy}
          rows={6}
          onChange={(event) => setDocumentText(event.target.value)}
          placeholder="{ &quot;schema_version&quot;: &quot;1.0&quot;, ... }"
        />
      </label>

      <label className="intake-field">
        Or read the NOR and SI PDFs here (needs an extraction key on the server)
        <input
          type="file"
          accept="application/pdf"
          multiple
          aria-label="NOR and SI PDFs"
          disabled={disabled || busy}
          onChange={(event) => void extractFromPdfs(event.target.files)}
        />
      </label>

      <button
        type="button"
        disabled={disabled || busy || documentText.trim() === "" || legId === null}
        onClick={() => void importCourse()}
      >
        Import course
      </button>

      {error ? (
        <p className="panel-error" role="alert">
          {error}
        </p>
      ) : null}
      {note ? <p className="panel-note">{note}</p> : null}

      {checks.length > 0 ? (
        <ul className="intake-checks" aria-label="Import checks">
          {checks.map((check) => (
            <li key={check}>{check}</li>
          ))}
        </ul>
      ) : null}

      {rows.length > 0 ? (
        <>
          <ol className="intake-marks" aria-label="Imported marks">
            {rows.map((row, index) => {
              const isPlaced = placed(row) !== null;
              return (
                <li key={`${index}-${row.name}`} data-testid={`import-mark-${index}`}>
                  <div className="intake-mark-head">
                    <strong>{row.name}</strong>
                    <span className={isPlaced ? "intake-placed" : "intake-unplaced"}>
                      {isPlaced ? "placed" : "not placed"}
                    </span>
                  </div>
                  <blockquote className="intake-quote">{row.source}</blockquote>
                  <div className="intake-grid">
                    <label>
                      Name
                      <input
                        aria-label={`Name of imported mark ${index + 1}`}
                        value={row.name}
                        disabled={disabled || busy}
                        onChange={(event) => edit(index, { name: event.target.value })}
                      />
                    </label>
                    <label>
                      Latitude
                      <input
                        type="number"
                        step="0.00001"
                        min={-90}
                        max={90}
                        aria-label={`Latitude of ${row.name}`}
                        value={row.latitude}
                        placeholder="from the chart"
                        disabled={disabled || busy}
                        onChange={(event) => edit(index, { latitude: event.target.value })}
                      />
                    </label>
                    <label>
                      Longitude
                      <input
                        type="number"
                        step="0.00001"
                        min={-180}
                        max={180}
                        aria-label={`Longitude of ${row.name}`}
                        value={row.longitude}
                        placeholder="from the chart"
                        disabled={disabled || busy}
                        onChange={(event) => edit(index, { longitude: event.target.value })}
                      />
                    </label>
                    <label>
                      Leave to
                      <select
                        aria-label={`Rounding of ${row.name}`}
                        value={row.rounding}
                        disabled={disabled || busy}
                        onChange={(event) => edit(index, { rounding: event.target.value })}
                      >
                        <option value="">not confirmed</option>
                        <option value="port">port</option>
                        <option value="starboard">starboard</option>
                        <option value="none">none (gate)</option>
                      </select>
                    </label>
                  </div>
                </li>
              );
            })}
          </ol>
          <button
            type="button"
            disabled={disabled || busy || courseId === null || !ready}
            onClick={() => void confirm()}
          >
            Confirm course
          </button>
          {confirmedId !== null ? (
            <p className="panel-note" data-testid="intake-confirmed">
              Confirmed course {confirmedId}. Any edit above clears this and asks again.
            </p>
          ) : (
            <p className="panel-note">
              The imported course is not routable until every mark is placed and rounded.
            </p>
          )}
        </>
      ) : null}
    </section>
  );
}
