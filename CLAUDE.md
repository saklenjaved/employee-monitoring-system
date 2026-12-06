# Employee Monitoring & Workforce Productivity System

One repository, two halves that meet only through `contracts/`:
- `monitoring-platform/`: the Django backend (DRF and Django Templates over HTTPS, PostgreSQL for metadata, private S3 for screenshots). See `monitoring-platform/README.md`.
- `agent/`: the Python Windows agent (package `agent/winagent/`). See `agent/README.md`. It changes when the contract changes.

## Docs (read before any task)

`docs/` holds exactly three files. Do not add others.
- `docs/architecture-and-features.md`: start here. Architecture, feature catalogue (§7), defaults (§8), decisions register (§9), test commands (§11). It replaces both TADs; "TAD 13" items are the open decisions in §9.3 (`DEC-` IDs).
- `docs/action-log.md`: what was done and why, newest first. Read the last few entries for context.
- `docs/todo.md`: the backlog. Work against a ticket ID.

The agent API and event schema are in `contracts/api-contract.yaml` and `contracts/event-schema.json`.

## How we work

The user gives the **WHAT** and the **HOW**. Claude does the rest: follow the `feature-workflow` skill for every task, and finish every task with the `docs-sync` skill (action-log entry, ticket status, architecture file if facts changed). Ask only about real decisions; never pick a value for an open `DEC-` item.

## Non-negotiables

- No keystroke logging, typed-text capture, clipboard, webcam, microphone or continuous screen recording.
- HTTPS/TLS only for all agent-to-backend traffic. Never turn off certificate checks.
- The server decides organization ownership. Never trust an `organization_id` or `employee_id` sent by the client.
- Every query is scoped by organization and role, on the server.
- Never log tokens, signed URLs, screenshot contents or unnecessary personal data.
- Every code change ships with tests written to break it, and the changed lines reach 90% line-and-branch coverage. Never bypass the pre-commit gate (`--no-verify`).
- Anything that depends on an open decision (architecture §9.3, tickets marked 🔒) waits for explicit approval.

## Commands

| What | Command |
|---|---|
| Backend tests | `cd monitoring-platform && .venv/bin/python manage.py test` |
| Backend dev server | `cd monitoring-platform && .venv/bin/python manage.py runserver` |
| Agent tests | `cd agent && .venv/bin/python -m pytest -q` (Windows: `.venv\Scripts\python`) |
| Commit gate | `python3 scripts/check_change_coverage.py`. Runs automatically on `git commit` once `git config core.hooksPath .githooks` is set |

More (HTTPS agent API, local S3, management commands) in architecture §10.3 and §11.1.

## Where things are

- `.claude/rules/`: standing rules. They apply to every change.
- `.claude/skills/`:
  - Workflow: `feature-workflow` (start of every task), `docs-sync` (end of every task).
  - Tests: `adversarial-tests` (for every change), `commit-coverage-gate` (before every commit).
  - UI: `ui-information-architecture` (should this screen exist, where do its records live), `ui-page-build` (building any screen), `ui-ux-review` (checking it). Rules `ui-ux-standard` and `ui-components` apply to every template or style change.
  - Backend: `tenant-scoped-endpoint` (endpoints, pages, dashboards), `django-app-module`, `tenant-isolation-tests`, `screenshot-backend-flow`, `backend-testing`.
  - Agent: `add-agent-monitor`, `screenshot-flow`, `testing-and-debugging`.
- `.claude/agents/`: subagents that `feature-workflow` calls. Only `adversarial-tester` edits files (tests only); the three UI auditors edit only the "UI/UX audit findings" section of `docs/todo.md`; the others report.
  - `requirements-analyst`: the user's intent → a draft ticket with testable Acceptance lines (step 1).
  - `decision-analyst`: a brief with options and a recommendation for an open `DEC-` item (step 2).
  - `adversarial-tester`: tests written from the ticket to break the change; reports bugs, does not fix code (step 6).
  - `acceptance-verifier`: checks each Acceptance line in the running app on the demo database (step 6).
  - `ui-ux-auditor`: audits screens in the running app on demo data and adds `UX-` tickets to `docs/todo.md` (UI changes, step 7).
  - `ui-consistency-auditor`: scans templates and styles for breaks of the UI rules and adds `UX-` tickets to `docs/todo.md` (UI changes, step 7).
  - `ui-ia-auditor`: reads navigation and dashboards, checks one home per object, role questions and immutable records, and adds `UX-` tickets (new screens, menu or dashboard changes).
  - `agent-reviewer`: agent changes (privacy, security, sync, screenshots) (step 7).
  - `backend-permission-reviewer`: backend changes (tenant scope, roles, audit, privacy) (step 7).

## Status

POC working draft. Phases 0–6 of the backend are built and the agent works end to end. The current priorities are on the board in `docs/todo.md` §2.
