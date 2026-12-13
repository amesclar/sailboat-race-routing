import { useEffect, useId, useRef, useState } from "react";

import {
  PLACE_SEARCH_DEBOUNCE_MS,
  PLACE_SEARCH_MIN_CHARS,
  type PlaceLookup,
  placeLookupLine,
  placeLookupUrl,
} from "./places";

/**
 * The top bar's place search (SCRUM-737, reworked by SCRUM-954): it looks any place up by name as
 * the crew types, through the API's Nominatim route, and a picked place is what the page flies the
 * chart to. Nothing is saved and no library is searched: the app keeps no notion of a saved place
 * in the bar. A failure says the lookup failed rather than sitting on `Looking…`.
 *
 * The bar's clear control takes the place off the chart, and the words that found it go with it, or
 * the field still names a place the chart no longer marks (SCRUM-1095). The bar remounts this field
 * for a clear, which is the one reset that needs no effect: a fresh field holds no words and asks
 * nothing until the crew types.
 */
export function PlaceSearch({ onPick }: { onPick: (place: PlaceLookup) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PlaceLookup[]>([]);
  const [status, setStatus] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [message, setMessage] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const host = useRef<HTMLDivElement>(null);

  // Asked after a pause and dropped when the words change again, so a fast typist's last keystroke
  // is the only request that can land.
  useEffect(() => {
    const words = query.trim();
    if (words.length < PLACE_SEARCH_MIN_CHARS) {
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void fetch(placeLookupUrl(words), { signal: controller.signal })
        .then(async (response) => {
          if (!response.ok) {
            throw new Error(`the lookup answered ${response.status}`);
          }
          return (await response.json()) as PlaceLookup[];
        })
        .then((places) => {
          if (controller.signal.aborted) {
            return;
          }
          setResults(places);
          setActive(0);
          setStatus("ready");
        })
        .catch((reason: unknown) => {
          if (controller.signal.aborted) {
            return;
          }
          setResults([]);
          setStatus("error");
          setMessage(reason instanceof Error ? reason.message : "the lookup failed");
        });
    }, PLACE_SEARCH_DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  // A pick leaves the crew's own words in the field and closes the list; typing again asks again.
  const choose = (place: PlaceLookup) => {
    onPick(place);
    setOpen(false);
  };

  return (
    <div
      ref={host}
      className="relative"
      onBlur={(event) => {
        // A click on a result happens inside this host; anything else closes the list.
        if (!host.current?.contains(event.relatedTarget as Node | null)) {
          setOpen(false);
        }
      }}
    >
      <input
        type="search"
        className="w-48 rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.3rem] font-[inherit] text-[0.85rem] text-ink"
        aria-label="Location search"
        placeholder="Search a place"
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={open && results.length > 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        value={query}
        onChange={(event) => {
          const next = event.target.value;
          setQuery(next);
          // The field's own handler says what is happening, so the effect only waits and asks: a
          // state change made inside an effect would render twice for every keystroke.
          if (next.trim().length < PLACE_SEARCH_MIN_CHARS) {
            setResults([]);
            setStatus("idle");
            setOpen(false);
          } else {
            setStatus("loading");
            setOpen(true);
          }
        }}
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            setOpen(false);
            return;
          }
          if (!open && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
            setOpen(results.length > 0);
            return;
          }
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            if (results.length === 0) {
              return;
            }
            const step = event.key === "ArrowDown" ? 1 : -1;
            setActive((index) => (index + step + results.length) % results.length);
            return;
          }
          if (event.key === "Enter" && open && results.length > 0) {
            event.preventDefault();
            choose(results[active]);
          }
        }}
      />
      {open && (
        <div className="absolute left-0 top-[calc(100%+0.3rem)] z-20 w-80 rounded-[0.4rem] border border-hairline bg-panel p-[0.3rem] shadow-lg">
          <p className="px-[0.4rem] py-[0.2rem] text-[0.7rem] text-muted" aria-live="polite">
            {status === "loading" && "Looking the place up…"}
            {status === "error" && `The lookup failed: ${message}.`}
            {status === "ready" &&
              (results.length === 0
                ? `No place matches “${query.trim()}”.`
                : `Places that match “${query.trim()}”.`)}
          </p>
          <ul id={listId} role="listbox" aria-label="Places" className="flex flex-col">
            {results.map((place, index) => (
              <li key={`${place.name}-${place.latitude}-${place.longitude}`} role="none">
                <button
                  type="button"
                  role="option"
                  id={`${listId}-${index}`}
                  aria-selected={index === active}
                  className={`flex w-full flex-col items-start gap-[0.1rem] rounded-[0.3rem] px-[0.4rem] py-[0.25rem] text-left text-[0.8rem] ${
                    index === active ? "bg-sea text-ink" : "text-ink hover:bg-sea"
                  }`}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => choose(place)}
                >
                  <span className="font-bold">{placeLookupLine(place)}</span>
                </button>
              </li>
            ))}
          </ul>
          {status === "ready" && results.length > 0 ? (
            <p className="px-[0.4rem] py-[0.2rem] text-[0.65rem] text-muted">
              Place names from OpenStreetMap, under the ODbL.
            </p>
          ) : null}
        </div>
      )}
    </div>
  );
}
