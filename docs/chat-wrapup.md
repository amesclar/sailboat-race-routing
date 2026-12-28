# Chat wrap-up for parallel chats

Use this page at the end of each parallel chat, before the chat is archived. It says what to write
and where it goes. At the start of the chat, use [chat-ownership.md](chat-ownership.md).

Chat names use `<version>-<role>`: `x.x.x-dev`, `x.x.x-mt`, `x.x.x-ux` and `x.x.x-other`, where
`x.x.x` is the iteration version. Each new iteration opens new chats with its own version in the
name.

## When to wrap up

- Wrap up when the chat's work is done, paused, or about to be archived.
- Update Jira first: ticket status, comments, merge hashes and links.
- Add one `[agent]` comment to the iteration's shared wrap-up ticket with your findings and open
  items (see [The wrap-up ticket](#the-wrap-up-ticket)).
- Then write the chat's findings page and merge it.
- Do not use the findings page in place of Jira or the repository record. Link to them instead.

## The wrap-up ticket

- Each iteration has **one shared wrap-up ticket** for all its chats. It sits under Tooling MVP and
  opens at round close, when the master test ticket closes (SCRUM-1413). For 0.2.7, SCRUM-1413
  covers the 0.2.6 wrap-up and the 0.2.7 start.
- Each chat adds **one `[agent]` comment** to that ticket before it archives. The comment gives what
  the chat covered, the findings not yet in Jira or the repository, and the open items with one
  owner and next step.
- Do not open a separate ticket for each chat's wrap-up.
- `x.x.x-dev` writes the retrospective docs in one pull request, using the comments and the per-chat
  findings pages. It moves the shared wrap-up ticket to Done when the retrospective is complete.

## What to write

Keep the page short. It is input for the retrospective, not a copy of the ticket list.

- **What this chat covered.** One or two lines with links to the main tickets, comments and files.
- **What went well.**
- **What slowed the work.**
- **Findings not yet in Jira or the repository.** Facts, observations, decisions and questions that
  are recorded nowhere else. Do not copy ticket history.
- **Questions for the retrospective.**
- **Open issues and handoff.** Each open item names one owner and the next step.

## Where it goes

- **Per-chat input:** `docs/retro/YYYY-MM-DD-<chat>.md`. Use the chat name from
  [chat-ownership.md](chat-ownership.md), in the `x.x.x-<role>` form. For example, for 0.2.7:
  `2026-12-26-0.2.7-dev.md`, `...-0.2.7-mt.md`, `...-0.2.7-ux.md` and `...-0.2.7-other.md`. Use the
  date the chat is wrapped up.
- **Final retrospective:** `docs/retro/YYYY-MM-DD.md`, owned by `x.x.x-dev` for that iteration. The
  date is the round close date. It combines the per-chat input pages and the owner's notes.
- **Index:** each chat adds its own row to [README.md](README.md) in its pull request and rebases on
  `develop` before merge. If two chats add rows together, the second resolves the conflict and
  re-runs `python3 scripts/rules.py check`.
- **Ownership:** each chat owns only its own findings page. `x.x.x-dev` owns the final
  retrospective. See [chat-ownership.md](chat-ownership.md).

## Start pack for the next chat

At wrap-up, name the next chat's start pack in the wrap-up ticket comment and in the "Open
issues and handoff" section:

- the new chat's name and its three-line first message, as
  [chat-ownership.md](chat-ownership.md#start-pack) gives it;
- the files to read first, in the start-pack order;
- for the dev chat: the first two or three topics, each with its question and a pointer to the page
  or ticket that holds the detail, so the next chat starts with a topic and not a blank page.

## Template

```markdown
# Chat wrap-up — x.x.x-mt

- **Recorded:** YYYY-MM-DD, by the agent from the `<chat name>` chat
  ([SCRUM-XXXX](https://nehes.atlassian.net/browse/SCRUM-XXXX)), on the shared wrap-up ticket.
- **Round:** x.x.x, master test ticket
  ([SCRUM-XXXX](https://nehes.atlassian.net/browse/SCRUM-XXXX)).
- **Status:** chat input for the x.x.x retrospective.

## What this chat covered

- One or two lines with links to the main tickets and files.

## What went well

- ...

## What slowed the work

- ...

## Findings not yet in Jira or the repository

- ...

## Questions for the retrospective

- ...

## Open issues and handoff

| Issue | State | Owner | Next step |
| --- | --- | --- | --- |
| SCRUM-XXXX | Open | Agent | ... |
```

## Before you archive

- Jira tickets have their final status, comments and links.
- The chat's findings and open items are in one `[agent]` comment on the shared wrap-up ticket.
- The findings page is merged and its row is in `docs/README.md`.
- Each open item names one owner and one next step.
- The start pack for the next chat is named: chat name, first message, files to read and the first
  topics.
- No file outside the chat's list was edited without the owning chat.
