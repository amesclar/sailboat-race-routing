// What the polar panel says about where its data comes from, and how a confidence level reads
// (SCRUM-1000). One copy, so the note and the labels cannot drift apart.

import type { Confidence } from "./api";
import { dateOf } from "./format";

/**
 * What the **i** beside the heading says (SCRUM-942, reworded by SCRUM-1213). Polar data arrives
 * as a table the crew uploads; the app reads no table from another site. One copy, so the note
 * cannot drift.
 */
export const POLAR_SOURCE_NOTE =
  "Polar data comes from a table the crew uploads: a shared file, a class table, or an estimate. " +
  "The app reads no table from another site. The numbers are for planning purposes only and not " +
  "for navigation.";

/**
 * Where a table's numbers come from, or the words for nobody saying so (SCRUM-1040). An empty
 * line is allowed at the upload, and a blank would read as a missing sentence.
 */
export function sourceNote(source: string | null | undefined): string {
  return (source ?? "").trim() || "source not given";
}

/** The day a table was loaded, for the line beside its source; empty when the API gave none. */
export function loadedNote(importedAt: string | undefined): string {
  return importedAt ? ` · loaded ${dateOf(importedAt)}` : "";
}

/**
 * What every reader of a polar says about the numbers, in the owner's words (SCRUM-1042). One
 * copy, so the card and the printed sheet cannot say different things.
 */
export const POLAR_DISCLAIMER =
  "The boat and polar data are used for planning purposes only and are not certified to be correct.";

/** How a confidence level reads next to a number. The disclaimer carries the warning. */
export const CONFIDENCE_NOTE: Record<Confidence, string> = {
  measured: "measured",
  generic: "generic",
  estimated: "estimate",
};
