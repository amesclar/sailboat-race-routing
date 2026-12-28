# Helper chat hand-off

Use this page for a helper chat: a chat that does one ticket owned by another chat (usually
`x.x.x-other`, `x.x.x-mt` or `x.x.x-ux`). The dev chat (`x.x.x-dev`) prepares the ticket and the
ready note. The owner opens the helper chat and pastes the start line. The helper reads this page
and the ticket, does the work, and replies with one ready-to-paste message.

## Start line

The dev chat writes the filled start line in the ticket and the ready note. The owner pastes it
as is:

> Read `docs/chat-ownership.md`. This chat is `x.x.x-<role>`. Start SCRUM-<key> as
> `docs/helper-handoff.md` says.

## Work

- Read `docs/chat-ownership.md`, then this page, then the ticket. The ticket holds the scope, the
  files you own, the branch name, the contract sections and the checks.
- Read the contract named on the ticket.
- Branch from an up-to-date `origin/develop` with the branch name on the ticket.
- Edit only the files named on the ticket. If you need another file, stop and send the Helper
  blocked message with the file and its owning chat.
- Run the checks named on the ticket. The required check is `python3 scripts/rules.py check`. Run
  the tests that cover your change.
- Commit with `SCRUM-<key>: <summary>` and the project commit footer. Push the branch and open a
  pull request to `develop` with the title `[SCRUM-<key>] <summary>`.
- Do not merge the pull request. The dev chat merges it after the required checks pass.
- Do not write to Jira or GitHub comments. The dev chat owns tracker writes and merge comments.
- Stay inside the ticket scope. Do not refactor other files.

## Helper done message

When the work is done and the pull request is open, reply with only this message in a code block,
filled in. The owner copies it to the dev chat.

```
Helper done — SCRUM-<key> (x.x.x-<role>)
PR #<n>: <url>
Branch: <name> @ <sha>
Changed: <files>
Checks: rules check pass; <tests> pass
Open: none
Ready for the dev chat to merge.
```

Fill every field. Write `Open: none` when nothing is open. If a gap or follow-up remains, list it
on the Open line and say whether the pull request is still ready to merge.

## Helper blocked message

When a decision, a missing file, a failing check you cannot fix, or unclear scope stops the work,
stop and reply with only this message in a code block, filled in. Do not guess.

```
Helper blocked — SCRUM-<key> (x.x.x-<role>)
Blocked by: <one line>
Tried: <one line>
Question: <one question>
Options: A <...>; B <...> (my pick: <A>)
Branch: <name> @ <sha>, <pushed/not pushed>
```

## Dev answer message

The dev chat replies with this message. The owner copies it back to the helper.

```
Dev answer — SCRUM-<key>
Decision: <answer>
Continue on branch <name>. PR to `develop`. Do not merge.
```

## If the helper stops without a hand-off message

The owner pastes the helper's last text to the dev chat. The dev chat reads the branch and the
pull request and decides the next step.
