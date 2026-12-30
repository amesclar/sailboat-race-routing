# Upload a file to a Jira ticket

`scripts/jira-attach.sh` puts one or more files on one Jira ticket. A tester uses it to attach the
screenshots to the key test ticket whose test they show (SCRUM-1009, SCRUM-1348, SCRUM-1459).

## Before you start

The script needs three environment variables, set and exported in `~/.zshrc`:

| Variable | What it holds |
| --- | --- |
| `JIRA_DOMAIN` | The site's address, for example `your-site.atlassian.net`. The scheme, a trailing slash and an `.atlassian.net` suffix are all accepted or stripped. |
| `JIRA_EMAIL` | The address the Jira account signs in with. |
| `JIRA_API_TOKEN` | A token from the Atlassian account's security page. |

The script stops and names the variable when one is missing. No value is in this repository, and none
belongs in it.

## Use it

```sh
scripts/jira-attach.sh SCRUM-918 screenshot.png
scripts/jira-attach.sh SCRUM-918 one.png two.png
scripts/jira-attach.sh SCRUM-918 "one.png, two.png"
```

The first argument is the ticket key. The remaining arguments are the file names inside
`~/Downloads`, as separate arguments or as a comma-separated list with spaces. Every file must be
there: the script checks them all first, refuses a name it cannot find, and prints the path it tried.
No file uploads when one is missing. On success it prints one line per file:
`Uploaded /Users/<you>/Downloads/screenshot.png to SCRUM-918.`

## What it does

- It posts each file to `/rest/api/3/issue/<KEY>/attachments` with the account's basic credentials
  and the `X-Atlassian-Token: no-check` header the attachment endpoint asks for.
- `--fail-with-body` makes a refusal exit non-zero and print Jira's own answer, so a failed upload does
  not look like a success.

## What it does not do

- It reads `~/Downloads` only. A file elsewhere is copied there first, or the script is run with the
  name it has in that folder.
- It does not check the type or the size. Jira decides what it accepts.
- It writes no comment and marks nothing. A note an agent posts starts with `[agent]`
  (`.rules/local/agents.md`); an attached file is not a note.

## Where the owner keeps it

The owner keeps a copy at the root of their checkout until the next cut, then uses this one. The
repository's copy is the one a fresh clone carries.
