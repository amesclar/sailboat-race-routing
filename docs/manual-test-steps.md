# Put a manual check on the round ticket

`./dev steps` puts one section of [manual-checks.md](manual-checks.md) on the manual test ticket as a
comment, with a marker after every criterion. The tester edits that comment with the results, so the
steps and what was seen stay in one place (SCRUM-1052).

## Use it

```sh
./dev steps SCRUM-1050 SCRUM-892
SCRUM-892 test steps added
```

The first key is the manual test ticket: the comment goes there. The second key names the section to
run, and is found the way `./dev checks` finds it — a case-insensitive part of a `##` heading. The
comment opens with `Test plan — SCRUM-892`, then that section's steps.

A second run finds that line and updates the comment it posted. It prints `SCRUM-892 test steps
updated` and adds no second copy, so a round carries one comment per section.

## Put the start block on the round once

The start block — the setup every section needs — is the same for the whole round. Post it once, on
the round ticket, before the sections (SCRUM-1070):

```sh
./dev add-startup SCRUM-1050
SCRUM-1050 start block added
```

One key, no section. The comment opens with `Start block — SCRUM-1050`, and a second run updates it.
`./dev steps` holds the steps alone, so a round with thirty sections carries the block one time.

## Before you start

The script needs the same three variables `scripts/jira-attach.sh` reads, set and exported in
`~/.zshrc`:

| Variable | What it holds |
| --- | --- |
| `JIRA_DOMAIN` | The site's address. A scheme, a trailing slash and an `.atlassian.net` suffix are accepted. |
| `JIRA_EMAIL` | The address the Jira account signs in with. |
| `JIRA_API_TOKEN` | A token from the Atlassian account's security page. |

A missing variable stops the script and names it. No value is in this repository.

## What it does

- It reads the section with `scripts/manual_checks.py`, so the comment is the text `./dev checks`
  prints for the same section: every criterion with `✅ / ❌ / ⚠️` after it.
- With `--startup` it posts the start block instead: one comment per round, with no markers, because
  setup is not a criterion.
- It sends that text as a comment in Jira's own format, so the steps arrive as a list with its code
  blocks, bold, italic, inline code and links.
- It lists the round's comments first. A comment that opens with this section's marker is updated;
  otherwise a new one is posted.
- It prints Jira's answer and exits non-zero when the request is refused, so a failed post does not
  look like a success.

## What it does not do

- It writes no `[agent]` marker. The tester's own account posts the comment, so it is that person's
  note, not an agent's write.
- It changes no other comment and no description. The round's plan stays as the cut wrote it.
- It posts one section per call. A round that runs four sections takes four calls.
