// The course on the chart (SCRUM-1008): the marks, the stored course they name, the file they came
// from, and the two questions a file asks — replace the marks, and store a copy the leg already holds.
//
// The page still needs the marks for the plan and the map, so the hook returns them; the card draws
// the list and the questions beside the chart.

import { useState } from "react";

import { type Course, type Leg, type Rounding, postJson, request } from "./api";
import { sameCourse, toMarks, type Waypoint } from "./waypoints";
import type { Act } from "./useAct";

/** A stored mark's rounding, when the server holds one the page can act on. */
function roundingOf(value: string | null): Rounding | undefined {
  return value === "port" || value === "starboard" || value === "none" ? value : undefined;
}

export function useCourse({ leg, act }: { leg: Leg | null; act: Act }) {
  const [course, setCourse] = useState<Waypoint[]>([]);
  // Bumped after an import that succeeded, so the chart fits the course it just put on screen
  // (SCRUM-754). A refused import never bumps it, so a bad file leaves the view where it was.
  const [fitToken, setFitToken] = useState(0);
  // The stored course the plan will name, when one was chosen from the leg's list (SCRUM-766).
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  // The stored course's version, when the page knows it (SCRUM-1262): shown in the plan's inputs.
  const [selectedCourseVersion, setSelectedCourseVersion] = useState<number | null>(null);
  // The course's own name when it has one (the file it was imported from, SCRUM-1091): the copied
  // triage block names it beside the course id and mark count.
  const [courseName, setCourseName] = useState<string | null>(null);
  // Bumped whenever a course is stored, so the list in the modal reads itself again.
  const [libraryVersion, setLibraryVersion] = useState(0);
  // An import that reads a course the leg already holds, waiting on the crew's answer (SCRUM-788).
  const [duplicate, setDuplicate] = useState<{
    stored: Course;
    combined: Waypoint[];
    fileName: string;
  } | null>(null);
  // The imported file waiting on the crew's answer before it replaces the marks on the chart.
  const [pendingGpx, setPendingGpx] = useState<{ waypoints: Waypoint[]; fileName: string } | null>(
    null,
  );
  // The mark the crew picked on the chart: it is ringed, a drag or an arrow key moves it, and a
  // right click opens its modal (SCRUM-927). One at a time, and none on a fresh page.
  const [selectedMark, setSelectedMark] = useState<number | null>(null);
  // The mark whose modal is open: the right click's mark, or none.
  const [editingMark, setEditingMark] = useState<number | null>(null);

  /** Any edit after a confirmation makes the confirmed course no longer what is on screen. */
  const changeCourse = (next: Waypoint[]) => {
    setCourse(next);
    setCourseName(null);
    // A mark that left the course takes its modal with it; the marks after it keep their labels.
    const keeps = (current: number | null) =>
      current !== null && current < next.length ? current : null;
    setSelectedMark(keeps);
    setEditingMark(keeps);
    setSelectedCourseId(null);
    setSelectedCourseVersion(null);
  };

  /** A stored course is the course on screen: its marks, and the id the next plan will name. */
  const showStoredCourse = (stored: Course) => {
    setCourse(
      [...stored.marks]
        .sort((left, right) => left.position - right.position)
        .map((mark) => ({
          name: mark.name,
          latitude: mark.latitude,
          longitude: mark.longitude,
          // The stored constraint comes back with the course, so the next plan still reads it.
          rounding: roundingOf(mark.rounding),
          // The note comes back too (SCRUM-758): the crew's words survive a restore from the list.
          ...(mark.note ? { note: mark.note } : {}),
        })),
    );
    setSelectedCourseId(stored.id);
    setSelectedCourseVersion(stored.version ?? null);
    setCourseName(stored.source_quote?.trim() || null);
    // A stored course can be an ocean away from the view on screen, and a chart that stays put reads
    // as a course that did not load (SCRUM-861). The same fit an import asks for.
    setFitToken((token) => token + 1);
  };

  /** Store the marks as the leg's course and make them the course on screen. */
  const storeCourse = async (combined: Waypoint[], fileName: string) => {
    if (leg === null) {
      // No race to store it against yet: the marks wait on screen and are stored with the leg.
      changeCourse(combined);
      setCourseName(`Imported from ${fileName}`.slice(0, 480));
      setFitToken((token) => token + 1);
      return;
    }
    const stored = await postJson<Course>(`/api/v1/legs/${leg.id}/courses`, {
      kind: "verified",
      // The file is the provenance: a stored course says where its marks came from.
      source_quote: `Imported from ${fileName}`.slice(0, 480),
      marks: toMarks(combined).map((mark, position) => ({
        ...mark,
        position,
      })),
    });
    setCourse(combined);
    setSelectedCourseId(stored.id);
    setSelectedCourseVersion(stored.version ?? null);
    setCourseName(`Imported from ${fileName}`.slice(0, 480));
    setLibraryVersion((version) => version + 1);
    // The whole course, appended marks included: the crew is looking at what just arrived.
    setFitToken((token) => token + 1);
  };

  /**
   * An uploaded file is a course like any other: stored against the leg, then chosen — unless the
   * leg already holds this course, in which case the crew is asked before anything is stored
   * (SCRUM-788). The file on disk is usually the same file that was imported last time.
   */
  const importCourse = (imported: Waypoint[], fileName: string) =>
    act(async () => {
      if (leg === null) {
        await storeCourse(imported, fileName);
        return;
      }
      const storedCourses = await request<Course[]>(`/api/v1/legs/${leg.id}/courses`);
      const match = storedCourses.find((held) =>
        sameCourse(imported, [...held.marks].sort((left, right) => left.position - right.position)),
      );
      if (match) {
        setDuplicate({ stored: match, combined: imported, fileName });
        return;
      }
      await storeCourse(imported, fileName);
    });

  /**
   * A file replaces the marks on the chart, and asks once when marks are already drawn: the question
   * arrives at the moment its answer matters (SCRUM-892, note 6).
   */
  const offerImport = (imported: Waypoint[], fileName: string) => {
    if (course.length > 0) {
      setPendingGpx({ waypoints: imported, fileName });
      return;
    }
    void importCourse(imported, fileName);
  };

  /** The crew said the stored course is the one they meant: use it and store nothing. */
  const acceptDuplicate = () => {
    if (duplicate === null) {
      return;
    }
    const { stored } = duplicate;
    setDuplicate(null);
    showStoredCourse(stored);
    setLibraryVersion((version) => version + 1);
    setFitToken((token) => token + 1);
  };

  /** The crew said the file is a course of its own after all: store it as an import always did. */
  const importDuplicate = () => {
    if (duplicate === null) {
      return;
    }
    const { combined, fileName } = duplicate;
    setDuplicate(null);
    void act(() => storeCourse(combined, fileName));
  };

  /** Pressing the chosen row clears the choice; its marks stay on the chart as page state. */
  const clearStoredCourse = () => {
    setSelectedCourseId(null);
    setSelectedCourseVersion(null);
    setCourseName(null);
  };

  /** Fit the chart to the whole course again, from the print warning (SCRUM-1332). */
  const showAllMarks = () => setFitToken((token) => token + 1);

  /** Deleting the course the planner was using leaves its marks on screen as an unsaved course. */
  const forgetCourse = (stored: Course) => {
    if (stored.id === selectedCourseId) {
      setSelectedCourseId(null);
      setSelectedCourseVersion(null);
      setCourseName(null);
    }
    // A question about a course that has just been deleted has no answer that means anything: the
    // "already stored" message used to stay up after the course went, over a file that now imports
    // cleanly (SCRUM-846).
    setDuplicate((asked) => (asked !== null && asked.stored.id === stored.id ? null : asked));
  };

  /** The page stored the marks on the plan's or the check's behalf: the plan names that course. */
  const adoptStoredId = (id: number) => {
    setSelectedCourseId(id);
    setSelectedCourseVersion(null);
    setLibraryVersion((version) => version + 1);
  };

  /** A plan that is opened again brings the marks it was made from, and the course it named. */
  const showPlanCourse = (marks: Waypoint[], courseId: number) => {
    setCourse(marks);
    setSelectedCourseId(courseId);
    setSelectedCourseVersion(null);
    setCourseName(null);
    setFitToken((token) => token + 1);
  };

  /** Cancel puts back the marks the modal was opened with, and the questions asked in it. */
  const restore = (marks: Waypoint[]) => {
    setCourse(marks);
    setCourseName(null);
    setSelectedCourseId(null);
    setSelectedCourseVersion(null);
    setDuplicate(null);
    setPendingGpx(null);
  };

  return {
    course,
    courseName,
    fitToken,
    selectedCourseId,
    selectedCourseVersion,
    libraryVersion,
    duplicate,
    pendingGpx,
    selectedMark,
    editingMark,
    setSelectedMark,
    setEditingMark,
    setPendingGpx,
    changeCourse,
    showStoredCourse,
    importCourse,
    offerImport,
    acceptDuplicate,
    importDuplicate,
    clearStoredCourse,
    showAllMarks,
    forgetCourse,
    adoptStoredId,
    showPlanCourse,
    restore,
  };
}
