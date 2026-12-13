// One action at a time (SCRUM-1008): the page's busy flag and the refusal the action reported.
// The card features take these as props, so only one action is ever in flight on the page.

import { useCallback, useState } from "react";

import { describe } from "./api";

/** The shape an action has: do the work, or report why it could not be done. */
export type Act = (
  work: () => Promise<void>,
  report?: (message: string) => void,
) => Promise<void>;

/**
 * The page's busy flag and its refusal.
 *
 * Every action clears the last refusal before it starts, because a stale refusal never outlives
 * the attempt that made it (SCRUM-844). `onStart` lets the page clear a refusal it keeps beside a
 * control of its own — the start card's fetch error.
 */
export function useAct(onStart?: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const act: Act = useCallback(
    async (work: () => Promise<void>, report: (message: string) => void = setError) => {
      setBusy(true);
      setError(null);
      onStart?.();
      try {
        await work();
      } catch (reason) {
        report(describe(reason));
      } finally {
        setBusy(false);
      }
    },
    [onStart],
  );
  return { busy, error, setError, act };
}
