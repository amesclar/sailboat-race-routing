// The footer's weather facts (SCRUM-1496, after the SCRUM-1494 spike): the wind model, its own
// last update time when the record carries one, and when the copy was retrieved. A live report is
// read from its wind provenance; an opened saved plan reads its frozen conditions source only, and
// says so when the plan carries no source record.

import type { ConditionsReport, ConditionsSource } from "./api";
import { dateTimeText } from "./format";

export const NO_WEATHER_SOURCE = "Weather source not recorded";

export type ModelFacts = { line: string };

function factsLine(
  source: string,
  runAt: string | null | undefined,
  retrievedAt: string,
): string {
  const model = source.trim() === "" ? "Not available" : source.trim();
  const update =
    runAt === null || runAt === undefined || runAt.trim() === ""
      ? "Not available"
      : dateTimeText(runAt);
  return `Wind model: ${model} · Last update: ${update} · Retrieved: ${dateTimeText(retrievedAt)}`;
}

/** The live reading's facts, or null when no conditions report has been fetched. */
export function liveModelFacts(report: ConditionsReport | null | undefined): ModelFacts | null {
  if (!report) {
    return null;
  }
  return { line: factsLine(report.wind.source, report.wind.model_run_at, report.wind.retrieved_at) };
}

/** An opened saved plan's facts, from its saved conditions source and nothing live. */
export function savedModelFacts(source: ConditionsSource | null | undefined): ModelFacts {
  if (!source) {
    return { line: NO_WEATHER_SOURCE };
  }
  return { line: factsLine(source.source, source.model_run_at, source.retrieved_at) };
}
