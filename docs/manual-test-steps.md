# Put a manual check in a key test ticket

`./dev steps` puts one section of [manual-checks.md](manual-checks.md) in the description of a key
test ticket, with a marker after every criterion. The tester edits that description with the results,
so the steps and what was seen stay in one place (SCRUM-1052, SCRUM-1348). The description carries a
line that links to the master test ticket, whose description holds the shared setup and rules
(SCRUM-1273).

## Use it

```sh
./dev steps SCRUM-1050 SCRUM-892 SCRUM-1103
SCRUM-1103 test steps added
```

The first key is the master test ticket of the round: its description must hold the setup block. The
middle argument names the section to load, and is found the way `./dev checks` finds it — a
case-insensitive part of a `##` heading. The last key is the key test ticket that receives the
description; it comes last because it changes most often. The description opens with `[agent]`, then one line:
`For environment setup see SCRUM-1050.` with the master key linked to that ticket, then a stamp line
`Steps updated <date time> PST, docs at develop <short hash>.` (SCRUM-1388), then the section's steps.

The script checks the master first. It stops with a sentence and writes nothing when the master
description has no setup block. Run `./dev add-startup SCRUM-1050` first.

A second run finds the pointer line and updates the description. It prints
`SCRUM-1103 test steps updated` and adds no second copy. It keeps line 1 as the tester left it — if
the tester removed `[agent]`, the line stays gone — and replaces the pointer, the stamp and the steps. So a
second run loses the tester's marks in the steps: run it again only at key start or when the owner
asks.

## Put the setup block in the master once

The setup block — the setup every key needs — is the same for the whole round. Write it once, in the
master test ticket's description, before the key tickets (SCRUM-1070):

```sh
./dev add-startup SCRUM-1050
SCRUM-1050 start block added
```

One key, no section. The script writes a `Start block — SCRUM-1050` heading and the block under it
into the master description, with no markers, because setup is not a criterion. A second run replaces
only that section, up to the next heading or the end of the description, and prints
`SCRUM-1050 start block updated`. Each key test ticket holds one pointer line instead of the whole
block, so a round with thirty keys carries the setup one time.

At the cut, write the goal first, run `./dev add-startup`, then add the summary table at the top,
after the goal and before the setup block.

## Check the round before it starts

`./dev preflight` checks a round's keys before testing starts and again at key start (SCRUM-1414).
It reads `docs/manual-checks.md`, `fixtures/data/manifest.json` and the round record
(`docs/manual-rounds.json`):

```sh
./dev preflight --round SCRUM-1088    # the keys of that round, in run order
./dev preflight SCRUM-1355 SCRUM-1270 # the keys named
./dev preflight                        # every key section on the page
```

It reports four kinds of finding for each key:

- **data:** every set the key loads with `./dev data load <id>` exists in the manifest, names the
  key in its tickets and matches the System setup label; a key that needs no set says `needs no test
  data set`, and manifest problems from `./dev data check` are listed too. No step names data that no
  manifest set serves (SCRUM-1372).
- **execution:** every step has a bold **Action** that names a screen, fold, control or field, and an
  **Expected** result; the section has its Goal, System setup and Initial app state, and its steps
  number from 1 without a gap.
- **command:** every `./dev <command>` exists in `./dev help`; no step or the shared start block
  names the old develop-freeze model, a bare `git switch develop` or `pull develop`.
- **overlap:** two keys ask for the same validation; the report names the key that keeps the check
  and the step to trim from the other.

It exits 0 when every key passes, 1 when there is any finding, and 2 on bad usage. Record the result
on the key test ticket or the master test ticket before the key starts; run it before the round
opens and at each key start.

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

- It reads the section with `scripts/manual_checks.py`, so the description is the text `./dev checks`
  prints for the same section: every criterion with `✅ / ❌ / ⚠️` after it.
- With `--startup` it writes the start block into the master description instead: the heading
  `Start block — SCRUM-<master>` and the block, with no markers.
- It sends the text in Jira's own format, so the steps arrive as a list with its code blocks, bold,
  italic, inline code and links.
- For the key test ticket it reads the master description first and checks for the setup heading.
  Then it reads the key description. When the pointer line is there, it keeps what is before it and
  writes the pointer and steps again; when it is not, it replaces the description with `[agent]`,
  the pointer and the steps.
- It prints what it did and exits non-zero when the request is refused, so a failed write does not
  look like a success.

## What it does not do

- On a first write it writes `[agent]` on line 1; the tester may remove that line when they start
  their results, and a later run keeps line 1 as it is.
- It touches no comment and no other ticket. The master ticket's goal and summary table stay as
  written; `--startup` replaces only its own section.
- It writes one section per call. A round that runs four keys takes four calls.
