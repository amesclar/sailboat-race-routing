# How to follow a manual check and report a finding

The round ticket's start block comment carries the setup every section needs. The section comments
on the same ticket carry the steps. This page says how a section reads and how to mark what you see.

## How a section reads

Every section opens with its **System setup** — the stack it starts, its flags and the one data set to load, with the command that loads it. When the check needs files or data the tester makes outside the app, a **Prepare test data** block comes next, before the page is touched. Then comes its **Initial app state** — the page actions that put the screen where step 1 needs it, with the course, boat, start and plan, or `none` and what the page shows. It then numbers its steps, and each step ends with a marker. A section whose screen changed says which ticket replaced it.

When a step enters data, it names the field first and then its value or action: **Boat and polar**: choose `J/120 - Generic`; **Start date**: 7 November 2026.

## Mark each step and report a finding

Write `✅` when the step holds, `❌` when it does not, and `⚠️` when it holds but something needs a follow-up. Report a `❌` or a `⚠️` with the section, the step number and a screenshot, and open a ticket for the follow-up a `⚠️` names.
