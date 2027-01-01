// The inputs a plan was made with, in the words the drawer reads them (SCRUM-1262).
//
// Two sources, one shape: an opened saved plan reads its frozen saved.inputs only and nothing
// from the page; a fresh plan is captured when the plan comes back, from the request it posted
// and the picks that produced it. A value the snapshot does not carry reads `Not recorded` — it
// is never filled from the page's current choices.

import type { Confidence, PlanRequest, SavedPlanInputs } from "./api";
import { CONFIDENCE_NOTE, loadedNote, sourceNote } from "./polarCopy";

/** The sentence for a field the snapshot does not carry, such as a plan saved before time_zone. */
export const NOT_RECORDED = "Not recorded";

/** What the server plans with when the request names no model: its own chain. */
export const AUTOMATIC_MODEL = "Automatic (HRRR, then GFS)";

export type PlanInputsRow = {
  label: string;
  value: string;
  /** A muted line under the value: the polar's source, the boat's dimensions, the zone name. */
  detail?: string;
};

export type PlanInputs = {
  kind: "fresh" | "saved";
  /** The heading the open list reads. */
  heading: string;
  /** The one-line summary beside the Show inputs button while the list is closed. */
  summary: string;
  rows: PlanInputsRow[];
};

/** What the page knows about a fresh plan when the plan comes back. */
export type FreshPlanInputs = {
  request: PlanRequest;
  marks: number;
  legName: string | null;
  boatName: string | null;
  hull: string | null;
  polarName: string | null;
  polarSource: string | null;
  polarConfidence: Confidence | null;
  polarImportedAt?: string | null;
  /** The chosen model's label from the model list, when the request named a model. */
  modelLabel: string | null;
  /** The stored course's version, when the page knows it (a chosen or imported course). */
  courseVersion?: number | null;
  /** The browser's zone: the zone the start date and time were entered in. */
  timeZone: string | null;
  /** The fetched conditions sentence; null when the page has none yet. */
  conditionsNote: string | null;
  /** The hull's draft in metres, its class table name and the sails on board (SCRUM-1484). */
  draftM?: number | null;
  classTable?: string | null;
  sails?: string[] | null;
  /** The boat's crew times in seconds (SCRUM-1484). */
  sailChangeSeconds?: number | null;
  tackGybeSeconds?: number | null;
};

/**
 * A date and time as the crew reads it in the plan's zone: `Sat 7 Nov 2026 07:00 PST`.
 *
 * The parts are put together here rather than left to the locale, so every browser writes the
 * same order. An unknown zone falls back to the browser's own, and an unreadable start to the
 * raw text.
 */
export function startText(startsAt: string | null | undefined, timeZone: string | null | undefined): string {
  const text = (startsAt ?? "").trim();
  if (text === "") {
    return NOT_RECORDED;
  }
  const at = new Date(text);
  if (Number.isNaN(at.getTime())) {
    return text;
  }
  const zone = (timeZone ?? "").trim();
  const format = (timeZoneName: string | undefined) =>
    new Intl.DateTimeFormat("en-GB", {
      ...(timeZoneName === undefined ? {} : { timeZone: timeZoneName }),
      weekday: "short",
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
      timeZoneName: "short",
    });
  let parts: Intl.DateTimeFormatPart[];
  try {
    parts = format(zone === "" ? undefined : zone).formatToParts(at);
  } catch {
    // A saved plan can carry a zone this browser does not know: read it in the local zone.
    parts = format(undefined).formatToParts(at);
  }
  const pick = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value ?? "";
  const clock = `${pick("hour")}:${pick("minute")}`;
  const zoneShort = pick("timeZoneName");
  return [pick("weekday"), pick("day"), pick("month"), pick("year"), clock, zoneShort]
    .filter((piece) => piece !== "")
    .join(" ");
}

/** The margin as a percent: `2%`, `7.5%`, never a rounded default. */
export function marginText(fraction: number | null | undefined): string {
  if (fraction === null || fraction === undefined || !Number.isFinite(fraction)) {
    return NOT_RECORDED;
  }
  const percent = Math.round(fraction * 10_000) / 100;
  return `${String(percent)}%`;
}

function textOr(value: string | null | undefined): string {
  const text = (value ?? "").trim();
  return text === "" ? NOT_RECORDED : text;
}

function polarDetail(source: string | null | undefined, importedAt?: string | null): string {
  return `Source: ${sourceNote(source)}${loadedNote(importedAt ?? undefined)}`;
}

/** A length in metres as the rows read it: `2.13 m`, or Not recorded when absent. */
function metresText(metres: number | null | undefined): string {
  if (metres === null || metres === undefined || !Number.isFinite(metres)) {
    return NOT_RECORDED;
  }
  return `${String(Math.round(metres * 100) / 100)} m`;
}

/** A crew time in seconds as the rows read it: `90 s`, or Not recorded when absent. */
function secondsText(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) {
    return NOT_RECORDED;
  }
  return `${String(seconds)} s`;
}

/** The sails on board as one line, or Not recorded when the snapshot carries none. */
function sailsText(sails: string[] | null | undefined): string {
  const names = (sails ?? []).map((sail) => sail.trim()).filter((sail) => sail !== "");
  return names.length === 0 ? NOT_RECORDED : names.join(", ");
}

function assemble({
  kind,
  heading,
  boatName,
  boatDetail,
  hull,
  draftM,
  classTable,
  sails,
  polarName,
  polarConfidence,
  polarSourceLine,
  courseName,
  courseVersion,
  marks,
  startsAt,
  timeZone,
  model,
  margin,
  sailChangeSeconds,
  tackGybeSeconds,
  conditionsLine,
}: {
  kind: PlanInputs["kind"];
  heading: string;
  boatName: string | null | undefined;
  boatDetail: string | null;
  hull: string | null | undefined;
  draftM: number | null | undefined;
  classTable: string | null | undefined;
  sails: string[] | null | undefined;
  polarName: string | null | undefined;
  polarConfidence: Confidence | null;
  polarSourceLine: string;
  courseName: string | null | undefined;
  courseVersion: number | null;
  marks: number | null;
  startsAt: string | null | undefined;
  timeZone: string | null | undefined;
  model: string;
  margin: string;
  sailChangeSeconds: number | null | undefined;
  tackGybeSeconds: number | null | undefined;
  conditionsLine: string;
}): PlanInputs {
  const boat = textOr(boatName);
  const polar = textOr(polarName);
  const confidence = polarConfidence === null ? null : CONFIDENCE_NOTE[polarConfidence];
  const courseParts = [textOr(courseName)];
  if (courseVersion !== null) {
    courseParts.push(`version ${courseVersion}`);
  }
  if (marks !== null) {
    courseParts.push(`${marks} ${marks === 1 ? "mark" : "marks"}`);
  }
  const zone = (timeZone ?? "").trim();
  const start = startText(startsAt, zone);
  const startDetail = zone === "" || start === NOT_RECORDED ? undefined : zone;
  const rows: PlanInputsRow[] = [
    {
      label: "Boat",
      value: boat,
      ...(boatDetail === null || boatDetail === "" ? {} : { detail: boatDetail }),
    },
    { label: "Hull", value: textOr(hull) },
    { label: "Draft", value: metresText(draftM) },
    { label: "Class table", value: textOr(classTable) },
    { label: "Sails on board", value: sailsText(sails) },
    {
      label: "Polar table",
      value: confidence === null ? polar : `${polar} · ${confidence} polar`,
      detail: polarSourceLine,
    },
    { label: "Course", value: courseParts.join(" · ") },
    { label: "Start", value: start, ...(startDetail === undefined ? {} : { detail: startDetail }) },
    { label: "Weather model", value: model },
    { label: "Sail-change margin", value: margin },
    { label: "Crew sail-change time", value: secondsText(sailChangeSeconds) },
    { label: "Tack/gybe time", value: secondsText(tackGybeSeconds) },
    { label: "Wind, current, waves", value: conditionsLine },
  ];
  const modelText = model === AUTOMATIC_MODEL ? "automatic model" : model;
  const startShort = start === NOT_RECORDED ? NOT_RECORDED : start.replace(/\s+[A-Z]{2,5}$/, "");
  const summary = [boat, polar, startShort, modelText].join(" · ");
  return { kind, heading, summary, rows };
}

/**
 * The block as plain text for the clipboard and a feedback report (SCRUM-1516): the heading, then
 * one line a row, `Label: value`, with the row's detail on an indented line under it.
 */
export function planInputsText(inputs: PlanInputs): string {
  const lines = [inputs.heading];
  for (const row of inputs.rows) {
    lines.push(`${row.label}: ${row.value}`);
    if (row.detail !== undefined && row.detail !== "") {
      lines.push(`  ${row.detail}`);
    }
  }
  return lines.join("\n");
}

/** The block as an opened saved plan reads it: its frozen saved inputs, and nothing else. */
export function savedPlanInputs(inputs: SavedPlanInputs): PlanInputs {
  const pins = inputs.pins;
  const source = inputs.conditions_source;
  const model = (inputs.request.model ?? source?.model ?? "").trim();
  return assemble({
    kind: "saved",
    heading: "This saved plan was made with",
    boatName: pins?.boat?.name,
    boatDetail: (inputs.boat_dimensions ?? "").trim() || null,
    hull: pins?.boat?.type,
    draftM: pins?.boat?.draft_m,
    classTable: pins?.boat?.class_table,
    sails: pins?.boat?.sails,
    polarName: pins?.polars?.name,
    polarConfidence: pins?.polars?.confidence ?? null,
    polarSourceLine: polarDetail(pins?.polars?.source),
    courseName: inputs.course_name,
    courseVersion: pins?.course?.version ?? null,
    marks: Array.isArray(inputs.marks) ? inputs.marks.length : null,
    startsAt: inputs.starts_at || inputs.request.starts_at,
    timeZone: inputs.time_zone,
    model: model === "" ? AUTOMATIC_MODEL : model,
    margin: marginText(inputs.change_margin),
    sailChangeSeconds: inputs.tuning?.sail_change_penalty_seconds,
    tackGybeSeconds: inputs.tuning?.tack_gybe_penalty_seconds,
    conditionsLine:
      source === null || source === undefined
        ? "no source recorded for this plan."
        : `${source.source} (${source.mode})`,
  });
}

/** The block as a fresh plan reads it: the request it posted and the picks that made it. */
export function freshPlanInputs(fresh: FreshPlanInputs): PlanInputs {
  const modelId = (fresh.request.model ?? "").trim();
  const boatHull = (fresh.hull ?? "").trim();
  return assemble({
    kind: "fresh",
    heading: "This plan was made with",
    boatName: fresh.boatName,
    boatDetail: boatHull === "" ? null : `hull ${boatHull}`,
    hull: fresh.hull,
    draftM: fresh.draftM,
    classTable: fresh.classTable,
    sails: fresh.sails,
    polarName: fresh.polarName,
    polarConfidence: fresh.polarConfidence,
    polarSourceLine: polarDetail(fresh.polarSource, fresh.polarImportedAt),
    courseName: fresh.legName,
    courseVersion: fresh.courseVersion ?? null,
    marks: fresh.marks,
    startsAt: fresh.request.starts_at,
    timeZone: fresh.timeZone,
    model:
      modelId === ""
        ? AUTOMATIC_MODEL
        : (fresh.modelLabel ?? "").trim() === ""
          ? modelId
          : (fresh.modelLabel as string),
    margin: marginText(fresh.request.change_margin),
    sailChangeSeconds: fresh.sailChangeSeconds,
    tackGybeSeconds: fresh.tackGybeSeconds,
    conditionsLine:
      fresh.conditionsNote === null || fresh.conditionsNote.trim() === ""
        ? "no source recorded for this plan."
        : fresh.conditionsNote,
  });
}
