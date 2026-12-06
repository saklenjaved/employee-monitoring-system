---
name: feature-workflow
description: The standard way to take a task from the user's WHAT (the outcome) and HOW (constraints or approach) to finished, verified and logged work. Use at the start of any feature, fix, change or investigation in this repository, including when the user names a todo ticket ID.
---

# Feature workflow

The user decides **WHAT** gets built and **HOW** it should be built. Claude does the heavy lifting: finding the code, planning, building, testing, reviewing and keeping the docs current. The user should only be asked about real decisions.

## 1. Understand the request
- Restate the task in one or two lines: the WHAT, and any HOW the user gave.
- Find the ticket in `docs/todo.md`. If the user gave none, search for a matching one. If there is none and the task is more than a small fix, propose a ticket (with a **Why** line) as part of the plan.
- If there is no ticket, or its **Acceptance** lines are missing or cannot be checked from outside, run the `requirements-analyst` agent with the user's words. Show its draft ticket and questions to the user, and write the ticket into `docs/todo.md` only after the user approves the Acceptance lines. Skip this for a small fix.
- Read the feature's row in `docs/architecture-and-features.md` §7, and the newest entries in `docs/action-log.md` for recent context.

## 2. Check the guardrails
- In scope? See [[project-scope-and-architecture]].
- Does it depend on an open decision (architecture §9.3, a `DEC-` ID, or a ticket marked 🔒)? If yes, stop and ask. Do not pick a default yourself. Run the `decision-analyst` agent on the `DEC-` item and give the user its brief, so the question comes with options and a recommendation.
- Does it touch keystrokes, screenshots, tokens, tenant data or roles? Re-read the matching rule before writing code.

## 3. Ask only what blocks the work
- Ask when the WHAT is unclear, when two reasonable HOWs lead to different results the user would care about, or when a rule or open decision is in the way.
- Do not ask what the code, the docs or a sensible default can answer. Pick it, and say what you picked in the plan.
- Ask all the questions at once, each with a recommended answer.

## 4. Plan
- For anything larger than a small fix, give a short plan before building: the files to change, the approach, the tests, and anything you chose on the user's behalf.
- Wait for the user's OK when the plan changes a contract, a data model, a default or the user experience. Otherwise go ahead.

## 5. Build
Use the skill that matches the work:

| Work | Skill |
|---|---|
| New or changed backend endpoint, page or dashboard | `tenant-scoped-endpoint` |
| Any page, form, dialog, style or front-end script change (what a user sees) | `ui-page-build` (rules `ui-ux-standard`, `ui-components`) |
| New Django app | `django-app-module` |
| Screenshots, agent side / backend side | `screenshot-flow` / `screenshot-backend-flow` |
| New agent signal or monitor | `add-agent-monitor` |

- Follow [[beginner-friendly-style]] and match the surrounding code.
- An endpoint or event change updates `contracts/` in the same change ([[api-contract-sync]]).

## 6. Verify
- Write tests with the `adversarial-tests` skill: their job is to break the change, not to pass. See [[test-every-change]]. For anything larger than a small fix, run the `adversarial-tester` agent instead of writing the tests yourself. Give it the ticket ID and which half changed, not an explanation of the code: it works from the Acceptance lines first. It edits test files only and reports bugs; you fix them and run it again.
- Agent: the `testing-and-debugging` skill. Backend: the `backend-testing` skill.
- Run the affected tests, then the whole suite for each half you touched.
- If the change shows up in the web UI or the HTTP API, run the `acceptance-verifier` agent with the ticket ID once the tests pass. It checks each Acceptance line in the running app on the demo database. Fix every **Fail** and run it again. Report every **Not verified** line to the user.
- If the change touches templates, styles or front-end scripts, run the `ui-ux-review` skill on each changed page and fix every Blocker and Major item.
- Report results honestly: what passed, what failed, what was not checked and why.

## 7. Review
- Agent changes: the `agent-reviewer` agent.
- Backend changes: the `backend-permission-reviewer` agent.
- UI changes (templates, styles, front-end scripts): run the `ui-ia-auditor` agent for any new page, menu item or dashboard change, then the `ui-consistency-auditor` agent, then the `ui-ux-auditor` agent on the changed pages. They add `UX-` tickets to `docs/todo.md`. Fix the Blocker and Major ones on the pages you changed; leave the rest as tickets and list their IDs in the report.
- Fix every Blocker and Major finding before reporting the task done, or explain why it is not one.

## 8. Record
- Run the `docs-sync` skill: action-log entry, ticket status, architecture file if the facts changed.

## 9. Report back
- What changed and why, in a few lines, with file links.
- Test and review results.
- What is not done or not verified, and any decision the user still needs to make.
- Do not commit or push unless the user asks. When committing, pass the `commit-coverage-gate` skill first; never use `--no-verify`.
