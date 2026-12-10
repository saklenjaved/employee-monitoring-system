# Architecture and features

> **Start here.** Read this file before you build, explore or fix anything. It is the single reference for what the product is, how it is built, which features exist and what has been decided.
>
> It replaces these earlier documents, whose content is merged here: the platform TAD (`TAD.md` and its figures), the agent TAD (`TAD-windows-agent.md`), the ADRs (0001–0009), `open-decisions.md`, `roadmap.md`, `employee-pairing-plan.md`, `it-deployment.md`, `manual-test-plan.md` and `user-flows.md`. The original TAD Word documents are still the formal source. This file is a faithful summary of them plus everything decided since.
>
> The machine-readable contracts live outside `docs/`: [`contracts/api-contract.yaml`](../contracts/api-contract.yaml) (agent API) and [`contracts/event-schema.json`](../contracts/event-schema.json) (event payloads). The agent tests load both files.
>
> Last full review: 2026-12-05.

## How to use this file

1. **Before a task**, find the feature in [section 7](#7-feature-catalogue) and read its row: status, where the code is, what is decided and what is open.
2. **Check the decisions** in [section 9](#9-decisions-register). If the task depends on an **open** item, stop and ask first. `CLAUDE.md` and `.claude/rules/project-scope-and-architecture.md` require this.
3. **Check the backlog** in [todo.md](todo.md) for a ticket. Work against its ID.
4. **After the task**, add an entry to [action-log.md](action-log.md). If the architecture, a default or a feature's status changed, update this file in the same change. The `docs-sync` skill in `.claude/skills/` does this.

Rules that always apply are in `.claude/rules/`. The short version is in [section 1.3](#13-non-negotiables).

---

## Contents

1. [The product in one page](#1-the-product-in-one-page)
2. [System architecture](#2-system-architecture)
3. [Backend (Django platform)](#3-backend-django-platform)
4. [Windows agent](#4-windows-agent)
5. [Data flows](#5-data-flows)
6. [Agent API and event contract](#6-agent-api-and-event-contract)
7. [Feature catalogue](#7-feature-catalogue)
8. [Configuration and defaults](#8-configuration-and-defaults)
9. [Decisions register](#9-decisions-register)
10. [Deployment and operations](#10-deployment-and-operations)
11. [Testing](#11-testing)
12. [User flows by persona (as built today)](#12-user-flows-by-persona-as-built-today)
13. [Glossary](#13-glossary)

---

## 1. The product in one page

### 1.1 What and why

A multi-organization (multi-tenant) SaaS for **employee monitoring and workforce productivity**. Every customer organization manages its own employees, teams, devices, monitoring policies, activity data, screenshots and reports.

A web application cannot see what happens on a desktop. So a **Windows agent** on each employee PC collects approved work-activity signals (foreground app, active and idle time, policy-controlled screenshots). The **Django platform** stores them and turns them into timelines and dashboards for each role.

Basis: PRD v5.0 and the two Technical Architecture Documents (platform TAD and agent TAD, working drafts).

### 1.2 Scope

**In scope**

- Organizations, employees, departments, teams and devices.
- Four roles: Super Admin, Admin, Manager, Employee.
- Desktop monitoring: active application and focused window, supported website usage, active and idle time.
- Periodic screenshots, controlled by organization policy, monitoring hours and exclusions.
- Productive, unproductive and neutral classification of apps and websites.
- Workday timeline, plus employee, team, organization and platform dashboards.
- By PRD priority: attendance and breaks, productivity goals, usage trends, software utilization and license ROI, CSV exports, audit logs, notifications, integrations.
- Privacy controls and transparency for employees: they can see the agent is installed and what state it is in.

**Out of scope (TAD 1.2, never build)**

- Continuous screen recording, webcam, microphone.
- Keystroke logging or any capture of typed text, clipboard or IME input.
- Payroll or salary calculation.
- Domain blocking, advanced USB or device monitoring.
- AI predictions or recommendations.

### 1.3 Non-negotiables

| Rule | Detail | Rule file |
|---|---|---|
| No keystrokes or typed text | Only *whether* and *when* input happened (`GetLastInputInfo`). No keyboard hooks, clipboard reads, webcam, microphone or recording. | `privacy-no-keystrokes.md` |
| HTTPS only | All agent-to-backend traffic uses TLS. Certificate checks are never turned off. | `security-device-auth.md` |
| Server decides ownership | The server resolves the organization and employee from the device or the logged-in user. An `organization_id` or `employee_id` from the client is never trusted. | `tenant-isolation.md` |
| Backend enforces roles | Every view, API, export and screenshot action checks role and scope on the server. Hiding a button is not access control. | `rbac-permissions.md` |
| Audit sensitive actions | Screenshot views and downloads, policy, role and rule changes, org and employee lifecycle: all written in the same transaction. | `audit-sensitive-actions.md` |
| No secrets in logs | No tokens, signed URLs, screenshot content or unneeded personal data in logs or the audit log. | `security-device-auth.md` |
| Idempotent sync | Every event has an agent-made UUID `event_id`. The server ignores duplicates. Retries use backoff with a cap. | `sync-and-idempotency.md` |
| Screenshots are the most sensitive data | Policy checks before capture, direct upload to private S3, local copy deleted, never stored as database blobs. | `screenshot-policy.md` |
| Contract and code match | An endpoint change updates `contracts/api-contract.yaml` in the same change. A new event type goes into `contracts/event-schema.json` first. | `api-contract-sync.md` |
| Simple code | Plain functions, clear names, Django conventions. No new libraries without asking. | `beginner-friendly-style.md` |

### 1.4 Who uses it

| Actor | Role in the system |
|---|---|
| **Super Admin** | Platform operator. Onboards organizations and their Admins. Sees counts only, never employee monitoring data (default, to confirm). |
| **Admin** | Customer administrator. Manages their own organization: people, teams, PCs, policy. Reviews all activity in the organization. |
| **Manager** | Team lead. Sees only the employees in their assigned teams. Can view screenshots if the organization allows it, and download only with an extra permission. |
| **Employee** | The person being monitored. Installs the agent, consents, and sees only their own data, never screenshots. |
| Windows agent | Collects permitted signals, applies local checks, queues and retries data, talks to the backend. |
| Django backend | Authenticates devices, validates events, applies policy and permissions, stores records. |
| Operations or IT | Packages releases, deploys the agent silently, watches agent health. |

---

## 2. System architecture

### 2.1 Overview

```
 Employee Windows PC                         Cloud (AWS EC2 target; Render used for the POC)
┌────────────────────────────┐   HTTPS    ┌──────────────────────────────────────────────┐
│ WinAgent (Python)          │──────────▶│ Django modular monolith                      │
│  monitors → events → queue │  /api/     │  Django Templates (web UI, HTMX, Chart.js)   │
│  screenshot manager        │  agent/v1  │  Django REST Framework (agent API)           │
│  tray, health, logs        │            │  management commands (summaries, cleanup)    │
└──────────┬─────────────────┘            └───────┬──────────────────────┬───────────────┘
           │ direct PUT (pre-signed URL)          │                      │
           ▼                                      ▼                      ▼
   ┌────────────────┐                     ┌──────────────┐       ┌───────────────┐
   │ Private S3      │◀──── object ref ───│ PostgreSQL    │       │ Email (Brevo) │
   │ screenshot PNGs │                    │ shared schema │       │ codes, links  │
   └────────────────┘                     └──────────────┘       └───────────────┘
 Browser users (all four roles) ── HTTPS ──▶ Django Templates
```

- Browser users and the agent talk to one Django application over HTTPS. Django applies authentication, organization isolation and role permissions.
- PostgreSQL stores structured data. Screenshot images go to a **private S3 bucket**, never into the database.
- Image bytes never pass through Django. The agent uploads straight to S3 with a short-lived pre-signed URL.
- Recurring work (usage summaries, retention cleanup, reports) runs as **Django management commands**, not inside web requests.

### 2.2 Where each part runs

| Location | Technology | Purpose |
|---|---|---|
| Employee PC | Python agent, pywin32, ctypes, psutil, mss and Pillow, pystray | Foreground window, idle signal, screenshots, tray |
| Network | HTTPS / TLS | Every agent and browser call |
| Application server | Django and DRF | Web UI, device registration and pairing, policy, ingestion, screenshot authorization |
| Database | PostgreSQL (SQLite in local development and tests) | Devices, events, policy, screenshot metadata, summaries, audit |
| File storage | Private Amazon S3 (local disk or `scripts/dev_s3.py` stand-in in development) | Screenshot images |
| Hosting | AWS EC2 (TAD target). The POC is prepared for Render | Django app and web server |
| Email | Brevo HTTPS API, with SMTP as fallback | Activation codes, setup links |

### 2.3 Repository layout

| Path | What it is |
|---|---|
| `agent/` | Windows agent. Package `agent/winagent/`, tests in `agent/tests/`, mock backend in `agent/mock_backend/`, installer in `agent/installer/winagent.iss`, build script `agent/build.ps1`. |
| `monitoring-platform/` | Django project. One folder per app, plus `config/`, `templates/`, `static/`, `scripts/` (PowerShell local setup, HTTPS runner, demo certificate, S3 stand-in). |
| `contracts/` | `api-contract.yaml` (OpenAPI 3) and `event-schema.json` (JSON Schema 2020-12). |
| `docs/` | This file, [action-log.md](action-log.md) and [todo.md](todo.md). Nothing else. |
| `.claude/` | Standing rules, skills (step-by-step guides) and subagents: requirements and decision analysts, an adversarial tester, an acceptance verifier and two reviewers. |

---

## 3. Backend (Django platform)

### 3.1 Apps (modular monolith, TAD 3)

One Django project and one deployable application. The apps are **not** microservices. Each app owns its models. Apps call each other only through small functions in `services.py`, for example `audit.services.record_event`. Views stay short. Imports go one way (`analytics` may read `monitoring`, never the other way round).

| App | Responsibility (TAD) | State |
|---|---|---|
| `accounts` | Users, login, activation, password reset, transfers (code only), the `role_required` decorator (`accounts/permissions.py`) | Built |
| `organizations` | Organizations, tenant context, enrollment tokens | Built |
| `workforce` | Employees (`EmployeeProfile` per organization), departments, teams, manager assignments, lifecycle | Built |
| `devices` | Registration codes, pairing, setup windows, monitoring start and consent, heartbeat, deployment page, agent API views | Built |
| `monitoring` | Event ingestion and validation, monitoring policy, active and idle | Built |
| `screenshots` | Screenshot policy, exclusions, upload authorization and completion, gallery, audited view and download, retention cleanup | Built |
| `productivity` | Categories and classification rules | Built |
| `analytics` | Dashboards for all roles, usage summaries (`build_summaries`), the employee Attendance page (first and last activity), `seed_demo` | Built |
| `audit` | Audit log, Super Admin deletion with a permanent `AuditDeletion` record | Built |
| `common` | Shared helpers | Built |
| `attendance` | Attendance and break records | **Not built** (only the simple Attendance page in `analytics`) |
| `reports` | Reports, scheduled CSV, export jobs | **Not built** (audited CSV exports: the organization dashboard and the audit log) |
| `notifications` | In-app and email notifications | **Not built** |
| `integrations` | External connectors | **Not built** (deferred, no providers chosen) |

### 3.2 Roles and access (PRD 2, TAD 4)

| Role | Access | Landing page |
|---|---|---|
| Super Admin | Organizations, Admins, audit logs. **Counts only**: no timelines or screenshots (default, to confirm). | `/dashboard/platform/` |
| Admin | Their own organization only. | `/dashboard/organization/` |
| Manager | Assigned teams only. Screenshots if `managers_can_view` is set; download only with `managers_can_download`. | `/dashboard/teams/` |
| Employee | Own usage, attendance and timeline. Never screenshots. | `/dashboard/me/` |

The landing pages come from `HOME_BY_ROLE` in `analytics/dashboards.py`. Access is enforced by `accounts/permissions.py: role_required` and the scoped querysets in `workforce/services.py`. The sidebar in `templates/base.html` is cosmetic only. A denied request returns 403 or 404, never the data. The web shows both on a product-styled page (`templates/403.html`, `404.html`, `403_csrf.html`) that never prints the address or exception text.

### 3.3 Multi-organization data design (TAD 5)

- One shared PostgreSQL database and schema. **Every organization-owned row has `organization_id`.**
- The organization comes from the logged-in user or the registered device. **Never** from a value the client sends.
- Every list, detail, create, update, delete, dashboard, export and screenshot action filters by organization. Records are looked up by ID **and** organization together, so another organization's record returns "not found".
- Managers are limited further to their assigned teams, and Employees to their own records.
- Every feature has a test proving that another organization cannot reach its data (skill `tenant-isolation-tests`).
- The same email address can exist in several organizations. Login shows an organization picker when the email and password match more than one.

Core entities (TAD 5): Organization, User, Role and Permission, Department, Team and UserTeam, Device and AgentRegistration, Application and Website, UsageRecord and ActivityRecord, Screenshot and ScreenshotPolicy, UsageCategory and ClassificationRule, AttendanceRecord and BreakRecord, UsageSummary, ExportJob, Notification, AuditLog, Integration, Goal, Subscription. The last row and the attendance, export and notification entities are not built yet.

### 3.4 Audit (PRD FR-21)

- Audited: screenshot view and download, monitoring and screenshot policy changes, permission and role changes, classification rule changes, organization create, update and deactivate, employee activation and deactivation, own name change (`user.name_changed`, the only entry that holds the old and new name), pairing events, device revoke, CSV export.
- Entries are never edited. Admins read only their own organization's entries. Entries are immutable from the UI (decision 2026-12-06, ticket UX-30): no page, route or Django admin action deletes them. Removal will be a system-run purge after export (DEC-19 retention, not built); `audit.services.delete_entries` is reserved for it and every deletion writes a permanent `AuditDeletion` row.
- The Audit logs page shows actions in plain words (for example "Membership invited") with the columns date and time, user, action and description.

---

## 4. Windows agent

### 4.1 Responsibilities (agent TAD 1.1)

Identify the registered device and keep its connection. Collect the active app and focused window. Collect supported website activity (stub today). Measure active and idle time without recording keys. Capture screenshots only when policy allows. Sync events and screenshot metadata. Show the employee that the agent is installed and what state it is in.

### 4.2 Components (agent TAD 5.1) and where they are

| Component | Files | State |
|---|---|---|
| Launcher | `__main__.py`, `launcher.py`, `bootstrap.py`, `config.py`, `schedule.py`, `agent_policy.py` | Done |
| Registration and authentication | `registration.py` (code path), `pairing.py` (pairing path), `credentials.py`, `platform_win.py` | Done |
| Application monitor | `monitors/app_monitor.py` | Done |
| Website monitor | `monitors/website_monitor.py` (`StubWebsiteMonitor`) | **Stub.** Emits nothing |
| Activity monitor | `monitors/activity_monitor.py` (`GetLastInputInfo`) | Done |
| Screenshot manager | `screenshots/` (policy check, capture, redaction, uploader) | Done. Blur is a solid fill (placeholder) |
| Sync manager | `sync.py`, `queue.py`, `sqlite_queue.py`, `api_client.py`, `http_client.py` | Done |
| Local state store | `config.py`, `credentials.py`, `sqlite_queue.py` | Done |
| Logging and health | `logging_setup.py`, `health.py` | Done |
| Tray | `tray.py` (pystray) | Done, minimal (see todo E12–E14) |
| Platform seam | `platform_base.py` (Protocols) and `platform_win.py` | All Windows calls sit behind Protocols, so the tests run on macOS and Linux with fakes |

### 4.3 Agent technical decisions (formerly ADRs)

| # | Decision | Status |
|---|---|---|
| ADR-1 | **Stack:** Python 3.11+ (developed on 3.14). pywin32, ctypes (`GetLastInputInfo`, DPAPI), psutil, mss, Pillow, winreg, pystray. `requests` with explicit `verify=True`. PyInstaller one-folder build. | Accepted for POC |
| ADR-2 | **Credential in DPAPI, current-user scope** (`CryptProtectData` without LOCAL_MACHINE). Only the same Windows user can decrypt it. No plaintext fallback: if DPAPI fails, storing fails. `DeviceCredential.__repr__` hides the token. | Accepted |
| ADR-3 | **Offline queue:** encrypted, bounded SQLite (`SqliteEventQueue`). At most 10,000 events and 72 h, each event encrypted with DPAPI, oldest dropped and counted when full. An in-memory queue holds events not yet written to SQLite. *(This replaced the first in-memory-only queue.)* | Built. Encryption and retention still need approval (TAD 13) |
| ADR-4 | **Screenshots off by default. The server policy is the only switch.** No local switch works: `[screenshots] enabled` in `config.toml` (written by the installer's `/SCREENSHOTS=1` and `WINAGENT_SCREENSHOTS`) is parsed but never read (dead code, todo CLN-2). The interval comes from the policy (600 s default). The local `interval_seconds` is only a fallback. Order: policy → hours → session → lock → excluded app → capture → redaction → temp file → authorize → direct S3 upload → complete → delete the temp file in `finally`. | Accepted |
| ADR-5 | **Window titles on, with exclusions.** Titles are cut to 256 characters. Apps in `excluded_apps` (KeePass, KeePassXC, 1Password, Bitwarden) produce no events. A title with a sensitive keyword (password, incognito, inprivate, private browsing) is dropped, and the app event is kept. **Note:** backend ingestion drops titles, but the heartbeat's `focus_title` is shown in the live view (todo M7). | Default, to confirm |
| ADR-6 | **Website tracking is a stub.** `website_visit` is reserved in the schema and never sent. Browsers show page titles, not URLs. A reliable URL needs a browser extension or UI Automation. Do not replace the stub without approval. | Accepted. Browser support is open (TAD 13) |
| ADR-7 | **Registration:** the pairing flow ([section 5.3](#53-device-pairing-and-silent-install)) replaced the registration-code flow. The code path (`POST /devices/register/`, `winagent register`, mock test code `DEMO-LOCAL-0001`) still exists for Admins and tests (todo CLN-3: decide whether to keep it). | Pairing is the decided flow |
| ADR-8 | **Per-user install and auto-start.** HKCU `...\CurrentVersion\Run` value `WinAgent`, no admin rights. Per-user **Inno Setup** installer (`agent/installer/winagent.iss`) switches auto-start on. | Accepted. Code signing open |
| ADR-9 | **Remote Desktop, Citrix and virtual desktop sessions are not monitored.** Detected with `GetSystemMetrics(SM_REMOTESESSION)` and a Citrix process check. The agent logs the session type only, collects nothing, takes no screenshots, and reports `unsupported_session`. | Default (TAD 13 open) |

### 4.4 Agent states shown to the employee

Health and the tray report one of these states: monitoring, `paused_hours`, `paused_policy`, `unsupported_session`, `locked`, waiting for pairing, waiting for start, re-registration required. The tray is a plain blue circle with a disabled status line ("state | Connected/Not connected") and **Quit agent**. "Connected" currently needs a successful event upload, not a heartbeat (todo E13).

---

## 5. Data flows

### 5.1 Activity events (TAD 6, agent TAD 8)

1. The agent samples the foreground app and window and the idle signal on the policy's interval, during monitoring hours only.
2. It creates timestamped events, each with an agent-made **UUID4 `event_id`**, and puts them in the queue.
3. The sync manager sends **bounded batches** (`batch_size` 500) to `POST /events/batch/` over HTTPS, with exponential backoff and a cap.
4. Django checks the device credential, the employee, the organization, the payload against `event-schema.json` (unknown fields are rejected) and the timestamps.
5. Valid events are stored with **server-resolved** organization and employee. Duplicate `event_id`s are ignored. The agent removes events from the queue only after the server acknowledges them.
6. `build_summaries` aggregates usage without double-counting overlaps. Dashboards read the summaries and enforce role and organization scope. Each successful pass records its time (`analytics.SummaryRun`); the Admin dashboard shows it and warns when it is over 2 minutes old.

### 5.2 Screenshots (TAD 7, agent TAD 9)

1. The agent checks: policy enabled for the organization, employee and device → inside monitoring hours → console session → not locked → app not excluded.
2. It captures (mss), applies redaction or blur (solid fill today) and writes a private temp file.
3. `POST /screenshots/authorize/`: Django re-checks policy, exclusions and device ownership, creates metadata and returns a **short-lived (300 s), object-specific pre-signed URL**.
4. The agent PUTs the image **straight to private S3**. The bytes never touch Django.
5. `POST /screenshots/{id}/complete/`: Django marks the upload complete.
6. The local file is deleted in `finally`. A failed upload never blocks event sync. Uploads that never complete are given up after 3600 s.
7. Admins and permitted Managers view through a permission-checked page (60 s view link) and download only with permission. **Every view and download is audited.** `cleanup_screenshots` enforces retention.

### 5.3 Device pairing and silent install

Decided design (implemented). It replaced the registration code typed by the employee.

1. IT installs WinAgent silently, or the employee downloads a **personal installer** from `/dashboard/me/` after ticking consent to install. The installer carries a secret: the **organization enrollment token** (`/ORGTOKEN`) or the employee's personal install token, which today travels in the file name (`WinAgentSetup-<token>.exe`).
2. The agent has no credential, so it creates a **pairing request** (PC name, OS, agent version; no employee identity) and polls every 15 s. The request expires after **10 min**. There is one open request per PC name.
3. While a **setup window** is open (Admin "Start Monitoring Setup" or "Send setup link", **2 min** since UX-361, currently **one per organization**), the employee's dashboard shows **"Approve this PC?"**. The employee enters their **account password** (decided: required) and approves.
4. The server creates the device under the employee's active membership. The agent polls, receives its credential **once**, and stores it with DPAPI. Credentials expire after `AGENT_CREDENTIAL_DAYS` and are renewed with `POST /devices/credential/renew/`.
5. Audited: setup started, pairing requested, approved (with PC name), expired, device revoked.

Differences from the original plan: the monitoring PIN was dropped. The employee agrees to the install and approves the PC with their password; nobody asks them again at start (5.4). The installer does carry a secret (the token).

Known issues: today the employee sees **every** pending PC in the organization; one setup window per organization makes onboarding sequential; revoking one PC expires every pairing request in the organization. See todo A15, A16, A18 and E0.

### 5.4 Monitoring start and consent

1. The Admin clicks **Start monitoring** (person page) and confirms. **The employee is not asked** (owner decision 2026-12-08, AL-20261208-05). The audit log names the Admin.
2. The agent receives the start on its next heartbeat and confirms it within 10 min (`MONITORING_START_TIMEOUT_SECONDS`). A PC that stays off longer needs a new click.
3. Monitoring is authorized for the **monitoring duration** (default **480 min**, set on the Screenshot settings page, but it controls *all* monitoring).
4. When it expires, the Admin has to click Start again.

The employee still agrees to install WinAgent, approves their PC with their password, and sees on their dashboard when monitoring is on. Those screens say that the Administrator can start monitoring without asking again. The old approval code (`request_approval`, `give_consent`) only serves requests that were waiting before this change; no page creates new ones. The rest of the consent model (standing authorization, pause and withdraw) is still 🔒 (DEC-17a).

A person with several PCs is shown from one that is collecting, else one that is paused, else the one seen last (`devices.start.latest_pc_statuses`), so a second PC never hides that monitoring is on.

### 5.5 Heartbeat and live status

While a start is waiting, the agent posts `POST /heartbeat/` every 10 s. Otherwise it posts it every `heartbeat_interval_seconds` (agent/winagent/config.py) with its version, state, session type and current focus (app and title). Every accepted agent request marks the PC as seen, not only the heartbeat. A device counts as **online** if seen in the last **90 s** (`DEVICE_ONLINE_SECONDS`). The employee's browser tab plays no part. The live panels poll with HTMX (organization dashboard every 10 s, employee table every 30 s, employee PC card every 4–20 s).

---

## 6. Agent API and event contract

Full detail: [`contracts/api-contract.yaml`](../contracts/api-contract.yaml) (OpenAPI 3.0.3, version 0.1.0), base `/api/agent/v1`, device bearer authentication, HTTPS only. Server files: `devices/api_urls.py` and `devices/api_views.py`.

| Endpoint | Purpose |
|---|---|
| `POST /devices/register/` | Register with a registration code (older path, still supported) |
| `GET /config/` | Monitoring policy: schedule, intervals, enabled signals, screenshot settings, exclusions |
| `POST /events/batch/` | Event ingestion. Returns accepted, duplicate and `rejected` counts |
| `POST /screenshots/authorize/` | Policy re-check, returns a pre-signed upload URL |
| `POST /screenshots/{screenshot_id}/complete/` | Confirms the upload |
| `POST /heartbeat/` | Version, state, connectivity, focus |
| `POST /pairing/requests/` | A PC with no credential asks to connect |
| `GET /pairing/requests/{request_id}/` | Poll. The credential is returned once, with `approved` |
| `POST /devices/credential/renew/` | Renew the credential with the current one. The old credential stops working |

Errors use the shape `{"code": "...", "detail": "..."}` (`devices/api_errors.py`). There are never stack traces. On an expired or invalid credential, the agent stops syncing and asks for re-registration instead of retrying forever.

**Event types** ([`contracts/event-schema.json`](../contracts/event-schema.json); `additionalProperties: false` everywhere, so typed text, `organization_id` and `employee_id` cannot be added):

| `event_type` | Payload summary |
|---|---|
| `app_focus` | process name, optional window title (≤256 characters), start and end |
| `activity_sample` | `state`: `active` or `idle` |
| `website_visit` | Reserved, never sent (stub) |
| `session_state` | `session_type` (console, rdp, citrix, vdi, unknown), `state` (monitoring, paused_hours, paused_policy, unsupported_session, locked) |

All timestamps are UTC ISO 8601 with a `Z` suffix.

---

## 7. Feature catalogue

Status key: **Built** works end to end · **Partial** works with known gaps · **Stub** has an interface only · **Not built** · 🔒 blocked on a decision. The `Todo` column names the tickets in [todo.md](todo.md).

### 7.1 Platform administration (Super Admin)

| Feature | Status | Where | Notes | Todo |
|---|---|---|---|---|
| First Super Admin | Built | `create_initial_superadmin` (env `INITIAL_SUPERADMIN_*`), `createsuperuser` | CLI only. No UI for a second Super Admin. | SA11 |
| Organization create, view, deactivate, activate | Partial | `/platform/organizations/` | One form creates the organization and invites its first Admin. Rename, search, filters, confirm on activate and deactivate, email to active Admins. No time zone at create (X2). No delete. | X2 |
| Invite and manage Admins | Built | `/platform/organizations/<pk>/admins/new/`, `/platform/organizations/admins/`, `/platform/organizations/admins/new/` | Edit and Deactivate on the organization page, no delete. Invitation age and code expiry shown. Changing a sign-in email cancels unused codes. A deactivated organization takes no new or repeated invitation. | |
| Platform dashboard | Partial | `/dashboard/platform/` | Counts only. Tiles and names link; warns when totals are out of date. Raw audit codes. | X3 |
| Audit log and deletion | Partial | `/audit/`, CSV at `/audit/export.csv` (Admin and Super Admin, the filtered rows, audited) | No UI deletion (UX-30). The export-then-purge command is not built. | UX-30, X3, SA10 |
| Transfers between organizations | 🔒 Code only | `accounts/transfers.py`, `workforce/lifecycle.py` | Not reachable. The `transfer_verify` URL is missing. | SA12 |

### 7.2 Organization setup (Admin)

| Feature | Status | Where | Notes | Todo |
|---|---|---|---|---|
| Activation by 8-digit code | Built | `/activate/` | Valid 24 h, locks after 5 tries. Only the inviter can resend. | E1 |
| Login, rate limit, password reset | Built | `/login/`, `/password-reset/` | 10 failures per email or 30 per IP in 15 min. Reset link valid 72 h. Pending accounts silently get no reset email. No link to `/activate/`. After a forced sign-out the page says why (organization deactivated, access ended, signed out); a session that only expired shows nothing. | E1 |
| Profile and password change | Built | `/account/`, `/account/password/` | Only the name can be edited (audited). | — |
| Departments | Partial | `/workforce/departments/` | No rename or delete. | A10 |
| Teams and manager assignment | Partial | `/workforce/teams/` | The only place to give a Manager teams. No delete or counts. | A8, A10 |
| People (invite, edit, deactivate, activate) | Partial | `/workforce/people/` | The one list of people. For Employees it shows monitoring state, last seen and today's productive share, with a link to their monitoring page. One at a time. No role change, no remove. Activate and Deactivate both revoke all PCs without saying so. | A6, A7, A9, A11, A12 |
| Monitoring policy | Partial | `/monitoring/settings/` | Time zone is free text, default UTC, while the UI shows IST. | X2, A2 |
| Screenshot policy | Built | `/screenshots/settings/` | No defaults on purpose. Capture cannot be enabled until interval, retention and blur are set. Hosts the monitoring-duration setting by mistake. | A3 🔒, A4 |
| Screenshot exclusions (team or employee) | Built | `/screenshots/exclusions/` | Not in the nav. Remove asks for confirmation (UX-95). | A5 |
| Classification rules and Unclassified | Partial | `/productivity/rules/`, `/analytics/unclassified/` | No delete button. Organization-level rules only from Unclassified. Empty without `build_summaries`. | A26, X10 |
| Deployment page | Partial | `/devices/deployment/` | Token card, install command, installer and `Deploy-WinAgent.ps1` downloads, and a table of PCs (one row per PC, plus PCs waiting for approval), filtered by connection state or "Ready to start". "Device offline" and "Connection failed" list every active PC of the organization, also those of Managers and Admins; the other filters list active Employees' PCs. Setup actions are on the person page. The token page can be re-posted. | A17, A19 |
| People setup state | Built | People list (Setup column, "Not connected now" and "Not signed in yet" filters) | One label per employee, from `devices.services.people_setup_states`. Each filter uses the same test as the dashboard figure that links to it. | UX-60, UX-59 |
| Enrollment token | Built | Deployment page, `issue_enrollment_token --org` | Shown once. A new token replaces the old one. | — |

### 7.3 Monitoring and review

| Feature | Status | Where | Notes | Todo |
|---|---|---|---|---|
| App and window tracking | Built | agent `app_monitor`, `monitoring` app | Titles dropped at ingestion. | M7 🔒 |
| Active and idle time | Built | agent `activity_monitor` | Threshold 300 s. | — |
| Website tracking | Stub 🔒 | agent `website_monitor` | Needs a browser decision (Chrome extension is a later phase). | DEC-03 |
| Screenshots capture and upload | Built | agent `screenshots/`, `screenshots` app | Blur is a placeholder. | DEC-05 |
| Usage summaries | Partial | `build_summaries` | On a developer computer `manage.py runserver` runs it every 15 s. A real server needs a scheduled run. | X10 |
| No data time | Built | `analytics/no_data.py`: gaps of 5 minutes or more inside monitoring hours, on a person's page and the employee's dashboard | Cannot tell sleep, shutdown, a stopped agent or records not yet uploaded apart. | UX-365 |
| Organization dashboard | Built | `/dashboard/organization/` | The attention badge and tile count the rows of "Needs attention". The "not signed in" figure is still wrong (A23). Times are labelled IST. PCs waiting for a monitoring start have their own row and a link on the "Monitoring active" tile. Starts not confirmed in time have their own row. | A23, X2 |
| Team dashboards (Manager) | Built | `/dashboard/teams/`, `/dashboard/teams/<pk>/` | No live roster. | M3, M4, M5 |
| Employee monitoring page | Partial | `/dashboard/employees/<pk>/` | Not in the nav; Admins reach it from People and the dashboard, Managers from their team page. It shows the person's own monitoring state (the same as People) and their account state. Profile button for Admins only. | A24 |
| Employee self-view | Built | `/dashboard/me/`, Attendance, Audits | The Audits page text promises more than it shows. | E9 🔒 |
| Screenshot gallery, view, download (no delete in the UI: screenshots are Immutable from the UI, removal only by the retention command, UX-61) | Partial | `/screenshots/` | Each thumbnail writes a view audit row. Managers see an empty page instead of "no permission". | A25 🔒, M2 |
| CSV export | Partial | Organization dashboard employees table | Audited. No reports module. | ROAD-2 |
| Live activity | Built | HTMX panels | Shows window titles to Admins and Managers. | M7 🔒 |

### 7.4 Agent and device lifecycle

| Feature | Status | Where | Notes | Todo |
|---|---|---|---|---|
| Silent per-user installer | Partial | `agent/installer/winagent.iss`, `agent/build.ps1` | Not compiled or tested on Windows since the move to `agent/`. Unsigned. | REL-1, E6 🔒 |
| Pairing with password approval | Partial | `devices/pairing.py`, agent `pairing.py` | Organization-wide list of pending PCs. Sequential onboarding. | A16, E0 🔒, E4 |
| Monitoring start | Partial | `devices/start.py` | The Admin starts it without asking the employee. 8 h expiry loop. | A13 🔒, A14 🔒 |
| Revoke, deactivate, reactivate | Partial | `workforce/services.py`, `devices/services.py` | Revoke expires every org request. A revoked agent retries every 10 min forever. | A18, E15 |
| Tray | Partial | `agent/winagent/tray.py` | Appears only after pairing. Minimal menu. | E12–E14, E16 |
| Offline queue and retry | Built | `sqlite_queue.py`, `sync.py` | Approval of encryption and retention is open. | DEC-06 |
| Remote and virtual desktop detection | Built | `platform_win.py` | Nothing is collected in those sessions. | DEC-09 |
| Notifications | Not built | — | Every handoff relies on someone noticing. | X6, A20 |

### 7.5 Roadmap features not built yet

Attendance and breaks (proper records), productivity goals, scheduled daily, weekly and monthly reports, the notifications app, software utilization and license ROI, integrations, the Chrome extension for websites, advanced analytics and alerts (P2), and production hardening (EC2, PostgreSQL, S3, backups). See the `ROAD-*` tickets in [todo.md](todo.md).

---

## 8. Configuration and defaults

Every value marked "default" is a **POC default, to confirm**. None of them is a product approval.

### 8.1 Organization monitoring policy (server, `/monitoring/settings/`)

| Setting | Default | Notes |
|---|---|---|
| Enabled | on | |
| Days, hours | Mon–Fri, 09:00–18:00 | |
| Time zone | `UTC` (free text) | Display is IST (`DISPLAY_TIMEZONE`). See todo X2. |
| Sample interval | 30 s | The agent allows 5..300 |
| Idle threshold | 300 s | The agent allows 60..3600 |
| Upload interval | 60 s | |
| Monitoring duration after approval | 480 min | Lives on the Screenshot settings page (todo A4) |

### 8.2 Screenshot policy (server, `/screenshots/settings/`)

Off until the Admin chooses an **interval, retention and blur** (no defaults on purpose, product-owner decision). If the policy omits an interval, the agent falls back to 600 s. Managers can view: on. Managers can download: off. Upload link 300 s, view link 60 s, give up on an unfinished upload after 3600 s.

### 8.3 Server timings (`monitoring-platform/config/settings.py`)

`settings.py` is the clean production file: plain values only, no conditions or loops (a test enforces it). Everything for a developer's computer is in `config/settings_local.py`, which `manage.py` uses; `wsgi.py` and `asgi.py` use `settings.py`. Production-only values (allowed hosts, site address, agent address, database) are empty until the production address is known.

| Setting | Value |
|---|---|
| `SETUP_WINDOW_MINUTES` | 2. A developer computer can set 1 to 60 in `.env` (for a demo). `.env` can also set `DJANGO_DEBUG=0` |
| `PAIRING_REQUEST_MINUTES` | 10 |
| `MONITORING_START_TIMEOUT_SECONDS` | 600 |
| `MONITORING_APPROVAL_TIMEOUT_SECONDS` | 86400 |
| `DEVICE_ONLINE_SECONDS` | 90 |
| `AGENT_CREDENTIAL_DAYS`, `REGISTRATION_CODE_DAYS` | See `settings.py` |
| Activation code | 8 digits, 24 h, 5 tries |
| Email backend | Brevo (`config.brevo_email.BrevoEmailBackend`) when `BREVO_API_KEY` is set, otherwise SMTP |

### 8.4 Agent (`agent/config.example.toml`, copied to `config.toml`)

| Key | Default |
|---|---|
| `api.base_url` | must be `https://` (local: `https://127.0.0.1:8443/api/agent/v1`) |
| `api.ca_bundle` | only for a private or self-signed CA. Verification can never be turned off |
| `monitoring.sample_interval_seconds` / `idle_threshold_seconds` | 30 / 300. The server policy wins; these apply until the first policy arrives |
| `sync_interval_seconds` / `heartbeat_interval_seconds` / `policy_refresh_seconds` | 15 / 30 / 300 (a longer heartbeat is shortened to 30; the installed agent uses 60 / 30 / 60) |
| `batch_size` | 500 |
| `queue_max_events` / `queue_max_age_hours` | 10,000 / 72 |
| `capture_window_title` | true |
| `excluded_apps` | KeePass.exe, KeePassXC.exe, 1Password.exe, Bitwarden.exe |
| `title_keywords_excluded` | password, incognito, inprivate, private browsing |
| `paths.data_dir` | credential, offline queue, logs, health |

---

## 9. Decisions register

### 9.1 Confirmed by the product owner

| Topic | Decision |
|---|---|
| Repository | Backend and agent in one repository: `monitoring-platform/` and `agent/`. The agent changes when the API contract changes. |
| Activity data | Idle time only (time since last input). No count of keyboard or mouse interactions. |
| Website tracking | The backend accepts website events now. The Chrome extension is a later, separate phase. |
| Screenshot access | Admin and assigned Managers can view. Download needs explicit permission. Employees never view screenshots. Every view and download is audited. |
| Screenshot settings | Frequency, retention and blur are set by the Admin per organization. **No default**: screenshots stay off until the Admin chooses. |
| Devices | One employee can have several devices. *(The older agent POC default said one per employee; the product-owner decision wins. See todo DEC-07.)* |
| First-release P1 | Usage trends, search and filters, CSV export, audit log screen, notifications, software utilization and license ROI. |
| Integrations | Deferred. Late phase, no providers chosen. |
| Login and hosting | Email and password with reset by email. No MFA in the first release. Docker locally, AWS EC2 later. |
| Pairing | Admin opens a setup window, the employee approves the PC with their **password**. The monitoring PIN was dropped. The Admin starts monitoring without asking the employee again (5.4). Confirmed again 2026-12-10 (PC-2): no approve or reject step for a start. |
| Installer | Per-user Inno Setup with silent switches. No admin rights. |
| Audit deletion | Replaced 2026-12-06: no UI deletion. A system-run purge after a retention period (DEC-19 open), exported first, always with a permanent `AuditDeletion` record. The UI delete is removed (AL-20261206-20); the purge command is not built. |
| Contracts location | `contracts/` at the repository root (decided 2026-12-05). |

### 9.2 Defaults in use (to confirm)

| Topic | Default |
|---|---|
| Employee web login | Employees log in and use the self-view dashboard |
| Super Admin data access | Organizations and platform data only, no timelines or screenshots |
| Platforms | Windows 10 and 11, 64-bit only (tested on Windows 11) |
| P0 scope | The full P0 list in PRD section 10 |
| Attendance, breaks, goals | After the first-release P1 items. Timeline shows active, idle and offline until then |
| Sampling and idle | 30 s and 300 s |
| Window titles | On, with exclusions (ADR-5) |
| Offline queue | Encrypted SQLite, 10,000 events, 72 h |
| Remote and virtual sessions | Not monitored (ADR-9) |
| Updates | No auto-update. Each version is a new install |
| Display time zone | IST everywhere (to be replaced by the organization's time zone, todo X2) |

### 9.3 Open (do not build behavior that depends on these without approval)

| ID | Item | Source | Why it matters |
|---|---|---|---|
| DEC-19 | Audit-log retention period before the system purge, and the export format | UX-30 | Sets how long entries are kept; legal and storage cost |
| DEC-01 | Supported Windows versions, 32 or 64-bit | TAD 13 | Compatibility and test coverage |
| DEC-02 | Code-signing certificate | TAD 13 | SmartScreen warnings, policy blocks, reliable silent install |
| DEC-03 | Browser support and extension responsibility | TAD 13 | How websites are captured and deduplicated |
| DEC-04 | Monitoring intervals and idle threshold (confirm defaults) | TAD 13 | Event volume and active/idle accuracy |
| DEC-05 | Screenshot frequency, blur rules, exclusions, retention, access rights, retention of failed uploads | TAD 13 | Privacy, storage cost |
| DEC-06 | Offline buffering approval, encryption, local retention | TAD 13 | Data recovery vs. data on disk |
| DEC-07 | Multiple-device policy (confirm "several devices" in code and docs) | TAD 13, roadmap | Onboarding and device lifecycle |
| DEC-08 | Agent update mechanism | TAD 13 | Maintenance of a fleet |
| DEC-09 | Remote Desktop, Citrix and virtual desktop support | TAD 13 | Session detection, screenshots |
| DEC-10 | Window titles: keep, limit, or hide from Managers | TAD 13 | Titles can hold mail subjects and file names |
| DEC-11 | Monitoring notice text for employees | PRD | Required for transparency. The setup email already refers to it |
| DEC-12 | Retention periods for events and summaries; backup and recovery targets | PRD, roadmap | Storage, compliance |
| DEC-13 | Email provider for production (Brevo in use) | Roadmap | Deliverability |
| DEC-14 | AWS region, managed or self-hosted PostgreSQL, backup schedule | Roadmap | Production readiness |
| DEC-15 | License-cost data source for ROI | Roadmap | Software utilization feature |
| DEC-16 | Registration-code expiry, and whether to keep the code path at all | Roadmap | Dead code vs. Admin fallback |
| DEC-17 | Consent model (standing consent vs. 8 h expiry), and the UX decisions A13, A25, E0, E9, SA12, M6, E1b | UX review 2026-12-05 | See todo section "Decisions" |

---

## 10. Deployment and operations

### 10.1 Silent IT deployment (employee does nothing)

Build once on a Windows build machine: run `agent\build.ps1`. It runs the tests, then PyInstaller, then Inno Setup 6 (`ISCC`), producing `agent\dist\WinAgentSetup-0.1.0.exe`. It also copies the installer to `monitoring-platform\agent_dist\WinAgentSetup.exe`, where the Admin Deployment page serves it to logged-in Admins. `build.ps1 -CheckOnly` checks the tools and signing settings without building.

Install in the **employee's own user session** (per-user, no admin rights, no UAC):

```bash
WinAgentSetup-0.1.0.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /APIURL=https://monitoring.example.com/api/agent/v1 /ORGTOKEN=<token>
```

- `/ORGTOKEN` is required. It comes from the Deployment page ("Make a token", shown once) or `python manage.py issue_enrollment_token --org "Name"`. A new token replaces the old one.
- `/APIURL` must be HTTPS. Without `/APIURL` or `/ORGTOKEN` the installer does nothing and reports an error.
- `/CAFILE=C:\path\ca.pem` only for a private CA. It is saved as `ca_bundle`.
- The installer copies to `%LOCALAPPDATA%\WinAgent\app`, writes `config.toml`, switches on the Run key, and starts the agent hidden. The agent then waits for pairing. Uninstall (Settings → Apps) removes the Run key.

| Tool | How | Watch out for |
|---|---|---|
| Intune | Win32 app, install behaviour "User" | Runs at each user's sign-in until installed |
| Group Policy logon script | User logon script runs the command | File must be on a readable share. GPO software install would need an MSI (not built) |
| RMM | Run in the logged-on user's session | **Never as SYSTEM**: that installs into the wrong profile |

The Deployment page also offers `Deploy-WinAgent.ps1` (parameter `-CaFile`). After install, the Admin uses **Connect a new PC** on the employee page so the employee can approve.

### 10.2 Code signing

Set before the build: `PFX_PATH`, `PFX_PASSWORD` (never printed), `TIMESTAMP_URL` (default `http://timestamp.digicert.com`) and optionally `SIGNTOOL_PATH`. With no `PFX_PATH` the build is unsigned and says so. With `PFX_PATH` set, any signing failure stops the build, so a build meant to be signed is never released unsigned. Buying the certificate is an open decision (DEC-02).

### 10.3 Backend operations

- Local: `cd monitoring-platform && .venv/bin/python manage.py runserver`. HTTPS agent API: `scripts/run_https.ps1`, with a demo certificate from `scripts/make_demo_cert.ps1`. Local S3 stand-in: `scripts/dev_s3.py` (`https://127.0.0.1:9100`). Development keeps screenshots on local disk unless `SCREENSHOT_STORAGE=screenshots.storage.S3Storage` is set, and `LocalStorage` refuses to start outside development.
- Management commands: `build_summaries` (`manage.py runserver` with `settings_local` runs it every 15 s by itself; any other server must schedule it every minute, for example with `scripts/schedule_summaries.ps1`), `cleanup_screenshots` (retention), `init_storage` (creates the private bucket and blocks public access), `issue_enrollment_token`, `create_initial_superadmin`, `seed_demo` (idempotent demo data in `demo.sqlite3`, selected with `SQLITE_PATH`).
- `manage.py check` fails without `DJANGO_SECRET_KEY` outside debug mode, on purpose.
- Environment: `.env` (see `.env.example`). Email uses Brevo when `BREVO_API_KEY` is set. HSTS is on outside debug.
- Production target: EC2, managed PostgreSQL, private S3, HTTPS, backups with a tested restore. The POC is prepared for Render. There is no Dockerfile, CI or production config yet (todo OPS-*).

---

## 11. Testing

### 11.1 Automated

| Suite | Command | Last known result |
|---|---|---|
| Agent | `cd agent && .venv/bin/python -m pytest -q` (Windows: `.venv\Scripts\python`) | 225 passed, 6 deselected (2026-12-10). Coverage 78% line-and-branch (2026-12-05); `platform_win.py` and `tray.py` are Windows-only (0% off Windows) |
| Agent, Windows-only | `pytest -m windows_manual -v` on a real PC | M01–M06 passed on Windows 11 Pro (first build) |
| Platform | `cd monitoring-platform && .venv/bin/python manage.py test` | 2,596 passed (2026-12-10, `feature/DEMO-readiness`). Coverage 93% line-and-branch (2026-12-05) |
| Commit gate | `python3 scripts/check_change_coverage.py` (runs from `.githooks/pre-commit`) | Runs the suite of each half a commit touches and blocks the commit if a test fails or the changed lines are under 90% covered |

**Test policy.** Every change gets tests written to break it (rule `test-every-change.md`, skill `adversarial-tests`). The pre-commit hook blocks a commit when a test fails or the changed lines are under 90% line-and-branch coverage (skill `commit-coverage-gate`). Enable the hook once per clone with `git config core.hooksPath .githooks`. Weakest files today: todo TST-1.

Important agent tests: `test_contracts.py` (code matches `contracts/`), `test_privacy_static.py` (no keyboard hooks, no forbidden fields), `test_network_recovery.py` (fake server that drops connections, no duplicates), `test_e2e.py` (the mock backend over real local HTTPS). The platform tests include tenant-isolation and role tests for each feature.

### 11.2 What must be verified (agent TAD 12)

Installation (clean install, upgrade, uninstall, startup, Windows versions) · Monitoring (foreground app, idle/active, timestamps, hours) · Website tracking (browsers, URLs, exclusions, no duplicates) · Screenshots (policy, schedule, blur, upload success and failure, access audit) · API and security (invalid device, token expiry, tenant isolation, payload validation, unauthorized screenshot access) · Network recovery (offline, retry, no duplicates) · Performance (CPU, memory, event volume, screenshot size) · Release (versioned installer, signing, staged rollout, update and rollback, health monitoring).

### 11.3 Manual Windows checklist

Run on a Windows 10 or 11 64-bit PC from `agent/`, after starting the mock backend or the platform.

| ID | Check | Steps | Expected |
|---|---|---|---|
| M01 | Install | `pip install -e ".[dev]"` in the venv | No errors |
| M02 | Registration | `python -m winagent register --config config.toml --code DEMO-LOCAL-0001` (mock only) | "device registered". `demo_data\credential.bin` exists and does not contain the token as text |
| M03 | Sign-in start | `python -m winagent autostart enable --config config.toml`, sign out and in | Agent starts, tray icon appears |
| M04 | Tray | `python -m winagent run --config config.toml` | Tray shows "Monitoring active \| Connected" |
| M05 | App and window | Open Notepad, then a document | `app_focus` events with `notepad.exe` and the title (`python -m mock_backend.show`) |
| M06 | Excluded app | Run KeePass (or a test exe renamed `KeePass.exe`) | No `app_focus` events for it |
| M07 | Idle | No input for more than 5 min (or `idle_threshold_seconds = 60`) | `activity_sample` turns `idle` |
| M08 | Resume | Move the mouse | Back to `active` within one sample |
| M09 | Browser | Open Chrome or Edge | App name only (URL is a stub) |
| M10 | Screenshots off | Default policy | No screenshot rows, no PNG in storage |
| M11 | Screenshots on | `"enabled": true` in `mock_backend\demo_policy.json`, restart, wait 10 min (or interval 60) | One PNG, one `completed` row, no leftover temp PNG |
| M12 | Blur | Set a blur region in the policy | Stored PNG has the region filled |
| M13 | Hours | Policy hours closed now | Health `paused_hours`, no new events |
| M14 | Offline | Stop the backend 2 min, restart | "Not connected" while stopped, then the queue drains with no duplicates |
| M15 | Remote session | Connect over Remote Desktop | Log shows `session type rdp ... no monitoring`. No events, no screenshots |
| M16 | CPU and memory | `python scripts\measure_usage.py --process python.exe --seconds 120` | Low CPU, memory well under 150 MB |
| M17 | Uninstall | `autostart disable`, stop, delete folder | No `WinAgent` value under HKCU Run |
| M18 | Log hygiene | Open `demo_data\logs\agent.log` | No tokens, no `Bearer`, no signed URLs, no screenshot content |
| M19 | Installer (to add) | Silent install on a clean Windows 11 user, pair, approve, uninstall | No windows, pairing request appears, Approve works, uninstall removes the Run key |

---

## 12. User flows by persona (as built today)

Traced from the code on 2026-12-05. The problems found are tickets in [todo.md](todo.md).

### 12.1 End-to-end journey to a first monitored employee

```
Ops (CLI) → Super Admin account
Super Admin: New organization → View → Add Admin → Create         (5 actions, 4 screens)
   └─ email: 8-digit code
Admin: /activate/ → empty dashboard ("All systems running smoothly")
   must find Monitoring settings and fix the time zone (default UTC, UI says IST)
   People → New person
   └─ email: 8-digit code
Employee: /activate/ → /dashboard/me/ → tick consent → download WinAgentSetup-<token>.exe
   run the unsigned installer (no wizard, no tray yet) → "Approve this PC?" (every pending PC in the org) + password
   card: "Monitoring not started"                        ← the Admin is not notified
Admin: has to notice → person page → Start monitoring → Monitoring Active  ← the employee is not notified
After 8 h the authorization expires → the Admin starts it again.
Dashboards stay empty unless build_summaries runs (`runserver` on a developer computer does it by itself).
```

Handoffs: Super Admin → Admin (email), Admin → Employee (email), Employee → Admin (**no notification**), Admin → Employee (**no notification**). The last two repeat every monitoring period.

### 12.2 Flow metrics today and targets

| Journey | Today | Target | Main tickets |
|---|---|---|---|
| Super Admin: new customer ready | 5 actions, 4 screens | 1 form, 1 action | SA2, SA3 |
| Admin: first login to a correct policy | wrong time zone, no guidance | checklist step, ~30 s | A1, A2, X2 |
| Admin: invite to monitoring active | ~5 actions, 2 handoffs | 2 actions, notified when live | A7, A13, A20, X6 |
| Employee: invite email to monitoring active | ~6 actions, 2 web visits + return trip | 3 actions (2 with E0) | E0, E1, E2, E7, A13 |
| Keep one person monitored for a week | 10 extra actions | 0 | A14 / E8 🔒 |
| Onboard 20 people | sequential, up to 30 min each | parallel | A16 |

### 12.3 Persona notes

- **Super Admin:** account only from the CLI. The dashboard shows counts. Onboarding lands on lists instead of the new organization. Admin actions are split between the org detail page and the Admins list. Organization deactivate signs people out silently.
- **Admin:** first login shows a dashboard of zeros with no checklist. Teams are the only place to assign Managers. Deactivate and Activate revoke all of a person's PCs without saying so. Setup actions were on two pages (Deployment, person page); UX-60 moved them to the person page only. A removed person cannot be re-invited.
- **Manager:** sees nothing until added to a team, with no next step shown. The Screenshots link is always shown, and when not allowed the page shows an empty state instead of "no permission". If the Admin never saved Screenshot settings, Managers cannot view even though the default is on.
- **Employee:** the PC card walks through Download → Install → Approve → Connected. The install token is in the file name, so renaming the file breaks setup. The toast after approval says monitoring starts (it does not). The pill says "Admin Approval Required" when the *employee* must approve. The tray appears only after pairing. A revoked agent retries every 10 min forever. The employee is **not told** the monitoring hours, whether screenshots are on, who can see them, that websites are tracked, or how long consent lasts. The "monitoring notice" the email mentions does not exist.

### 12.4 Design principles for every change

1. **One next step, always visible.** Empty states are onboarding, not dead ends.
2. **Push, don't poll.** When the next step belongs to someone else, notify them.
3. **Ask once, explain once.** Consent and approvals at the moment they matter, not every few hours.
4. **Transparency is a feature.** The monitored person sees what is collected, when, and who can see it.
5. **Same words everywhere.** One name per concept, readable audit text, one time-zone rule.
6. **Recoverable by default.** Destructive actions say what they break, and recovery never needs the CLI.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Agent, WinAgent | The Python program on the employee PC (`agent/winagent/`) |
| Enrollment token, org token | Organization secret passed to the installer (`/ORGTOKEN`) so a PC may ask to pair |
| Install token | Per-employee token in the personal installer downloaded from `/dashboard/me/` |
| Pairing request | A PC with no credential asking to connect. Expires after 10 min |
| Setup window | 2-min period, opened by the Admin or by the employee's own download, in which the employee can approve a PC |
| Monitoring start | The Admin's start that authorizes monitoring for 480 min |
| Device credential | Bearer token issued once at pairing, stored with DPAPI, renewable |
| Policy | Organization monitoring and screenshot settings the agent downloads from `/config/` |
| Summary | Aggregated usage built by `build_summaries` for dashboards |
| TAD 13 | The "decisions to confirm" section of the TADs. Its items are open until approved |
| P0, P1, P2 | Broken or misleading / biggest friction / polish |
| 🔒 | Needs a product-owner decision before anyone builds it |
