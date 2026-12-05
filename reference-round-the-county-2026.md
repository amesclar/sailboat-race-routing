# Reference race: Round the County 2026

The fixed comparison case for routing work: one race, one boat, and the numbers its result was
scored from. Every figure below is transcribed from the two published results pages on the date
noted; where a fact is not on those pages it says so.

- **Race:** Round the County 2026, November 7–8, 2026, Orcas Island Yacht Club and Friday Harbor
  Sailing Club.
- **Example boat:** Margaret II, sail number USA 46344, skipper David Shepherdson, rated in
  **PHRF 2** and in **ORC 3** — the same boat and the same two days, scored twice, which is what
  makes it useful as a comparison case. The class, **J/120**, is supplied by the requester and is
  not stated on either results page.
- **Sources, read 2026-12-05:**
  - PHRF, division PHRF 2: <https://roundthecounty.com/pastRTCresults/rtc2026-phrf.html>
  - ORC, division ORC 3: <https://roundthecounty.com/pastRTCresults/rtc2026-orc.html>
  - Both pages were fetched as raw HTML and every figure below was read cell by cell from the tables,
    not from rendered text. Each page declares itself a fixed copy made 2026-11-19 21:52 UTC from the
    results database, so the numbers are the final ones rather than a live, shifting table.

## Scoring, as the results pages state it

- PHRF and multihull: **time-on-distance**.
- ORC: **5-band time-on-time**.
- **Combined corrected time over both days** (SI 15) decides the division places.
- Penalties: OCS/DNF/RET slowest plus 1 hour, DNS/DSQ/DNC plus 2 hours, DNE plus 24 hours.

## Margaret II in PHRF 2

PHRF rating **51**, start **2**.

| Day | Course | Finish | Elapsed | Corrected |
| --- | --- | --- | --- | --- |
| Saturday | Short | 11:00:58 | 2:10:58 | 1:58:11 |
| Saturday | Full | 13:56:58 | 5:06:58 | 4:40:16 |
| Sunday | Short | 11:03:46 | 2:13:46 | 1:59:11 |
| Sunday | Full | 13:31:55 | 4:41:55 | 4:12:45 |

- Saturday day score, division corrected: 4:40:16 — place 2.
- Sunday day score, division corrected: 4:12:45 — place 2.
- **Combined: 8:53:01 corrected, 2nd of 9 in PHRF 2**; 19th in the PHRF overall.
- Total elapsed over both days: 9:48:53.

Division context: Hooligan (USA 75111, rating 48) won with 8:42:35 and Nefarious (53, rating 57)
was third with 8:55:34.

## Margaret II in ORC 3

ORC rating **1.2005 Saturday / 1.3017 Sunday**, start **2**. ORC 3 sailed the full course on both
days.

| Day | Course | Finish | Elapsed | Corrected |
| --- | --- | --- | --- | --- |
| Saturday | Short | 11:00:58 | 2:10:58 | 2:37:13 |
| Saturday | Full | 13:56:58 | 5:06:58 | 6:08:30 |
| Sunday | Short | 11:03:46 | 2:13:46 | 2:54:07 |
| Sunday | Full | 13:31:55 | 4:41:55 | 6:06:58 |

- Saturday day score, division corrected: 6:08:30 — place 2.
- Sunday day score, division corrected: 6:06:58 — place 2.
- **Combined: 12:15:28, 2nd of 12 in ORC 3**; 22nd in the ORC overall.
- Total elapsed over both days: 9:48:53, the same as the PHRF line, because it is the same race.

Division context: Hooligan (rating 1.2023/1.3063) won with 11:59:13 and Lodos (1.2072/1.3134) was
third with 12:17:22.

## What this data can and cannot be compared against

- **Within a division, the corrected placing is the comparison.** Across divisions it is not: the
  two fleets were scored by different methods.
- **ORC corrected times are longer than elapsed time on this boat**, because both multipliers exceed
  1 (5:06:58 elapsed becomes 6:08:30 corrected on Saturday). Reading an ORC corrected time as if it
  were elapsed understates nothing; it is a different quantity.
- **PHRF and ORC corrected times are not comparable as absolute values**, neither with each other nor
  across boats. Only the ordering inside a division, and the elapsed times themselves, are directly
  usable.
- **The elapsed lines are the routing target.** Both scoring systems were computed from the same
  elapsed times, so a model that predicts elapsed time per course is checked against one set of
  numbers, not two.
- **Two course columns per day, one of them scored.** Both division headers say the same thing,
  `Start 2 · Saturday: full course · Sunday: full course` — PHRF 2 as well as ORC 3 — and both tables
  still publish a short-course and a full-course line for each boat on each day. The full-course line is
  the one that counted: Margaret II's day-score corrected times (4:40:16 Saturday, 4:12:45 Sunday) are
  her full-course corrected times, not her short-course ones (1:58:11, 1:59:11). Treat the short-course
  line as recorded but not scored, and make a routing comparison say which line it reproduces. The
  course geometry, the wind and the current for 7–8 November 2026 are not on these pages and are not
  recorded here.
- **Crew and boat configuration are not on these pages.** They are inputs a routing comparison needs
  and this record does not supply.
