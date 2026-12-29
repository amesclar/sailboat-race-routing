<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/chat.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Timestamps in a chat reply

- **Open every chat reply with the local time.** The first line is `[YYYY-MM-DD HH:MM ZONE]`, from
  the machine's clock when the reply starts, with the zone and its offset named. The reply is that
  of its first line; the stamp is not added at the end.
- **The stamp is for the reader, not product data.** It carries the reader's zone; product times
  stay in UTC and are shown in the event's local zone.
- **Chat only.** A tracker write keeps `[agent]` on line 1 and no stamp; a reply that becomes a
  page drops the stamp.
