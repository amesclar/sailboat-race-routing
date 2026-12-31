// The request a plan is made from, and the files it leaves (SCRUM-997).
//
// Pure and free of React: the page builds the body here so the JSON, the GPX and the CSV it exports
// are the same plan the schedule shows.

import { download, downloadGet, type PlanRequest } from "./api";
import { changeMargin, startsAt, type ConditionInputs } from "./conditions";
import type { HardWaypoint } from "./waypoints";

/** The server-rendered files: CSV, the planned-route GPX and the print PDF. */
export type ServerFormat = "gpx" | "csv" | "pdf";

/** The page's own values that become a plan request. */
export type PlanRequestInputs = {
  courseId: number;
  boatId: number;
  polarId: number;
  conditions: ConditionInputs;
  windModel: string;
};

/**
 * The body the plan, the GPX and the CSV all take.
 *
 * The start and the model are all the weather input (SCRUM-891): the API reads the series at the
 * start and along the route, so the screen and the files walk the same hours. The plan always
 * routes over the water, so the body carries no route flag (SCRUM-1465).
 */
export function planRequestFor(inputs: PlanRequestInputs): PlanRequest {
  return {
    course_id: inputs.courseId,
    boat_id: inputs.boatId,
    polar_set_id: inputs.polarId,
    starts_at: startsAt(inputs.conditions.startDate, inputs.conditions.startTime),
    change_margin: changeMargin(inputs.conditions),
    ...(inputs.windModel === "" ? {} : { model: inputs.windModel }),
  };
}

/**
 * The body a replan posts (SCRUM-1422): the plan's own request and the user-moved waypoints in
 * track order. The exports re-post this body, so the files match the plan on screen after a Replan.
 * A request with no hard waypoints sends none: the planner is free.
 */
export type WaypointPlanRequest = PlanRequest & { hard_waypoints?: HardWaypoint[] };

export function replanRequest(
  base: PlanRequest,
  hardWaypoints: readonly HardWaypoint[],
): WaypointPlanRequest {
  return {
    ...base,
    ...(hardWaypoints.length === 0
      ? {}
      : {
          hard_waypoints: hardWaypoints.map(({ id, latitude, longitude }) => ({
            id,
            latitude,
            longitude,
          })),
        }),
  };
}

/** GPX is a sub-path of the plan; the CSV and the PDF hang off it as an extension. */
export function planExportPath(legId: number, format: ServerFormat): string {
  return format === "gpx"
    ? `/api/v1/legs/${legId}/plans/gpx`
    : `/api/v1/legs/${legId}/plans.${format}`;
}

/** The name a fresh plan's file is saved under, from the leg's name. */
export function planFileName(legName: string, format: ServerFormat): string {
  return `plan-${legName.replace(/\s+/g, "-").toLowerCase()}.${format}`;
}

/** The name a saved plan's file is saved under. */
export function savedPlanFileName(savedId: number, format: ServerFormat): string {
  return `saved-plan-${savedId}.${format}`;
}

/** Save a fresh plan's export by re-posting the request the schedule was made from. */
export async function savePlanExport(
  leg: { id: number; name: string },
  request: PlanRequest,
  format: ServerFormat,
  fileName?: string,
): Promise<void> {
  await download(planExportPath(leg.id, format), request, fileName ?? planFileName(leg.name, format));
}

/** Save a saved plan's export: it renders the numbers it froze, so it takes no body. */
export async function saveSavedPlanExport(
  savedId: number,
  format: ServerFormat,
  fileName?: string,
): Promise<void> {
  await downloadGet(
    `/api/v1/saved-plans/${savedId}/${format}`,
    fileName ?? savedPlanFileName(savedId, format),
  );
}
