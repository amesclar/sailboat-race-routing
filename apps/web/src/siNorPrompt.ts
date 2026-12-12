/**
 * The prompt from `docs/si-nor-intake.md`, verbatim.
 *
 * It is duplicated here because the page cannot read the docs at runtime; change the contract page
 * and this string in the same commit, or the pane starts asking for a different object.
 */
export const SI_NOR_PROMPT = `You are extracting race course data from a Notice of Race (NOR) and Sailing Instructions (SI) for a
sailboat race, for a route planner that cannot read prose.

Rules for your answer:
- Use only the attached documents. Do not use general knowledge of the venue or the race.
- Answer all ten questions. If a document does not say, use null and add that question number to
  "unanswered". Never guess a coordinate, a rounding side or a time.
- For every answer, name the document and the section it came from in "source".
- Copy coordinates exactly as printed into "coordinate_as_written", and also give decimal degrees in
  WGS84. If the printed value is degrees and decimal minutes, convert it and keep the original
  string. Latitude is negative south of the equator, longitude negative west of Greenwich.
- Give times as 24-hour local time with the event's time zone named separately.
- If the documents describe more than one course, return every course and say which divisions sail
  which one. Do not merge them.
- Return one JSON object only. No prose before or after it, no Markdown code fence, no comments.

The ten questions:
1. Event: name, organizing club, venue, race date or dates, and time zone.
2. Divisions: which classes, rating systems (ORC, PHRF, one design) or fleets race, and the warning
   or start time of each.
3. Starting line: location, the marks or boats at each end, and the start procedure.
4. Course: the ordered list of marks for each course, with each mark's name, position and rounding
   side (leave to port or starboard). Say whether the course is fixed or chosen by signal on the
   day, and which divisions sail which course.
5. Finish line: location and the marks or boats at each end.
6. Changes: shortened-course rules, alternate courses and how a change is signalled.
7. Restricted areas: prohibited zones, traffic separation schemes, shoals, obstructions and any area
   the fleet must avoid, with a boundary where one is given.
8. Time limits: finish deadline, mark-rounding time limits and the scoring method.
9. Rules that affect routing: engine use, tide or current gates, mandatory waypoints and anything
   that limits where boats may sail.
10. Conflicts: amendments, addenda, and any place where the NOR and SI disagree, with which takes
    precedence.

Return the object documented in docs/si-nor-intake.md, with every key present: schema_version,
event, divisions, start_line, courses (each with legs, rounding and source), finish_line,
restricted_areas, time_limits, routing_rules, conflicts, unanswered.`;
