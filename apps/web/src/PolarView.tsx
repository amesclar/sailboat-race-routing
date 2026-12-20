// The polar panel: which set is in use, where it came from, and what it predicts at one point.
// The provenance is deliberately loud. A generic seed and a parametric estimate are not
// measurements, and the page must never let a predicted speed look like one.

import { type FormEvent, useCallback, useEffect, useState } from "react";

import { describe, request } from "./api";
import { ORC_SEARCH_URL } from "./boats";
import {
  CONFIDENCE_NOTE,
  POLAR_DISCLAIMER,
  POLAR_SOURCE_NOTE,
  loadedNote,
  sourceNote,
} from "./polarCopy";
import { ACCENT_BUTTON, INPUT, LABEL, NOTE, PANEL, PANEL_HEADING } from "./polarStyles";
import { PolarChart, type PolarPoint } from "./PolarChart";
import { PolarImport, SampleDownload } from "./PolarImport";
import { type Units, formatSpeed, formatSpeedCompact } from "./units";

// The server's three words, verbatim: `estimated` is the API's value for a parametric fallback,
// and a mismatch here would render an undefined label next to a predicted speed.
export type Confidence = "measured" | "generic" | "estimated";

type Boat = { id: number; name: string };

export type PolarSet = {
  id: number;
  name: string;
  source: string;
  confidence: Confidence;
  points: PolarPoint[];
  /** The day the table was loaded, as the API returns it (SCRUM-1040). */
  imported_at?: string;
};

type Reading = {
  speed_knots: number;
  twa_deg: number;
  tws_knots: number;
  outside_range: boolean;
  confidence: Confidence;
  source: string;
};


export function PolarView({
  units,
  insideCard = false,
  chosenBoatId,
  hull,
  onPolarImported,
}: {
  units: Units;
  /**
   * Drawn inside the boat card (SCRUM-955): no card of its own, a smaller heading, and the sets,
   * the i and the import form directly under the boat they belong to.
   */
  insideCard?: boolean;
  /**
   * The boat the card follows (SCRUM-1015): the one chosen in the boat card. Left out, the card
   * reads the first boat, which is what a page with no boat choice shows.
   */
  chosenBoatId?: number | null;
  /** The chosen boat's hull, which titles the chart (SCRUM-1015). */
  hull?: string | null;
  /**
   * Told the id of the table just imported (SCRUM-1211): the boat card and the page's readiness
   * read the boat and its polars from their own state, so they must load them again.
   */
  onPolarImported?: (setId: number) => void | Promise<void>;
}) {
  const [boats, setBoats] = useState<Boat[]>([]);
  const [boatId, setBoatId] = useState<number | null>(null);
  const [sets, setSets] = useState<PolarSet[]>([]);
  const [setId, setSetId] = useState<number | null>(null);
  const [twa, setTwa] = useState("90");
  const [tws, setTws] = useState("12");
  const [reading, setReading] = useState<Reading | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Whether the **i** note beside the heading is open (SCRUM-942). Closed on arrival: the panel
  // already says the curve is a starting point, and the note is the longer answer for a press.
  const [noteOpen, setNoteOpen] = useState(false);
  // Whether the import form is on screen (SCRUM-674). `null` follows the boat: a boat with no set
  // opens with the form, one that has a set starts with it closed, and Add polar or Cancel says
  // which way from then on.
  const [formOpen, setFormOpen] = useState<boolean | null>(null);
  // Whether the curve is on screen (SCRUM-964). Closed on arrival: the card is short until the
  // crew asks for the picture, which is redrawn from the table it is showing.
  const [chartOpen, setChartOpen] = useState(false);

  const loadSets = useCallback(async (id: number, select?: number) => {
    const loaded = await request<PolarSet[]>(`/api/v1/boats/${id}/polar-sets`);
    setSets(loaded);
    setSetId(select ?? loaded[0]?.id ?? null);
    setReading(null);
    setChartOpen(false);
  }, []);

  const loadBoats = useCallback(async () => {
    const loaded = await request<Boat[]>("/api/v1/boats");
    setBoats(loaded);
    // The chosen boat when the card is told one, the first boat otherwise (SCRUM-1015).
    const first = chosenBoatId ?? loaded[0]?.id ?? null;
    setBoatId(first);
    if (first === null) {
      setSets([]);
      setSetId(null);
      return;
    }
    await loadSets(first);
  }, [chosenBoatId, loadSets]);

  useEffect(() => {
    // Every state write below happens after an await, so the first render is never cascaded into.
    let active = true;
    void (async () => {
      try {
        await loadBoats();
      } catch (reason) {
        if (active) {
          setError(describe(reason));
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [loadBoats]);

  const act = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  }, []);

  const createBoat = () =>
    act(async () => {
      await request<Boat>("/api/v1/boats", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13 }),
      });
      await loadBoats();
    });

  const measure = (event: FormEvent) => {
    event.preventDefault();
    void act(async () => {
      if (boatId === null || setId === null) {
        return;
      }
      const query = `twa=${encodeURIComponent(twa)}&tws=${encodeURIComponent(tws)}`;
      const answer = await request<Reading>(
        `/api/v1/boats/${boatId}/polar-sets/${setId}/speed?${query}`,
      );
      setReading(answer);
    });
  };

  const imported = useCallback(
    async (set: PolarSet) => {
      if (boatId !== null) {
        // The set just imported becomes the one the panel reads, and the form gets out of the way.
        await loadSets(boatId, set.id);
        setFormOpen(false);
      }
      // The card and the page's readiness follow the import without a reload (SCRUM-1211).
      await onPolarImported?.(set.id);
    },
    [boatId, loadSets, onPolarImported],
  );

  const polar = sets.find((candidate) => candidate.id === setId) ?? null;
  const showForm = formOpen ?? sets.length === 0;

  // Inside the boat card the polar is a part of that card, not a second panel: a rule above it,
  // a smaller heading, and no border or background of its own (SCRUM-955).
  const panelClass = insideCard ? "flex flex-col gap-3 border-t border-hairline pt-3" : PANEL;
  const headingClass = insideCard ? "m-0 text-lg font-bold" : PANEL_HEADING;
  const Heading = insideCard ? "h3" : "h2";

  return (
    <section
      className={panelClass}
      aria-label={insideCard ? "Polar sets" : "Boat polar"}
      role={insideCard ? "group" : undefined}
    >
      <div className="flex items-center gap-2">
        <Heading className={headingClass}>{insideCard ? "Polar sets" : "Boat polar"}</Heading>
        {/* The source of a saved table, one press away and beside the boat it belongs to. */}
        <button
          type="button"
          className="flex h-5 w-5 cursor-pointer items-center justify-center rounded-full border border-hairline bg-transparent p-0 font-[inherit] text-xs font-bold text-muted hover:border-accent hover:text-accent"
          aria-label="Where the polar data come from"
          aria-expanded={noteOpen}
          aria-controls="polar-source-note"
          data-testid="polar-info"
          onClick={() => setNoteOpen((open) => !open)}
        >
          i
        </button>
      </div>
      <p className={NOTE}>
        The curve the routing will read. A generic seed or an estimate is a starting point, not a
        measurement — the label travels with every speed taken from it.
      </p>

      {noteOpen ? (
        <div
          id="polar-source-note"
          className="flex flex-col gap-1 rounded-lg border border-hairline bg-sea px-3 py-2 text-sm text-muted"
          data-testid="polar-source-note"
        >
          <p className="m-0">
            {POLAR_SOURCE_NOTE.upload}{" "}
            <a href={ORC_SEARCH_URL} target="_blank" rel="noreferrer" className="text-accent">
              ORC Sailor Services
            </a>
            . {POLAR_SOURCE_NOTE.phrf}
          </p>
        </div>
      ) : null}

      {error ? (
        <p
          className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink"
          role="alert"
        >
          {error}
        </p>
      ) : null}

      {boats.length === 0 ? (
        <button
          type="button"
          className={ACCENT_BUTTON}
          onClick={createBoat}
          disabled={busy}
          data-testid="create-boat"
        >
          Create the J/120 boat
        </button>
      ) : null}

      {/* A type with no table: the panel says what is missing and names both ways out, because a
          plan needs a polar and none ships for this hull (SCRUM-943, SCRUM-1041). No curve is
          drawn: the upload below is the only way in, and a stand-in would read as data. */}
      {boats.length > 0 && sets.length === 0 ? (
        <p className="m-0 text-sm text-warn-ink" data-testid="polar-missing" role="status">
          {hull ? `The type ${hull} has no polar.` : "This boat has no polar set yet."} Load a table
          below, or choose a boat of a type that has one: without a polar no plan can be made.
        </p>
      ) : null}

      {/* Every set the boat holds, one row each (SCRUM-674): the name, what to think of it and
          where it came from, with a click choosing the one the chart and the plan read. */}
      {sets.length > 0 ? (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Polar sets" data-testid="polar-sets">
          {sets.map((candidate) => {
            const chosen = candidate.id === setId;
            return (
              <li key={candidate.id}>
                <button
                  type="button"
                  className={`flex w-full cursor-pointer flex-col items-start gap-[0.15rem] rounded-[0.5rem] border px-3 py-2 text-left font-[inherit] ${
                    chosen
                      ? "border-accent bg-chart"
                      : "border-hairline bg-transparent hover:border-accent"
                  }`}
                  aria-pressed={chosen}
                  data-testid={`polar-set-${candidate.id}`}
                  onClick={() => {
                    setSetId(candidate.id);
                    setReading(null);
                    setChartOpen(false);
                  }}
                >
                  <span className="text-sm font-bold text-ink">{candidate.name}</span>
                  <span className="text-xs text-muted">
                    {CONFIDENCE_NOTE[candidate.confidence]} · source: {sourceNote(candidate.source)}
                    {loadedNote(candidate.imported_at)}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}

      {/* The sample is offered whether the form is open or closed (SCRUM-1013): a crew that has no
          table of its own needs it before it can fill the form in. */}
      {boats.length > 0 ? <SampleDownload /> : null}

      {boats.length > 0 && showForm ? (
        <>
          <PolarImport
            boatId={boatId}
            disabled={busy}
            onImported={imported}
            onError={(message) => setError(message)}
          />
          {/* A boat with no set opens with the form, so Cancel has nothing to hide it to. */}
          {sets.length > 0 ? (
            <button
              type="button"
              className="cursor-pointer self-start rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted hover:border-accent hover:text-accent"
              data-testid="cancel-polar"
              onClick={() => setFormOpen(false)}
            >
              Cancel
            </button>
          ) : null}
        </>
      ) : null}

      {boats.length > 0 && !showForm ? (
        <button
          type="button"
          className={ACCENT_BUTTON}
          disabled={busy}
          data-testid="show-polar-form"
          onClick={() => setFormOpen(true)}
        >
          Add polar
        </button>
      ) : null}

      {polar ? (
        <>
          {/* The confidence badge is gone (SCRUM-1042): nobody certifies the numbers, measured or
              not, so the sentence below the chart says what they are worth. */}
          <p className="m-0 text-sm text-muted" data-testid="polar-provenance">
            {polar.name} · source: {sourceNote(polar.source)}
            {loadedNote(polar.imported_at)}
            {hull ? ` · type: ${hull}` : ""}
          </p>

          {/* The curve is a picture of the table below, not the table itself: it is drawn on a
              press, and the press says which table it is for (SCRUM-964). */}
          <button
            type="button"
            className={`${ACCENT_BUTTON} self-start`}
            aria-expanded={chartOpen}
            aria-controls="polar-chart"
            aria-label={`${chartOpen ? "Hide" : "Show"} polar chart for ${polar.name}`}
            data-testid="show-polar-chart"
            onClick={() => setChartOpen((open) => !open)}
          >
            {chartOpen ? "Hide polar chart" : "Show polar chart"}
          </button>

          {chartOpen ? (
            <div id="polar-chart" className="flex flex-col gap-2">
              {/* The title names the hull the curve belongs to, so a crew reading two hulls in turn
                  can tell which table is on screen (SCRUM-1015). */}
              <p className="m-0 text-sm font-bold" data-testid="polar-chart-title">
                {hull ?? polar.name} · {polar.name}
              </p>
              {/* The speed form and its reading sit with the curve they change, at the top of the
                  graph and only while it is open (SCRUM-1236). */}
              <form className="flex flex-wrap items-end gap-3" onSubmit={measure}>
                <label className={LABEL}>
                  TWA, °
                  <input
                    type="number"
                    className={INPUT}
                    min={0}
                    max={180}
                    value={twa}
                    onChange={(event) => setTwa(event.target.value)}
                  />
                </label>
                <label className={LABEL}>
                  TWS, kn
                  <input
                    type="number"
                    className={INPUT}
                    min={1}
                    step="0.5"
                    value={tws}
                    onChange={(event) => setTws(event.target.value)}
                  />
                </label>
                <button type="submit" className={ACCENT_BUTTON} disabled={busy}>
                  Predict speed
                </button>
              </form>
              {reading ? (
                <p className="m-0 tabular-nums" data-testid="polar-speed">
                  {formatSpeed(reading.speed_knots, units.speed)} at {reading.twa_deg}° /{" "}
                  {formatSpeedCompact(reading.tws_knots, units.speed)} —{" "}
                  <span data-testid="polar-speed-confidence">
                    {CONFIDENCE_NOTE[reading.confidence]}
                  </span>
                  {reading.outside_range ? " — outside the table's range" : ""}
                </p>
              ) : null}
              <PolarChart
                points={polar.points}
                units={units}
                selected={
                  reading
                    ? { twa: reading.twa_deg, tws: reading.tws_knots, speed: reading.speed_knots }
                    : undefined
                }
              />
            </div>
          ) : null}

          <p className="m-0 text-sm text-muted" data-testid="polar-disclaimer">
            {POLAR_DISCLAIMER}
          </p>
        </>
      ) : null}
    </section>
  );
}
