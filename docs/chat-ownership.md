# Chat file ownership for parallel chats

Use this page at the start of each parallel chat. Point the chat here and name the chat it is.
Before archiving a chat, use [chat-wrapup.md](chat-wrapup.md).

Chat names use `<version>-<role>`: `x.x.x-dev`, `x.x.x-mt`, `x.x.x-ux` and `x.x.x-other`, where
`x.x.x` is the iteration version (for example `0.2.7-mt`). Each new iteration opens new chats with
its own version in the name.

Suggested start line:

> Read `docs/chat-ownership.md`. This chat is `<chat name>`. Do not edit files outside that chat's
> list. You may read files outside the list. If you need to change a file outside the list, stop and
> name the file and the chat that owns it; do not edit it.

Suggested first message (three lines):

> Read `docs/chat-ownership.md`. This chat is `<chat name>`. Read the start pack, post a 5-line
> state summary, then wait for topic 1.

## Start pack

Read these before anything else:

- This page.
- The newest decision log (`docs/plans/decisions-<version>.md`), the one before it, and the last
  retrospective (`docs/retro/YYYY-MM-DD.md`).
- The iteration package page (`docs/plans/iteration-<version>-YYYY-MM-DD.md`).
- `docs/freeze.json`.
- The previous chat's wrap-up comment and findings page, for the open-items table
  (`docs/retro/YYYY-MM-DD-<chat>.md`); the master test ticket when a round is open.

Then post a state summary of no more than five lines: where the iteration stands, the open items
and the proposed first topics. Wait for topic 1.

| Chat | Owns | Main files and tickets |
| --- | --- | --- |
| `x.x.x-dev` | Code, merges, release cut, shared docs and rules. | `apps/**`, `scripts/**`, `VERSION`, both manifests, `docs/release-notes.md`, `docs/freeze.json`, `docs/README.md`, `docs/chat-ownership.md`, `docs/chat-wrapup.md`, `docs/helper-handoff.md`, `docs/plans/**`, the final retrospective `docs/retro/YYYY-MM-DD.md`, `.rules/**` and `docs/rules/**`. |
| `x.x.x-mt` | Manual testing, test steps and data, round tickets and triage. | `docs/manual-checks.md`, `docs/manual-rounds.json`, `docs/retro/YYYY-MM-DD-x.x.x-mt.md`, the master and key test tickets. Sends code findings to `x.x.x-dev`. |
| `x.x.x-ux` | Mock-ups, screen reviews, flow and use-case notes. | Mock-up HTML pages, design and review docs, `docs/retro/YYYY-MM-DD-x.x.x-ux.md`. No app code, test steps or release files. |
| `x.x.x-other` | Side-line work outside app features. | SCRUM-1375, SI/NOR course documents and GPX, course fixtures, its own docs, `docs/retro/YYYY-MM-DD-x.x.x-other.md`. No release or test files. |

## Shared files

- **`docs/README.md`:** `x.x.x-dev` owns the page. Each chat adds only its own row in its pull
  request and rebases on `develop` before merge. If two chats add rows together, the second chat
  resolves the conflict and re-runs `python3 scripts/rules.py check`.
- **`docs/chat-ownership.md` and `docs/chat-wrapup.md`:** only `x.x.x-dev`.
- **`docs/retro/`:** each chat owns its own input file `docs/retro/YYYY-MM-DD-<chat>.md`. `x.x.x-dev`
  owns the final `docs/retro/YYYY-MM-DD.md`.
- **`docs/manual-checks.md` and `docs/manual-rounds.json`:** only `x.x.x-mt`. Other chats send a
  step or data change to `x.x.x-mt`.
- **`docs/release-notes.md`, `VERSION`, both manifests and `docs/freeze.json`:** only `x.x.x-dev`.
- **`.rules/**` and `docs/rules/**`:** one chat changes the source, runs
  `python3 scripts/rules.py render`, and names the change to the others.

## Helper chats

- **A helper chat does one ticket owned by another chat,** usually `x.x.x-other`, `x.x.x-mt` or
  `x.x.x-ux`.
- **The dev chat prepares the ticket and the ready note.** The ticket holds the scope, files,
  branch, contract and checks. The ready note holds the start line, filled in.
- **The start line names the chat and the ticket key.**
  [helper-handoff.md](helper-handoff.md) holds the shared steps and the done, blocked and
  dev-answer message formats.
- **The helper opens the pull request; the dev chat merges it.** The owner copies the helper's
  done or blocked message to the dev chat, and copies the dev answer back when the helper is
  blocked.
- **The ticket's ownership line is the helper's file list.** It names the files that helper may
  edit, even when that chat's normal list is smaller.

## Chat-specific guidelines

### `x.x.x-dev`

- Own the code merges, the release cut, the testing branch and the round record (`docs/freeze.json`).
- Do not edit test steps. Send a step or data change to `x.x.x-mt`.
- Set `round_closed: true` in `docs/freeze.json` when the owner closes the master test ticket;
  the cut pull request clears the record.
- Own the final retrospective and include each chat's input page.
- Keep `docs/README.md` in step with the docs changes.

### `x.x.x-mt`

- Own the manual test steps, test data, master ticket and key test tickets.
- Send code findings to `x.x.x-dev`. Do not edit app code, release files or shared docs.
- Use a key test ticket for each key. Load steps at key start and update the master summary table.
- Write `docs/retro/YYYY-MM-DD-x.x.x-mt.md` before archive, using `docs/chat-wrapup.md`.

### `x.x.x-ux`

- Own mock-ups, screen reviews, flow and use-case notes.
- Do not edit app code, test steps or release files. Send code changes to `x.x.x-dev`, and test-step
  changes to `x.x.x-mt`.
- Record each agreed design decision in the design or review doc.
- Write `docs/retro/YYYY-MM-DD-x.x.x-ux.md` before archive, using `docs/chat-wrapup.md`.

### `x.x.x-other`

- Own side-line work outside app features: SCRUM-1375, the SI/NOR course documents and GPX, and the
  course fixtures.
- Do not edit release or test files. Send app code changes to `x.x.x-dev`.
- Write `docs/retro/YYYY-MM-DD-x.x.x-other.md` before archive, using `docs/chat-wrapup.md`.

## Rules

- One chat owns each file or folder. A file must appear in only one chat's list.
- If no chat owns a file, ask the owner before you edit it.
- If you need a change outside your list, name the file and the owning chat. Do not edit it.
- Rebase on `develop` and merge one pull request at a time. Round fixes then merge into the
  testing branch named in `docs/freeze.json`; `develop` stays open for code.
- Write your findings page before archive, as `docs/chat-wrapup.md` says.
- This table is for the parallel chats of the current iteration. Update it when the chats or owners
  change; a new iteration uses its own version in the chat names.
- The decisions behind this table are in
  [plans/iteration-0-2-7-2026-12-26.md](plans/iteration-0-2-7-2026-12-26.md).
