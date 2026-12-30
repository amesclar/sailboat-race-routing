// What the chart itself is showing (SCRUM-738, SCRUM-1008): the hour the time bar names, the point
// on screen and the report for both. It needs no plan — a crew that has planned nothing still reads
// what the weather is doing where they are looking — and nothing here feeds the plan's maths.

import { useEffect, useState } from "react";

import { type ConditionsReport, describe, request } from "./api";
import {
  chartReading,
  conditionsWindow,
  readableReport,
  stepHour,
  waveNotice,
} from "./chartConditions";
import { START_CENTRE } from "./mapView";
import { missingDataLine } from "./missingData";
import type { Waypoint } from "./waypoints";

export function useChartReadout({
  shownAt,
  course,
  enabled = true,
}: {
  /** The hour the shell's time bar names; a bare page reads the hour it opened in. */
  shownAt?: string;
  /** The marks on the chart: the first one is the start the readout reads. */
  course: Waypoint[];
  /** False where the hook only exists to watch a second hour (SCRUM-1464): it asks the API nothing. */
  enabled?: boolean;
}) {
  const [openedAt] = useState(() => stepHour(new Date(), 0).toISOString());
  const hour = shownAt ?? openedAt;
  const [centre, setCentre] = useState<[number, number]>(START_CENTRE);
  const [chartAnswer, setChartAnswer] = useState<
    | { at: string; report: ConditionsReport; error: null }
    | { at: string; report: null; error: string }
    | null
  >(null);
  // Bumped by the retry: the same hour and place are asked for once more.
  const [chartTry, setChartTry] = useState(0);
  // Whether that retry is still out, so the readout can say what it is doing (SCRUM-952).
  const [chartTrying, setChartTrying] = useState(false);
  // A drawn course is where the plan starts, so its first mark wins over the centre; the primitives
  // are what the effect depends on, not the mark object the editor rebuilds on every edit.
  const startMark = course[0] ?? null;
  const placeLatitude = startMark?.latitude ?? centre[1];
  const placeLongitude = startMark?.longitude ?? centre[0];
  const placeName = startMark === null ? "Chart centre" : `${startMark.name} (start mark)`;

  useEffect(() => {
    if (!enabled) {
      return;
    }
    const { start, end } = conditionsWindow(hour);
    const query = new URLSearchParams({
      latitude: String(placeLatitude),
      longitude: String(placeLongitude),
      start,
      end,
    });
    let live = true;
    request<ConditionsReport>(`/api/v1/conditions?${query.toString()}`)
      .then((body) => {
        if (!live) {
          return;
        }
        setChartTrying(false);
        const answer = readableReport(body);
        setChartAnswer(
          answer === null
            ? {
                at: hour,
                report: null,
                // A missing series is said in the words the retry uses, so the reason and the
                // control agree about what is being fetched (SCRUM-952).
                error:
                  `${missingDataLine("wind")} No wind or current series came back for ` +
                  "this hour and place; press Retry the wind.",
              }
            : { at: hour, report: answer, error: null },
        );
      })
      .catch((reason: unknown) => {
        // A refusal is named where the values would be: a failed fetch is not an empty sky.
        if (live) {
          setChartTrying(false);
          setChartAnswer({ at: hour, report: null, error: describe(reason) });
        }
      });
    return () => {
      live = false;
    };
  }, [hour, placeLatitude, placeLongitude, chartTry, enabled]);

  // An answer is only shown under the hour it was asked for, so a step change never puts last
  // hour's numbers under this hour's clock while the new fetch is still out.
  const chartNow = enabled && chartAnswer?.at === hour ? chartAnswer.report : null;
  const chartError = enabled && chartAnswer?.at === hour ? chartAnswer.error : null;
  const reading = chartNow === null ? null : chartReading(chartNow, hour);

  const retry = () => {
    setChartTrying(true);
    setChartTry((attempt) => attempt + 1);
  };

  return {
    hour,
    openedAt,
    centre,
    setCentre,
    chartNow,
    chartError,
    reading,
    waveNote: waveNotice(chartNow),
    placeLatitude,
    placeLongitude,
    placeName,
    chartTrying,
    retry,
  };
}
