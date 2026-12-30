// The footer's model facts (SCRUM-1457): the shown weather model's data time and refresh cadence.
// The words follow the selected model; the page does not refresh itself. A model whose run time is
// not published leaves the footer without facts rather than showing a guessed hour.

import type { ConditionsReport, ForecastModel } from "./api";
import { clock } from "./format";

export type ModelFacts = { dataAsOf: string; refresh: string };

function zoneName(date: Date): string {
  const parts = new Intl.DateTimeFormat("en-US", { timeZoneName: "short" }).formatToParts(date);
  return parts.find((part) => part.type === "timeZoneName")?.value ?? "";
}

export function modelFactsOf(
  report: ConditionsReport | null,
  models: readonly ForecastModel[],
  windModel: string,
): ModelFacts | null {
  if (report === null) {
    return null;
  }
  const runAt = report.wind.model_run_at;
  if (typeof runAt !== "string" || runAt === "") {
    return null;
  }
  const when = new Date(runAt);
  if (Number.isNaN(when.getTime())) {
    return null;
  }
  const dataAsOf = `Data as of ${clock(runAt)} ${zoneName(when)}`;
  const model = models.find((candidate) => candidate.id === windModel);
  if (model === undefined || !(model.update_hours > 0)) {
    return { dataAsOf, refresh: "Refresh info: not stated" };
  }
  const next = new Date(when.getTime() + model.update_hours * 3_600_000);
  return {
    dataAsOf,
    refresh: `Refresh info: every ${model.update_hours} h (next ${clock(next.toISOString())} ${zoneName(next)})`,
  };
}
