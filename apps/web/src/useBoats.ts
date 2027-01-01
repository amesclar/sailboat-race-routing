// The boat and its polar table (SCRUM-1008): the boats list, the one the plan uses, its polar sets,
// the hull list the form offers, and the edit, delete and filter controls of the Boat card.
//
// The page owns neither of these values by itself: the plan reads `boatId` and `polarId`, and the
// card draws everything else. The hooks reports a change of boat through `onBoatChosen`, because a
// plan belongs to the boat it was made for and another boat starts from nothing.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  type Boat,
  type BoatType,
  type PolarSet,
  describe,
  patchJson,
  postJson,
  putJson,
  remove,
  request,
} from "./api";
import { boatLabels, boatType, classFirst } from "./boats";
import { type Units, convertLength, lengthInMetres, lengthValue } from "./units";
import type { Act } from "./useAct";

/** The boat form's fields: the boat type, the name, its dimensions, tuning and crew values. */
export type BoatForm = {
  /** The stored boat type the boat links to (SCRUM-1206); its dimensions live there. */
  boatTypeId: number | null;
  name: string;
  /** The selected type's dimensions, in the page's units (SCRUM-1365). */
  loa: string;
  beam: string;
  draft: string;
  /** The boat's tuning and crew values (SCRUM-1206, SCRUM-1365). */
  adjustment: string;
  sailChange: string;
  tackGybe: string;
  /** The sails the boat carries, comma separated. Empty keeps the boat's own list. */
  sails: string;
};

/** A class name with case and spacing folded, so a seeded stored row matches its class. */
function foldedName(name: string): string {
  return name.trim().replace(/\s+/g, " ").toLowerCase();
}

const DEFAULT_BOAT: BoatForm = {
  boatTypeId: null,
  name: "J/120",
  loa: "",
  beam: "",
  draft: "",
  adjustment: "1.00",
  sailChange: "90",
  tackGybe: "15",
  sails: "",
};

/** A stored type's dimensions as the boat form reads them, or blank when the type has none. */
function dimensionsOf(type: BoatType | undefined, units: Units): Pick<BoatForm, "loa" | "beam" | "draft"> {
  const field = (metres: number | null | undefined, unit: Units["length"]) =>
    metres === null || metres === undefined ? "" : lengthValue(metres, unit).toFixed(2);
  return {
    loa: field(type?.loa_m, units.length),
    beam: field(type?.beam_m, units.length),
    draft: field(type?.draft_m, units.depth),
  };
}

/** A typed dimension in metres for the API; blank or not positive reads as no measurement. */
function typedMetres(text: string, unit: Units["length"]): number | null {
  const value = Number(text.trim());
  if (text.trim() === "" || !Number.isFinite(value) || value <= 0) {
    return null;
  }
  return lengthInMetres(value, unit);
}

const DEFAULT_CLASS = "J/120";

export function useBoats({
  units,
  act,
  onError,
  onPlanCleared,
  onBoatChosen,
}: {
  /** The unit the form is typed in. */
  units: Units;
  act: Act;
  /** Report a refusal the page shows in its own banner. */
  onError: (message: string) => void;
  /** The plan no longer fits: all boats are gone. */
  onPlanCleared: () => void;
  /** A boat was chosen: the plan belongs to the old boat, so the panel says the inputs changed. */
  onBoatChosen: () => void;
}) {
  const [boats, setBoats] = useState<Boat[]>([]);
  const [boatId, setBoatId] = useState<number | null>(null);
  // Whether the Add boat button has opened the form beside the list.
  const [addingBoat, setAddingBoat] = useState(false);
  // Whether the open form edits the chosen boat rather than making a new one (SCRUM-966).
  const [editingBoat, setEditingBoat] = useState(false);
  // Whether the delete question is on screen: a boat is not removed on one press.
  const [deletingBoat, setDeletingBoat] = useState(false);
  // The hulls a crew added, beside the three this build compiles in (SCRUM-951).
  const [boatTypes, setBoatTypes] = useState<BoatType[]>([]);
  const [addingType, setAddingType] = useState(false);
  const [polars, setPolars] = useState<PolarSet[]>([]);
  const [polarId, setPolarId] = useState<number | null>(null);
  // The text that narrows the boat list while the crew types (SCRUM-892, note 7); the field is one
  // type-ahead field that shows the chosen boat when no filter is typed (SCRUM-1311).
  const [boatFilter, setBoatFilter] = useState("");
  const [boatForm, setBoatForm] = useState<BoatForm>(() => ({ ...DEFAULT_BOAT }));

  // A unit change converts the lengths typed in the boat form: the labels follow the settings,
  // and so must the numbers beside them (SCRUM-1231, SCRUM-1449).
  const lastUnits = useRef(units);
  useEffect(() => {
    const before = lastUnits.current;
    lastUnits.current = units;
    if (before.length === units.length && before.depth === units.depth) {
      return;
    }
    setBoatForm((form) => ({
      ...form,
      loa: convertLength(form.loa, before.length, units.length),
      beam: convertLength(form.beam, before.length, units.length),
      draft: convertLength(form.draft, before.depth, units.depth),
    }));
  }, [units]);

  const loadPolars = useCallback(async (id: number) => {
    const loaded = await request<PolarSet[]>(`/api/v1/boats/${id}/polar-sets`);
    setPolars(loaded);
    setPolarId(loaded[0]?.id ?? null);
  }, []);

  /**
   * Take the boats, the hulls and the race's legs the page read on mount (SCRUM-1008).
   *
   * The three requests are sent together by the page, so the store's first boat becomes the boat
   * the page plans with and its polar sets load at once.
   */
  const adopt = useCallback(
    async (loadedBoats: Boat[], loadedTypes: BoatType[]) => {
      setBoatTypes(loadedTypes);
      // The form's Class starts on the seeded class type when there is one (SCRUM-1206).
      const seeded = loadedTypes.find((stored) => foldedName(stored.name) === foldedName(DEFAULT_CLASS));
      if (seeded !== undefined) {
        setBoatForm((form) =>
          form.boatTypeId === null
            ? { ...form, boatTypeId: seeded.id, ...dimensionsOf(seeded, units) }
            : form,
        );
      }
      // The class boat leads the list, so it is the boat the page opens on.
      const ordered = classFirst(loadedBoats);
      setBoats(ordered);
      const first = ordered[0]?.id ?? null;
      setBoatId(first);
      if (first !== null) {
        await loadPolars(first);
      }
    },
    [loadPolars, units],
  );

  /** A type the crew saved joins the list, or replaces the edited row, and the form follows it. */
  const typeAdded = (saved: BoatType) => {
    const known = boatTypes.some((candidate) => candidate.id === saved.id);
    setBoatTypes((current) =>
      known
        ? current.map((candidate) => (candidate.id === saved.id ? saved : candidate))
        : [...current, saved],
    );
    if (!known) {
      // The new type becomes the form's Type: the boat links to it by id (SCRUM-1206).
      setBoatForm((form) => ({ ...form, boatTypeId: saved.id, ...dimensionsOf(saved, units) }));
    } else {
      // An edited type's dimensions update a boat form that already points at it (SCRUM-1365).
      setBoatForm((form) =>
        form.boatTypeId === saved.id ? { ...form, ...dimensionsOf(saved, units) } : form,
      );
    }
    setAddingType(false);
  };

  /** A Type picked in the boat form brings its stored dimensions into the fields (SCRUM-1365). */
  const chooseBoatType = (id: number) => {
    const chosenType = boatTypes.find((stored) => stored.id === id);
    setBoatForm((form) => ({
      ...form,
      boatTypeId: id,
      ...(chosenType === undefined ? {} : dimensionsOf(chosenType, units)),
    }));
  };

  // The rows' names, with the saved date on two that would otherwise read the same (SCRUM-966).
  const boatNames = useMemo(
    () => new Map(boats.map((candidate, index) => [candidate.id, boatLabels(boats)[index]])),
    [boats],
  );
  // The other boats that read the chosen boat's table: the hull's table is one table (SCRUM-973).
  const chosenBoat = boats.find((candidate) => candidate.id === boatId) ?? null;
  const sameTableBoats =
    chosenBoat === null
      ? []
      : boats
          .filter(
            (candidate) =>
              candidate.id !== chosenBoat.id && boatType(candidate) === boatType(chosenBoat),
          )
          .map((candidate) => candidate.name);
  const polar = polars.find((candidate) => candidate.id === polarId) ?? null;

  /**
   * The Class list: the three compiled hulls, then every hull a crew added (SCRUM-951).
   * The seeded class tables are stored rows for the same three hulls, so they do not repeat them
   * (SCRUM-1230).
   */
  const classChoices: {
    type: string;
    loa: string | null;
    beam: string | null;
    draft: string | null;
  }[] = useMemo(
    () =>
      boatTypes.map((stored) => ({
        type: stored.name,
        loa: stored.loa_m === null ? null : lengthValue(stored.loa_m, units.length).toFixed(2),
        beam: stored.beam_m === null ? null : lengthValue(stored.beam_m, units.length).toFixed(2),
        draft: stored.draft_m === null ? null : lengthValue(stored.draft_m, units.depth).toFixed(2),
      })),
    [boatTypes, units],
  );

  /**
   * The form's fields as the request's body (SCRUM-1011, SCRUM-1206, SCRUM-1365). An empty sail
   * field sends no inventory at all, so a new boat keeps the default sails and an edit keeps the
   * ones the boat already has. The sail-change margin is not in the form and stays out of the body.
   */
  const boatBody = () => {
    const sails = boatForm.sails
      .split(",")
      .map((name) => name.trim())
      .filter((name) => name !== "");
    return {
      // The boat links to its stored type by id; dimensions live on the type only (SCRUM-1206).
      boat_type_id: boatForm.boatTypeId ?? 0,
      name: boatForm.name.trim() || DEFAULT_BOAT.name,
      adjustment_factor: Number(boatForm.adjustment),
      sail_change_penalty_seconds: Math.round(Number(boatForm.sailChange)),
      tack_gybe_penalty_seconds: Math.round(Number(boatForm.tackGybe)),
      ...(sails.length > 0 ? { sails } : {}),
    };
  };

  /**
   * A dimension the crew changed in the boat form is saved on its linked type (SCRUM-1365):
   * dimensions belong to the type (SCRUM-1206), so the type's fields are updated with the same
   * measurements and the boats of that type follow at once. Untouched fields send no request.
   */
  const saveDimensions = async () => {
    const typeId = boatForm.boatTypeId;
    if (typeId === null) {
      return;
    }
    const stored = boatTypes.find((candidate) => candidate.id === typeId);
    if (stored === undefined) {
      return;
    }
    const shown = dimensionsOf(stored, units);
    const loaChanged = boatForm.loa !== shown.loa;
    const beamChanged = boatForm.beam !== shown.beam;
    const draftChanged = boatForm.draft !== shown.draft;
    if (!loaChanged && !beamChanged && !draftChanged) {
      return;
    }
    const updated = await putJson<BoatType>(`/api/v1/boat-types/${typeId}`, {
      name: stored.name,
      // Untouched fields keep the stored metres exactly, so a switch to feet does not round them.
      loa_m: loaChanged ? typedMetres(boatForm.loa, units.length) : stored.loa_m,
      beam_m: beamChanged ? typedMetres(boatForm.beam, units.length) : stored.beam_m,
      draft_m: draftChanged ? typedMetres(boatForm.draft, units.depth) : stored.draft_m,
      source: stored.source,
    });
    setBoatTypes((current) =>
      current.map((candidate) => (candidate.id === updated.id ? updated : candidate)),
    );
  };

  /**
   * Save the form: a new boat, or the changes to the chosen one (SCRUM-966).
   *
   * An edit is a PATCH of the fields the form shows, so the boat keeps its id, its inventory and
   * the plans already saved against it; only the numbers the crew corrected change.
   */
  const saveBoat = () =>
    act(async () => {
      await saveDimensions();
      const body = boatBody();
      const chosen = boats.find((candidate) => candidate.id === boatId);
      if (editingBoat && chosen !== undefined) {
        const updated = await patchJson<Boat>(`/api/v1/boats/${chosen.id}`, body);
        setBoats((current) =>
          classFirst(current.map((candidate) => (candidate.id === updated.id ? updated : candidate))),
        );
        setEditingBoat(false);
        setAddingBoat(false);
        return;
      }
      const created = await postJson<Boat>("/api/v1/boats", body);
      setBoats((current) => classFirst([...current, created]));
      setBoatId(created.id);
      setAddingBoat(false);
      await loadPolars(created.id);
    });

  /** A plan belongs to the boat it was made for, so another boat starts from nothing. */
  const chooseBoat = (id: number) => {
    setBoatId(id);
    setPolarId(null);
    onBoatChosen();
    // A polar list that cannot be read used to be an unhandled rejection: the button stayed
    // disabled and nothing on screen said why (SCRUM-878).
    void loadPolars(id).catch((reason: unknown) => onError(describe(reason)));
  };

  /** The form opens on the chosen boat's own values, in the page's units (SCRUM-966). */
  const startEditBoat = () => {
    if (chosenBoat === null) {
      return;
    }
    const stored = boatTypes.find((candidate) =>
      chosenBoat.boat_type_id !== null && chosenBoat.boat_type_id !== undefined
        ? candidate.id === chosenBoat.boat_type_id
        : foldedName(candidate.name) === foldedName(boatType(chosenBoat)),
    );
    setBoatForm({
      boatTypeId: chosenBoat.boat_type_id ?? stored?.id ?? null,
      name: chosenBoat.name,
      ...dimensionsOf(stored, units),
      adjustment: (chosenBoat.adjustment_factor ?? 1).toFixed(2),
      sailChange: String(chosenBoat.sail_change_penalty_seconds ?? 90),
      tackGybe: String(chosenBoat.tack_gybe_penalty_seconds ?? 15),
      sails: (chosenBoat.sails ?? []).map((sail) => sail.name).join(", "),
    });
    setEditingBoat(true);
    setAddingBoat(true);
    setDeletingBoat(false);
  };

  /**
   * Read the boats, the hulls and the chosen boat's polar sets again after a polar import
   * (SCRUM-1211). An upload can move the boat to a new type, so the card's type label, the
   * same-table line, the polar strip, the readiness ticks and the plan's polar id refresh together.
   */
  const reloadAfterPolar = useCallback(
    async (polarSetId?: number) => {
      const [loadedBoats, loadedTypes] = await Promise.all([
        request<Boat[]>("/api/v1/boats"),
        request<BoatType[]>("/api/v1/boat-types"),
      ]);
      setBoatTypes(loadedTypes);
      const ordered = classFirst(loadedBoats);
      setBoats(ordered);
      const current = ordered.find((candidate) => candidate.id === boatId) ?? ordered[0] ?? null;
      if (current === null) {
        setBoatId(null);
        setPolars([]);
        setPolarId(null);
        return;
      }
      setBoatId(current.id);
      const loaded = await request<PolarSet[]>(`/api/v1/boats/${current.id}/polar-sets`);
      setPolars(loaded);
      setPolarId(
        polarSetId !== undefined && loaded.some((candidate) => candidate.id === polarSetId)
          ? polarSetId
          : (loaded[0]?.id ?? null),
      );
    },
    [boatId],
  );

  /**
   * Remove the chosen boat, after the question (SCRUM-966).
   *
   * A saved plan pins its own numbers, so it never changes with the boat it was made for: the
   * question says so, and the page moves to another boat or to the empty state.
   */
  const deleteBoat = () =>
    act(async () => {
      if (chosenBoat === null) {
        return;
      }
      await remove(`/api/v1/boats/${chosenBoat.id}`);
      const rest = classFirst(boats.filter((candidate) => candidate.id !== chosenBoat.id));
      setBoats(rest);
      setDeletingBoat(false);
      setEditingBoat(false);
      setAddingBoat(false);
      const next = rest[0];
      if (next === undefined) {
        setBoatId(null);
        setPolars([]);
        setPolarId(null);
        onPlanCleared();
        return;
      }
      chooseBoat(next.id);
    });

  return {
    boats,
    boatId,
    boatTypes,
    polars,
    polarId,
    polar,
    chosenBoat,
    boatNames,
    sameTableBoats,
    classChoices,
    boatForm,
    setBoatForm,
    addingBoat,
    setAddingBoat,
    editingBoat,
    setEditingBoat,
    deletingBoat,
    setDeletingBoat,
    addingType,
    setAddingType,
    boatFilter,
    setBoatFilter,
    adopt,
    typeAdded,
    chooseBoatType,
    saveBoat,
    chooseBoat,
    startEditBoat,
    deleteBoat,
    reloadAfterPolar,
  };
}
