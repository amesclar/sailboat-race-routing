// The shape the run page speaks to the API, in one place. The server types are the source of
// truth; these mirror the fields the page actually reads, so a rename on either side is a
// compile error here rather than an `undefined` on the screen.

export type Confidence = "measured" | "generic" | "estimated";

export type Boat = {
  id: number;
  name: string;
  /** The hull, as the API stores it: `J/120` for the class boat (SCRUM-676). */
  type?: string;
  /** The boat type it links to (SCRUM-1206); its dimensions live there. */
  boat_type_id?: number | null;
  /** The four tuning values: the boat's own, unless a plan request overrides them. */
  adjustment_factor?: number;
  change_margin?: number;
  sail_change_penalty_seconds?: number;
  tack_gybe_penalty_seconds?: number;
  created_at?: string;
  /** The sails the boat carries, in the crew's order (SCRUM-1011). */
  sails?: { name: string }[];
};

/** A hull a crew added, with the table every boat of it starts from (SCRUM-951). */
export type BoatType = {
  id: number;
  name: string;
  loa_m: number | null;
  beam_m: number | null;
  draft_m: number | null;
  /** The type's polar table, when it has one (SCRUM-1363). */
  polar_set_id?: number | null;
  polar_name?: string | null;
  /** Where its default table came from: the file the crew uploaded. */
  source: string;
};

export type PolarPoint = {
  twa_deg: number;
  tws_knots: number;
  speed_knots: number;
};

export type PolarSet = {
  id: number;
  name: string;
  source: string;
  confidence: Confidence;
  /** The day the table was loaded (SCRUM-1040); absent on a saved plan's pinned copy. */
  imported_at?: string;
  points: PolarPoint[];
};

/**
 * The side a mark is left on. A closed set, because the planner reads it as a rule: `none` is a
 * mark rounded normally, and `port`/`starboard` are the NOR's "must be kept to ..." constraints.
 */
export type Rounding = "port" | "starboard" | "none";

export type Mark = {
  name: string;
  latitude: number;
  longitude: number;
  /** The constraint, when the crew set one on the chart (SCRUM-745). */
  rounding?: Rounding | null;
  /** The crew's own words about the mark, kept with the stored course (SCRUM-758). */
  note?: string | null;
};

export type StoredMark = Mark & {
  id: number;
  position: number;
  rounding: string | null;
  /** The SI/NOR words that named this mark, when it came in through the import. */
  source_quote?: string | null;
};

export type Course = {
  id: number;
  leg_id: number;
  version?: number;
  /** Where it came from, in the words of whoever stored it: an upload names its file. */
  source_quote?: string | null;
  /** When it was stored, so the list can order newest first and say so. */
  created_at?: string;
  marks: StoredMark[];
};

/** One mark the SI/NOR document names, placed or not, with the quote that named it. */
export type ImportedMark = {
  name: string;
  latitude: number | null;
  longitude: number | null;
  rounding: string | null;
  source_quote: string;
};

/** The capped API path's answer: the same document a chat would return, and what it cost. */
export type ExtractionResult = {
  document: unknown;
  cached: boolean;
  tokens: number;
  model: string;
  document_hash: string;
};

/** What an import returns: the unconfirmed course, every named mark, and what to check. */
export type CourseImport = {
  course: Course;
  marks: ImportedMark[];
  unplaced: string[];
  checks: string[];
};

/** The kinds of thing a race document names; the same closed list the server stores. */
export type PlaceKind =
  | "buoy"
  | "can"
  | "light"
  | "headland"
  | "bridge"
  | "dock"
  | "gate centre"
  | "start-line end"
  | "finish-line end"
  | "other";

/**
 * A place the lookup found, and nothing more: no id, because nothing is stored (SCRUM-954).
 */
export type PlaceLookup = {
  name: string;
  region: string;
  country: string;
  latitude: number;
  longitude: number;
};

/**
 * A named chart position the crew captured, with the provenance that says how exact it is.
 *
 * `coordinate_decimal` and `coordinate_minutes` are both rendered by the server from the one
 * stored pair, so the screen cannot show a notation the library does not hold.
 */
export type Place = {
  id: number;
  venue: string;
  name: string;
  code: string;
  latitude: number;
  longitude: number;
  kind: string;
  status: string;
  method: string;
  zoom: number | null;
  precision_m: number | null;
  needs_review: boolean;
  captured_by: string;
  captured_at: string;
  aliases: string[];
  coordinate_decimal: string;
  coordinate_minutes: string;
};

export type Leg = {
  id: number;
  number: number;
  name: string;
};

export type Race = {
  id: number;
  name: string;
  starts_on?: string;
  time_zone?: string;
  legs: Leg[];
};

export type Conditions = {
  wind_from_deg: number;
  wind_knots: number;
  current_set_deg: number;
  current_drift_knots: number;
};

/** A series' provenance: what produced it, how, and how old the copy is. */
export type ProvenanceMode = "forecast" | "archived" | "prediction";

export type Provenance = {
  source: string;
  mode: ProvenanceMode;
  detail: string;
  resolution_km: number | null;
  retrieved_at: string;
  model_run_at: string | null;
  age_hours: number;
};

/** The minimal provenance block a plan carries back to its sheet. */
export type ConditionsSource = {
  source: string;
  mode: ProvenanceMode;
  retrieved_at: string;
  /**
   * The model's own run or data time, not when we asked (SCRUM-1106). Null when the source
   * publishes neither, and the plan says so rather than printing `retrieved_at` as one.
   */
  model_run_at?: string | null;
  resolution_km?: number | null;
  detail?: string | null;
  /** The model the crew chose; absent when the planner's own chain answered (SCRUM-842). */
  model?: string | null;
};

/** One wind model a plan may be made with, and the numbers a crew judges it by (SCRUM-842). */
export type ForecastModel = {
  id: string;
  label: string;
  resolution_km: number;
  area: string;
  update_hours: number;
  forecast_horizon_hours: number;
  archive_starts_on: string;
};

export type WindSampleOut = { at: string; from_deg: number; knots: number };
export type CurrentSampleOut = { at: string; set_deg: number; drift_knots: number };
export type TideSampleOut = { at: string; height_m: number; datum: string };

/** The hourly series a fetched plan walks, trimmed to the fields the plan needs. */
export type ConditionsSeries = {
  wind: WindSampleOut[];
  current: CurrentSampleOut[];
};

/** One conditions request: wind, current and tide for a point and window, with their sources. */
export type WaveSampleOut = {
  at: string;
  height_m: number;
  period_s: number | null;
  direction_deg: number | null;
};

export type ConditionsReport = {
  latitude: number;
  longitude: number;
  start: string;
  end: string;
  wind: Provenance & { samples: WindSampleOut[] };
  current: Provenance & { stations: string[]; samples: CurrentSampleOut[] };
  tide: {
    station: string;
    station_name: string;
    datum: string;
    provenance: Provenance;
    samples: TideSampleOut[];
  } | null;
  /** Reference only: the grid is too coarse to resolve a pass, and the plan never uses it. */
  waves: (Provenance & { samples: WaveSampleOut[] }) | null;
  warnings: string[];
};

/**
 * The body the plan, the GPX and the CSV all take.
 *
 * `crossover` is deliberately absent: left out, the server filters the class table down to the
 * sails this boat carries, and the plan names the sails it used. Sending a table here would be a
 * second, unsynchronised copy of boat data on the client.
 */
export type PlanRequest = {
  course_id: number;
  boat_id: number;
  polar_set_id: number;
  starts_at: string;
  /** The model the plan's wind is read from; absent, the API asks HRRR and then GFS. */
  model?: string;
  change_margin: number;
};

export type LegSailChange = {
  sail: string;
  distance_nm: number;
  from_seconds: number;
  latitude: number;
  longitude: number;
};

export type PlannedLeg = {
  index: number;
  from_waypoint: string;
  to_waypoint: string;
  from_mark: string;
  to_mark: string;
  bearing_deg: number;
  distance_nm: number;
  twa_deg: number;
  tws_knots: number;
  /** The sampled wind direction at this leg's start, degrees true. */
  wind_from_deg: number;
  /** The sampled current at this leg's start: where it sets, and how hard. */
  current_set_deg: number;
  current_drift_knots: number;
  boat_speed_knots: number;
  ground_speed_knots: number;
  /** The plan this leg flies, such as `Main + Genoa 1`, written by the server (SCRUM-867). */
  sail: string;
  outside_range: boolean;
  started_at: string;
  arrived_at: string;
  /** The wind at this leg's arrival (SCRUM-1103); absent on a plan saved before it. */
  end_wind_from_deg?: number | null;
  end_tws_knots?: number | null;
  /**
   * `planned`, `gap` or `provisional` (SCRUM-1105). A gap is a leg the water will not let the
   * boat sail; the legs after it are estimated. Absent on a plan saved before it.
   */
  state?: "planned" | "gap" | "provisional";
  /**
   * Sail changes the leg makes after it starts (SCRUM-1104), each with its point on the chord and
   * its moment counted from the leg's start. Empty when one sail lasts to the mark.
   */
  sail_changes?: LegSailChange[];
  /** This leg's own warnings; the server also repeats them in the plan's flat list. */
  warnings?: string[];
  /**
   * The line the router solved for this leg, in order (SCRUM-921). Empty when the plan walked the
   * marks, so the chart draws the chord it always drew.
   */
  points?: SavedTrackPoint[];
  /**
   * The tacks and gybes the routed line makes (SCRUM-1124). Empty on a walked leg, on a straight
   * line, and on a plan saved before the track points carried a heading and TWA.
   */
  manoeuvres?: Manoeuvre[];
};

/** A tack or a gybe on a routed leg: a turn across the wind's axis. */
export type ManoeuvreKind = "tack" | "gybe";

/** One tack or gybe on a routed leg, at the point the turn arrives at (SCRUM-1124). */
export type Manoeuvre = {
  kind: ManoeuvreKind;
  latitude: number;
  longitude: number;
  arrived_at: string;
};

/** A leg the water will not let the boat sail, and why (SCRUM-1105). */
export type PlanGap = {
  index: number;
  from_waypoint: string;
  to_waypoint: string;
  reason: string;
};

export type Plan = {
  legs: PlannedLeg[];
  distance_nm: number;
  duration_seconds: number;
  arrived_at: string;
  warnings: string[];
  /** The gaps the plan carries, in order; absent on a plan saved before SCRUM-1105. */
  gaps?: PlanGap[];
};

/** A saved plan's row in its leg's list: enough to choose one, not the schedule (SCRUM-839). */
export type SavedPlanSummary = {
  id: number;
  leg_id: number;
  name: string;
  created_at: string;
  starts_at: string;
  legs: number;
  distance_nm: number;
  duration_seconds: number;
  arrived_at: string;
  warnings: number;
};

/** One point of a routed leg's frozen line, with the heading and TWA it was steered at (SCRUM-1124). */
export type SavedTrackPoint = {
  latitude: number;
  longitude: number;
  arrived_at: string;
  heading_deg?: number | null;
  twa_deg?: number | null;
};

/** The provenance and request a plan was saved with, read back with its numbers. */
export type SavedPlanInputs = {
  starts_at: string;
  conditions: Conditions;
  conditions_source: ConditionsSource | null;
  change_margin: number;
  /** The effective tuning values the plan was priced with (SCRUM-1206). */
  tuning?: {
    adjustment_factor: number;
    change_margin: number;
    sail_change_penalty_seconds: number;
    tack_gybe_penalty_seconds: number;
  };
  planning_model_version?: number;
  step_seconds: number;
  /** A plan saved before SCRUM-1465 may carry this stored flag; it is not shown as an input. */
  route?: boolean;
  time_zone: string;
  course_name: string;
  boat_dimensions: string;
  marks: {
    name: string;
    latitude: number;
    longitude: number;
    rounding: string | null;
    note?: string | null;
  }[];
  request: PlanRequest;
  pins: {
    boat: {
      name: string;
      /** The hull, its draft, its class table name and its sails (SCRUM-1484). */
      type?: string | null;
      draft_m?: number | null;
      class_table?: string | null;
      sails?: string[] | null;
    };
    polars: { name: string; source: string; confidence: Confidence };
    course: { version: number };
  };
};

/** A saved plan: the schedule it froze, and the inputs it was computed from. */
export type SavedPlan = {
  id: number;
  leg_id: number;
  name: string;
  created_at: string;
  plan: Plan & { legs: (PlannedLeg & { points: SavedTrackPoint[] })[] };
  inputs: SavedPlanInputs;
  /** Set when the plan was saved under an older planning model version (SCRUM-1206). */
  model_note?: string | null;
};

/** The API's `detail`, when it refused with one: that sentence is meant for the person. */
async function detailOf(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string") {
        return detail;
      }
    }
  } catch {
    // Not JSON: the status line is all there is to report.
  }
  return "";
}

/**
 * How long a call may take before the page stops waiting (SCRUM-878).
 *
 * A fetch that never settles used to leave the caller's `busy` flag true for ever: every button
 * stayed disabled and no error was on screen, and a reload was the only way out. A request now
 * gives up, and the refusal is a sentence the page can show like any other.
 */
export const REQUEST_TIMEOUT_MS = 60_000;

/** Fetch, with a deadline: the one place a call can end without an answer. */
async function send(url: string, init?: RequestInit, timeoutMs = REQUEST_TIMEOUT_MS): Promise<Response> {
  try {
    return await fetch(url, { ...init, signal: init?.signal ?? AbortSignal.timeout(timeoutMs) });
  } catch (reason) {
    if (reason instanceof DOMException && reason.name === "TimeoutError") {
      throw new Error("The API did not answer in time. Try again.", { cause: reason });
    }
    // A fetch that never reached the server (offline, blocked, DNS) rejects with a TypeError such
    // as "Failed to fetch". The crew gets a sentence it can act on instead (SCRUM-1503).
    if (reason instanceof TypeError) {
      throw new Error("Could not reach the server. Check your connection and try again.", {
        cause: reason,
      });
    }
    throw reason;
  }
}

export async function request<T>(
  url: string,
  init?: RequestInit,
  timeoutMs = REQUEST_TIMEOUT_MS,
): Promise<T> {
  const response = await send(url, init, timeoutMs);
  if (!response.ok) {
    const detail = await detailOf(response);
    const method = init?.method ?? "GET";
    throw new Error(detail || `${method} ${url} answered ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function postJson<T>(url: string, body: unknown): Promise<T> {
  return request<T>(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function patchJson<T>(url: string, body: unknown): Promise<T> {
  return request<T>(url, {
    method: "PATCH",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function putJson<T>(url: string, body: unknown): Promise<T> {
  return request<T>(url, {
    method: "PUT",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

/**
 * POST a body and save the file that comes back.
 *
 * The exports take the same body as the plan, so the page keeps the request it planned with and
 * hands it to this: the schedule on screen and the file cannot describe different courses.
 */
export async function download(url: string, body: unknown, fileName: string): Promise<void> {
  const response = await send(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await detailOf(response);
    throw new Error(detail || `POST ${url} answered ${response.status}`);
  }
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(href);
}

/**
 * GET a file and save it.
 *
 * A saved plan's export renders the numbers it froze, so it takes no body: asking again with the
 * plan's request would evaluate the leg anew, which is the thing a saved plan exists to prevent.
 */
export async function downloadGet(url: string, fileName: string): Promise<void> {
  const response = await fetch(url);
  if (!response.ok) {
    const detail = await detailOf(response);
    throw new Error(detail || `GET ${url} answered ${response.status}`);
  }
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(href);
}

/**
 * DELETE something that answers with nothing.
 *
 * `request` reads the body as JSON, and a 204 has none, so this asks for the status line alone.
 */
export async function remove(url: string): Promise<void> {
  const response = await fetch(url, { method: "DELETE" });
  if (!response.ok) {
    const detail = await detailOf(response);
    throw new Error(detail || `DELETE ${url} answered ${response.status}`);
  }
}

/** The sentence to show a person for a failed call. */
export function describe(reason: unknown): string {
  return reason instanceof Error ? reason.message : String(reason);
}
