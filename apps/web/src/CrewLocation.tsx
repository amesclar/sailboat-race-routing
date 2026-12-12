import { useEffect, useRef, useState } from "react";

import {
  LOCATE_DISMISSED_KEY,
  locateSentence,
  readFix,
  type CrewFix,
} from "./geolocation";

/**
 * Where the crew is, on the chart (SCRUM-739): **Locate me** asks the browser and the page flies
 * there. On a page that opens with no course the ask happens by itself, once; a refusal, a missing
 * position or a slow browser says so in a notice instead of leaving the chart on the wrong water.
 * The notice is dismissible, and a dismissal is remembered, so the prompt does not come back.
 */
export function CrewLocation({
  askOnLoad,
  onLocate,
}: {
  /** True when the page opened without a course: a course wins over the crew's position. */
  askOnLoad: boolean;
  onLocate: (fix: CrewFix) => void;
}) {
  const [notice, setNotice] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const asked = useRef(false);
  const locate = useRef(onLocate);

  const settle = (outcome: Awaited<ReturnType<typeof readFix>>) => {
    setAsking(false);
    if (outcome.kind === "position") {
      setNotice(null);
      locate.current(outcome.fix);
      return;
    }
    setNotice(locateSentence(outcome.kind));
  };

  const ask = () => {
    setAsking(true);
    void readFix(navigator.geolocation).then(settle);
  };

  useEffect(() => {
    locate.current = onLocate;
  }, [onLocate]);

  useEffect(() => {
    if (!askOnLoad || asked.current) {
      return;
    }
    // A browser without the API cannot be asked, and there is nothing the crew could do about
    // it: the chart stays on its own centre rather than opening with a notice about a missing API.
    if (navigator.geolocation === undefined) {
      return;
    }
    asked.current = true;
    if (window.localStorage.getItem(LOCATE_DISMISSED_KEY) === "1") {
      return;
    }
    // The first ask only, and its answer is the first thing to set state: a state change made here
    // would render the chart twice on open.
    void readFix(navigator.geolocation).then(settle);
    // `settle` is a fresh closure each render; the ask happens once, on the load this effect sees.
  }, [askOnLoad]);

  return (
    <div className="pointer-events-none absolute bottom-[3.2rem] left-[0.9rem] z-[2] flex max-w-[min(24rem,calc(100%-1.8rem))] flex-col items-start gap-[0.4rem]">
      <button
        type="button"
        className="pointer-events-auto cursor-pointer rounded-[0.4rem] border border-hairline bg-panel/95 px-[0.55rem] py-1 font-[inherit] text-[0.78rem] text-ink shadow-lg hover:border-accent hover:text-accent"
        data-testid="locate-crew"
        title="Centre the chart on your position"
        onClick={ask}
      >
        {asking ? "Locating…" : "Locate me"}
      </button>
      {notice === null ? null : (
        <p
          role="status"
          className="pointer-events-auto m-0 flex items-start gap-[0.5rem] rounded-[0.4rem] border border-hairline bg-panel/95 px-[0.55rem] py-[0.4rem] text-[0.75rem] text-ink shadow-lg"
          data-testid="location-notice"
        >
          <span>{notice}</span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.3rem] border border-hairline bg-transparent px-[0.4rem] py-[0.1rem] font-[inherit] text-[0.72rem] text-muted hover:border-accent hover:text-accent"
            data-testid="dismiss-location-notice"
            onClick={() => {
              window.localStorage.setItem(LOCATE_DISMISSED_KEY, "1");
              setNotice(null);
            }}
          >
            Got it
          </button>
        </p>
      )}
    </div>
  );
}
