import { expect, test, type APIRequestContext, type APIResponse } from "@playwright/test";

/**
 * SCRUM-1363 through the API, as the manual key SCRUM-1442 checks it (SCRUM-1478): a boat type
 * starts from an existing polar table, a type may have none, a file and a polar are refused
 * together, an edit assigns another polar, and a table's speeds can be replaced. The suite owns
 * the API and its throwaway database, so no boat a person made is touched.
 */
const API = "/api/v1";

const POINTS = [
  { twa_deg: 30, tws_knots: 6, speed_knots: 3 },
  { twa_deg: 30, tws_knots: 10, speed_knots: 4 },
  { twa_deg: 90, tws_knots: 6, speed_knots: 5 },
  { twa_deg: 90, tws_knots: 10, speed_knots: 6.5 },
];

const EDITED = [
  { twa_deg: 30, tws_knots: 6, speed_knots: 3.2 },
  { twa_deg: 30, tws_knots: 10, speed_knots: 4.2 },
  { twa_deg: 90, tws_knots: 6, speed_knots: 5.2 },
  { twa_deg: 90, tws_knots: 10, speed_knots: 6.7 },
];

/** A name no other run used, so a leftover row cannot be mistaken for this run's. */
function runName(what: string): string {
  return `e2e ${what} ${Date.now().toString(36)}`;
}

async function checked(response: APIResponse, what: string): Promise<APIResponse> {
  if (!response.ok()) {
    throw new Error(`${what} failed: ${response.status()} ${await response.text()}`);
  }
  return response;
}

async function addType(
  request: APIRequestContext,
  body: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  return (
    await checked(await request.post(`${API}/boat-types`, { data: body }), "adding the boat type")
  ).json();
}

async function addPolar(
  request: APIRequestContext,
  name: string,
): Promise<{ id: number; boat_type_id: number; name: string }> {
  const owner = await addType(request, { name: `${name.slice(0, 30)} owner` });
  const polar = await checked(
    await request.post(`${API}/boat-types/${String(owner.id)}/polar-sets/import`, {
      data: {
        name,
        format: "csv",
        data: "TWA,6,10\n30,3.0,4.0\n90,5.0,6.5\n",
        source: "certificate.csv",
        confidence: "measured",
      },
    }),
    "importing the polar table",
  );
  return await polar.json();
}

async function addBoat(
  request: APIRequestContext,
  name: string,
  boatTypeId: number,
): Promise<{ id: number }> {
  return (
    await checked(
      await request.post(`${API}/boats`, { data: { name, boat_type_id: boatTypeId } }),
      "adding the boat",
    )
  ).json();
}

test.describe("boat-type polar tables", () => {
  let boats: { request: APIRequestContext; id: number }[] = [];

  test.afterEach(async () => {
    for (const boat of boats) {
      await boat.request.delete(`${API}/boats/${boat.id}`);
    }
    boats = [];
  });

  const boatOf = async (
    request: APIRequestContext,
    name: string,
    boatTypeId: number,
  ): Promise<{ id: number }> => {
    const boat = await addBoat(request, name, boatTypeId);
    boats.push({ request, id: boat.id });
    return boat;
  };

  test("a type starts from an existing polar and the type that held it loses it (SCRUM-1363)", async ({
    request,
  }) => {
    const polar = await addPolar(request, runName("measured table"));
    const name = runName("Express 37");

    const hull = await addType(request, {
      name,
      loa_m: 11.28,
      polar_set_id: polar.id,
      source: "picked from the list",
    });

    expect(hull.polar_set_id).toBe(polar.id);
    expect(hull.polar_name).toBe(polar.name);
    const listed = new Map<number, { polar_set_id: number | null }>(
      ((await (await request.get(`${API}/boat-types`)).json()) as {
        id: number;
        polar_set_id: number | null;
      }[]).map((entry) => [entry.id, entry]),
    );
    expect(listed.get(Number(hull.id))?.polar_set_id).toBe(polar.id);
    expect(listed.get(polar.boat_type_id)?.polar_set_id).toBeNull();
    const boat = await boatOf(request, runName("boat"), Number(hull.id));
    const sets = await (await request.get(`${API}/boats/${boat.id}/polar-sets`)).json();
    expect(sets.map((row: { id: number }) => row.id)).toEqual([polar.id]);
  });

  test("a type with no polar is allowed (SCRUM-1363)", async ({ request }) => {
    const hull = await addType(request, { name: runName("No table yet") });

    expect(hull.polar_set_id).toBeNull();
    expect(hull.polar_name).toBeNull();
  });

  test("both a file and a polar are refused and no type is made (SCRUM-1363)", async ({
    request,
  }) => {
    const polar = await addPolar(request, runName("measured table"));
    const both = runName("Both 40");
    const unknown = runName("Broken 30");

    const withFile = await request.post(`${API}/boat-types`, {
      data: {
        name: both,
        data: "TWA,6\n30,3.0\n",
        polar_set_id: polar.id,
      },
    });
    const withUnknown = await request.post(`${API}/boat-types`, {
      data: { name: unknown, polar_set_id: 999999 },
    });

    expect(withFile.status()).toBe(422);
    expect(withUnknown.status()).toBe(422);
    const names = ((await (await request.get(`${API}/boat-types`)).json()) as { name: string }[]).map(
      (entry) => entry.name,
    );
    expect(names).not.toContain(both);
    expect(names).not.toContain(unknown);
  });

  test("an edit assigns another polar and reads its speeds (SCRUM-1363)", async ({
    request,
  }) => {
    const first = await addPolar(request, runName("first table"));
    const second = await addPolar(request, runName("second table"));
    const name = runName("Express 37");
    const hull = await addType(request, { name, polar_set_id: first.id });
    const boat = await boatOf(request, runName("boat"), Number(hull.id));

    const edited = await request.put(`${API}/boat-types/${String(hull.id)}`, {
      data: { name, polar_set_id: second.id },
    });

    expect(edited.status()).toBe(200);
    expect((await edited.json()).polar_set_id).toBe(second.id);
    const sets = await (await request.get(`${API}/boats/${boat.id}/polar-sets`)).json();
    expect(sets.map((row: { id: number }) => row.id)).toEqual([second.id]);
    const speed = await request.get(
      `${API}/boats/${boat.id}/polar-sets/${second.id}/speed?twa=90&tws=10`,
    );
    expect(speed.status()).toBe(200);
    expect((await speed.json()).speed_knots).toBe(6.5);
    const refused = await request.put(`${API}/boat-types/${String(hull.id)}`, {
      data: { name, polar_set_id: 999999 },
    });
    expect(refused.status()).toBe(422);
    const after = new Map<number, { polar_set_id: number | null }>(
      ((await (await request.get(`${API}/boat-types`)).json()) as {
        id: number;
        polar_set_id: number | null;
      }[]).map((entry) => [entry.id, entry]),
    );
    expect(after.get(Number(hull.id))?.polar_set_id).toBe(second.id);
  });

  test("a table's speeds can be replaced (SCRUM-1363)", async ({ request }) => {
    const polar = await addPolar(request, runName("editable table"));
    const boat = await boatOf(request, runName("boat"), polar.boat_type_id);

    const before = await request.get(`${API}/boats/${boat.id}/polar-sets`);
    expect(((await before.json()) as { version: number }[])[0].version).toBe(1);

    const edited = await request.put(`${API}/polar-sets/${polar.id}`, { data: { points: EDITED } });

    expect(edited.status()).toBe(200);
    expect((await edited.json()).version).toBe(2);
    const speed = await request.get(
      `${API}/boats/${boat.id}/polar-sets/${polar.id}/speed?twa=30&tws=6`,
    );
    expect((await speed.json()).speed_knots).toBe(3.2);
    // A gap and a repeated cell are refused with 400; an unknown polar is not found.
    const gap = [EDITED[0], EDITED[1], EDITED[3]];
    expect((await request.put(`${API}/polar-sets/${polar.id}`, { data: { points: gap } })).status()).toBe(400);
    const repeated = await request.put(`${API}/polar-sets/${polar.id}`, {
      data: { points: [EDITED[0], EDITED[0]] },
    });
    expect(repeated.status()).toBe(400);
    expect((await request.put(`${API}/polar-sets/999999`, { data: { points: POINTS } })).status()).toBe(404);
    // The refusals left the stored table as the edit set it.
    const stored = await (await request.get(`${API}/boat-types/${polar.boat_type_id}/polar-sets`)).json();
    const points = (stored as { points: { twa_deg: number; tws_knots: number; speed_knots: number }[] }[])[0]
      .points;
    expect(points).toHaveLength(EDITED.length);
    expect(points.find((point) => point.twa_deg === 30 && point.tws_knots === 6)?.speed_knots).toBe(
      3.2,
    );
  });
});
