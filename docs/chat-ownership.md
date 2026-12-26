# Chat file ownership for 0.2.7

Use this page at the start of each parallel chat. Point the chat here and name the chat it is.

Suggested start line:

> Read `docs/chat-ownership.md`. This chat is `<chat name>`. Do not edit files outside that chat's
> list. You may read files outside the list. If you need to change a file outside the list, stop and
> name the file and the chat that owns it; do not edit it.

| Chat | Owns | Main files and tickets |
| --- | --- | --- |
| `0.2.7-dev` | Code, merges, release cut, shared docs and rules. | `apps/**`, `scripts/**`, `VERSION`, both manifests, `docs/release-notes.md`, `docs/freeze.json`, `docs/README.md`, `docs/plans/**`, `.rules/**` and `docs/rules/**`. |
| `0.2.7-mt` | Manual testing, test steps and data, round tickets and triage. | `docs/manual-checks.md`, `docs/manual-rounds.json`, the master and key test tickets. Sends code findings to `0.2.7-dev`. |
| `0.2.7-ux` | Mock-ups, screen reviews, flow and use-case notes. | Mock-up HTML pages, design and review docs. No app code, test steps or release files. |
| `0.2.7-other` | Side-line work outside app features. | SCRUM-1375, SI/NOR course documents and GPX, course fixtures, and its own docs. No release or test files. |

## Rules

- One chat owns each file or folder. A file must appear in only one chat's list.
- If no chat owns a file, ask the owner before you edit it.
- If you need a change outside your list, name the file and the owning chat. Do not edit it.
- Rebase on `develop` and merge one pull request at a time.
- This table is for the 0.2.7 parallel chats. Update it when the chats or owners change.
- The decisions behind this table are in
  [plans/iteration-0-2-7-2026-12-26.md](plans/iteration-0-2-7-2026-12-26.md).
