// The weather the plan is made with (SCRUM-1008): the start card's inputs, the hour's reading and
// its provenance, the models the crew may ask for, and the depth grid the course is checked against.
//
// The page keeps the start card's refusal beside its banner, so the hook takes that flag; everything
// else in the start card belongs here.

import { useEffect, useState } from "react";

import {
  type ConditionsReport,
  type ConditionsSource,
  type ForecastModel,
  type Leg,
  describe,
  request,
} from "./api";
import {
  DEFAULT_CONDITIONS,
  type ConditionInputs,
  fetchWindow,
  noteOf,
  startsAt,
} from "./conditions";
import type { DepthReport } from "./depth";
import { type Waypoint } from "./waypoints";

export function useConditions({
  leg,
  course,
  fetchError,
  setFetchError,
}: {
  leg: Leg | null;
  /** The marks on the chart: the first one is where the start card reads. */
  course: Waypoint[];
  /** Why the last reading failed, kept by the page beside its banner (SCRUM-844). */
  fetchError: string | null;
  setFetchError: (message: string | null) => void;
}) {
  const [conditions, setConditions] = useState<ConditionInputs>(DEFAULT_CONDITIONS);
  // What a fetch put in the form, and the provenance the plan must carry while it is there.
  const [fetched, setFetched] = useState<{ note: string; source: ConditionsSource } | null>(null);
  // The whole fetched report, kept so the tide and waves can be shown and the plan can walk it.
  const [report, setReport] = useState<ConditionsReport | null>(null);
  // The models the conditions fetch may be asked for, and the one the crew chose (SCRUM-842).
  // An empty choice is the planner's own chain, which is what every plan made before this did.
  const [models, setModels] = useState<ForecastModel[]>([]);
  const [windModel, setWindModel] = useState("");
  // What water the depth check covers (SCRUM-880): the API holds the boxes, so the page asks once
  // and answers for whichever course is on screen.
  const [depthReport, setDepthReport] = useState<DepthReport | null>(null);

  // The recorded depth is read once, like the model list. A failed request leaves the notice out:
  // the plan's own warnings still say depth was not checked, and a notice about a grid nobody
  // could describe would be a guess.
  useEffect(() => {
    let live = true;
    request<DepthReport>("/api/v1/depth")
      .then((body) => {
        if (live) {
          setDepthReport(body);
        }
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  // The model list is read once; a page whose request fails keeps the automatic chain, which is
  // what the form shows when it has no models to offer.
  useEffect(() => {
    let live = true;
    request<ForecastModel[]>("/api/v1/forecast-models")
      .then((body) => {
        if (live) {
          setModels(body);
        }
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  /**
   * A model the crew picks changes what the card reads at once (SCRUM-842).
   *
   * The reading itself runs in the effect below, so the choice has one path, not two.
   */
  const changeModel = (model: string) => setWindModel(model);

  // The start card says what the hour holds without being asked (SCRUM-891): the four boxes and
  // their button are gone, so a course, a start or a model change reads the hour again. The reading
  // is not a plan input — the API reads the series itself — and it does not set the page busy: a
  // crew may press Plan while it is in flight.
  const startLatitude = course[0]?.latitude;
  const startLongitude = course[0]?.longitude;
  useEffect(() => {
    const first = course[0];
    if (leg === null || first === undefined) {
      return;
    }
    let live = true;
    // The plan keeps the time the crew typed; only the weather window moves when it would straddle
    // now, which the form moves to the next whole hour (SCRUM-858).
    const starts = startsAt(conditions.startDate, conditions.startTime);
    const window = fetchWindow(starts);
    const query = new URLSearchParams({
      latitude: String(first.latitude),
      longitude: String(first.longitude),
      start: window.start,
      end: window.end,
    });
    if (windModel) {
      query.set("model", windModel);
    }
    void (async () => {
      try {
        const fetchedReport = await request<ConditionsReport>(
          `/api/v1/conditions?${query.toString()}`,
        );
        if (!live) {
          return;
        }
        // The page says what that hour holds; the plan asks the API for the series itself.
        const got = noteOf(fetchedReport, starts);
        const moved = window.moved
          ? ` The window starts ${window.start.slice(11, 16)} UTC, the next whole hour: a start` +
            " at or before now cannot be met by one archived and one forecast series."
          : "";
        setFetched({
          note: `${got.note}${moved}`,
          source: windModel ? { ...got.source, model: windModel } : got.source,
        });
        setReport(fetchedReport);
        setFetchError(null);
      } catch (reason) {
        if (live) {
          setFetchError(describe(reason));
        }
      }
    })();
    return () => {
      live = false;
    };
    // The start, the first mark and the model are the whole input of a reading.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    leg,
    startLatitude,
    startLongitude,
    conditions.startDate,
    conditions.startTime,
    windModel,
  ]);

  const changeConditions = (next: ConditionInputs) => setConditions(next);

  /** Cancel puts back the start the modal was opened with. */
  const restore = (back: ConditionInputs, note: { note: string; source: ConditionsSource } | null) => {
    setConditions(back);
    setFetched(note);
  };

  /** Read the depth grid again, after the crew recorded a box (SCRUM-880). */
  const reloadDepth = () => {
    request<DepthReport>("/api/v1/depth").then(setDepthReport, () => undefined);
  };

  // One start value the tick and the Plan button both read, so they cannot disagree.
  const startSet = conditions.startDate.trim() !== "" && conditions.startTime.trim() !== "";

  return {
    conditions,
    fetched,
    report,
    models,
    windModel,
    depthReport,
    fetchError,
    startSet,
    changeConditions,
    changeModel,
    restore,
    reloadDepth,
  };
}
