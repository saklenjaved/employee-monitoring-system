# Action log

> An auditable record of what we (the team and Claude) did, **why** we did it, and what it changed. Read the last few entries before starting work. They tell you where we are and what was decided.
>
> Companion files: [architecture-and-features.md](architecture-and-features.md) (what the system is) and [todo.md](todo.md) (what is next).

## How to write an entry

- **Newest first.** Add a new entry at the top of the "Log" section.
- **One entry per meaningful action or decision.** Examples: a feature built, a bug fixed, an investigation finished, a decision taken, files deleted or moved, a release, an environment change. Do not log trivial edits.
- **Never edit or delete an old entry.** If an entry was wrong, add a new entry that corrects it and refers to the old ID. That keeps the log auditable.
- **ID format:** `AL-YYYYMMDD-NN` (date plus a two-digit counter for that day).
- **Never write secrets** (tokens, passwords, API keys, signed URLs) or personal data beyond what the work needs.

### Entry template

```markdown
### AL-YYYYMMDD-NN · <short title>
- **Date:** YYYY-MM-DD
- **Who:** <person> / Claude / both. Say who asked and who did the work.
- **Type:** Decision | Feature | Fix | Investigation | Cleanup | Docs | Release | Environment
- **Ticket:** <todo ID, or "none">
- **Why:** the problem or goal, in one or two sentences. This is the most important field.
- **What:** what was done. Name files and commands.
- **Decision:** what was decided and by whom, if anything. "None" otherwise.
- **Verification:** how we know it works (tests run and their result, manual check). Say "not verified" plainly when that is true.
- **Follow-ups:** new or changed todo IDs.
```

`Who` names come from the git history or from the person who made the request. Entries before 2026-12-05 were rebuilt afterwards from git history and the old documents. They are marked *(reconstructed)*.

---

## Log

### AL-20261206-02 · Four SDLC subagents, and the reviewers made read-only
- **Date:** 2026-12-06
- **Who:** Irfan (asked for an AI-run SDLC where he brings intent and decisions). Claude (reviewed the setup and did the work).
- **Type:** Feature, Docs
- **Ticket:** none (Claude setup)
- **Why:** One session wrote the ticket, the code, the tests for that code and the log about itself, so the only independent checks were the two reviewers. Tests written in the same context as the code tend to repeat its mistakes. The reviewers' prompts said "only report", but with no `tools:` line they could edit files.
- **What:**
  - New agents in `.claude/agents/`: `requirements-analyst` (intent → draft ticket with testable Acceptance lines; read-only), `decision-analyst` (brief with options and a recommendation for an open `DEC-` item; read-only), `adversarial-tester` (writes tests from the ticket before reading the diff, edits test files only, reports bugs instead of fixing them, and never uses git commands that discard the builder's uncommitted work), `acceptance-verifier` (checks each Acceptance line in the running app on `demo.sqlite3` on port 8765 with email turned off; never on `db.sqlite3`).
  - `agent-reviewer` and `backend-permission-reviewer` now have `tools: Read, Grep, Glob, Bash` and may use Bash only for read-only commands.
  - `feature-workflow` steps 1, 2 and 6 call the new agents. The user approves a drafted ticket's Acceptance lines before it is written into `docs/todo.md`. `CLAUDE.md` lists the six agents and the step that uses each one. Architecture §2.3 describes `.claude/` as rules, skills and subagents.
- **Decision:** Irfan chose these four agents and the reviewer fix as the first set. Claude chose which tools each agent gets, port 8765 and the email-off settings for the verifier. Not built yet: solution-architect, builder agents, docs-auditor, release-manager, CI (OPS-1).
- **Verification:** not verified by running an agent. No Python changed, so no test suites were run. Checked that every skill, rule, path and command named in the new agents exists (`seed_demo`, `SQLITE_PATH`, `BREVO_API_KEY`/`EMAIL_HOST` environment precedence over `.env` in `config/settings.py`). The new agents load only in a new session.
- **Follow-ups:** none created. Run each agent once on a real ticket (for example one from the P0 sweep) and adjust its prompt.

### AL-20261206-01 · Fold the `access_control` app into `accounts`
- **Date:** 2026-12-06
- **Who:** Irfan (asked after an app review). Claude (did the work).
- **Type:** Cleanup
- **Ticket:** none (small refactor)
- **Why:** A review of the backend apps found that `access_control` was a full Django app with no models, URLs or templates, only the 37-line `role_required` decorator. It checks `user.role`, which `accounts` defines, so a separate app added structure without a reason.
- **What:** Moved `access_control/permissions.py` to `accounts/permissions.py` and its tests to `accounts/tests/test_permissions.py` (with `git mv`). Updated the import in the views of 10 apps, removed `access_control` from `INSTALLED_APPS` and deleted the empty app. It had no migrations or database rows. Added three tests: a view open to any role admits all four roles (including a Super Admin with no organization), such a view still needs login, and a deactivated organization logs the user out before the role check can return 403. Updated architecture §3.1 and §3.2, the module-boundaries rule and the backend README. The decorator's behavior is unchanged.
- **Decision:** Irfan approved folding `access_control` into `accounts`. Merging `productivity` into `analytics` was raised but not approved: it would move a table, so it needs its own ticket.
- **Verification:** `manage.py check` clean; `makemigrations --check` found no changes; `manage.py test`: 1,015 passed. Each new test was checked against a broken copy of the decorator (role checked first; empty roles blocking everyone) and failed as expected. Commit gate: 100% of changed lines covered (10/10), passed. Not committed.
- **Follow-ups:** none created. Open points from the review: the `workforce` and `devices` apps import each other, and the optional `productivity` merge.

### AL-20261205-09 · Adversarial test policy and a 90% changed-line coverage gate on commit
- **Date:** 2026-12-05
- **Who:** Irfan (asked and decided). Claude (did the work).
- **Type:** Feature, Decision, Environment
- **Ticket:** ENV-5 (agent venv part); new TST-1
- **Why:** Nothing required tests for new changes, and tests written only to pass hide bugs. Irfan wants every change tested to find loopholes and edge cases, and commits blocked when the change is under 90% covered.
- **What:**
  - Rule `.claude/rules/test-every-change.md`: tests come from the intended behavior, must be able to fail, no overfitting, 90% changed-line coverage, never bypass the gate, `# pragma: no cover` only with a reason.
  - Skill `adversarial-tests`: an attack list (tenants and roles, inputs, time, repetition, failure, state, privacy) and a deliberate-break check for each important test.
  - Skill `commit-coverage-gate`, script `scripts/check_change_coverage.py` (standard library only) and hook `.githooks/pre-commit`. The gate runs the whole suite of each half the commit touches under `coverage --branch` and blocks on a failing test, changed-line coverage under 90%, an untested changed file, a bare pragma, or a partly staged Python file. Enabled here with `git config core.hooksPath .githooks`.
  - Added `coverage>=7.6,<8` to the dev dependencies of both halves (`monitoring-platform/requirements-dev.txt`, `agent/pyproject.toml`). Created `agent/.venv`. `.coverage` files are git-ignored.
  - `.claude/settings.json` denies `git commit --no-verify` / `-n` for Claude.
  - Linked the new skills from `CLAUDE.md`, `feature-workflow`, `backend-testing` and `testing-and-debugging`; recorded the baseline and test policy in architecture §11.1.
- **Decision:** Irfan: every change gets adversarial tests, and a commit is blocked below 90% changed-line coverage. Claude chose line-and-branch coverage, the "untested changed file" check and the pragma rule; `coverage` is the only new library.
- **Verification:** baseline: agent 220 passed, 5 skipped, 78% coverage; platform 1,012 passed, 93%. Gate probes on throwaway files (removed afterwards): untested new module blocked (0%); half-tested module blocked (71.4%); fully tested module passed (100%); bare pragma blocked; partly staged file blocked; a real `git commit` with a failing test was blocked by the hook; untested agent module blocked.
- **Follow-ups:** TST-1 (raise coverage of the weakest existing files), OPS-1 now also runs the gate in CI. ENV-5 marked Done for the agent venv; the dev server is started on demand.

### AL-20261205-08 · Claude rules, skills and agents brought in line with the three docs
- **Date:** 2026-12-05
- **Who:** Irfan (asked and decided). Claude (did the work).
- **Type:** Docs, Cleanup
- **Ticket:** none
- **Why:** After the docs moved into three files, the `.claude/` guidance still cited the deleted TADs by section number, described the backend as owned elsewhere, called the offline queue "off" although it is built, and had overlapping files. Nothing told Claude to keep the three docs current after a task.
- **What:**
  - New skills: `docs-sync` (update and cross-check the three docs after every task), `feature-workflow` (the user gives WHAT and HOW, Claude plans, builds, verifies, reviews and records), `backend-testing` (Django testing and debugging).
  - Merged `privacy-reviewer` into `agent-reviewer` and `backend-permission-reviewer`, and `dashboard-view` into `tenant-scoped-endpoint`. Deleted the two merged files.
  - Rules: `project-scope-and-architecture` now covers both halves built in this repo. `sync-and-idempotency` describes the built SQLite queue and keeps its bounds under DEC-06. `django-module-boundaries` lists built and planned apps as in §3.1.
  - Replaced every "TAD n" reference in rules and skills with an architecture section or a `DEC-` ID. `add-agent-monitor` now updates `contracts/event-schema.json` first.
  - Rewrote `CLAUDE.md`: both halves, the three docs, the workflow, commands and the skill and reviewer list.
  - [todo.md](todo.md) OPS-5 acceptance now names the two remaining reviewers.
- **Decision:** Irfan: keep the three docs in sync after each task, using the `docs-sync` skill.
- **Verification:** every `[[rule]]` link and every skill or agent name in `.claude/` and `CLAUDE.md` resolves; no references to deleted files remain. No code changed, so no test suites were run.
- **Follow-ups:** none.

### AL-20261205-07 · Docs restructured into three files; contracts moved
- **Date:** 2026-12-05
- **Who:** Irfan (asked and decided). Claude (did the work).
- **Type:** Docs, Decision
- **Ticket:** none
- **Why:** `docs/` had grown to more than 20 overlapping files (two TADs, nine ADRs, plans, test plans, audits, flow reviews). Some contradicted each other, and nobody knew where to start. We want one starting point, one auditable history and one backlog.
- **What:**
  - Created [architecture-and-features.md](architecture-and-features.md), merging both TADs, ADRs 0001, 0002, 0004, 0005, 0006, 0008, 0009, `open-decisions.md`, `roadmap.md`, `employee-pairing-plan.md`, `it-deployment.md`, `manual-test-plan.md` and `user-flows.md`.
  - Created this action log, backfilled from git history.
  - Rewrote [todo.md](todo.md) as the backlog (epics and tickets), merging the old `todo.md`, `user-flow-improvements.md`, the open roadmap phases and every open decision.
  - Moved `docs/api-contract.yaml` and `docs/event-schema.json` to `contracts/`. Updated the agent tests, code comments, READMEs, `CLAUDE.md`, rules, skills and the reviewer agent to the new paths.
  - Deleted every other file in `docs/`, including `tad-assets/` (the three TAD figures; the flows they drew are described in the architecture file, section 5).
- **Decision:** Irfan: `docs/` holds exactly three Markdown files. The contracts are machine-readable and loaded by tests, so they move to `contracts/` instead of being deleted. Files are named `architecture-and-features.md` and `action-log.md` (kebab case, no spaces).
- **Contradictions fixed while merging:**
  - Screenshots: ADR 0004 (server policy is the only switch) wins over `open-decisions.md` ("needs both the local and policy flag").
  - Registration: pairing replaced the registration code.
  - Installer: Inno Setup is chosen.
  - Devices per employee: the product owner's "several devices" wins over the POC default "one", recorded as DEC-07.
- **Verification:** search for references to the deleted files: none left. Every relative link and anchor in the three docs resolves. Agent suite: 220 passed, 5 skipped (in a temporary venv; `agent/.venv` still does not exist). Platform suite: 1,012 passed.
- **Follow-ups:** DOC-1 (`queue.py` docstring is out of date), DEC-07.

### AL-20261205-06 · Five superseded docs deleted
- **Date:** 2026-12-05
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Cleanup
- **Ticket:** none
- **Why:** an overview of `docs/` found five files that were superseded or stale: ADR 0003 (in-memory queue, replaced by SQLite), ADR 0007 (registration code, replaced by pairing), `audit.md` (snapshot from 2026-11-02), `test-plan.md` (first-build plan, old layout) and `tad-coverage.md` (it said there was no installer).
- **What:** `git rm` of the five files. Repointed `agent/pyproject.toml`, `agent/tests/test_windows_manual.py`, `agent/tests/test_performance.py`, `agent/winagent/queue.py` and `docs/open-decisions.md` to files that still exist.
- **Decision:** Irfan: delete them.
- **Verification:** no references left. The edited files parse (`py_compile`, `tomllib`). Agent tests not run (no venv).
- **Follow-ups:** superseded by AL-20261205-07.

### AL-20261205-05 · Overview of the docs folder
- **Date:** 2026-12-05
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Investigation
- **Ticket:** none
- **Why:** to decide which documents are still needed.
- **What:** read all 27 items in `docs/` and checked which code, tests, rules and READMEs refer to each. Sorted them into 17 "needed" and 10 "not needed". Found three stale lines in "needed" docs (screenshot switch, registration default, installer).
- **Decision:** none at the time (it led to AL-06 and AL-07).
- **Verification:** n/a (read-only).
- **Follow-ups:** none.

### AL-20261205-04 · Agent moved into `agent/`, docs refreshed, user-flow review and to-do *(reconstructed)*
- **Date:** 2026-12-05
- **Who:** Irfan Kungda (commit `af8bcc9`), working with Claude.
- **Type:** Cleanup, Investigation, Docs
- **Ticket:** none
- **Why:** the agent sat at the repository root next to `monitoring-platform/`. It was hard to tell which files belonged to which part, and the docs had drifted from the code.
- **What:**
  - Moved `winagent/`, `tests/`, `installer/`, `build.ps1` and related files into `agent/`. Removed `requirements.txt` and `start_winagent.bat`.
  - Fixed the stale ADRs, `api-contract.yaml`, `it-deployment.md` and `employee-pairing-plan.md`.
  - Wrote `user-flows.md` (every persona flow, traced from the code) and `user-flow-improvements.md` (the X, SA, A, M and E proposals with priorities).
  - Wrote `todo.md`.
- **Decision:** agent work happens in `agent/` with its own `.venv`.
- **Verification:** agent suite 220 passed, platform suite 1,012 passed. The Windows scripts (`build.ps1`, installer, `scripts/*.ps1`) could **not** be run on the Mac after the path changes (REL-1).
- **Follow-ups:** everything in the todo at that time.

### AL-20261205-03 · Admin invitation email failure investigated *(reconstructed)*
- **Date:** 2026-12-05
- **Who:** Irfan, with Claude.
- **Type:** Investigation, Environment
- **Ticket:** ENV-1, ENV-2, ENV-3, ENV-4
- **Why:** Admin invitation emails were not arriving.
- **What:**
  - Found a typo in `.env` (`BREVO_API_Key` instead of `BREVO_API_KEY`), so the server fell back to SMTP. Fixed it, and the server now uses `config.brevo_email.BrevoEmailBackend`.
  - Found that the Mac's hostname `Irfan's-MacBook-Pro` contains an apostrophe, which makes Gmail SMTP drop the `EHLO`.
- **Decision:** none.
- **Verification:** not verified. Brevo refused read-only account lookups with 403, so it is unknown whether the restricted key can send.
- **Follow-ups:** ENV-1 (confirm Brevo sends), ENV-2 (hostname), ENV-3 (safe EHLO backend), ENV-4 (better failure message).

### AL-20261205-02 · Local Django server setup *(reconstructed)*
- **Date:** 2026-12-05
- **Who:** Irfan, with Claude.
- **Type:** Environment
- **Ticket:** ENV-5
- **Why:** to run the platform locally on the Mac.
- **What:** set up `monitoring-platform/.venv` and ran `manage.py runserver`. The server was later stopped from outside.
- **Verification:** n/a.
- **Follow-ups:** ENV-5.

### AL-20261126-01 · Installation, dashboard and IST changes *(reconstructed)*
- **Date:** 2026-11-26
- **Who:** saklen (commits `012436a`, `092fa8a`, `3e648ef`, `62142dc`, `38807b2`)
- **Type:** Feature, Fix
- **Ticket:** none
- **Why:** to make the install-to-monitoring flow work end to end and the dashboards usable.
- **What:**
  - Showed all times in IST.
  - Revoke, deactivate and reactivate now reset the whole setup.
  - The installer opens the dashboard after install.
  - Added the employee monitoring page and Admin actions.
  - Activation now signs employees and Admins in.
  - UI consistency pass. Fixed WinAgent installation and the employee dashboard flow.
- **Decision:** display time zone fixed to IST. Later found to clash with the UTC policy default (X2).
- **Verification:** not recorded.
- **Follow-ups:** X2, A11.

### AL-20261124-01 · Activation email diagnostics and password toggle *(reconstructed)*
- **Date:** 2026-11-24
- **Who:** saklen (`fe65f8e`, `a607fc7`)
- **Type:** Fix, Feature
- **What:** log the full traceback when an activation email fails. Add a show/hide toggle to password fields.

### AL-20261123-01 · Super Admin pages, audit deletion, screenshot controls *(reconstructed)*
- **Date:** 2026-11-23
- **Who:** saklen (`d2066bc`, `bc2864e`)
- **Type:** Feature, Decision
- **What:**
  - The same email can exist in several organizations.
  - Super Admin audit deletion with a permanent `AuditDeletion` record.
  - Admins page, organization pages, role redirect.
  - Employee profile data. Screenshot duration and ON/OFF control. Screenshot time zone. Agent screenshot fixes.
- **Decision:** the Super Admin decided that only the Super Admin may delete audit entries, and only through `audit.services.delete_entries`. Recorded in `.claude/rules/audit-sensitive-actions.md`.

### AL-20261122-01 · Render preparation and first Super Admin from env *(reconstructed)*
- **Date:** 2026-11-22
- **Who:** saklen (`c75cfc6`, `b2e0bd1`)
- **Type:** Environment, Feature
- **What:** prepared the Django project for Render. Added `create_initial_superadmin`, which reads `INITIAL_SUPERADMIN_*` on start.

### AL-20261121-01 · Platform, agent and installer added *(reconstructed)*
- **Date:** 2026-11-20 to 2026-11-21
- **Who:** saklen (`aee7af5`, `71e9ad1`, `44984fd`)
- **Type:** Feature
- **What:**
  - Django platform (Phases 0–7 of the old roadmap: accounts, organizations, access control, workforce, devices, monitoring, productivity, analytics, screenshots, audit).
  - Employee pairing with password approval (the monitoring PIN was dropped for a consent step).
  - Per-user Inno Setup installer.
- **Decision:** pairing replaces the registration code. Installer: Inno Setup, per user.

### AL-20261102-02 · Platform audit and dynamic UI *(reconstructed)*
- **Date:** 2026-11-02
- **Who:** team, with Claude.
- **Type:** Investigation, Fix, Feature
- **What:**
  - Baseline: 516 tests with 15 errors, all from stale `User.profile` lookups. Fixed them with per-organization `EmployeeProfile` lookups.
  - Added `seed_demo`. Added the HTMX live panel, Chart.js trend charts, live list filtering and toasts.
  - Tests: 533 passing.
- **Gaps recorded:** attendance, reports, notifications, integrations, goals and the Chrome extension were not built. Layout at phone width not checked. Chart.js and HTMX were loaded from a CDN.
- **Follow-ups:** ROAD-*, X12, OPS-4.

### AL-20261102-01 · Platform roadmap and Claude project rules *(reconstructed)*
- **Date:** 2026-11-02
- **Who:** saklen (`61be542`)
- **Type:** Decision, Docs
- **What:** wrote the platform roadmap (phases 0–11) and the `.claude/` rules, skills and reviewer agents.
- **Decision:** the product owner confirmed:
  - Backend in this repository.
  - Idle time only.
  - Website events accepted now, with the Chrome extension later.
  - Screenshot access for Admin and permitted Managers only, download by permission, all audited.
  - Screenshot settings have no default.
  - Several devices per employee.
  - The first-release P1 list.
  - Integrations deferred.
  - Email and password login without MFA.
  - Docker locally, EC2 later.

### AL-20261101-01 · Windows agent POC created *(reconstructed)*
- **Date:** 2026-11-01
- **Who:** saklen (`06bcc8b`)
- **Type:** Feature, Decision
- **What:**
  - Python agent: launcher, DPAPI credential, app and activity monitors, website stub, screenshot manager, sync with retries and deduplication, health and logs, tray.
  - Mock backend over HTTPS. 127 tests.
- **Decision:** ADRs 0001–0009, now summarized in [architecture-and-features.md section 4.3](architecture-and-features.md#43-agent-technical-decisions-formerly-adrs).
