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
  remove,
  request,
} from "./api";
import { boatLabels, boatType, classFirst } from "./boats";
import {
  type Units,
  convertLength,
  lengthInMetres,
  lengthValue,
} from "./units";
import type { Act } from "./useAct";

/** The boat form's fields: the hull, the name, the three dimensions and its sails (SCRUM-1011). */
export type BoatForm = {
  type: string;
  name: string;
  loa: string;
  beam: string;
  draft: string;
  /** The sails the boat carries, comma separated. Empty keeps the boat's own list. */
  sails: string;
};

/**
 * The hulls the form offers, each with the dimensions its class boat starts from (SCRUM-947).
 * The API seeds one generic boat for each of these, so the form's list and the store's boats
 * name the same three hulls.
 */
const CLASS_BOAT = { type: "J/120", loa: "12.09", beam: "3.65", draft: "2.13" } as const;
const BOAT_CLASSES = [
  CLASS_BOAT,
  { type: "San Juan 24", loa: "7.32", beam: "2.13", draft: "1.22" },
  { type: "Olson 25", loa: "7.62", beam: "2.51", draft: "1.37" },
] as const;

/** A class name with case and spacing folded, so a seeded stored row matches its class. */
function foldedName(name: string): string {
  return name.trim().replace(/\s+/g, " ").toLowerCase();
}

const COMPILED_CLASS_NAMES = new Set(BOAT_CLASSES.map((hull) => foldedName(hull.type)));

const DEFAULT_BOAT: BoatForm = {
  type: CLASS_BOAT.type,
  name: CLASS_BOAT.type,
  loa: CLASS_BOAT.loa,
  beam: CLASS_BOAT.beam,
  draft: CLASS_BOAT.draft,
  sails: "",
};

/** The class boat's metres as the form reads them: feet when the page is set to feet. */
function boatFormIn(units: Units): BoatForm {
  const field = (metres: string) => lengthValue(Number(metres), units.length).toFixed(2);
  return {
    type: DEFAULT_BOAT.type,
    name: DEFAULT_BOAT.name,
    loa: field(DEFAULT_BOAT.loa),
    beam: field(DEFAULT_BOAT.beam),
    draft: field(DEFAULT_BOAT.draft),
    sails: DEFAULT_BOAT.sails,
  };
}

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
  /** A boat was chosen: the plan belongs to the old boat, so the page drops it. */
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
  const [boatForm, setBoatForm] = useState<BoatForm>(() => boatFormIn(units));

  // The form is typed in the page's unit, so a change of unit converts what is already on screen
  // rather than leaving a metre value under a foot label.
  const previousUnits = useRef<Units>(units);
  useEffect(() => {
    const from = previousUnits.current;
    if (from.length === units.length && from.depth === units.depth) {
      return;
    }
    previousUnits.current = units;
    setBoatForm((form) => ({
      ...form,
      loa: convertLength(form.loa, from.length, units.length),
      beam: convertLength(form.beam, from.length, units.length),
      draft: convertLength(form.draft, from.depth, units.depth),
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
      // The class boat leads the list, so it is the boat the page opens on.
      const ordered = classFirst(loadedBoats);
      setBoats(ordered);
      const first = ordered[0]?.id ?? null;
      setBoatId(first);
      if (first !== null) {
        await loadPolars(first);
      }
    },
    [loadPolars],
  );

  /** A type the crew just added joins the Class list, and the form starts on it. */
  const typeAdded = (created: BoatType) => {
    setBoatTypes((current) => [...current, created]);
    // A new hull's own numbers, and an empty field for a measurement it does not carry: the last
    // class's number never stands under a new class's name (SCRUM-1014).
    const field = (metres: number | null, unit: typeof units.length) =>
      metres === null ? "" : lengthValue(metres, unit).toFixed(2);
    setBoatForm((form) => ({
      ...form,
      type: created.name,
      loa: field(created.loa_m, units.length),
      beam: field(created.beam_m, units.length),
      draft: field(created.draft_m, units.depth),
    }));
    setAddingType(false);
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
    () => [
      ...BOAT_CLASSES.map((hull) => ({ ...hull })),
      ...boatTypes
        .filter((stored) => !COMPILED_CLASS_NAMES.has(foldedName(stored.name)))
        .map((stored) => ({
          type: stored.name,
          loa: stored.loa_m === null ? null : stored.loa_m.toFixed(2),
          beam: stored.beam_m === null ? null : stored.beam_m.toFixed(2),
          draft: stored.draft_m === null ? null : stored.draft_m.toFixed(2),
        })),
    ],
    [boatTypes],
  );

  /** The form's fields as the request's body: the hull, the name and the three dimensions. */
  /**
   * The form's fields as the request's body (SCRUM-1011). An empty sail field sends no inventory at
   * all, so a new boat keeps the default sails and an edit keeps the ones the boat already has.
   */
  const boatBody = () => {
    const sails = boatForm.sails
      .split(",")
      .map((name) => name.trim())
      .filter((name) => name !== "");
    return {
      // The hull is typed, so two J/120s can be told apart from a different class (SCRUM-676).
      type: boatForm.type.trim() || DEFAULT_BOAT.type,
      name: boatForm.name.trim() || DEFAULT_BOAT.name,
      loa_m: lengthInMetres(Number(boatForm.loa), units.length),
      beam_m: lengthInMetres(Number(boatForm.beam), units.length),
      draft_m: lengthInMetres(Number(boatForm.draft), units.depth),
      ...(sails.length > 0 ? { sails } : {}),
    };
  };

  /**
   * Save the form: a new boat, or the changes to the chosen one (SCRUM-966).
   *
   * An edit is a PATCH of the fields the form shows, so the boat keeps its id, its inventory and
   * the plans already saved against it; only the numbers the crew corrected change.
   */
  const saveBoat = () =>
    act(async () => {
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
    // A measurement the boat does not carry reads as an empty field, not as the last boat's number
    // (SCRUM-1014).
    const shown = (metres: number | null | undefined, unit: typeof units.length) =>
      metres === null || metres === undefined ? "" : lengthValue(metres, unit).toFixed(2);
    setBoatForm({
      type: boatType(chosenBoat),
      name: chosenBoat.name,
      loa: shown(chosenBoat.loa_m, units.length),
      beam: shown(chosenBoat.beam_m, units.length),
      draft: shown(chosenBoat.draft_m, units.depth),
      // The boat's own sails, so an edit that touches nothing else sends the list back unchanged.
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
    saveBoat,
    chooseBoat,
    startEditBoat,
    deleteBoat,
    reloadAfterPolar,
  };
}
