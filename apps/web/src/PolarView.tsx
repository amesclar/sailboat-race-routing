// The polar panel: which set is in use, where it came from, and what it predicts at one point.
// The provenance is deliberately loud. A generic seed and a parametric estimate are not
// measurements, and the page must never let a predicted speed look like one.

import { type FormEvent, useCallback, useEffect, useState } from "react";

import { describe, putJson, request } from "./api";
import { CONFIDENCE_NOTE, POLAR_DISCLAIMER, POLAR_SOURCE_NOTE } from "./polarCopy";
import { ACCENT_BUTTON, INPUT, LABEL, NOTE, PANEL, PANEL_HEADING } from "./polarStyles";
import { PolarChart, type PolarPoint } from "./PolarChart";
import { PolarImport } from "./PolarImport";
import { type Units, formatSpeed, formatSpeedCompact } from "./units";

// The server's three words, verbatim: `estimated` is the API's value for a parametric fallback,
// and a mismatch here would render an undefined label next to a predicted speed.
export type Confidence = "measured" | "generic" | "estimated";

type Boat = { id: number; name: string; type?: string };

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

function sourceCell(source: string | null | undefined): string {
  return (source ?? "").trim() || "NA";
}

function tableKey(twa: number, tws: number): string {
  return `${twa}|${tws}`;
}

export function PolarView({
  units,
  insideCard = false,
  chosenBoatId,
  hull,
  onPolarImported,
  openFormToken,
  openTableToken,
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
  /** A press of Create a polar in the type form opens the Add polar form on this mount (SCRUM-1366). */
  openFormToken?: number;
  /** A press of Edit polar in the Boat links fold opens the first polar's table (SCRUM-1362). */
  openTableToken?: number;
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
  const [formOpen, setFormOpen] = useState<boolean | null>(() =>
    (openFormToken ?? 0) > 0 ? true : null,
  );
  // Which row has its chart or editable table open (SCRUM-1367). Nothing is drawn until pressed.
  const [chartFor, setChartFor] = useState<number | null>(null);
  const [tableFor, setTableFor] = useState<number | null>(null);
  const [tableDraft, setTableDraft] = useState<Record<string, string>>({});
  const [tableMessage, setTableMessage] = useState<string | null>(null);
  const [savedNote, setSavedNote] = useState<string | null>(null);

  const loadSets = useCallback(async (id: number, select?: number, openFirstTable = false) => {
    const loaded = await request<PolarSet[]>(`/api/v1/boats/${id}/polar-sets`);
    const selected = select ?? loaded[0]?.id ?? null;
    setSets(loaded);
    setSetId(selected);
    setReading(null);
    setChartFor(null);
    setTableFor(null);
    setTableMessage(null);
    if (openFirstTable && loaded.length > 0) {
      const target = loaded.find((candidate) => candidate.id === selected) ?? loaded[0];
      const draft: Record<string, string> = {};
      for (const point of target.points) {
        draft[tableKey(point.twa_deg, point.tws_knots)] = String(point.speed_knots);
      }
      setTableDraft(draft);
      setTableFor(target.id);
    }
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
    await loadSets(first, undefined, (openTableToken ?? 0) > 0);
  }, [chosenBoatId, loadSets, openTableToken]);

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

  const effectiveHull =
    hull ?? boats.find((candidate) => candidate.id === boatId)?.type ?? null;

  const imported = useCallback(
    async (set: PolarSet, fileName?: string) => {
      if (boatId !== null) {
        // The set just imported becomes the one the panel reads, and the form gets out of the way.
        await loadSets(boatId, set.id);
        setFormOpen(false);
        setSavedNote(`${effectiveHull ?? "The boat type"} receives polar ${fileName ?? set.name}`);
      }
      // The card and the page's readiness follow the import without a reload (SCRUM-1211).
      await onPolarImported?.(set.id);
    },
    [boatId, effectiveHull, loadSets, onPolarImported],
  );

  const toggleChart = (candidate: PolarSet) => {
    setSetId(candidate.id);
    setReading(null);
    setChartFor((current) => (current === candidate.id ? null : candidate.id));
  };

  const toggleTable = (candidate: PolarSet) => {
    setSetId(candidate.id);
    if (tableFor === candidate.id) {
      setTableFor(null);
      return;
    }
    const draft: Record<string, string> = {};
    for (const point of candidate.points) {
      draft[tableKey(point.twa_deg, point.tws_knots)] = String(point.speed_knots);
    }
    setTableDraft(draft);
    setTableMessage(null);
    setTableFor(candidate.id);
  };

  const saveTable = (candidate: PolarSet) => {
    void act(async () => {
      const points = candidate.points.map((point) => {
        const typed = tableDraft[tableKey(point.twa_deg, point.tws_knots)];
        const speed = Number(typed);
        return {
          twa_deg: point.twa_deg,
          tws_knots: point.tws_knots,
          speed_knots:
            typed !== undefined && typed.trim() !== "" && Number.isFinite(speed) && speed >= 0
              ? speed
              : point.speed_knots,
        };
      });
      const updated = await putJson<PolarSet>(`/api/v1/polar-sets/${candidate.id}`, { points });
      setSets((current) =>
        current.map((stored) => (stored.id === updated.id ? updated : stored)),
      );
      setTableDraft(
        Object.fromEntries(
          updated.points.map((point) => [
            tableKey(point.twa_deg, point.tws_knots),
            String(point.speed_knots),
          ]),
        ),
      );
      setTableMessage(`Table saved for ${updated.name}.`);
    });
  };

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
          <p className="m-0">{POLAR_SOURCE_NOTE}</p>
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
          {effectiveHull ? `The type ${effectiveHull} has no polar.` : "This boat has no polar set yet."} Load a table
          below, or choose a boat of a type that has one: without a polar no plan can be made.
        </p>
      ) : null}

      {boats.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            className={ACCENT_BUTTON}
            disabled={busy}
            data-testid="show-polar-form"
            aria-expanded={showForm}
            onClick={() => setFormOpen(true)}
          >
            Add polar
          </button>
          <span className="max-w-[60ch] text-sm text-muted" data-testid="polar-ownership-line">
            A polar belongs to the boat type, and a boat reads the polar of its type.
          </span>
        </div>
      ) : null}

      {boats.length > 0 && showForm ? (
        <>
          <PolarImport
            boatId={boatId}
            boatType={effectiveHull}
            units={units}
            disabled={busy}
            onImported={imported}
            onError={(message) => setError(message)}
          />
          <button
            type="button"
            className="cursor-pointer self-start rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted hover:border-accent hover:text-accent"
            data-testid="cancel-polar"
            onClick={() => setFormOpen(false)}
          >
            Cancel
          </button>
        </>
      ) : null}

      {savedNote ? (
        <p className="m-0 text-sm text-good-ink" role="status" data-testid="polar-saved-note">
          {savedNote}
        </p>
      ) : null}

      {/* Every set the boat holds, one row each (SCRUM-1367): the agreed text and the chart and
          table actions. A press on the row chooses the set the plan reads. */}
      {sets.length > 0 ? (
        <ul
          className="m-0 flex list-none flex-col gap-2 p-0"
          aria-label="Polar sets"
          data-testid="polar-sets"
        >
          {sets.map((candidate) => {
            const chosen = candidate.id === setId;
            const chartOpen = chartFor === candidate.id;
            const tableOpen = tableFor === candidate.id;
            const twaList = [...new Set(candidate.points.map((point) => point.twa_deg))].sort(
              (a, b) => a - b,
            );
            const twsList = [...new Set(candidate.points.map((point) => point.tws_knots))].sort(
              (a, b) => a - b,
            );
            const speedAt = (angle: number, wind: number) =>
              candidate.points.find(
                (point) => point.twa_deg === angle && point.tws_knots === wind,
              );
            return (
              <li
                key={candidate.id}
                className={`flex flex-col gap-2 rounded-[0.5rem] border px-3 py-2 ${
                  chosen ? "border-accent bg-chart" : "border-hairline"
                }`}
                data-testid={`polar-row-${candidate.id}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    className="cursor-pointer border-0 bg-transparent p-0 text-left font-[inherit] text-sm font-bold text-ink"
                    aria-pressed={chosen}
                    data-testid={`polar-set-${candidate.id}`}
                    onClick={() => {
                      setSetId(candidate.id);
                      setReading(null);
                    }}
                  >
                    {candidate.name} - {candidate.confidence} - {sourceCell(candidate.source)}
                  </button>
                  <span className="flex flex-wrap items-center gap-2 text-sm">
                    <button
                      type="button"
                      className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                      aria-expanded={chartOpen}
                      data-testid={chosen ? "show-polar-chart" : `view-chart-${candidate.id}`}
                      onClick={() => toggleChart(candidate)}
                    >
                      {chartOpen ? "Hide chart" : "View chart"}
                    </button>
                    <button
                      type="button"
                      className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                      aria-expanded={tableOpen}
                      data-testid={chosen ? "show-polar-table" : `view-table-${candidate.id}`}
                      onClick={() => toggleTable(candidate)}
                    >
                      {tableOpen ? "Hide table" : "View table"}
                    </button>
                  </span>
                </div>

                {chartOpen ? (
                  <div id="polar-chart" className="flex flex-col gap-2">
                    <p className="m-0 text-sm font-bold" data-testid="polar-chart-title">
                      {effectiveHull ?? candidate.name} · {candidate.name}
                    </p>
                    {/* The speed form and its reading sit with the curve they change, at the top of
                        the graph and only while it is open (SCRUM-1236). */}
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
                      points={candidate.points}
                      units={units}
                      selected={
                        reading
                          ? { twa: reading.twa_deg, tws: reading.tws_knots, speed: reading.speed_knots }
                          : undefined
                      }
                    />
                  </div>
                ) : null}

                {tableOpen ? (
                  <div className="flex flex-col gap-2" data-testid={`polar-table-${candidate.id}`}>
                    <div className="max-h-64 overflow-auto rounded-lg border border-hairline bg-chart px-3 py-2">
                      <table
                        className="border-collapse text-left text-xs"
                        data-testid="polar-table"
                      >
                        <tbody>
                          <tr>
                            <td className="px-2 py-0.5 text-muted">TWA \ TWS</td>
                            {twsList.map((wind) => (
                              <td key={wind} className="px-2 py-0.5 font-semibold text-ink">
                                {wind}
                              </td>
                            ))}
                          </tr>
                          {twaList.map((angle) => (
                            <tr key={angle}>
                              <td className="px-2 py-0.5 font-semibold text-ink">{angle}</td>
                              {twsList.map((wind) => {
                                const point = speedAt(angle, wind);
                                const key = tableKey(angle, wind);
                                return (
                                  <td key={wind} className="px-1 py-0.5">
                                    {point ? (
                                      <input
                                        type="number"
                                        min={0}
                                        step="0.1"
                                        className="w-16 rounded border border-hairline bg-sea px-1 py-0.5 font-[inherit] text-xs text-ink"
                                        aria-label={`Speed at ${angle}° and ${wind} kn`}
                                        data-twa={angle}
                                        data-tws={wind}
                                        data-testid={`polar-cell-${angle}-${wind}`}
                                        value={tableDraft[key] ?? String(point.speed_knots)}
                                        onChange={(event) =>
                                          setTableDraft((current) => ({
                                            ...current,
                                            [key]: event.target.value,
                                          }))
                                        }
                                      />
                                    ) : (
                                      <span className="px-1 text-muted">—</span>
                                    )}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="flex flex-wrap items-center gap-3">
                      <button
                        type="button"
                        className={ACCENT_BUTTON}
                        disabled={busy}
                        data-testid="save-polar-table"
                        onClick={() => saveTable(candidate)}
                      >
                        Save the table
                      </button>
                      <span className="text-xs text-muted">
                        Edit any speed, then save. Boats of type {effectiveHull ?? "this type"} read
                        this table.
                      </span>
                    </div>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      ) : null}

      {tableMessage ? (
        <p className="m-0 text-sm text-good-ink" role="status" data-testid="polar-table-message">
          {tableMessage}
        </p>
      ) : null}

      {polar ? (
        <p className="m-0 text-sm text-muted" data-testid="polar-disclaimer">
          {POLAR_DISCLAIMER}
        </p>
      ) : null}
    </section>
  );
}
