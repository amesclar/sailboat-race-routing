// The plans a leg keeps (SCRUM-839): save the plan on screen, reopen one, rename it, or delete it.
//
// A saved plan is the numbers it was planned with, not a recipe to plan again: opening one shows its
// schedule and its exports render that copy, so a polar edited or a course renamed afterwards cannot
// rewrite a plan somebody kept. Deleting asks first, because the plan is the only copy.

import { useCallback, useEffect, useRef, useState } from "react";

import {
  type PlanRequest,
  type SavedPlan,
  type SavedPlanSummary,
  describe,
  patchJson,
  postJson,
  remove,
  request,
} from "./api";
import { clock, dateOf, elapsed } from "./format";
import { type Units, formatDistance } from "./units";

function label(row: SavedPlanSummary, units: Units): string {
  const warnings = row.warnings === 1 ? "1 warning" : `${row.warnings} warnings`;
  return [
    `Planned from ${clock(row.starts_at)} on ${dateOf(row.starts_at)}`,
    formatDistance(row.distance_nm, units.distance, 1),
    elapsed(row.duration_seconds),
    `arrive ${clock(row.arrived_at)}`,
    warnings,
  ].join(" · ");
}

export function SavedPlans({
  legId,
  planRequest,
  openId,
  units,
  disabled = false,
  refreshToken = 0,
  saveToken = 0,
  onOpen,
}: {
  legId: number;
  /** The request the plan on screen was made with, or null when nothing has been planned. */
  planRequest: PlanRequest | null;
  /** The saved plan currently on screen, if any. */
  openId: number | null;
  units: Units;
  disabled?: boolean;
  /** Bumped by the page after a plan is saved elsewhere, so the list reads itself again. */
  refreshToken?: number;
  /** Bumped by the bottom bar's Save button (SCRUM-1480), so Save sits beside Export and Print. */
  saveToken?: number;
  onOpen: (saved: SavedPlan) => void;
}) {
  const [rows, setRows] = useState<SavedPlanSummary[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [name, setName] = useState("");
  const [failure, setFailure] = useState<string | null>(null);
  // One at a time: the plan being renamed, and the plan waiting on a yes to be deleted.
  const [renaming, setRenaming] = useState<SavedPlanSummary | null>(null);
  const [renameText, setRenameText] = useState("");
  const [deleting, setDeleting] = useState<SavedPlanSummary | null>(null);
  const [busy, setBusy] = useState(false);
  // The request and name of the last save (SCRUM-1486): a second press with no change makes no
  // second copy, and a new plan or a new name enables the button again.
  const [savedSignature, setSavedSignature] = useState<string | null>(null);
  const lastSaveToken = useRef(saveToken);

  const read = useCallback(async () => {
    try {
      const listed = await request<SavedPlanSummary[]>(`/api/v1/legs/${legId}/plans/saved`);
      setRows(listed);
      setFailure(null);
      setLoaded(true);
    } catch (reason) {
      setFailure(describe(reason));
    }
  }, [legId]);

  useEffect(() => {
    // Read after the first paint: the list is the leg's, and the page may still be mounting.
    void (async () => {
      await read();
    })();
  }, [read, refreshToken]);

  // What the button would save right now; the same text saved twice is one plan.
  const signature =
    planRequest === null ? null : JSON.stringify({ request: planRequest, name: name.trim() });
  const alreadySaved = signature !== null && signature === savedSignature;

  const save = () =>
    void (async () => {
      if (planRequest === null || alreadySaved) {
        return;
      }
      const savedText = signature;
      setBusy(true);
      try {
        const saved = await postJson<SavedPlan>(`/api/v1/legs/${legId}/plans/saved`, {
          name: name.trim() || null,
          request: planRequest,
        });
        setSavedSignature(savedText);
        setName("");
        await read();
        // The crew just saved it, so it is the plan they are looking at.
        onOpen(saved);
      } catch (reason) {
        setFailure(describe(reason));
      } finally {
        setBusy(false);
      }
    })();

  // The bottom bar's Save button asks this card to save the plan on screen (SCRUM-1480).
  useEffect(() => {
    if (saveToken === lastSaveToken.current) {
      return;
    }
    lastSaveToken.current = saveToken;
    save();
    // `save` reads the current plan and name each render; the token is the only trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [saveToken]);

  const open = (row: SavedPlanSummary) =>
    void (async () => {
      try {
        onOpen(await request<SavedPlan>(`/api/v1/saved-plans/${row.id}`));
      } catch (reason) {
        setFailure(describe(reason));
      }
    })();

  const rename = (row: SavedPlanSummary) =>
    void (async () => {
      try {
        const renamed = await patchJson<SavedPlan>(`/api/v1/saved-plans/${row.id}`, {
          name: renameText.trim(),
        });
        setRows((current) =>
          current.map((candidate) =>
            candidate.id === row.id ? { ...candidate, name: renamed.name } : candidate,
          ),
        );
        setRenaming(null);
        setFailure(null);
      } catch (reason) {
        setFailure(describe(reason));
      }
    })();

  const forget = (row: SavedPlanSummary) =>
    void (async () => {
      try {
        await remove(`/api/v1/saved-plans/${row.id}`);
        setRows((current) => current.filter((candidate) => candidate.id !== row.id));
        setDeleting(null);
        setFailure(null);
      } catch (reason) {
        setFailure(describe(reason));
      }
    })();

  return (
    <section
      className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
      aria-label="Saved plans"
      data-testid="saved-plans"
    >
      <div>
        <h2 className="m-0 text-xl font-bold">Saved plans</h2>
        {/* The agreed sentence (SCRUM-1352, SCRUM-1312 part 7): it wraps at the panel or card width. */}
        <p className="m-0 text-sm text-muted" data-testid="saved-plans-sentence">
          Saved plans keeps its original inputs (boat, polars, weather, etc) and results. Editing
          the course and planning again creates a new plan in addition to the original plan.
        </p>
      </div>

      {failure === null ? null : (
        <p
          role="status"
          className="m-0 max-w-[60ch] rounded-[0.35rem] border border-alert-edge bg-alert-bg px-[0.5rem] py-[0.3rem] text-sm text-alert-ink"
          data-testid="saved-plans-error"
        >
          {failure}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <label className="text-sm text-muted">
          Plan name{" "}
          <input
            className="rounded-[0.35rem] border border-hairline bg-transparent px-2 py-1 font-[inherit] text-sm text-ink"
            value={name}
            maxLength={120}
            placeholder="Plan 7 Nov 10:00 UTC"
            disabled={disabled || busy || planRequest === null}
            data-testid="saved-plan-name"
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          disabled={disabled || busy || planRequest === null || alreadySaved}
          title={alreadySaved ? "This plan is already saved" : undefined}
          data-testid="save-plan"
          onClick={save}
        >
          Save this plan
        </button>
      </div>
      {planRequest === null ? (
        <p className="m-0 text-sm text-muted">Plan the leg to have something to save.</p>
      ) : null}

      {!loaded && failure === null ? (
        <p role="status" className="m-0 text-sm text-muted">
          Reading the plans saved for this leg…
        </p>
      ) : rows.length === 0 ? (
        <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
          No plans saved for this leg yet.
        </p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {rows.map((row) => (
            <li
              key={row.id}
              className="flex flex-col gap-2 rounded-[0.5rem] border border-hairline px-3 py-2"
              data-testid={`saved-plan-row-${row.id}`}
            >
              {/* The plan name and details keep the full row width (SCRUM-1486); the controls, and
                  the delete question, sit in their own rows below them. */}
              <div className="flex flex-wrap items-center gap-3">
              <span className="min-w-0 flex-1 text-sm" data-testid={`saved-plan-${row.id}`}>
                <span className="block font-medium">{row.name}</span>
                <span className="block text-muted">{label(row, units)}</span>
                {row.id === openId ? (
                  <span className="mt-1 inline-block rounded-full border border-accent px-2 text-[0.7rem] text-accent">
                    on screen
                  </span>
                ) : null}
              </span>
              {renaming?.id === row.id ? (
                <>
                  <input
                    className="rounded-[0.35rem] border border-hairline bg-transparent px-2 py-1 font-[inherit] text-sm text-ink"
                    value={renameText}
                    maxLength={120}
                    aria-label={`New name for ${row.name}`}
                    data-testid="rename-input"
                    onChange={(event) => setRenameText(event.target.value)}
                  />
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                    disabled={disabled || renameText.trim() === ""}
                    data-testid="rename-save"
                    onClick={() => rename(row)}
                  >
                    Rename it
                  </button>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
                    onClick={() => setRenaming(null)}
                  >
                    Cancel
                  </button>
                </>
              ) : deleting?.id === row.id ? null : (
                <>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                    disabled={disabled}
                    data-testid={`open-${row.id}`}
                    onClick={() => open(row)}
                  >
                    Open
                  </button>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted disabled:cursor-default disabled:opacity-50"
                    disabled={disabled}
                    data-testid={`rename-${row.id}`}
                    onClick={() => {
                      setRenaming(row);
                      setRenameText(row.name);
                      setDeleting(null);
                    }}
                  >
                    Rename
                  </button>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted disabled:cursor-default disabled:opacity-50"
                    disabled={disabled}
                    data-testid={`delete-${row.id}`}
                    onClick={() => {
                      setDeleting(row);
                      setRenaming(null);
                    }}
                  >
                    Delete
                  </button>
                </>
              )}
              </div>
              {deleting?.id === row.id ? (
                <div
                  className="flex flex-wrap items-center gap-2"
                  data-testid={`delete-confirm-${row.id}`}
                >
                  <span role="status" className="mr-auto text-sm text-muted">
                    Delete this plan? It cannot be brought back.
                  </span>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-alert-edge bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-alert-ink"
                    data-testid="delete-save"
                    onClick={() => forget(row)}
                  >
                    Delete it
                  </button>
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
                    data-testid="delete-cancel"
                    onClick={() => setDeleting(null)}
                  >
                    Cancel
                  </button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
