// The polar panel: which set is in use, where it came from, and what it predicts at one point.
// The provenance is deliberately loud. A generic seed and a parametric estimate are not
// measurements, and the page must never let a predicted speed look like one.

import { type FormEvent, useCallback, useEffect, useState } from "react";

import { PolarChart, type PolarPoint } from "./PolarChart";
import { PolarImport } from "./PolarImport";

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
};

type Reading = {
  speed_knots: number;
  twa_deg: number;
  tws_knots: number;
  outside_range: boolean;
  confidence: Confidence;
  source: string;
};

/** How a confidence level reads next to a number. Only one of them is a measurement. */
const CONFIDENCE_NOTE: Record<Confidence, string> = {
  measured: "measured",
  generic: "generic seed — not verified",
  estimated: "estimate — not verified",
};

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(`${init?.method ?? "GET"} ${url} answered ${response.status}`);
  }
  return (await response.json()) as T;
}

function describe(reason: unknown): string {
  return reason instanceof Error ? reason.message : String(reason);
}

export function PolarView() {
  const [boats, setBoats] = useState<Boat[]>([]);
  const [boatId, setBoatId] = useState<number | null>(null);
  const [sets, setSets] = useState<PolarSet[]>([]);
  const [setId, setSetId] = useState<number | null>(null);
  const [twa, setTwa] = useState("90");
  const [tws, setTws] = useState("12");
  const [reading, setReading] = useState<Reading | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadSets = useCallback(async (id: number, select?: number) => {
    const loaded = await request<PolarSet[]>(`/api/v1/boats/${id}/polar-sets`);
    setSets(loaded);
    setSetId(select ?? loaded[0]?.id ?? null);
    setReading(null);
  }, []);

  const loadBoats = useCallback(async () => {
    const loaded = await request<Boat[]>("/api/v1/boats");
    setBoats(loaded);
    const first = loaded[0]?.id ?? null;
    setBoatId(first);
    if (first === null) {
      setSets([]);
      setSetId(null);
      return;
    }
    await loadSets(first);
  }, [loadSets]);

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

  const seed = () =>
    act(async () => {
      if (boatId === null) {
        return;
      }
      await request<PolarSet>(`/api/v1/boats/${boatId}/polar-sets/seed`, { method: "POST" });
      await loadSets(boatId);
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
        await loadSets(boatId, set.id);
      }
    },
    [boatId, loadSets],
  );

  const polar = sets.find((candidate) => candidate.id === setId) ?? null;

  return (
    <section className="polar-panel" aria-label="Boat polar">
      <h2>Boat polar</h2>
      <p className="polar-note">
        The curve the routing will read. A generic seed or an estimate is a starting point, not a
        measurement — the label travels with every speed taken from it.
      </p>

      {error ? (
        <p className="polar-error" role="alert">
          {error}
        </p>
      ) : null}

      {boats.length === 0 ? (
        <button type="button" onClick={createBoat} disabled={busy} data-testid="create-boat">
          Create the J/120 boat
        </button>
      ) : null}

      {boats.length > 0 && sets.length === 0 ? (
        <button type="button" onClick={seed} disabled={busy} data-testid="seed-polar">
          Seed the J/120 polar
        </button>
      ) : null}

      {boats.length > 0 ? (
        <PolarImport
          boatId={boatId}
          disabled={busy}
          onImported={imported}
          onError={(message) => setError(message)}
        />
      ) : null}

      {sets.length > 1 ? (
        <label className="polar-pick">
          Polar set
          <select
            value={setId ?? ""}
            onChange={(event) => {
              setSetId(Number(event.target.value));
              setReading(null);
            }}
          >
            {sets.map((candidate) => (
              <option key={candidate.id} value={candidate.id}>
                {candidate.name}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      {polar ? (
        <>
          <p className="polar-provenance" data-testid="polar-provenance">
            <span className="polar-badge" data-testid="polar-confidence">
              {CONFIDENCE_NOTE[polar.confidence]}
            </span>{" "}
            · {polar.name} · source: {polar.source}
          </p>

          <PolarChart
            points={polar.points}
            selected={
              reading
                ? { twa: reading.twa_deg, tws: reading.tws_knots, speed: reading.speed_knots }
                : undefined
            }
          />

          <form className="polar-query" onSubmit={measure}>
            <label>
              TWA, °
              <input
                type="number"
                min={0}
                max={180}
                value={twa}
                onChange={(event) => setTwa(event.target.value)}
              />
            </label>
            <label>
              TWS, kn
              <input
                type="number"
                min={1}
                step="0.5"
                value={tws}
                onChange={(event) => setTws(event.target.value)}
              />
            </label>
            <button type="submit" disabled={busy}>
              Predict speed
            </button>
          </form>

          {reading ? (
            <p className="polar-speed" data-testid="polar-speed">
              {reading.speed_knots.toFixed(2)} kn at {reading.twa_deg}° / {reading.tws_knots} kn —{" "}
              <span data-testid="polar-speed-confidence">
                {CONFIDENCE_NOTE[reading.confidence]}
              </span>
              {reading.outside_range ? " — outside the table's range" : ""}
            </p>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
