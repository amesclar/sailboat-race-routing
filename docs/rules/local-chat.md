<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/chat.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Timestamps in a chat reply

- **Open every chat reply with the local time.** The first line is `[YYYY-MM-DD HH:MM ZONE]`, read
  from the machine's clock when the reply starts, with the zone named and the offset it carries. The
  reply is that of its first line, so the stamp is not added at the end.
- **The stamp is a reading for the reader, not product data.** It carries the reader's zone. The rule
  that every time in the product is stored in UTC and shown in the event's local zone does not apply
  here.
- **Chat only.** A tracker write keeps `[agent]` on its first line and needs no stamp. A ticket, a page
  or a comment carries its own date where it needs one; a reply that becomes a page drops the stamp.
