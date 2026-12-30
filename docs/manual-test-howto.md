# How to follow a manual check and report a finding

The master test ticket's description carries the setup every key needs. Each key test ticket's
description starts with a line that links to it, then the steps. This page says how a section reads
and how to mark what you see.

## How a section reads

Every section opens with its **Goal** — one sentence saying what the check proves or what the tester should see — then its **System setup**: the stack it starts, its flags and the one data set to load, with the command that loads it. When the check needs files or data the tester makes outside the app, a **Prepare test data** block comes next, before the page is touched. Then comes its **Initial app state** — the page actions that put the screen where step 1 needs it, with the course, boat, start and plan, or `none` and what the page shows. It then numbers its steps, and each step ends with a marker. A section whose screen changed says which ticket replaced it.

Each **Action** names where to act first, then the action: **Plan Results**: press **Save this plan** in the **Saved plans** card. When a step enters data, it names the field first and then its value or action: **Boat and polar**: choose `J/120 - Generic`; **Start date**: 7 November 2026.

## Mark each step and report a finding

Edit the key test ticket description in place. Keep the marker that matches, delete the others, and
write the result beside the step. You may remove the `[agent]` line when you start. Close the key
test ticket when its test is complete.

Write `✅` when the step holds, `❌` when it does not, and `⚠️` when it holds but something needs a follow-up. Report a `❌` or a `⚠️` with the section, the step number and a screenshot attached to the key test ticket, and open a ticket for the follow-up a `⚠️` names.
