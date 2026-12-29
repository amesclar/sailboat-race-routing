// The Boat and polar card (SCRUM-1008): the boat the plan uses, its table, the hull list and the
// form that adds or edits a boat. Its state lives in `useBoats`; the card draws it and reports the
// chosen boat and polar to the page, which is all the plan needs from here.

import {
  type ReactElement,
  type ReactNode,
  cloneElement,
  isValidElement,
  useId,
  useRef,
  useState,
} from "react";

import { AddBoatType, type PolarChoice } from "./AddBoatType";
import type { BoatType } from "./api";
import { boatLabel, boatType } from "./boats";
import type { BoatFold } from "./planSections";
import { KNOWN_SAILS, knownSail, nearestSail, sailNames, unknownSails } from "./sailNames";
import { lengthLabel, type Units } from "./units";
import type { useBoats } from "./useBoats";

export function BoatCard({
  boat,
  units,
  busy,
  marginPercent,
  onMargin,
  onError,
  polarNeeded,
  fold,
  onFold,
  openFormToken,
  onCreatePolar,
  children,
}: {
  boat: ReturnType<typeof useBoats>;
  /** The page's unit set for the Dimensions fields (SCRUM-1365). */
  units: Units;
  busy: boolean;
  /** The sail-change margin, as the form's field reads it. */
  marginPercent: string;
  onMargin: (value: string) => void;
  onError: (message: string) => void;
  /** The sentence the Boats fold shows when the chosen boat's type has no polar. */
  polarNeeded: string;
  /** The open fold of Boat and polar (SCRUM-1364): one at a time. */
  fold: BoatFold;
  onFold: (fold: BoatFold) => void;
  /** Opens the polar form when Create a polar in the type form was pressed (SCRUM-1366). */
  openFormToken?: number;
  onCreatePolar?: () => void;
  /** Panels the page renders inside the card — the boat's polar view. */
  children?: ReactNode;
}) {
  const {
    boats,
    boatId,
    polar,
    chosenBoat,
    boatNames,
    sameTableBoats,
    boatTypes,
    boatForm,
    setBoatForm,
    chooseBoatType,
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
    typeAdded,
    saveBoat,
    chooseBoat,
    startEditBoat,
    deleteBoat,
    reloadAfterPolar,
  } = boat;
  // One type-ahead field replaces the filter and the pulldown (SCRUM-1311). While the crew types,
  // the words in the field are only a filter: the chosen boat, its polar and the plan keep naming
  // the chosen boat until a row is picked. When the field shows the chosen boat, the list offers
  // every boat with the chosen one active.
  const chosenLabel = chosenBoat === null ? "" : (boatNames.get(chosenBoat.id) ?? chosenBoat.name);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [typing, setTyping] = useState(false);
  const listId = useId();
  const fieldId = useId();
  const host = useRef<HTMLDivElement>(null);
  const fieldText = typing ? boatFilter : chosenLabel;
  const boatQuery = typing ? boatFilter.trim().toLowerCase() : "";
  // The filter reads the boat's name and its class (SCRUM-1094): a crew that types "ol" finds an
  // Olson 25 whose own name holds no such letters, as the round expected of a search by class.
  const shownBoats =
    boatQuery === ""
      ? boats
      : boats.filter(
          (candidate) =>
            candidate.name.toLowerCase().includes(boatQuery) ||
            boatType(candidate).toLowerCase().includes(boatQuery),
        );
  const chosenIndex = Math.max(
    0,
    shownBoats.findIndex((candidate) => candidate.id === boatId),
  );
  const openAtChosen = () => {
    setOpen(true);
    if (!typing) {
      setActive(chosenIndex);
    }
  };
  const pickBoat = (id: number) => {
    chooseBoat(id);
    setOpen(false);
    setTyping(false);
    setBoatFilter("");
    setActive(0);
  };
  const margin = Number(marginPercent);
  // The names the plan can choose, and the ones this inventory holds that it cannot (SCRUM-1030):
  // the field suggests the table's sails, and the note beside it names a typed name the plan will
  // skip. Nothing is renamed: the crew's own words are kept until the crew accepts a suggestion.
  const unknownSailNames = unknownSails(boatForm.sails);
  const sailFixes = unknownSailNames
    .map((typed) => ({ typed, suggestion: nearestSail(typed) }))
    .filter((fix): fix is { typed: string; suggestion: string } => fix.suggestion !== null);
  const acceptSail = (typed: string, suggestion: string) =>
    setBoatForm((current) => ({
      ...current,
      sails: sailNames(current.sails)
        .map((name) => (name === typed ? suggestion : name))
        .join(", "),
    }));
  // The plan's names, listed on the page (SCRUM-1097). A browser's suggestion list filters to the
  // text already typed, so a click on its arrow showed nothing when the field held a name. This
  // pick holds all eight in the table's spelling, and the button adds the chosen one. Nothing is
  // renamed: the crew's own words stay until the crew takes a suggestion.
  const [editingType, setEditingType] = useState<BoatType | null>(null);
  // Tokens from the Boat links fold open the Polars fold with the table or the form (SCRUM-1362).
  const [rowFormToken, setRowFormToken] = useState(0);
  const [rowTableToken, setRowTableToken] = useState(0);
  const [sailToAdd, setSailToAdd] = useState<string>(KNOWN_SAILS[0]);
  const sailListed = sailNames(boatForm.sails).some((name) => knownSail(name) === sailToAdd);
  const addSail = () =>
    setBoatForm((current) => ({
      ...current,
      sails: [...sailNames(current.sails), sailToAdd].join(", "),
    }));
  // Each stored boat type owns one polar table; the picker offers the tables the store returns.
  const existingPolars: PolarChoice[] = boatTypes.flatMap((stored) =>
    stored.polar_set_id === null || stored.polar_set_id === undefined
      ? []
      : [{ id: stored.polar_set_id, name: stored.polar_name ?? `Polar ${stored.polar_set_id}`, type: stored.name }],
  );
  const boatsOfType = (stored: BoatType) =>
    boats.filter((candidate) =>
      candidate.boat_type_id !== null && candidate.boat_type_id !== undefined
        ? candidate.boat_type_id === stored.id
        : boatType(candidate) === stored.name,
    ).length;
  // The polar a listed boat reads: its stored type's table, or the chosen boat's table of the
  // same type when the type list has not named it yet (SCRUM-1362).
  const polarNameFor = (listed: (typeof boats)[number]): string | null => {
    const stored = boatTypes.find((type) =>
      listed.boat_type_id !== null && listed.boat_type_id !== undefined
        ? type.id === listed.boat_type_id
        : type.name.trim().toLowerCase() === boatType(listed).trim().toLowerCase(),
    );
    if (stored !== undefined) {
      return stored.polar_set_id !== null && stored.polar_set_id !== undefined
        ? (stored.polar_name ?? `Polar ${stored.polar_set_id}`)
        : null;
    }
    if (
      polar !== null &&
      chosenBoat !== null &&
      boatType(chosenBoat).trim().toLowerCase() === boatType(listed).trim().toLowerCase()
    ) {
      return polar.name;
    }
    return null;
  };
  const editPolarFromLink = (listed: (typeof boats)[number]) => {
    chooseBoat(listed.id);
    setRowTableToken((token) => token + 1);
    onFold("polars");
  };
  const addPolarFromLink = (listed: (typeof boats)[number]) => {
    chooseBoat(listed.id);
    setRowFormToken((token) => token + 1);
    onFold("polars");
  };

  return (
    <section className="flex flex-col gap-3" aria-label="Boat">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Boat folds">
        {(
          [
            ["boats", "Boats"],
            ["types", "Boat types"],
            ["polars", "Polars"],
            ["links", "Boat links"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={`cursor-pointer rounded-[0.4rem] border bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-sm ${
              fold === key
                ? "border-accent text-accent"
                : "border-hairline text-muted hover:border-accent hover:text-accent"
            }`}
            aria-pressed={fold === key}
            data-testid={`boat-fold-${key}`}
            onClick={() => onFold(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {fold === "boats" ? (
        <div className="flex flex-col gap-3" data-testid="boats-fold">
          <p className="m-0 max-w-[70ch] text-sm text-muted">
            The hull the polar is estimated from. The J/120 values are the class boat.
          </p>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[0.8rem] text-muted">Boat</span>
            {boats.length > 0 ? (
              <div className="flex flex-wrap items-baseline gap-3">
            {/* Add boat stays after a save, so a second boat never needs a reload (SCRUM-966). */}
            <button
              type="button"
              className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
              disabled={busy}
              data-testid="show-boat-form"
              onClick={() => {
                setEditingBoat(false);
                setDeletingBoat(false);
                setAddingBoat(true);
              }}
            >
              Add boat
            </button>
            <button
              type="button"
              className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline disabled:cursor-default disabled:opacity-50"
              disabled={busy || chosenBoat === null}
              data-testid="edit-boat"
              onClick={startEditBoat}
            >
              Edit boat
            </button>
            <button
              type="button"
              className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline disabled:cursor-default disabled:opacity-50"
              disabled={busy || chosenBoat === null}
              data-testid="delete-boat"
              onClick={() => {
                setEditingBoat(false);
                setAddingBoat(false);
                setDeletingBoat(true);
              }}
            >
              Delete boat
            </button>
              </div>
            ) : null}
          </div>
      {boats.length > 0 ? (
        <div className="flex flex-col gap-2">
          {/* Two ways to give a boat, on one row (SCRUM-892, note 18): the type-ahead field
              first, then the crew's own table. The filter and the list share one field
              (SCRUM-955), and the list follows the combobox pattern of PlaceSearch.tsx
              (SCRUM-1311). */}
          {/* The row wraps and never grows past the card, so a narrow window keeps the field and
              the button in reach (SCRUM-1094). */}
          <div className="flex min-w-0 flex-wrap items-end gap-3">
            <div
              ref={host}
              className="relative flex min-w-0 flex-1 basis-[12rem] flex-col gap-1 text-[0.8rem] text-muted"
              onBlur={(event) => {
                // A click on a boat row happens inside this host; anything else closes the list
                // and puts the chosen boat back in the field.
                if (!host.current?.contains(event.relatedTarget as Node | null)) {
                  setOpen(false);
                  setTyping(false);
                  setBoatFilter("");
                }
              }}
            >
              <label className="flex flex-col gap-1" htmlFor={fieldId}>
                Boat
                <input
                  id={fieldId}
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  role="combobox"
                  aria-expanded={open}
                  aria-controls={listId}
                  aria-autocomplete="list"
                  aria-activedescendant={
                    open && shownBoats.length > 0 ? `${listId}-${active}` : undefined
                  }
                  data-testid="boat-selector"
                  placeholder="Type a boat name or class"
                  autoComplete="off"
                  value={fieldText}
                  disabled={busy}
                  onFocus={openAtChosen}
                  onChange={(event) => {
                    setTyping(true);
                    setBoatFilter(event.target.value);
                    setOpen(true);
                    setActive(0);
                  }}
                  onKeyDown={(event) => {
                    if (event.key === "Escape") {
                      if (open) {
                        event.preventDefault();
                      }
                      setOpen(false);
                      setTyping(false);
                      setBoatFilter("");
                      return;
                    }
                    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                      event.preventDefault();
                      if (!open) {
                        openAtChosen();
                        return;
                      }
                      if (shownBoats.length === 0) {
                        return;
                      }
                      const step = event.key === "ArrowDown" ? 1 : -1;
                      setActive((index) => (index + step + shownBoats.length) % shownBoats.length);
                      return;
                    }
                    if (event.key === "Enter" && open) {
                      const pick = shownBoats[active];
                      if (pick !== undefined) {
                        event.preventDefault();
                        pickBoat(pick.id);
                      }
                    }
                  }}
                />
              </label>
              {open ? (
                <div className="absolute left-0 top-[calc(100%+0.3rem)] z-20 w-full min-w-[14rem] rounded-[0.4rem] border border-hairline bg-panel p-[0.3rem] shadow-lg">
                  <ul
                    id={listId}
                    role="listbox"
                    aria-label="Boats"
                    className="m-0 flex list-none flex-col p-0"
                  >
                    {shownBoats.map((shown, index) => (
                      <li key={shown.id} role="none">
                        <button
                          type="button"
                          role="option"
                          id={`${listId}-${index}`}
                          aria-selected={index === active}
                          className={`flex w-full cursor-pointer items-center rounded-[0.3rem] border-0 bg-transparent px-[0.4rem] py-[0.25rem] text-left text-[0.8rem] ${
                            index === active ? "bg-sea text-ink" : "text-ink hover:bg-sea"
                          }`}
                          onMouseEnter={() => setActive(index)}
                          onClick={() => pickBoat(shown.id)}
                        >
                          {boatNames.get(shown.id) ?? shown.name}
                        </button>
                      </li>
                    ))}
                  </ul>
                  {shownBoats.length === 0 ? (
                    <p
                      className="m-0 px-[0.4rem] py-[0.2rem] text-[0.8rem] text-muted"
                      role="status"
                    >
                      No boat matches
                    </p>
                  ) : null}
                </div>
              ) : null}
            </div>
          </div>
          {polar === null ? (
            // The no-polar sentence sits directly under the boat selector, where the crew looks
            // after choosing a boat (SCRUM-1041, SCRUM-1237, SCRUM-1364).
            <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="polar-strip">
              {polarNeeded}
            </p>
          ) : null}
        </div>
      ) : null}
      {boats.length > 0 && polar !== null ? (
        <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="polar-strip">
          <span
            className="inline-block rounded-full border border-accent px-2 py-[0.1rem] text-[0.75rem] tracking-[0.02em] text-accent"
            data-testid="run-polar"
          >
            {polar.confidence === "measured" ? "measured polar" : `${polar.confidence} polar`}
          </span>{" "}
          · {polar.name} · source: {polar.source}
        </p>
      ) : null}
      {/* The table is the hull's, so a crew reads which other boats plan from it (SCRUM-973,
          SCRUM-966): two boats that read one table are two names here. */}
      {boats.length === 0 || chosenBoat === null ? null : (
        <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="boats-same-table">
          {sameTableBoats.length === 0
            ? `No other boat reads ${boatType(chosenBoat)}'s table.`
            : `Also read by ${boatType(chosenBoat)}'s table: ${sameTableBoats.join(", ")}.`}
        </p>
      )}
      {deletingBoat && chosenBoat !== null ? (
        <div
          className="flex flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-sea px-4 py-3"
          role="group"
          aria-label="Delete the boat"
        >
          <span role="status" className="m-0 text-sm text-muted">
            Delete {boatNames.get(chosenBoat.id) ?? chosenBoat.name}? A saved plan keeps its own
            numbers.
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-alert-edge bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-alert-ink disabled:cursor-default disabled:opacity-50"
            disabled={busy}
            data-testid="confirm-delete-boat"
            onClick={deleteBoat}
          >
            Delete it
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
            onClick={() => setDeletingBoat(false)}
          >
            Keep it
          </button>
        </div>
      ) : null}
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex max-w-[14rem] flex-col gap-1 text-[0.8rem] text-muted">
          Sail-change margin, %
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="number"
            min={0}
            max={99}
            step="0.5"
            value={marginPercent}
            onChange={(event) => onMargin(event.target.value)}
            data-testid="sail-change-margin"
          />
        </label>
        <p className="m-0 max-w-[60ch] text-sm text-muted">
          A sail changes only when the candidate beats the one in force by more than this, so two
          rules a hundredth of a knot apart do not flap on every leg. {Number.isFinite(margin) ? margin : 0}
          % here is {(Number(marginPercent) / 100).toFixed(3)} in the request.
        </p>
      </div>
      {boats.length === 0 || addingBoat ? (
        <form
          className="flex flex-col gap-3"
          aria-label={editingBoat ? "Edit boat" : "New boat"}
          data-testid={editingBoat ? "edit-boat-form" : "new-boat-form"}
          onSubmit={(event) => {
            event.preventDefault();
            saveBoat();
          }}
        >
          <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
            {/* Type, not Class (SCRUM-1343, SCRUM-1365): the boat links to a stored type by id. */}
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Type
              <select
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                data-testid="boat-type"
                value={boatForm.boatTypeId ?? ""}
                onChange={(event) => chooseBoatType(Number(event.target.value))}
              >
                {boatTypes.map((hull) => (
                  <option key={hull.id} value={hull.id}>
                    {hull.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Name
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                value={boatForm.name}
                onChange={(event) => setBoatForm({ ...boatForm, name: event.target.value })}
              />
            </label>
          </div>
          <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="polar-through-type">
            Polars are assigned through boat type. Please change boat type to change polar.
          </p>
          {/* Dimensions belong to the boat type: the fields show the selected type's numbers and a
              change is saved back to that type when the boat is saved (SCRUM-1206, SCRUM-1365). */}
          <fieldset className="m-0 flex flex-col gap-3 rounded-[0.6rem] border border-hairline p-3">
            <legend className="px-1 text-[0.8rem] text-muted">Dimensions</legend>
            <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                LOA, {lengthLabel(units.length)}
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0}
                  step="0.01"
                  value={boatForm.loa}
                  onChange={(event) => setBoatForm({ ...boatForm, loa: event.target.value })}
                  data-testid="boat-loa"
                />
              </label>
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                Beam, {lengthLabel(units.length)}
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0}
                  step="0.01"
                  value={boatForm.beam}
                  onChange={(event) => setBoatForm({ ...boatForm, beam: event.target.value })}
                  data-testid="boat-beam"
                />
              </label>
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                Draft, {lengthLabel(units.depth)}
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0}
                  step="0.01"
                  value={boatForm.draft}
                  onChange={(event) => setBoatForm({ ...boatForm, draft: event.target.value })}
                  data-testid="boat-draft"
                />
              </label>
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                Boat/Sail age correction
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0.5}
                  max={1.5}
                  step="0.01"
                  value={boatForm.adjustment}
                  onChange={(event) => setBoatForm({ ...boatForm, adjustment: event.target.value })}
                  aria-label="Boat/Sail age correction"
                  data-testid="boat-adjustment"
                />
                <span className="text-[0.75rem] text-muted">
                  Adjustment factor for boat/sail age &gt;1 is better than polar performance
                </span>
              </label>
            </div>
          </fieldset>
          <fieldset className="m-0 flex flex-col gap-3 rounded-[0.6rem] border border-hairline p-3">
            <legend className="px-1 text-[0.8rem] text-muted">Crew performance</legend>
            <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                Sail change duration, s
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0}
                  max={600}
                  step="5"
                  value={boatForm.sailChange}
                  onChange={(event) => setBoatForm({ ...boatForm, sailChange: event.target.value })}
                  data-testid="boat-sail-change"
                />
              </label>
              <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
                Tack/gybe duration, s
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  type="number"
                  min={0}
                  max={180}
                  step="1"
                  value={boatForm.tackGybe}
                  onChange={(event) => setBoatForm({ ...boatForm, tackGybe: event.target.value })}
                  data-testid="boat-tack-gybe"
                />
              </label>
            </div>
          </fieldset>
            {/* The sails the boat carries, in the crew's order (SCRUM-1011). The plan reads this
                list, so a leg that flies a sail the boat lacks says so in its warnings. It takes a
                full row of the grid, because a list of sails is longer than a measurement. */}
            <label className="col-span-full flex flex-col gap-1 text-[0.8rem] text-muted">
              Sail inventory
              {/* The field holds many names, so it is a box of two rows rather than one line,
                  full width under the measurements (SCRUM-1097). */}
              <textarea
                className="min-h-[3.2rem] w-full resize-y rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                value={boatForm.sails}
                placeholder="Mainsail, Genoa 1, Genoa 3, Spinnaker medium"
                rows={2}
                onChange={(event) => setBoatForm({ ...boatForm, sails: event.target.value })}
                data-testid="boat-sails"
              />
              <span className="text-[0.75rem] text-muted">Comma separated list</span>
            </label>
            {/* The names the plan can choose, on the page (SCRUM-1097): the table's own spelling,
                so a name taken from here is the name the plan uses. */}
            <div className="col-span-full flex flex-wrap items-end gap-2">
              <label className="flex min-w-[12rem] flex-1 flex-col gap-1 text-[0.8rem] text-muted">
                The sails the plan can choose
                <select
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  value={sailToAdd}
                  onChange={(event) => setSailToAdd(event.target.value)}
                  data-testid="sail-name-list"
                >
                  {KNOWN_SAILS.map((sail) => (
                    <option key={sail} value={sail}>
                      {sail}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                disabled={busy || sailListed}
                data-testid="add-sail"
                onClick={addSail}
              >
                Add the sail
              </button>
              <span className="text-[0.75rem] text-muted">
                {sailListed ? "The inventory already holds it." : "Adds it to the list above."}
              </span>
            </div>
            {unknownSailNames.length === 0 ? null : (
              <p
                className="col-span-full m-0 rounded-[0.4rem] border border-warn-edge bg-warn-bg px-2 py-1 text-[0.78rem] text-warn-ink"
                data-testid="sail-name-note"
              >
                The plan cannot choose {unknownSailNames.join(", ")}: the table it reads holds no
                sail by that name. It can choose {KNOWN_SAILS.join(", ")}. A name is kept as it is
                typed.
                {sailFixes.length === 0 ? null : (
                  <span className="mt-1 flex flex-wrap gap-2">
                    {sailFixes.map((fix) => (
                      <button
                        key={fix.typed}
                        type="button"
                        className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-accent"
                        data-testid={`use-sail-${fix.typed}`}
                        onClick={() => acceptSail(fix.typed, fix.suggestion)}
                      >
                        Use {fix.suggestion} for {fix.typed}
                      </button>
                    ))}
                  </span>
                )}
              </p>
            )}
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
              disabled={busy}
              data-testid="create-boat-run"
            >
              {editingBoat ? "Save the changes" : "Save the boat"}
            </button>
            {boats.length > 0 ? (
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                disabled={busy}
                data-testid="cancel-boat"
                onClick={() => {
                  setAddingBoat(false);
                  setEditingBoat(false);
                }}
              >
                Cancel
              </button>
            ) : null}
          </div>
        </form>
      ) : null}
        </div>
      ) : null}
      {fold === "types" ? (
        <div className="flex flex-col gap-2" data-testid="types-fold">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
              disabled={busy}
              data-testid="add-boat-type"
              onClick={() => {
                if (addingType && editingType === null) {
                  setAddingType(false);
                } else {
                  setEditingType(null);
                  setAddingType(true);
                }
              }}
            >
              Add type
            </button>
          </div>
          {addingType ? (
            <AddBoatType
              disabled={busy}
              units={units}
              editing={editingType}
              polars={existingPolars}
              onAdded={(saved) => {
                typeAdded(saved);
                setEditingType(null);
              }}
              onError={onError}
              onCancel={() => {
                setAddingType(false);
                setEditingType(null);
              }}
              onCreatePolar={onCreatePolar}
            />
          ) : null}
          <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm" aria-label="Boat types">
            {boatTypes.map((stored) => {
              const count = boatsOfType(stored);
              return (
                <li
                  key={stored.id}
                  className="flex flex-wrap items-center justify-between gap-2"
                  data-testid={`boat-type-row-${stored.id}`}
                >
                  <span>
                    <b>{stored.name}</b> — {stored.source}{" "}
                    <span className="rounded-full border border-hairline px-2 py-[0.05rem] text-[0.72rem] text-muted">
                      {count} {count === 1 ? "boat" : "boats"}
                    </span>
                  </span>
                  <button
                    type="button"
                    className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                    disabled={busy}
                    data-testid={`edit-boat-type-${stored.id}`}
                    onClick={() => {
                      setEditingType(stored);
                      setAddingType(true);
                    }}
                  >
                    Edit
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}
      {fold === "polars" ? (
        <div className="flex flex-col gap-2" data-testid="polars-fold">
      {/* The polar card is the page's child, and it follows the boat this card has chosen
          (SCRUM-1015): the choice is handed to it here, so the curve is the chosen hull's. */}
      {isValidElement(children)
        ? cloneElement(
            children as ReactElement<{
              chosenBoatId?: number | null;
              hull?: string | null;
              onPolarImported?: (setId: number) => void | Promise<void>;
              openFormToken?: number;
              openTableToken?: number;
            }>,
            {
              chosenBoatId: chosenBoat?.id ?? null,
              hull: chosenBoat === null ? null : boatType(chosenBoat),
              openFormToken: Math.max(openFormToken ?? 0, rowFormToken),
              openTableToken: rowTableToken,
              // The card and the readiness follow an upload at once (SCRUM-1211). Only a component
              // child (the polar view) takes the callback; a DOM child would get an unknown prop.
              ...(typeof children.type === "string" ? {} : { onPolarImported: reloadAfterPolar }),
            },
          )
        : children}
        </div>
      ) : null}
      {fold === "links" ? (
        <div className="flex flex-col gap-2" data-testid="links-fold">
          <p className="m-0 max-w-[70ch] text-sm text-muted">
            This information is for reference only. Boat/Polar changes are done in the Boat screen
            by assigning a different Boat type.
          </p>
          <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="boat-chain">
            The chain is <b>boat → boat type → polar</b>: a boat reads the polar of its type. Press
            a row to open the Boats fold with that boat selected. Boat links is a read-only view;
            change the boat type in Edit boat to change its polar.
          </p>
          <div className="overflow-auto">
            <table
              className="w-full border-collapse text-left text-sm"
              aria-label="Boat links"
              data-testid="boat-links-table"
            >
              <thead>
                <tr>
                  <th className="border-b border-hairline px-2 py-1">Boat</th>
                  <th className="border-b border-hairline px-2 py-1">Boat type</th>
                  <th className="border-b border-hairline px-2 py-1">Polar</th>
                </tr>
              </thead>
              <tbody>
                {boats.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="px-2 py-1 text-muted" data-testid="boat-links-empty">
                      No boat chosen.
                    </td>
                  </tr>
                ) : (
                  boats.map((listed) => {
                    const polarName = polarNameFor(listed);
                    const selected = listed.id === boatId;
                    return (
                      <tr
                        key={listed.id}
                        className={`cursor-pointer border-b border-hairline ${
                          selected ? "bg-chart" : ""
                        }`}
                        data-testid={`boat-link-row-${listed.id}`}
                        aria-selected={selected}
                        onClick={() => {
                          chooseBoat(listed.id);
                          onFold("boats");
                        }}
                      >
                        <td className="px-2 py-1 font-bold text-ink">{boatLabel(listed)}</td>
                        <td className="px-2 py-1 text-muted">{boatType(listed)}</td>
                        <td className="flex flex-wrap items-center gap-2 px-2 py-1">
                          <span>{polarName ?? "no polar"}</span>
                          {polarName !== null ? (
                            <button
                              type="button"
                              className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                              data-testid={`edit-polar-${listed.id}`}
                              onClick={(event) => {
                                event.stopPropagation();
                                editPolarFromLink(listed);
                              }}
                            >
                              Edit polar
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                              data-testid={`add-polar-${listed.id}`}
                              onClick={(event) => {
                                event.stopPropagation();
                                addPolarFromLink(listed);
                              }}
                            >
                              Add polar
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </section>
  );
}
