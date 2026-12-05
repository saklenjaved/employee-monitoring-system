---
name: docs-sync
description: Update the three files in docs/ (architecture-and-features.md, action-log.md, todo.md) at the end of every task and check they agree with each other and with the code. Use after any task that changed code, config, contracts, a decision or a ticket, and whenever asked to tidy or check the docs.
---

# Docs sync

`docs/` holds exactly three files. Each has one job:

| File | Job | Changes when |
|---|---|---|
| `docs/architecture-and-features.md` | What the system **is**: architecture, feature catalogue (§7), defaults (§8), decisions register (§9), test commands (§11) | The architecture, a feature's status, a default or a decision changed |
| `docs/action-log.md` | What we **did** and **why**, newest first, never edited | After every meaningful task, always |
| `docs/todo.md` | What is **next**: board (§2), epics and tickets | A ticket started, finished, changed or was created |

Never add another file to `docs/`. The machine-readable contracts live in `contracts/` and are covered by [[api-contract-sync]].

## When to run

At the end of every task that changed code, configuration, contracts, a decision or the backlog. Skip it only for pure questions and trivial edits (a typo, a comment). If unsure, write the log entry.

## Steps

1. **Collect the facts.** From this task: the ticket ID (or "none"), who asked, what changed (files and commands), what was decided and by whom, and the real test results. Run `git status` and `git diff --stat` so no changed file is missed.

2. **Write the action-log entry.** Add it at the top of the "Log" section in `docs/action-log.md`, using the entry template in that file.
   - ID `AL-YYYYMMDD-NN`. Read the newest entry and take the next number for today (start at `01` on a new day).
   - **Why** is the most important field. Write the problem or goal, not the change.
   - **Verification** gives the real result: the test command, the count passed or failed, the manual check. Write "not verified" plainly when it is true. Never claim a check that was not run.
   - Never edit or delete an older entry. To correct one, add a new entry that names the old ID.
   - No tokens, passwords, API keys, signed URLs, screenshot content or personal data.

3. **Update `todo.md`.**
   - Worked ticket: set `Status` (`In progress`, `In review`, `Blocked` or `Done`), tick its box when done, and check its **Acceptance** lines one by one. Only mark `Done` when every acceptance line is met. Otherwise leave it open and say which lines are left.
   - Follow-ups found during the task: add a ticket under the right epic using the ticket format in that file. No **Why**, no ticket.
   - If the order of work changed, update the board in §2.
   - Do not move `Done` tickets to the Done section. That happens at grooming, unless the user asks.

4. **Update `architecture-and-features.md` only when the facts changed.**
   - Feature built, changed or removed → its row in §7 (status, where the code is, gaps, ticket IDs).
   - A new default or config key → §8.
   - A decision made by the product owner → move it from §9.3 (open) or §9.2 (default) to §9.1 (confirmed), and close the matching `DEC` ticket in `todo.md`.
   - A new app, component, flow or endpoint → §3, §4, §5 or §6.
   - Test counts → the "Last known result" column in §11.1, only from a run done in this task.
   - Change the "Last full review" date only after a full review of the file, not for a small edit.

5. **Check the three files agree.** Fix any mismatch before finishing:
   - Every ticket ID named in the new log entry and in §7 exists in `todo.md`.
   - A ticket marked `Done` in `todo.md` has a log entry that names it.
   - Every `DEC-` ID in `todo.md` matches §9.3, and a decided item is not still listed as open.
   - A feature's status in §7 agrees with its ticket status.
   - Paths named in the docs exist (`ls` them). Relative links between the three files still resolve.
   - If an endpoint or event changed, `contracts/` was updated in the same change.

6. **Report.** In the final message, list the log entry ID and which of the three files changed. If a file was left alone on purpose, say why.

## Do not

- Do not invent decisions. Record a decision only when the user or the product owner made it, and name them.
- Do not rewrite or reformat sections the task did not touch.
- Do not copy code or long command output into the docs. Name the file and give the result.
- Do not mark anything verified that only ran against fakes without saying so (see the `testing-and-debugging` skill).
