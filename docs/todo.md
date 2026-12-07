# Backlog (our Jira)

> The single list of work to do: why each item matters, what "done" means, and in what order. Read [architecture-and-features.md](architecture-and-features.md) first for context, and record finished work in [action-log.md](action-log.md).
>
> Last groomed: 2026-12-05.

---

## 0. Product context: why this backlog looks the way it does

**What we are building.** A multi-tenant monitoring and productivity SaaS. Customers buy it to answer one question: *"Is my team's time going where it should?"* They keep it only if it is **trusted**. Admins must trust that the numbers are right. Employees must trust that the product watches work, not people. Buyers (HR, legal, IT) must trust that it is privacy-safe and easy to deploy.

**Where we are.** The core works end to end as a POC: the agent collects, pairing works, dashboards render, screenshots are policy-controlled and audited. What stands between us and a first real customer is **not** more features. It is three things:

1. **Trust bugs.** Pages that are wrong or misleading today (wrong time zone, broken buttons, copy that lies about what happens next). One wrong number or a broken Delete button in a demo kills credibility. → **Epic P0.**
2. **Time-to-value.** Getting one employee monitored takes about 11 actions, 4 handoffs with no notifications, an 8-hour consent loop, and sequential onboarding. A self-serve SaaS dies here. → **Epic ONB.**
3. **Open product decisions.** Consent model, monitoring notice, screenshot retention, code signing. Engineering cannot finish onboarding until the product owner decides these, and several are legal or privacy questions. → **Epic DEC**, worked **in parallel** with P0.

**North-star metric:** *time from "Admin activated" to "first employee shows Monitoring Active"*. Today it takes multiple sessions and depends on people noticing things. Target: **under 10 minutes, in one sitting, with no support call.**

**Supporting metrics:** actions per journey (see architecture §12.2), the share of invited employees who reach "Monitoring Active" within 24 h, the number of weekly re-consent actions (target 0), and support questions per onboarded organization.

**Guardrails (never traded for speed):** no keystrokes, typed text, clipboard, webcam, microphone or recording. The server decides tenant ownership. Sensitive actions are audited. HTTPS only. Anything marked 🔒 waits for an explicit decision.

---

## 1. How to use this file

**Ticket format**

```markdown
#### <ID> · <title>
`Priority` · `Type` · `Size` · `Status` · Owner: <name or unassigned> · Depends on: <IDs>
- **Why:** the user or business problem (most important line).
- **What:** the change.
- **Acceptance:** observable checks that prove it is done.
- **Where:** files and areas involved.
- **Notes:** risks, rules to follow, open questions.
```

| Field | Values |
|---|---|
| Priority | **P0** broken or misleading today · **P1** biggest friction or required for launch · **P2** polish · **P3** later |
| Type | Bug · Feature · Decision · Ops · Tech-debt · Docs |
| Size | **S** under a day · **M** 1–3 days · **L** more than 3 days |
| Status | `Todo` · `In progress` · `Blocked` · `In review` · `Done` |
| 🔒 | Needs a product-owner decision before anyone builds it |

**Workflow rules**

1. Pick from the **Now** column first (section 2). Set the status to `In progress` and put your name as owner.
2. A 🔒 ticket stays `Blocked` until its DEC ticket is `Done`. Write the decision into the DEC ticket and into the architecture file §9.
3. When done: tick the box, set the status to `Done`, add an action-log entry with the ticket ID, and move the ticket to the bottom of section 12 "Done" the same day. Delete it from section 12 two weeks after completion.
4. Backend changes need tenant-isolation and role tests (skill `tenant-isolation-tests`). Agent changes go through the `agent-reviewer` agent. Endpoint changes update `contracts/` in the same change.
5. New idea? Add it as `Todo` under the right epic with a **Why** line. No Why, no ticket.

**ID prefixes:** `X` cross-cutting UX · `SA` Super Admin · `A` Admin · `M` Manager · `E` Employee (web and agent) · `DEC` decisions · `UX` UI/UX audit findings (written by the audit agents) · `ENV` environment · `REL` agent release · `OPS` platform operations · `CLN` cleanup · `DOC` docs · `ROAD` roadmap features. The UX IDs (X, SA, A, M, E) come from the 2026-12-05 flow review and are kept so older notes still match.

---

## 2. Board: Now / Next / Later

| Now (this week) | Next (onboarding sprint) | Later |
|---|---|---|
| — (ENV done, see section 12) | A1 Getting Started checklist | Remaining P1 (section 9) |
| **P0 sweep:** X1, X2/A2, SA1, A6, A15, A17, A18, A22, A23, M1, M2, E3 | SA2 One-step new customer | P2 polish (section 10) |
| DEC-17a–f to the product owner | A7 Bulk invite | ROAD features (section 11) |
| REL-1 Windows script check | A16 + E4 Per-employee pairing | OPS-5 Production hardening |
| OPS-1 CI | X6 + A20 Notifications | |
| | E1 One-click activation · E5 Installer token | |
| | X10 Scheduled summaries | |

**Why this order.** The P0 sweep is about 2 days and removes everything that embarrasses us in a demo. Decisions take calendar time (legal and product), so we start them now, alongside P0. The onboarding sprint is the biggest lever on the north-star metric and depends on those decisions. Polish and new modules come after onboarding works.

---

## 3. Epic ENV: environment and email (do now)

**Why this epic:** invitations are the front door. If the activation email does not arrive, no Admin, Manager or Employee can ever start. This blocks every demo.

#### ENV-2 · Fix the Mac hostname for the SMTP fallback
`P2` · `Ops` · `S` · `Todo` · Owner: Irfan (needs sudo)
- **Why:** macOS `HostName` is `Irfan's-MacBook-Pro`. The apostrophe makes Gmail drop the `EHLO`, so the SMTP fallback fails locally.
- **What:** `sudo scutil --set HostName Irfans-MacBook-Pro`
- **Acceptance:** `scutil --get HostName` shows no apostrophe. The SMTP fallback sends a test email.

#### ENV-3 · Safe SMTP EHLO name
`P2` · `Tech-debt` · `S` · `Todo` · Depends on: none
- **Why:** any developer machine with an odd hostname breaks SMTP. We should not depend on everyone renaming their computer.
- **What:** a small SMTP backend in `monitoring-platform/config/`, next to `brevo_email.py`. It strips invalid characters from the hostname, or uses an optional `EMAIL_LOCAL_HOSTNAME`. Use it when Brevo is not configured. Document it in `.env.example`.
- **Acceptance:** a test with a hostname containing an apostrophe and spaces produces a valid EHLO name. Brevo (HTTPS) is unaffected.

#### ENV-4 · Clearer email failure message
`P2` · `Bug` · `S` · `Todo`
- **Why:** "…the email could not be sent. Send a new code." gives the Admin no clue what to do.
- **What:** add "The server log shows the reason", matching `devices/views.py:89`. Then (with X9) rewrite it for non-developers.
- **Acceptance:** the message appears on every invitation-send failure path.

---

## 4. Epic P0: trust sweep (broken or misleading today, about 2 days)

**Why this epic:** each item is a place where the product is wrong or says something untrue. In a monitoring product, a wrong number or a broken audit action is a trust failure, not a cosmetic bug. We fix all of them before anyone outside the team uses the product.

#### X1 · Confirm dialog drops the clicked button
`P0` · `Bug` · `S` · `Todo`
- **Why:** single-row audit **Delete** does nothing useful today. The dialog calls `form.requestSubmit()` without the button, so the `single` value is never sent. Every `data-confirm` form that relies on a named submit button is affected.
- **What:** store the submitter when the dialog opens, and call `form.requestSubmit(submitter)`.
- **Acceptance:**
  - [ ] Per-row audit Delete deletes exactly that row and writes an `AuditDeletion` record.
  - [ ] All other `data-confirm` forms still work.
  - [ ] Test or manual check recorded.
- **Where:** `monitoring-platform/static/js/app.js:170`.

#### X2 / A2 · One time-zone rule
`P0` · `Bug` · `M` · `Todo`
- **Why:** the policy defaults to `UTC` while every page says IST. The default 09:00–18:00 therefore really means 14:30–23:30 IST, while the label says IST. Admins will set the wrong hours and see wrong timelines. This is the most damaging "wrong number" in the product.
- **What:**
  - Every page shows times in the **organization's** time zone.
  - The time zone is asked for at organization creation, with a picker (not free text) defaulting to the browser's zone.
  - Remove hardcoded `IST` and `Asia/Kolkata` from templates (including the employee home date and the "Monitoring settings in effect" label).
  - Fix the "UTC" label on the Deletion history page.
  - The first-run step shows the hours in plain words: "Mon–Fri, 9:00–18:00 India Standard Time".
- **Acceptance:**
  - [ ] An organization in `Europe/London` sees London times everywhere, and an IST organization sees IST.
  - [ ] There is no hardcoded zone left in templates (grep).
  - [ ] Monitoring hours are enforced in the org zone (test).
- **Where:** `config/settings.py` (`DISPLAY_TIMEZONE`), monitoring policy model and form, templates, `analytics`.
- **Notes:** a data migration is needed for existing organizations (keep their current zone).

#### SA1 · Add Admin copy is wrong
`P0` · `Bug` · `S` · `Todo`
- **Why:** the page promises "a link to choose a password", but the email contains an 8-digit code. The new Admin is confused at their very first step.
- **Acceptance:** the copy matches the email ("an email with an 8-digit activation code").

#### A6 · New person copy and a 500 on a race
`P0` · `Bug` · `S` · `Todo`
- **Why:** the same wrong copy as SA1. A double submit can also raise a `ValueError` from `open_invitation`, which shows a 500 page.
- **Acceptance:** the copy is fixed. A double submit shows a form error, not a 500 (test).

#### A15 · "Resend link" always fails
`P0` · `Bug` · `S` · `Todo`
- **Why:** the button only appears while the employee's own setup window is open. `open_setup_window` has no case for that, hits the one-per-organization constraint, and shows "Another setup is still open". The button never works.
- **Acceptance:** Resend reuses or extends the employee's own open window and sends the email (test).
- **Where:** `devices/pairing.py: open_setup_window`.

#### A17 · Token page can be re-posted; filters return 405
`P0` · `Bug` · `S` · `Todo`
- **Why:** after "Make a new token", the page is rendered at a POST-only URL. A refresh silently replaces the token the Admin just copied, so IT installs fail. The filters return 405.
- **What:** post/redirect/get. Show the token once, from the session.
- **Acceptance:** a refresh never changes the token. Filters work after making a token.

#### A18 · Revoking one PC expires every pairing request in the organization
`P0` · `Bug` · `S` · `Todo`
- **Why:** other employees' "Approve this PC?" cards disappear in the middle of their setup. That breaks parallel onboarding and is very confusing.
- **Acceptance:** a revoke expires only that employee's requests (test with two employees).
- **Where:** `devices/services.py:146-148`.

#### A22 · Employee "Monitoring on" pill shows the organization policy
`P0` · `Bug` · `S` · `Todo`
- **Why:** an Admin reads "Monitoring on" for someone who has never installed the agent. This is a false statement about a person.
- **Acceptance:** the pill shows the employee's own state: Active, Paused, Waiting for employee, Not set up.

#### A23 · "Needs attention" counts are wrong
`P0` · `Bug` · `S` · `Todo`
- **Why:** "not signed in (invitation pending)" actually counts activated people who never logged in. The Admin chases the wrong people.
- **Acceptance:** "Invitation pending" counts memberships with `is_active=False`, and "Activated, never signed in" is a separate item (tests).

#### M1 · Manager "Profile" button is a 403
`P0` · `Bug` · `S` · `Todo`
- **Why:** a visible button that leads to a 403 tells the Manager the product is broken.
- **Acceptance:** Managers see a read-only profile panel, or no button. No 403 is reachable from the UI.

#### M2 · Manager screenshots: nav and default
`P0` · `Bug` · `S` · `Todo`
- **Why:** the Screenshots link is always shown. When access is not allowed, the page says "no screenshots yet" instead of "no permission". If the Admin never saved Screenshot settings, Managers cannot view even though "Managers can view" defaults to on.
- **Acceptance:**
  - [ ] The nav item is shown only when allowed, or the page explains "Your organization has not given Managers access to screenshots."
  - [ ] An unsaved policy behaves like the documented default.
  - [ ] Role tests pass.

#### E3 · Misleading employee copy
`P0` · `Bug` · `S` · `Todo`
- **Why:** the employee is told things that are not true at the moment they decide whether to trust the product.
- **What:**
  - Change the toast "Monitoring starts on it in the background" to state the real next step.
  - Change the "Admin Approval Required" pill to "Your approval needed".
  - Tick step 4 "PC connected" when the PC is connected.
- **Acceptance:** every state of the PC card matches what actually happens next.

---

## 5. Epic DEC: decisions for the product owner 🔒

**Why this epic:** these questions decide consent, privacy, legal exposure and cost. Engineering must not guess. Each one blocks tickets. Start them now: they take calendar time. Record each answer in the ticket **and** in architecture §9.

### 5.1 UX and consent decisions (from the 2026-12-05 flow review)

#### DEC-17a · Consent model (A14 / E8)
`P1` · `Decision` · `Blocked on product owner`
- **Question:** keep the 8-hour consent expiry, or move to a **standing consent** that lasts until revoked or until the policy changes (policy-version bump), with employee pause and withdraw?
- **Why it matters:** today keeping one person monitored for a week costs 10 extra Admin and employee actions. That is the biggest recurring friction in the product. It is also a legal and privacy question.
- **Options:**
  1. Standing consent with pause and withdraw *(recommended)*.
  2. Keep the expiry, but let the employee renew alone and send email before it expires.
  3. Keep as is.
- **Unblocks:** A14, E8, E14 (Pause).

#### DEC-17b · One "Set up monitoring" action (A13 / E7)
- **Question:** collapse "Send setup link" and "Start monitoring" into one Admin action, with one combined employee screen (notice → install → approve PC with password → monitoring starts)?
- **Why it matters:** removes one Admin step and one handoff. It changes the consent order in `devices/start.py`.
- **Unblocks:** A13, E7, A19.

#### DEC-17c · Personal installer identifies the employee (E0)
- **Question:** resolve the personal install token to the employee who downloaded it (single-use, short-lived) and pair directly, dropping the password "Approve this PC?" step for personal installs?
- **Why it matters:** gets the employee journey to 2 actions. It **reverses** the decided "password required to approve" rule, so it needs explicit sign-off. IT installs with the organization token keep approval.
- **Unblocks:** E0.

#### DEC-17d · Monitoring notice text (E2, also DEC-11)
- **Question:** the wording of the plain-language notice: what is collected and never collected, hours, who sees what, retention, how to pause or withdraw.
- **Why it matters:** transparency is a buying criterion and probably a legal requirement. The setup email already links to a notice that does not exist.
- **Unblocks:** E2, E14.

#### DEC-17e · Screenshot presets (A3)
- **Question:** approve preset values *Off* · *Light* (every 30 min, kept 30 days) · *Standard* (every 10 min, kept 90 days)?
- **Why it matters:** removes a blank-form decision for Admins. Retention is open in TAD 13.
- **Unblocks:** A3.

#### DEC-17f · Smaller policy questions

| Item | Question | Unblocks |
|---|---|---|
| A25 | Does a gallery thumbnail count as an audited "view"? (Today 24 thumbnails write 24 audit rows and download 24 full images.) | A25 |
| M7 / DEC-10 | May Admins and Managers see window titles in the live view? (Ingestion drops titles, but the heartbeat shows them.) Until decided: app name only. | M7, M3 |
| E9 | May employees see who viewed their screenshots? Until decided: fix the Audits page text so it matches what is shown. | E9 |
| E6 / DEC-02 | Buy a code-signing certificate (or use an internal one)? | E6, REL-2 |
| E1b | SSO with Microsoft or Google, and MFA? | E1b |
| SA12 | Transfers between organizations: wire up or delete? | SA12 |
| M6 | Content of the weekly team digest email | M6 |

### 5.2 TAD 13 and roadmap open items

Track each one to a decision. Details and reasons are in architecture §9.3.

- [ ] **DEC-01** Supported Windows versions and 32/64-bit (default: 10 and 11, 64-bit).
- [ ] **DEC-02** Code-signing certificate (see E6).
- [ ] **DEC-03** Browser support and who owns the extension. Unblocks ROAD-6.
- [ ] **DEC-04** Confirm sampling 30 s and idle 300 s.
- [ ] **DEC-05** Screenshot blur rules, exclusions, retention, retention of failed uploads (this build deletes immediately).
- [ ] **DEC-06** Offline queue encryption and retention (built: DPAPI, 10,000 events, 72 h). Approve or change.
- [ ] **DEC-07** Devices per employee. The product owner said "several". Check that the code and the backend constraints allow it, then close.
- [ ] **DEC-08** Agent update mechanism (today: none, reinstall).
- [ ] **DEC-09** Remote Desktop, Citrix and virtual desktops (today: not monitored).
- [ ] **DEC-12** Retention for events and summaries. Backup and recovery targets.
- [ ] **DEC-13** Production email provider (Brevo in use).
- [ ] **DEC-14** AWS region, managed PostgreSQL, backup schedule.
- [ ] **DEC-15** License-cost data source (for ROAD-4).
- [ ] **DEC-16** Registration-code path: keep as an Admin fallback, or delete (see CLN-3). Expiry if kept.
- [ ] **DEC-19** Audit-log retention period (and export format) before the system purge. Needed by UX-30. Do not pick a value. *Note 2026-12-07:* owner is not sure yet. Depends on customer location (EU or not) and contract retention terms. Options: keep indefinitely, or keep for N years. If "keep indefinitely", remove the purge job and `AuditDeletion` from UX-30.
- [ ] **DEC-18** Confirm the "default, to confirm" rows in architecture §9.2 (employee web login, Super Admin counts-only, Windows only, P0 = PRD §10, attendance after P1).

---

## 6. Epic ONB: onboarding sprint (time-to-value)

**Why this epic:** this is where the north-star metric moves. Each ticket removes a step, a handoff or a wait. Target: an Admin goes from activation to a first monitored employee in under 10 minutes, and 20 people can be onboarded in parallel.

#### A1 · Getting Started checklist
`P1` · `Feature` · `M` · `Todo` · Depends on: X2
- **Why:** a brand-new Admin lands on a dashboard of zeros that says "All systems are running smoothly". They have no idea what to do, and that is where trial users leave.
- **What:** a checklist on the organization dashboard until it is complete:
  1. Confirm the time zone and hours.
  2. Invite people.
  3. Screenshots on or off.
  4. Install on the first PC.
  5. First data arrives.

  Each step has one button. The checklist can be dismissed. Replace the misleading "running smoothly" text for new organizations.
- **Acceptance:** each step ticks itself from real data. A new organization sees the checklist and an org with data does not. Role test: only Admins see it.

#### SA2 · One-step "New customer"
`P1` · `Feature` · `M` · `Todo` · Depends on: X2
- **Why:** onboarding a customer takes 5 actions on 4 screens and ends on a list. It should be one form.
- **What:** one form (organization name, time zone, first Admin email and name). The organization and the invitation are created in **one transaction**, then the Super Admin lands on the new organization's detail page. Audited.
- **Acceptance:** one submit creates both, and the Admin email is sent. A failure rolls back both (test).

#### A7 · Bulk invite
`P1` · `Feature` · `M` · `Todo`
- **Why:** inviting 20 people one by one is a support ticket waiting to happen.
- **What:** paste emails or upload a CSV (email, name, role, team, department). Preview the rows with per-row errors, then "Invite all". Optional "Set up monitoring after they activate" checkbox (with A13).
- **Acceptance:** a 20-row CSV with 2 bad rows invites 18 and reports 2. Tenant-scoped. Audited per invitation.

#### A16 + E4 · Per-employee setup windows and pairing bound to the install token
`P1` · `Feature` · `L` · `Todo`
- **Why:**
  - One setup window per organization makes onboarding **sequential** ("Another employee is connecting a PC right now").
  - Every employee sees **every** pending PC in the organization. That is both a privacy gap and a usability gap ("which hostname is mine?").
- **What:**
  - Bind each pairing request to the install token of the employee who downloaded the installer.
  - "Approve this PC?" shows only that employee's PC: "Your PC **DESKTOP-ABC12** is ready".
  - Remove the one-window-per-organization constraint.
  - IT installs with the organization token keep the hostname list, but only during a window the Admin opened for that person.
- **Acceptance:**
  - [ ] Two employees can pair at the same time.
  - [ ] Neither sees the other's PC.
  - [ ] The org-token path still works.
  - [ ] Tenant and role tests pass.
  - [ ] `contracts/api-contract.yaml` is updated if the pairing payloads change.
- **Where:** `devices/pairing.py` (`organization_for_token` lines 100–121), agent `pairing.py`, employee dashboard templates.

#### X6 + A20 · Notifications: email plus in-app bell
`P1` · `Feature` · `M` · `Todo` · Depends on: ENV-1
- **Why:** every handoff today relies on someone *noticing*. This is the largest single cut to time-to-value. The `notifications` app is already in the TAD.
- **What:**
  - Notify on: PC ready to start, monitoring request waiting for you, employee approved, invitation accepted, agent offline for more than 24 h.
  - Send the Admin a weekly setup summary ("3 of 12 PCs not connected").
  - Build a new `notifications` app (skill `django-app-module`).
- **Acceptance:** each event creates an in-app notification and an email to the right people only (role and tenant tests). No monitoring content (titles, screenshots) in emails.

#### E1 · One-click activation
`P1` · `Feature` · `S` · `Todo`
- **Why:** copying an 8-digit code from an email into a form is friction for every invited user.
- **What:**
  - Put the code in the signed link, so the page asks only for a password. Keep the manual field as a fallback.
  - Add "Activate your account" to `/login/`.
  - Password reset tells pending accounts to use their invitation instead of silently sending nothing.
- **Acceptance:** clicking the email link and setting a password signs the person in. A pending account that tries reset sees guidance.

#### E5 · Installer does not depend on the file name
`P1` · `Feature` · `M` · `Todo`
- **Why:** the install token is in the file name (`WinAgentSetup-<token>.exe`). A browser that renames the file to "(1)", or an employee who renames it, breaks setup without a clear error. It also exposes the token in the Downloads folder listing.
- **What:** embed the token in a sidecar or a signed download URL, or fall back to dashboard pairing. If the token is missing: "Download the installer again from your dashboard."
- **Acceptance:** a renamed installer still pairs, or shows the plain message. Reviewed by `agent-reviewer`.

#### X10 · Operations run themselves
`P1` · `Ops` · `M` · `Todo`
- **Why:** dashboards and Unclassified are **empty** unless someone runs `build_summaries` by hand. Screenshot retention is promised but not enforced without `cleanup_screenshots`.
- **What:** schedule both as part of the deployment. Show "Data last updated N min ago" on dashboards. Warn the Super Admin when summaries are stale.
- **Acceptance:** a fresh deployment fills dashboards with no manual command. Retention deletes expired images (test).

---

## 7. Epic REL: agent release readiness

**Why this epic:** the agent runs on customer PCs. A broken installer or an unsigned binary blocked by SmartScreen ends a pilot on day one.

#### REL-1 · Run the Windows scripts after the move to `agent/`
`P1` · `Ops` · `S` · `Todo` · Owner: needs a Windows machine
- **Why:** `agent/build.ps1`, `agent/installer/winagent.iss` and `monitoring-platform/scripts/*.ps1` (including `make_demo_cert.ps1`) were path-edited on a Mac and never run since.
- **Acceptance:**
  - [ ] `build.ps1` produces `WinAgentSetup-0.1.0.exe` and copies it to `monitoring-platform/agent_dist/`.
  - [ ] The local scripts run.
  - [ ] Manual check M19 passes: silent install on a clean Windows 11 user, no windows, pairing request appears, Approve works, uninstall removes the Run key.

#### REL-2 · Code signing (E6) 🔒
`P1` · `Ops` · `M` · `Blocked` · Depends on: DEC-02
- **Why:** unsigned installers trigger SmartScreen and may be blocked by company policy.
- **What:** with a certificate, set `PFX_PATH`, `PFX_PASSWORD` and `TIMESTAMP_URL`, and sign `winagent.exe` and the installer. Add a "Installing WinAgent… done ✓" finish screen.
- **Acceptance:** signed binaries pass SmartScreen on a clean PC. A misconfigured signing setup stops the build (already designed that way).

#### REL-3 · Manual Windows checklist on the current build
`P1` · `Ops` · `S` · `Todo` · Depends on: REL-1
- **Why:** M01–M18 were last run on the first build.
- **Acceptance:** M01–M19 results recorded in an action-log entry.

---

## 8. Epic OPS / CLN / DOC: platform operations, cleanup, docs

#### OPS-1 · Continuous integration
`P1` · `Ops` · `S` · `Todo`
- **Why:** 1,232 tests protect tenant isolation and privacy only if they run on every push.
- **Acceptance:** CI runs the agent suite (Linux, with fakes) and the platform suite on each push and pull request. A red build blocks merging. CI also runs `scripts/check_change_coverage.py` against the pull request's changes, so the 90% changed-line gate cannot be skipped with `--no-verify`.

#### OPS-2 · Dockerfile and Render configuration
`P1` · `Ops` · `M` · `Todo`
- **Why:** deployment is manual. The project is "prepared for Render" but has no container or config in the repository.
- **Acceptance:** one command builds and deploys a staging environment with HTTPS, PostgreSQL, private storage and the scheduled jobs from X10.

#### OPS-3 · Check the real backend against the agent contract
`P1` · `Tech-debt` · `S` · `Todo`
- **Why:** the agent tests check `contracts/`, but the platform tests do not read it yet. The server could drift without anyone noticing.
- **Acceptance:** a platform test validates each agent endpoint's responses against `contracts/api-contract.yaml`, and ingestion against `contracts/event-schema.json`.

#### OPS-4 · Serve Chart.js and HTMX locally
`P2` · `Tech-debt` · `S` · `Todo`
- **Why:** they load from cdnjs, so dashboards break without internet, and a third party sees every dashboard load.
- **Acceptance:** both are served from `static/` and pinned. Dashboards work offline.

#### OPS-5 · Production hardening (old roadmap Phase 11)
`P1` · `Ops` · `L` · `Todo` · Depends on: DEC-12, DEC-14
- **Why:** required before real customer data.
- **What:** security review, privacy review, load check against measured event volume and screenshot size, EC2 (or chosen host) with HTTPS, private S3 (`init_storage`), managed PostgreSQL, backups with a **tested restore**.
- **Acceptance:** `security-review`, `backend-permission-reviewer` and `agent-reviewer` report no blockers. A restore works on a clean server.

#### OPS-6 · Revert temporary agent test values (verify)
`P2` · `Tech-debt` · `S` · `Todo`
- **Why:** the old roadmap listed temporary values used during development: screenshot interval 15 s (should be 600 s), code minimum 15 s (should be 60 s), policy refresh 60 s (should be 300 s). `config.example.toml` already shows `policy_refresh_seconds = 300`, but the rest is not confirmed.
- **Acceptance:** a grep in `agent/winagent/` and `agent/mock_backend/` shows production values. The `config.py` validation minimums match architecture §8.4.

#### TST-1 · Raise coverage of the weakest existing files
`P2` · `Tech-debt` · `M` · `Todo`
- **Why:** the pre-commit gate only measures new changes. Existing code with little or no coverage is where untested bugs already live, and the next small edit there will be blocked until tests exist.
- **What:** write adversarial tests (skill `adversarial-tests`) for, in order: `accounts/transfers.py` (30%) and `workforce/lifecycle.py` (0%), unless CLN-1 deletes them; `organizations/management/commands/issue_enrollment_token.py` (0%); `analytics/management/commands/build_summaries.py` (59%); `accounts/backends.py` (67%). Agent: `__main__.py` (44%), `bootstrap.py` (40%), `connect_window.py` (31%), moving logic out of Windows-only code where needed.
- **Acceptance:** each listed file is at 90% line-and-branch coverage or deleted, and every new test was checked to fail against a deliberate break.
- **Where:** baseline in architecture §11.1 (2026-12-05: platform 93%, agent 78%).

#### CLN-1 · Remove dead platform features
`P2` · `Tech-debt` · `M` · `Todo` · Depends on: SA12
- **Why:** dead code confuses readers and reviewers. The rule `beginner-friendly-style` asks for simple code.
- **What:** the monitoring PIN remnants, the old registration-code page, and transfers (only if SA12 decides "delete").
- **Acceptance:** code removed, migrations clean, tests pass.

#### CLN-2 · Remove the unused `/SCREENSHOTS` switch
`P2` · `Tech-debt` · `S` · `Todo`
- **Why:** `[screenshots] enabled` is parsed but never read (ADR-4). An IT admin could believe `/SCREENSHOTS=1` does something.
- **Acceptance:** removed from `agent/installer/winagent.iss`, `agent/build.ps1` (`WINAGENT_SCREENSHOTS`) and `agent/winagent/config.py`. Tests updated.

#### CLN-3 · Registration-code path: keep or remove 🔒
`P2` · `Tech-debt` · `S` · `Blocked` · Depends on: DEC-16
- **Why:** pairing replaced it, but `POST /devices/register/`, `winagent register` and the mock still use it. Two onboarding paths means twice the security surface.
- **Acceptance:** if kept, it is documented as an Admin fallback with an expiry. If removed, the endpoint is removed from `contracts/` with a version note.

#### DOC-1 · Fix the out-of-date `queue.py` docstring
`P2` · `Docs` · `S` · `Todo`
- **Why:** it says "The POC uses the in-memory implementation only… events are lost on process exit". The SQLite queue exists. That misleads anyone reviewing offline behavior.
- **Acceptance:** the docstring describes the in-memory and SQLite queues as built.

---

## 9. Epic P1: remaining friction

**Why this epic:** after onboarding works, these items decide whether daily use feels finished and whether Admins can run the product without us. Grouped by persona. Each line is a ticket. Expand it to the full format when it moves to "Now".

### Cross-cutting
- [ ] **X3** `S` Human-readable audit text ("Priya invited Raj as Employee"), drop the always-empty IP column, add an Organization filter for the Super Admin. *Why:* raw codes like `membership.invited` appear on four pages, and an audit log nobody can read is not an audit log.
- [ ] **X4** `S` Branded 403 and 404 pages with the reason and a "Go to your dashboard" button. *Why:* today they are Django's plain pages.
- [ ] **X5** `S` Explain system sign-outs on `/login/` (organization deactivated, access ended, signed out). *Why:* today users are dropped silently.
- [ ] **X7** `S` One form style (`includes/_form_fields.html`) for every `form.as_p` page: organization, Admin, department, team, person, monitoring, screenshot, exclusion. *Why:* half the forms look unfinished.
- [ ] **X8** `S` One confirmation modal everywhere (including screenshot delete and exclusion Remove). Confirm every action that revokes devices or resets setup, and say what it breaks. *Why:* Activate revokes PCs without a confirm.
- [ ] **X9** `S` Terminology pass: "People" everywhere, one name for rules, explain "WinAgent" the first time, remove developer text ("AGENT_BASE_URL", "build.ps1 and ISCC", "server terminal").

### Super Admin
- [ ] **SA3** `S` Stay in context after create, resend and cancel (no bounce to lists or Add Admin).
- [ ] **SA4** `S` Edit and Delete Admins on the organization detail page. "New Admin" with an organization picker on the Admins list.
- [ ] **SA5** `S` Clickable platform dashboard (org names link, tiles filter). Replace the duplicate Admins table with "Organizations needing attention": no active Admin, invitation older than 3 days, agents offline, summaries stale.
- [ ] **SA6** `S` Rename an organization in the UI (audited), not through `/admin/`.
- [ ] **SA7** `S` Email affected Admins on organization deactivate or reactivate and on edits to their own account. Depends on X6.
- [ ] **SA8** `S` Invitation health ("Invited 3 days ago, not activated"), inline Resend, show code expiry.

### Admin
- [ ] **A3** `S` 🔒 Screenshot presets (Off, Light, Standard) that fill the form visibly. Save is still required. Blur labelled "not applied by the current agent". Depends on DEC-17e.
- [ ] **A4** `S` Move "Monitoring duration after approval" from Screenshot settings to Monitoring settings. *Why:* it controls all monitoring.
- [ ] **A8** `S` Team field on the person form and "Add to team" on the person page.
- [ ] **A9** `M` Change role Employee ↔ Manager (audited). Revoke devices when leaving the Employee role.
- [ ] **A10** `M` Rename and delete departments and teams (ask where the members go). Member and manager counts.
- [ ] **A11** `S` Say the device side effects ("disconnects 1 PC"). **Activate must not revoke** when there is nothing to revoke (`workforce/services.py:201-214` always calls `revoke_devices_for`).
- [ ] **A13** `M` 🔒 One "Set up monitoring" action. Depends on DEC-17b.
- [ ] **A14** `M` 🔒 Standing consent. Depends on DEC-17a.
- [ ] **A19** `S` Deployment page as the single setup surface, one primary action per row. Person-page setup card matches it. Fix the "Next:" text.
- [ ] **A24** `S` Employees in the nav (`/dashboard/employees/`).
- [ ] **A25** `M` 🔒 Thumbnail view not counted as a "view" (or one audit row per gallery page). Depends on DEC-17f.
- [ ] **A26** `S` Rules: Delete button (the URL exists), team-level rule from Unclassified, bulk classify.

### Manager
- [ ] **M3** `M` Live team roster as the landing page: state, current app (no titles), today's active time, productive share.
- [ ] **M4** `S` "You're not in a team yet. Ask {Admin} to add you." Notify the Admin on first sign-in with no teams.
- [ ] **M5** `S` Context-aware breadcrumbs (Dashboard / Team / Employee). The same quick ranges on every dashboard.
- [ ] **M7** `S` 🔒 Show only the app name in the live view until DEC-17f decides on titles. *Why:* titles can hold mail subjects and file names, and ingestion already drops them.

### Employee (web)
- [ ] **E0** `M` 🔒 Personal installer pairs directly. Depends on DEC-17c.
- [ ] **E2** `M` 🔒 Monitoring notice page `/dashboard/me/notice/`, generated from the live policy, shown before download and always in the nav. Depends on DEC-17d.
- [ ] **E7** `S` 🔒 Combined consent with A13.
- [ ] **E8** `M` 🔒 Pause and withdraw from the dashboard, which notifies the Admin. Depends on DEC-17a.
- [ ] **E9** `M` 🔒 "My data" page: who viewed or downloaded my screenshots. Meanwhile, fix the Audits page text. Depends on DEC-17f.
- [ ] **E10** `S` Explain revokes and deactivations on the card ("Your Admin disconnected this PC on 3 Dec").

### Employee (desktop agent; review with `agent-reviewer`)
- [ ] **E12** `S` Tray from the moment of install, including "Waiting for you to approve this PC in your browser", plus "Open dashboard". *Why:* there is no feedback at the step where the employee needs it most.
- [ ] **E13** `S` Status-coloured icon (green, grey, amber, red). Plain labels ("Disconnected by your Admin"). "Connected" follows the heartbeat, not the first upload.
- [ ] **E14** `S` Tray menu: Open dashboard · What is collected · Pause (🔒 E8) · About and version · Quit.

### UI/UX audit findings
Written by the `ui-ux-auditor` and `ui-consistency-auditor` agents, one line per problem, with the next free `UX-n` ID. The rules are `ui-ux-standard` and `ui-components`. Expand a line to the full ticket format when it moves to "Now".

- [ ] **UX-4** `P2` `M` audit/log_list.html, analytics/organization.html, analytics/platform.html, analytics/unclassified.html, productivity/rule_list.html, organizations/_figures.html: each page defines its own status badge, stat tile or table instead of the shared `.status`, `.tiles` and `.data-table` (`.al-badge`, `.ra-badge`, `.ms-pill`, `.rl-cat`, `.uc-type`, `.al-card`, `.plat-stat`, `.org-fig`, `.al-table`). *Why:* the copies drift in colour, size and mobile behaviour, so a token change does not reach them. *Rule:* ui-components: Shared pieces. *Found:* read of the 16 page-level `<style>` blocks (one per template, 16 files); 2026-12-06. *Fix:* extend `.status` and `.tiles` in `base.html` for the missing variants, move each page to them, and delete the page CSS.
- [ ] **UX-5** `P2` `S` analytics/organization.html (donut `style="background: conic-gradient(#059669 ...)"` and three swatch `style=` attributes), analytics/_employee_admin.html, analytics/employee.html, analytics/unclassified.html, productivity/rule_list.html, analytics/platform.html: 16 inline `style=` attributes in 7 files and about 40 hard-coded hex colours outside the token block (`#f59e0b`, `#059669`, `#94a3b8`, `#e5e7eb`, `#fff`). *Why:* the donut track `#e5e7eb` and the light swatches have no dark value, so the chart is wrong in the dark theme, and a token change misses them. *Rule:* ui-components: Tokens; ui-ux-standard §7. *Found:* greps `style="` (16) and hex/`rgb(` outside `base.html` (about 40); 2026-12-06. *Fix:* use `--color-online`, `--c-warn`, `--cat-*` tokens and classes; pass the donut angles through CSS variables set by a class, not an inline style.
- [x] **UX-29** `P2` `S` sidebar and platform pages (Super Admin): "Admins" sits at the same level as "Organizations" in the menu, and "Manage organizations" and "Manage Admins" sit side by side on the dashboard, although an Admin belongs to one organization. *Why:* the layout says they are equals, so a new Super Admin does not learn that an organization owns its Admins. *Rule:* ui-ux-standard §0 (hierarchy matches the data). *Seen:* owner review, 2026-12-06. *Fix:* manage Admins inside each organization (SA4) and keep one cross-organization "Admins" directory only if the Super Admin needs to find an Admin by email (say so); remove the paired buttons. **Done (checked 2026-12-07, AL-20261207-14):** the paired dashboard buttons are gone, Admins are managed on their organization's page, and the Admins directory states its cross-organization job.
- [ ] **UX-30** `P1` `M` audit log (Super Admin): remove the UI delete ("Delete" per row, "Delete selected", "Select all matching") and replace it with a system-run purge. *Why:* an audit log that can be deleted from a page is not a reliable record, and buyers (HR, legal, IT) test exactly this. *Decision 2026-12-06:* owner asked Claude to choose; chosen option B: no UI deletion; a management command purges entries older than the retention period after exporting them; every purge writes `AuditDeletion`. The retention period is **DEC-19** (open): build the purge so the value is a setting, with no default value chosen. Until DEC-19 is decided, remove the UI delete and keep entries. *Rule:* ui-ux-standard §0 (immutable means immutable); `audit-sensitive-actions`. *Acceptance:* no delete control or endpoint for entries is reachable by any role (403 or 404, test it); `delete_entries` is called only by the purge command; the purge needs an export first and writes `AuditDeletion`; SA10 is closed as obsolete. **Status 2026-12-07:** the UI delete is gone. Still open: the export-then-purge command (waits for DEC-19).

- [x] **UX-38** `P2` `S` Admins list (Super Admin): **Decided 2026-12-07 (owner): option B. Remove Delete, keep Deactivate only. Done: already in place (commit 5fa700b); checked 2026-12-07, AL-20261207-01.** "Delete" in the row menu permanently removes an Admin account, although Deactivate already blocks sign-in and keeps the record. The code refuses when records depend on the account and writes `admin.deleted` to the audit log, so history is kept by email, but the person can no longer be reactivated. *Why:* a hard delete beside a reversible action in the same menu is easy to hit, and an Admin who owns approvals or audit entries is a record, not just an account. *Rule:* ui-ux-standard §0 (lifecycle class: archive-only versus editable). *Seen:* read of `admin_list.html:81-86` and `organizations/services.py:91-112`, 2026-12-06. *Options for the owner:* (A) keep Delete as it is (Admin accounts are Editable, with the confirm and the audit entry); (B) remove Delete and keep only Deactivate (Admin accounts are Archive-only, safest); (C) keep Delete only for Admins who never activated (pending invitations), and Deactivate for everyone else. Do not pick one without the owner.
- [x] **UX-41** `P2` `S` audit log (Super Admin and Admin): **Decided 2026-12-07 (owner): option B. CSV export of filtered entries for Admin (own organization) and Super Admin. Remove the "Status" column in the same change. Done (AL-20261207-03): CSV at `/audit/export.csv`, Status column and filter removed.** The Log archetype needs an export, and UX-30 and DEC-19 require an export before any system purge, but the page has none (the Admin monitoring-status page has a CSV, the audit page does not). The "Status" filter and column show "Recorded" for most entries, so it filters almost nothing. *Why:* an auditor cannot take the record out of the product, and the purge in UX-30 cannot be built without it. *Rule:* ui-ux-standard §0.1 (Log: filter, search, export, time zone); §0. *Seen:* read of `audit/views.py`, `audit/urls.py` (one route), `log_list.html`, 2026-12-06. *Options for the owner:* (A) CSV export of the filtered entries for the Super Admin only, (B) CSV for Admin (own organization) and Super Admin, (C) export only through the purge command, no page button. Format and retention are part of DEC-19. Do not pick one without the owner. Drop or rename the Status column in the same change if it stays "Recorded" for most rows.
- [x] **UX-49** `P1` `M` (Done: AL-20261207-02) Admin dashboard, "Monitoring status" section (Employees and Teams tables): Merge. The same people and teams are already in the Employees table and the Team performance card on the same page. *Why:* the Admin reads the same status twice on one screen and has to check that the two agree. *Rule:* ui-ux-standard §0 (one home per object). *Seen:* read of `analytics/organization.html:457-510` and `dashboards.py:253-303`, 2026-12-07. *Fix:* delete the section; keep one Employees table with a status column and the Monitored count on Team performance.
- [x] **UX-50** `P1` `S` Admin dashboard, "Device status" donut (top) and "Device connections" donut (bottom): Merge. **Done (AL-20261207-05): kept "Device status", removed "Device connections".** Both show online and offline PCs, and both link to Deployment. *Why:* two charts answer one question, and the Admin cannot tell whether they match. *Rule:* ui-ux-standard §0.1 (dashboard widgets), §0.3 (one figure, one source). *Seen:* read of `analytics/organization.html:319-333` and `:552-558`, 2026-12-07. *Fix:* keep one device figure beside the attention list and remove the other.
- [x] **UX-51** `P1` `S` (Done: AL-20261207-07) Admin dashboard, "Live activity" and "Recent events" cards: Remove. Both are event feeds on the landing page, and "Recent events" repeats the Audit logs page that its "View all activity" link opens. *Why:* a feed of past events is not a decision, and the audit page already has filters and search. *Rule:* ui-ux-standard §0 (one home per object; dashboard must-not-have). *Seen:* read of `analytics/organization.html:389-404` and `:569-614`, 2026-12-07. *Fix:* remove both cards; per-person activity stays on the employee's page, and account and device events stay on Audit logs.
- [x] **UX-52** `P1` `S` (Done: AL-20261207-06) Admin dashboard, "Recent screenshots" card: Remove. It lists employee names and capture times that the Screenshots page lists with filters. *Why:* a second, unfiltered screenshot list on the landing page, and the names are sensitive. *Rule:* ui-ux-standard §0 (one home per object; §0.1 dashboard must-not-have). *Seen:* read of `analytics/organization.html:615-629`, 2026-12-07. *Fix:* remove the card; keep "Screenshot activity" only as a count that links to the Screenshots list for that range.
- [x] **UX-53** `P1` `S` (Done: AL-20261207-08) Admin dashboard, "Monitoring settings in effect" card (eight read-only tiles and two buttons): Remove from the dashboard. The Monitoring settings and Screenshot settings pages are its home, and the sidebar already has both. *Why:* a settings summary with no decision on it, repeated as a second entry point to settings. *Rule:* ui-ux-standard §0.1 (Settings archetype is not a dashboard widget), §0 (no inventory without action). *Seen:* read of `analytics/organization.html:633-653`, 2026-12-07. *Fix:* replace it with one line, "Monitoring: On, Mon–Fri 09:00–18:00 in your time zone", linking to Monitoring settings. The IST label is X2's job.
- [x] **UX-54** `P1` `S` Admin dashboard, bottom "System status" bar ("All systems are running smoothly" and "Monitoring starts: n requested, n confirmed"): Remove. **Done (AL-20261207-09).** *Why:* the bar shows no decision, its warning repeats the Needs attention list, and its counts are not linked. *Rule:* ui-ux-standard §0.1 (dashboard figures must support a decision). *Seen:* read of `analytics/organization.html:655-661`, 2026-12-07. *Fix:* delete the section.
- [x] **UX-55** `P1` `S` Admin dashboard, action rows in the Employees card and the header links ("Install WinAgent", "Open Employees", "Manage devices", "Manage teams", "Change monitoring", "Change screenshots", "Open Screenshots", "View all activity"): Remove, keeping "Add employee" as the one primary action and "Export CSV". *Why:* each one repeats a sidebar item, so the page offers the same doors twice. *Rule:* ui-ux-standard §0 (one home per object; no "Manage X" links to pages with a menu item). *Seen:* read of `analytics/organization.html:412-418`, `:320`, `:360`, `:560`, `:572`, `:638-639`, 2026-12-07. *Fix:* delete the links. "View an employee's monitoring" stays until A24 decides the nav item. **Done (AL-20261207-19).** Kept by owner decision: the "Open Employees" link in Needs attention. "Change monitoring", "Change screenshots" and "View all activity" were not on the page any more.
- [x] **UX-56** `P1` `M` **Done: committed in `909ee5c`, follow-up `43237c3`, pushed to `origin/feature/admin` (AL-20261207-27, -28, -29). Decided: Admin role question confirmed by owner; Employees table kept on the dashboard and Top websites dropped. Review minors fixed in AL-20261207-29; owner questions still open: badge counts rows not people, poll cost, deactivated employees' PCs.** Admin landing page (dashboard): Move. The first row is four counts, and "Needs attention" is a collapsed panel below them. Nothing in the first row answers "is my team's time going where it should, and is monitoring healthy?", and the page has 14 sections where the rule allows six widgets. *Why:* the Admin must scroll and open panels to learn what needs them, which is the opposite of "what needs attention now, worst first". *Rule:* ui-ux-standard §0.1 (Dashboard: first row of exceptions, at most 6 widgets), §0.2 (role question). *Seen:* read of `analytics/organization.html` and `analytics/views`, 2026-12-07. *Fix:* put the attention list expanded in the first row (or "All clear"), keep Monitoring overview and Team performance as the next row, and move Departments, Top websites, Devices, Screenshots, Recent events and the Employees table to their home pages or to tabs under the dashboard. Ask the owner to confirm the role question first (see the report).
- [ ] **UX-57** `P2` `S` Admin dashboard, KPI tiles ("Total employees", "Active devices", "Monitoring active", "Attention required"): Keep the figures, add links. None of the four links to the filtered list it counts; "Attention required" links only to the collapsed panel. *Why:* a number the Admin cannot open is one they cannot act on. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts). *Seen:* read of `templates/analytics/_live.html:3-34`, 2026-12-07. *Fix:* link "Total employees" to People, "Monitoring active" to People filtered by monitoring, "Active devices" to Deployment filtered to online, and "Attention required" to the attention list; use one name for PCs ("PCs online", see X9).
- [ ] **UX-58** `P2` `S` Admin dashboard, "Attention" badge and "Attention required" count against the Needs attention list: they disagree. The count adds approvals, not-signed-in people and offline devices, while the list also shows active people with no PC, devices with errors and unclassified items. *Why:* the badge says 3 and the list shows 5 rows, so the Admin cannot trust either. *Rule:* ui-ux-standard §0.3 (one figure, one definition). *Seen:* read of `analytics/services.py:586-634` and `organization.html:279-299`, 2026-12-07. Related to A23 (the wording and definition of the not-signed-in item); this ticket is the count and list mismatch only. *Fix:* count the rows the list shows, or state the definition in the panel, and add a test that the badge equals the number of list rows.
- [ ] **UX-59** `P2` `S` Admin dashboard, Needs attention links: the label and the target differ. "Show employees" opens the Deployment page's "Employees and devices" table, and "Investigate" jumps to the dashboard table. *Why:* the link promises one place and opens another. *Rule:* ui-ux-standard §8 (say what the button does), §0.2 (cross-links go to the object's home). *Seen:* read of `analytics/organization.html:283-296`, 2026-12-07. *Fix:* link each row to the list it names, with the same label as its target.
- [ ] **UX-60** `P1` `S` Deployment page (Admin), "Employees and devices" table (`devices/deployment.html:126-192`): Merge. It is a second list of People with install state, beside the People list (the home) and the dashboard's Employees table. *Why:* a person's setup state now lives in three places and the Admin does not know which one to trust. *Rule:* ui-ux-standard §0 (one home per object). *Seen:* read of `devices/deployment.html`, 2026-12-07. Related to A19 (single setup surface); this ticket is the list, A19 is the actions. *Fix:* keep the PC table on Deployment, and show each person's setup state as a column or a link on the People list.
- [ ] **UX-62** `P2` `S` Admin dashboard, name: the browser title is "Organization dashboard", the heading is "Welcome back, <name>", and the sidebar says "Dashboard". *Why:* three names for one place, and the title does not match the menu. *Rule:* ui-ux-standard §0 (one name per place), §8. *Seen:* read of `analytics/organization.html:3,240`, 2026-12-07. *Fix:* one title, "Dashboard", in the title and the sidebar; keep the greeting as a line below the heading, not as the heading.
- [ ] **UX-63** `P2` `S` Admin dashboard, period selector: "Today" always charts 14 days ("No application time was recorded from 24 Nov to 7 Dec"), while "Last 30 days" charts 8 Nov to 7 Dec correctly. *Why:* the chart and the selected period disagree, so the Admin reads two weeks as today. *Rule:* ui-ux-standard §0.3 (one figure, one definition), §1. *Seen:* 1440 px, dark theme, organization with no data, 2026-12-07. *Fix:* chart the selected range (Today shows the hours of today).
- [ ] **UX-64** `P2` `S` Admin dashboard: the breadcrumb landmark is printed empty (`nav aria-label="Breadcrumb"` with no items), the defect UX-42 closed for other pages. *Why:* a screen reader announces an empty landmark on the landing page. *Rule:* ui-ux-standard §6 (landmarks); regression of UX-42. *Seen:* 1440 px, DOM read, 2026-12-07. *Fix:* render the nav only when the crumbs block has content, in the Admin dashboard template too.
- [ ] **UX-65** `P2` `S` Admin pages Rules and Unclassified: the Rules title and breadcrumb say "Classification rules" while the sidebar says "Rules", and the glossary bans that term; the Unclassified title ("Unclassified items") is a third name for the sidebar "Unclassified", and its breadcrumb points to "Classification rules". *Why:* three names for one place, one of them a term the glossary bans. *Rule:* ui-ux-standard §8 (glossary), §0 (one name per place). *Seen:* 1440 and 375 px, DOM read, 2026-12-07. *Fix:* title "Rules" with its one-line purpose below, title "Unclassified" on the second page, and breadcrumb "Rules" on Unclassified.
- [ ] **UX-66** `P2` `S` Admin pages People, Teams, Departments, Rules, Monitoring settings and Screenshot settings: the last breadcrumb item repeats the `h1` directly below ("Dashboard / People" over "People"). The rule of UX-43 closed only the Super Admin pages. *Why:* the same words twice, and the trail does not show where "up" is. *Rule:* ui-ux-standard §0 (one name per place). *Seen:* 1440 px, dark theme, DOM read, 2026-12-07. *Fix:* end each trail at "Dashboard" (or the parent), as UX-43 does.
- [ ] **UX-67** `P2` `S` Admin, Monitoring settings page: the text "Policy version 1" is an internal counter, and the glossary names this page "Monitoring settings" (not "policy"). *Why:* the Admin reads a developer term on a settings page. *Rule:* ui-ux-standard §1 (no developer terms), §8 (glossary). *Seen:* 1440 px, DOM read, 2026-12-07. *Fix:* replace it with "Last saved <date and time>", and keep the version number for the agent only.
- [ ] **UX-68** `P2` `S` Admin People, Teams and Rules lists, and dashboard links at 375 px ("Create a team", "Add an employee", "Show as table"): sort headers are 17 px high and text actions 20 to 22 px. *Why:* small targets are hard to tap, and the sort control is the only way to re-order a list on a phone. *Rule:* ui-ux-standard §6 (targets 24 px minimum, 44 px on touch layouts); extends UX-22, which covers buttons only. *Seen:* 375 px, dark theme, `getBoundingClientRect`, 2026-12-07. *Fix:* 44 px minimum height for sort links and inline text actions under 600 px, in `base.html`.
- [ ] **UX-70** `P2` `S` Admin audit log, User column: **Decided 2026-12-07 (owner): option A. Show the name only, hide the Super Admin's email for Super Admin actions. Implementation still to do.** The audit entry keeps the user ID. *Rule:* audit-sensitive-actions (no personal details beyond the record ID); ui-ux-standard §5.
- [x] **UX-69** `P2` `S` Admin dashboard at 768 px: the "Top applications" and "Team performance" cards, and the "Employees" and "Teams" cards, sit side by side at about 352 px each, so the Teams table scrolls sideways inside a 352 px box (433 px of content). *Why:* at tablet width the tables need sideways scrolling to read. *Rule:* ui-ux-standard §7 (two-column layouts collapse to one column below 800 px); ui-components, layout rules. *Seen:* 768 px, dark theme, `getBoundingClientRect`, 2026-12-07. *Fix:* collapse `.grid-2` and `.row-three` to one column below 800 px. **Done (checked 2026-12-07, AL-20261207-14):** `.row-two` is one column at 1100 px and below, `.row-three` is gone, and the Employees and Teams cards were removed by UX-49.
- [x] **UX-71** `P1` `S` **Done (closed as moot 2026-12-07, AL-20261207-29): the Employees table is removed from the Admin dashboard in commit `909ee5c`, so the 340 px scroll box no longer exists. The fix patch was not applied and is not needed.** Admin dashboard, Employees table (`.emp-scroll`): the table sits in a box 340 px high with sideways scrolling, so at 1440 px the "Activity" column is cut off (it ends at 1448 px, the box at 1376 px), 11 rows show as about 6, and at 375 px a 1,148 px table scrolls inside a 314 px box. The box has no `tabindex`, role or name, so a keyboard-only user cannot scroll it to the hidden columns, and the Employee name is not fixed, so after scrolling right a row has no name. *Why:* part of the table is unreachable without a mouse, and the Admin loses which row is which. *Rule:* ui-ux-standard §6 (keyboard, labels and names), §7 (wide tables scroll inside their own box); ui-components, Scripts and states. *Seen:* 1440 px light theme and 375 px dark theme, DOM read and screenshot, 2026-12-07. Related to UX-56 (moving the table to its home) and UX-68; this ticket is the scroll box. *Fix:* give the box `tabindex="0"`, `role="region"` and an `aria-label`, fix the Employee column while scrolling, drop the 340 px height limit for this table, and cut columns so the table fits at 1440 px.
- [ ] **UX-72** `P2` `S` Admin dashboard, Employees table, "Monitoring" and "Agent" columns: two status columns describe one PC in different words, so a row reads "Installed – Pending approval" beside "Online", and a person who has not activated their account reads "Not connected" in both columns (People calls this state "Pending activation"). *Why:* the Admin cannot tell whether the PC is working or waiting, and the same state has three names. *Rule:* ui-ux-standard §0.3 (one figure, one definition), §8 (same word, same thing). *Seen:* 1440 px, light and dark theme, demo organization, 2026-12-07. Severity P2 because the data is correct and only the wording conflicts. *Fix:* one "Status" column with one set of words (for example Waiting for approval, Monitoring, Offline, Not installed, Not activated) shared with People and Deployment.
- [ ] **UX-73** `P2` `S` Admin dashboard, Employees table: the column "Queued" is a developer term (events waiting on the PC), "Application time" shows "0s" while "Productive" and "Activity" show "-" for the same row with no data, and the table has no count in its title. *Why:* the Admin cannot read what "Queued" means or act on it, and "0s" next to "-" reads as two different facts. *Rule:* ui-ux-standard §1 (no developer terms, durations), §8; §0.3 (a label says what the number counts). *Seen:* 1440 px, DOM read, 2026-12-07. *Fix:* rename or remove "Queued" (keep it for an unhealthy-PC exception in Needs attention), show one empty marker with a short reason ("No data in this range"), and title the table "Employees (11)".
- [ ] **UX-74** `P2` `S` Admin dashboard, Team performance card: every team shows "-" with an empty bar under "Productivity" and a red "0 / 3" under "Monitored", with no reason given, the rows are in alphabetical order (Data, Platform, Support) and not worst first, and "Monitored" has no unit or link. *Why:* the Admin cannot tell "no data yet" from "0% productive", or which team needs a look, and cannot open the 3 people behind the figure. *Rule:* ui-ux-standard §0.1 (exceptions first, worst first; every number links to its filtered list), §3 (empty state with a reason). *Seen:* 1440 px, light and dark theme, demo organization, 2026-12-07. *Fix:* show "No data in this range" instead of "-" and an empty bar, sort by the weakest team first, label the column "Monitored employees", and link each count to People filtered by that team.
- [ ] **UX-75** `P2` `S` analytics/organization.html, analytics/unclassified.html, productivity/rule_list.html: each page defines its own `.sr-only` class (and the dashboard also redefines `[hidden]`, `.grid-2` and `.section-title`), although `base.html` already has `.visually-hidden`. *Why:* three copies of one helper, and the page `.grid-2` overrides the shared one, which is why the 800 px collapse of UX-69 does not apply. *Rule:* ui-components: Shared pieces (do not copy a block into a second template). *Found:* grep `\.sr-only` in templates (3 hits, 3 files), read of `organization.html:6-217`, 2026-12-07. *Fix:* use `.visually-hidden` in the three templates and delete the local copies.
- [ ] **UX-76** `P2` `S` Admin dashboard, "Refresh" button (`onclick="location.reload()"`) and the HTMX polling (key numbers every 10 s, Recent events every 15 s, Employees table every 30 s): the button is an inline handler that does nothing with JavaScript off, and the three swapped regions have no `aria-live` or busy state. *Why:* the figures change under a screen-reader user with no announcement, and the page already refreshes itself, so the button adds a second way to do the same thing. *Rule:* ui-components: Scripts (no inline handlers, works without JS); ui-ux-standard §6 (live updates announce through `aria-live`). *Found:* grep `onclick=` (1 hit), `hx-trigger` (3 hits) in `organization.html`, 2026-12-07. *Fix:* remove the button (or make it a link to the same URL), and mark the polled regions `aria-live="polite"` with `aria-busy` during the swap.
- [ ] **UX-77** `P2` `S` Admin dashboard headings: "Departments and websites" and "Devices and screenshots" are `h2` section titles, and the cards inside them are also `h2`; the "Employees" and "Monitoring settings" cards are `h2` with no parent. *Why:* the outline is flat, so a screen-reader user cannot tell a section from a card. *Rule:* ui-ux-standard §6 (headings in order). *Found:* read of `organization.html:439-442,476-479`, 2026-12-07. *Fix:* make the card titles `h3` under a section `h2`. If UX-56 removes these sections, close this ticket with it.
- [ ] **UX-78** `P2` `S` organizations/admin_list.html: an inline `<style>` block (lines 5-8, `.admin-name`, `.admin-org a`) styles one bold name and one link colour. *Why:* a page-level copy of a style the shared table and link classes should give, so a token change does not reach it. *Rule:* ui-components: Tokens, Shared pieces. *Found:* read of `admin_list.html:5-8`; the page-level `<style>` count is in UX-4, 2026-12-07. *Fix:* use a shared class (or `td strong`) in `base.html` and delete the block.
- [ ] **UX-79** `P2` `S` organizations/admin_list.html:36 and organizations/detail.html:60: the status pill says "Inactive" while the confirm dialog, toast and filter say "deactivated" (`organizations/views.py:122,187`). *Why:* one state, two words, so the Super Admin cannot tell whether the two mean the same. *Rule:* ui-ux-standard §8 (same word, same thing), §2. *Found:* greps `Inactive` (2 template hits) and `deactivated` in `organizations/views.py`, 2026-12-07. *Fix:* pick one word ("Deactivated") for the pill, dialog, toast and filter; the dashboard "Inactive" agent state in `analytics/services.py` is a different thing and keeps its own word.
- [ ] **UX-80** `P2` `S` analytics/employee.html:3 and workforce/person_detail.html:2: the browser title is the person's full name. *Why:* names land in browser history, tab lists and shared screenshots. *Rule:* ui-ux-standard §5 (no personal data in titles). *Found:* grep `block title` with name fields (2 hits), 2026-12-07. *Fix:* use "Employee dashboard" and "Person" as titles, and keep the name in the `h1`.
- [x] **UX-61** `P1` `S` Screenshot detail (Admin): **Done 2026-12-07 (AL-20261207-04): delete view, route, service and button removed; tests added.** **Decided 2026-12-07 (owner): option B. No delete in the UI. Removal only by the retention command (`cleanup_screenshots`)..** The page `templates/screenshots/detail.html:20-24` has a "Delete screenshot" form guarded by the browser `confirm()` box. *Why:* a destructive action on the most sensitive record, with no written lifecycle class (Immutable from the UI). *Rule:* ui-ux-standard §0.3 (lifecycle class), §5 (destructive action); ui-components: Confirmation. *Acceptance:* the screenshot detail page has no Delete control; no role can delete a screenshot through the web UI or a web route (403 or 404, tested); `cleanup_screenshots` still removes expired screenshots and their images; screenshot view and download audit entries are unchanged. *Seen:* read of `templates/screenshots/detail.html:20-24`, 2026-12-07; also found by the consistency audit as UX-81 (merged here).
- [ ] **UX-82** `P2` `S` screenshots/detail.html:11 and screenshots/list.html:192: static inline `style=` for image width, border and pager layout. *Why:* layout and a border in an attribute skip the tokens and the dark theme. *Rule:* ui-components: Tokens (no inline style for layout). *Found:* grep `style="` in templates (2 hits in `screenshots/`; not listed in UX-5), 2026-12-07. *Fix:* add classes (`.shot-image`, `.pager-center`) in `base.html`.
- [ ] **UX-83** `P2` `S` analytics/organization.html: dead CSS left after UX-49 to UX-52 removed the cards: `.list-plain` (4 rules), `.list-plain .when`, and the `attn` class on the Needs attention `<section>` has no rule. *Why:* about 5 unused rules in a 170-line page `<style>` block that a reader must still scan, and they copy a list style the shared pieces already cover. *Rule:* ui-components: Shared pieces (no page-level copies); beginner-friendly-style. *Found:* read of `organization.html:6-172` against the body, 2026-12-07 (no dead JS: `drawShotBars` and `drawTrend` are both still used; `app.js` has no donut or live-feed code). *Fix:* delete the unused rules.
- [ ] **UX-84** `P2` `S` analytics/services.py (`live_activity` at 636, `recent_activity_feed` at 896, `ACTIVITY_FEED`, `ACTIVITY_STATUS_LABELS`, `activity_page`): the Admin dashboard still runs both feed queries (one on every 10 s live poll) and nothing renders them, since UX-51 removed the cards. *Why:* wasted database work on the busiest polled endpoint, and dead code that still carries raw audit wording. *Rule:* beginner-friendly-style; django-module-boundaries (views and services stay short). *Found:* grep `live.activity`, `command.activity`, `activity_page` in templates and views (0 uses), 2026-12-07. *Fix:* remove the two calls, the `activity` keys and the unused constants, and update the tests that call them (`test_dashboards.py:498-507`, `test_live_and_trends.py:407-470`); keep `recent_activity` for the employee page.
- [ ] **UX-85** `P2` `S` Admin dashboard, "Device status" ring: the legend lists a blue "Pending approval" swatch (`#2563eb`) that the ring never draws, because `_device_donut` only sets the online and offline segments and the rest is a grey track (`#e5e7eb`). *Why:* the legend says three states, the ring shows two, and "n registered" at the top does not include the pending count. *Rule:* ui-ux-standard §0.3 (one figure, one definition), §6 (status not by colour alone). *Found:* read of `organization.html:256-267` and `analytics/dashboards.py:233-247`, 2026-12-07. *Fix:* drop "Pending approval" from the legend (it is already in Needs attention) or draw it, and state what the grey part means.
- [ ] **UX-86** `P2` `S` Admin dashboard, header "Attention" count (`.notif-count`): white text (`#fff`) on amber `#f59e0b` is about 2.1:1, below the 4.5:1 minimum, in both themes. *Why:* the count that tells the Admin how many items need attention is hard to read. *Rule:* ui-ux-standard §6 (contrast 4.5:1); ui-components: Tokens. *Found:* read of `organization.html:22`, contrast worked by hand, 2026-12-07. Needs the live auditor to confirm. *Fix:* use a warning token pair (`--c-warn` text on a light tint, or dark text on amber) with a dark-theme value.
- [ ] **UX-87** `P2` `S` Admin dashboard (`organization.html`, `_live.html`): the words "Employees", "Open Employees", "Add employee", "Total employees", "Employee" (column) and "employees" (rank rows, Needs attention) are used for the page the glossary and sidebar call "People". *Why:* one place, two names; UX-45 fixed this only for the Super Admin pages. *Rule:* ui-ux-standard §8 (glossary: People), §2 (same word). *Found:* grep `Employees|employee` in the two templates (about 14 hits), 2026-12-07. *Fix:* "People" for the card, link and count labels; "Add person" for the action; keep "employee" only where the glossary allows. Do after UX-55 and UX-72, which remove or rename some of these.
- [ ] **UX-88** `P1` `M` Admin, People list (`person_list`), dashboard "Employees" card and "Employees" index (`/dashboard/employees/`, `dashboard_employees`, reached from "View an employee's monitoring"): Merge. Three lists of the same people, each with search or a table, and the index is also the breadcrumb parent of the employee dashboard and the person page. *Why:* the Admin does not know which list is the home, and the monitoring numbers sit in a different place from the name list. *Rule:* ui-ux-standard §0 (one home per object), §0.1 (List: no second list of the same records). *Seen:* read of `organization.html:327-374`, `analytics/dashboard_urls.py:8`, `base.html:613`, 2026-12-07. Related to UX-56, UX-60 and A24 (A24 would add a second nav item for the same people; decide it together with this). *Fix:* make People the one list, add the monitoring columns (status, last seen, productive %) or a "Monitoring" tab to it, point the employee breadcrumbs at People, and drop the index page and its dashboard link.
- [ ] **UX-89** `P1` `S` Admin dashboard, "Top applications", "Top websites" and "Departments" cards: 🔒 Decide. The cards rank names and times, but no decision is written for them, and each name is plain text with no link to a filtered list or to Rules. *Why:* the Admin sees what exists, not what to do, and the figures cannot be opened. *Rule:* ui-ux-standard §0 (decision test), §0.1 (every number links to the filtered list it counts). *Seen:* read of `organization.html:273-292` and `:376-411`, 2026-12-07. UX-56 moves Departments and Top websites but names no decision for Top applications. *Options for the owner:* (A) remove the three cards from the dashboard and keep the data on the employee and team pages; (B) keep Top applications only, with each row linking to Rules when unclassified, and move Departments and Top websites to a tab; (C) keep all three and state the decision each supports. Do not pick one without the owner.
- [ ] **UX-90** `P2` `S` Admin sidebar (`base.html:609-639`): "Unclassified" sits beside "Rules" although it is the queue that feeds Rules, "Monitoring" holds Screenshots and Rules while the Monitoring settings sit under "Setup" (with Screenshot settings in another place from Screenshots), and "Compliance" is a group of one item. *Why:* the menu follows the tables, not the job, so the Admin looks for a setting in two groups, and the Unclassified count is already an attention item that links there. *Rule:* ui-ux-standard §0.2 (sidebar grouped by job; a child is reached from its parent), §0 (hierarchy matches the data). *Seen:* read of `base.html:609-639`, 2026-12-07. Related to A4. *Fix:* reach Unclassified from a tab or link on Rules (the dashboard attention row already links to it), put Monitoring settings and Screenshot settings together under one "Settings" group, and move Audit logs into it or next to Screenshots as "Records".
- [ ] **UX-91** `P2` `S` Admin dashboard, "Screenshot activity" card, empty state: the card is 357 px high, the chart area is 240 px of blank space and the one sentence "No screenshots were captured in this range." sits at its bottom edge, with no reason and no action although screenshots are Off and the interval, retention and blur are "Not set". *Why:* the Admin sees a large empty box and cannot tell "switched off" from "nothing captured", or what to do. *Rule:* ui-ux-standard §3 (empty: one sentence and the one action that fills it). *Seen:* 1440 px, light and dark, demo organization with screenshots off, 2026-12-07. *Fix:* when there are no captures show only the `.empty` block ("Screenshots are off. Turn them on in Screenshot settings.") and no chart box; when on but empty, say "None captured in this range".
- [ ] **UX-92** `P2` `S` Admin dashboard, "Top applications" card (`.card-body.scroll-y`): the ranking sits in a 340 px box that scrolls inside the page (about 5 of 10 rows visible, scroll height 628 px), the box has no `tabindex`, name or "see all" link, and the rows are not links. *Why:* a scroll box inside a scrolling page hides ranks 6 to 10, and a keyboard-only user may not be able to scroll it (not confirmed here; same defect as UX-71 for the Employees box). *Rule:* ui-ux-standard §6 (keyboard, names), §0.4 (answer first). *Seen:* 1440 px, light and dark, Last 30 days, 2026-12-07. *Fix:* show the top 5 with no inner scroll, or give the box `tabindex="0"` and a label. Links on the rows: see UX-89.
- [ ] **UX-93** `P2` `S` Admin dashboard, "Top applications" and "Team performance" row: the two cards are stretched to the same height (448 px), so Team performance with three teams leaves 192 px (43% of the card) blank under its table, while Top applications scrolls inside its own box. *Why:* a half-empty card beside a crowded one looks unfinished and pushes "Employees" down the page. *Rule:* ui-ux-standard §0.4 (whitespace separates groups, not fills cards), ui-components: Layout. *Seen:* 1440 px, light theme, Last 30 days, 2026-12-07. *Fix:* cap the application list so both cards fit their content (see UX-92), or align the cards to the top without stretching.
- [ ] **UX-94** `P2` `S` Admin dashboard, "Device status" card: the legend counts (Online 6, Offline 4, Pending approval 0) and the centre total "10 devices" are plain text, and the only link is "Manage devices", which opens the Deployment page unfiltered. *Why:* the Admin sees 4 offline PCs but cannot open those 4 devices. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts). *Seen:* 1440 px, light and dark, 2026-12-07. *Fix:* make each legend count a link to the devices list filtered by state. Depends on a status filter on Deployment; UX-55 plans to remove the "Manage devices" button, so these links become the entry point.
- [x] **UX-95** `P1` `S` **Done (AL-20261207-13).** screenshots/exclusions.html:14-16: the "Remove" button on an exclusion posts at once, with no confirmation. *Why:* removing a team or person from the list turns screenshots on for them from the next capture, which is a privacy-sensitive change that a mis-click makes silently. *Rule:* ui-ux-standard §5 (confirmation pattern); ui-components: Confirmation. *Found:* grep `method="post"` (35 forms) against `data-confirm` (6 forms); this form is the one privacy-sensitive form without it, 2026-12-07. *Fix:* add `data-confirm-title="Remove this exclusion?"` and a body that names the team or person and says screenshots start for them.
- [ ] **UX-96** `P2` `S` workforce/team_list.html:15 ("Edit" link) and screenshots/exclusions.html:15 ("Remove" button): every row has the same link or button text and no name for the row. *Why:* a screen-reader user hears "Edit, Edit, Edit" in a list of links and cannot tell which team each opens (`organizations/detail.html:64` already adds `aria-label="Edit <email>"`). *Rule:* ui-ux-standard §6 (labels and names). *Found:* grep `>Edit<`, `>Remove<` (2 template hits without a label), 2026-12-07. *Fix:* add `aria-label="Edit team {{ team.name }}"` and `aria-label="Remove exclusion for {{ name }}"`.
- [ ] **UX-97** `P2` `S` all data-changing forms except sign-in and account activation (about 33 forms, for example person create, team form, monitoring and screenshot settings, rules, exclusions, device approve and deployment actions): only `login.html` and `activate.html` carry `data-busy-text`, so a second press posts twice. *Why:* UX-46 was closed with the handler in `app.js` but the attribute was applied to two forms; a double press on "Create" or "Save" can make a duplicate or a confusing error. *Rule:* ui-ux-standard §3 (every button that changes data shows a busy state and cannot be pressed twice). *Found:* grep `data-busy-text` (2 hits) against `method="post"` (35 hits), 2026-12-07. *Fix:* make `setUpBusy` in `app.js` cover every `form[method=post]` by default, with the label taken from the button, and keep `data-busy-text` only as an override.
- [ ] **UX-98** `P2` `S` list and table empty states in about 14 templates (workforce/person_list, team_list, department_list, screenshots/exclusions, analytics/employee_index, team, teams, my_audits, my_section, devices/deployment, analytics/organization, workforce/person_detail, screenshots/list `.gal-empty`): each writes its own `<tr><td class="muted">No ... yet.</td></tr>` and only 4 templates use `includes/_empty.html`; People, Teams, Departments, Exclusions and Employees say "No ... yet." with no next action. *Why:* the empty state should be one sentence and the one action that fills the list, and the copies drift. *Rule:* ui-ux-standard §3 (empty); ui-components: Empty state, Shared pieces. *Found:* grep `{% empty %}` (24 hits in 17 files) against `_empty.html` (4 templates), 2026-12-07. *Fix:* use `_empty.html` in every list, with an action where one exists ("Add a person", "Create a team", "Add a department"); use "People" not "employees" in the wording (see UX-87).
- [ ] **UX-99** `P2` `S` static/js/app.js:45 (`fillTable`): the hidden data table for the trend chart is built with `<th>` cells that have no `scope`. *Why:* UX-1 added `scope="col"` to every template table, but this one is made by script, so a screen reader cannot tie a cell to its column. *Rule:* ui-ux-standard §6 (tables use `th` with `scope`). *Found:* read of `app.js:43-53`, grep `<th` in `static/js` (1 line), 2026-12-07. *Fix:* write `<th scope="col">` in the header string.
- [ ] **UX-100** `P2` `S` durations in `analytics/templatetags/analytics_extras.py:15-26` (`duration`) and `static/js/app.js:37-41` (`hours`): they print "2h 05m", "3m 05s" and "0s", while the standard reads "3 h 20 min", and the two code paths each have their own format. *Why:* every dashboard, employee and team page shows time in a format the rule does not allow, and a JS chart table and a server table can differ. *Rule:* ui-ux-standard §1 (durations read as "3 h 20 min"). *Found:* read of both functions, 2026-12-07. Related to UX-73 (the "0s" versus "-" marker). *Fix:* one format ("2 h 05 min", "3 min", "45 s") in the filter and the same text in `hours()`, with a test for both.
- [ ] **UX-101** `P2` `S` audit/log_list.html:38-39 and screenshots/list.html:57: dead `.al-empty` rules (the page now uses `includes/_empty.html`, nothing has the class), and the screenshot dialog sets its own backdrop colour `rgba(11, 16, 32, .62)` in a page `<style>` block with no token or dark value. *Why:* unused CSS to scan, and a hard-coded colour that a token change misses (not listed in UX-5, which names only analytics and productivity files). *Rule:* ui-components: Tokens, Shared pieces; beginner-friendly-style. *Found:* grep `al-empty` (2 hits, both CSS) and `rgba(` in `screenshots/list.html` (1 hit), 2026-12-07. *Fix:* delete `.al-empty`; take the backdrop from the shared `.modal-backdrop` token or add `--c-backdrop` to `base.html`.
- [x] **UX-102** `P2` `S` **Committed (538e06d). Acceptance passed for the demo case (AL-20261207-25). Second-PC and Manager-PC cases covered by tests, not seen live. UI review of the populated list still open.** Admin dashboard, Needs attention, "n devices reported an error on the last check" with "Show PCs": the link can open an empty list. The dashboard counts every active PC with an error (`command_center`, `with_errors` in `analytics/services.py`), but `deployment?connection=failed` shows only each active Employee's most recently seen PC (`_deployment_rows` in `devices/views.py`). So an error on a person's older second PC, or on a Manager's PC, is counted and never shown. *Why:* the Admin is told a device is broken and cannot find it. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts), §0.3 (one figure, one definition). *Found:* adversarial test run for UX-54 in a scratch copy, both cases, 2026-12-07; the behaviour is older than UX-54. *Related:* UX-58, UX-59. *Fix:* count and list the same set of PCs: either Deployment shows every PC in error, or the dashboard counts only what Deployment lists. The first is better, because a broken PC should not be hidden.
- [x] **UX-103** `P1` `S` **Committed (5a1c474). Acceptance passed (AL-20261207-25). UI check pending.** Admin dashboard, Needs attention, "n active employees with no connected PC" with "Show employees": the link opens an empty or shorter list. The dashboard counts active employees with no PC seen in the last few minutes (`employees_to_connect` in `analytics/services.py`), but the link goes to `deployment?install=waiting`, which lists only people with no registered PC at all (`_deployment_row` in `devices/views.py`). Anyone whose PC is installed but offline is counted and not shown. *Why:* the Admin is told 10 people are not connected and sees "0 shown". *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts), §0.3 (one figure, one definition). *Seen:* acceptance run for UX-54 on the demo database, Northwind (10 counted, 0 shown) and Contoso (0 shown), 2026-12-07; older than UX-54. *Related:* UX-58, UX-59, UX-102. *Fix:* the link opens a Deployment filter that means the same as the count ("not connected now"), or the row counts only people with no PC installed and says so, since offline PCs already have their own row.
- [x] **UX-104** `P1` `S` (Done: AL-20261207-11) Admin dashboard, Monitoring switched off: "Needs attention" can say "All clear" and "Nothing needs your attention right now", and the only statement that monitoring is off is the "Monitoring: Off" link at the very bottom of the page. *Why:* nothing is being collected, and the first screen tells the Admin that all is well. *Rule:* ui-ux-standard §0.1 (exceptions first, an "All clear" state only when nothing needs attention), §0.2 (is monitoring healthy), §1 (most important status first). *Found:* read of `organization.html:198-235,419-421` and `analytics/services.py` `live_status` (no check of `policy.enabled`), 2026-12-07. *Related:* UX-56, UX-58. *Fix:* when monitoring is off, add a Needs attention row ("Monitoring is off. Nothing is collected.") that links to Monitoring settings and counts in the badge.
- [ ] **UX-105** `P2` `S` Admin dashboard: the key-number tiles refresh every 10 s, but the "Needs attention" panel and the header "Attention" badge are drawn once, so after a change the "Attention required" tile can show 1 while the panel still says "All clear" (or the reverse). *Why:* one figure shows two values on one screen, and a new problem has no row to act on until a reload. *Rule:* ui-ux-standard §0.3 (the same number must match). *Found:* read of `organization.html:185-235` (outside the polled `#live-panel`) and `dashboards.organization_live` (renders `_live.html` only), 2026-12-07. *Related:* UX-58 (definition of the count), UX-76 (announcing the refresh). *Fix:* refresh the badge, the panel and the tiles from one partial, keeping the panel's open or closed state.
- [x] **UX-106** `P2` `S` **Closed as not applicable 2026-12-07 (owner), nothing was built (AL-20261207-15):** the screenshot settings form and `update_policy` refuse to save screenshots on without a complete setup, so this state cannot happen. screenshots/settings.html, incomplete setup (screenshots switched on with the interval, retention or blur missing): the "Finish setup" link from the dashboard lands on a page that marks no missing field; the only hint is a muted sentence, "Screenshots are off until you choose ...", above a ticked "Capture screenshots" box. *Why:* the Admin is sent to fix something and is not shown what. *Rule:* ui-ux-standard §0.1 (Settings: current value and what it affects), §4 (name each bad field), ui-components (`.status` pill, `.field-error`). *Found:* read of `settings.html:7-15`, `forms.py:38-49` and `services.py:81-82`, 2026-12-07. The form and the service refuse to save this state, so it comes only from data written another way. *Fix:* show the state as a `.status.bad` pill with words and list the missing settings next to their fields (do with X7); no default values (DEC-05). *Note:* the dashboard "Finish setup" link was removed (AL-20261207-11); the form refuses to save this state.
- [ ] **UX-107** `P2` `S` screenshots/settings.html, "Which PCs have these settings": a PC with screenshots off, excluded or not set up reads "Monitoring disabled", although activity monitoring may be on, and a failed upload shows its raw error code. *Why:* the Admin reads that all monitoring stopped for that person, and cannot act on a code. *Rule:* ui-ux-standard §1 (no raw codes), §8 (same word, same thing). *Found:* read of `screenshots/views.py:46-53` and `settings.html:31`, 2026-12-07. *Fix:* say "Screenshots off", "Excluded" or "Setup not finished", and map error codes to plain words.
- [ ] **UX-108** `P2` `S` analytics/services.py, Admin dashboard data that nothing renders: `live_status` today figures (`active_today_seconds`, `idle_today_seconds`, `people_active_today`, per-row `app_seconds_today` and `activity_percent_today`), `command_center` `employees`, `monitoring`, the `registered`, `online`, `revoked` and `pending_approval` device counts and the uploaded and failed screenshot counts, and the `people` names in `employees_to_connect`. *Why:* queries run for no screen, the live ones again on every 10 s poll, and a second set of the same counts can drift from the shown ones. *Rule:* ui-ux-standard §0.3 (one figure, one source); beginner-friendly-style. *Found:* grep of each key in templates, views and `static/js` (0 uses; some are read by tests), 2026-12-07. *Related:* UX-84 (activity feeds, not repeated here). *Fix:* remove the keys and their queries and update the tests that read them.
- [ ] **UX-109** `P2` `S` Admin dashboard wording for a count of one: the attention row reads "1 unclassified app or website need a category", and the header link is named "1 items need attention", which also does not contain its visible text "Attention". *Why:* broken sentences look unfinished, and a voice-control user who says "Attention" may not reach the link. *Rule:* ui-ux-standard §8 (short, correct sentences), §6 (labels and names). *Found:* read of `organization.html:186,227`, 2026-12-07. *Fix:* pluralize the verb and noun, and name the link "Attention: 1 item".
- [ ] **UX-110** `P1` `S` Employee dashboard (own view): the PC connection area is replaced every 4 or 20 seconds, so a ticked "I agree to install WinAgent" box is cleared and keyboard focus is lost before the person presses "Download WinAgent setup"; the Admin dashboard Employees table (30 s) and the person page setup card (10 s) lose focus and scroll position the same way. *Why:* the employee has to race the refresh to give consent, and a `role="alert"` banner inside the same area is inserted again on each refresh. *Rule:* ui-ux-standard §6 (focus is not moved unexpectedly), §4 (typed values stay in the form). *Found:* read of `employee.html:79-87` (the pause condition checks only the password field), `_monitoring_card.html:43-50`, `organization.html:320`, `_setup_card.html:1`, 2026-12-07. Needs a live check. Related: UX-76. *Fix:* refresh only the status text, or skip the refresh while focus or a ticked box is inside the area, and move the alert outside the refreshed region.
- [ ] **UX-111** `P1` `S` Every self-refreshing panel (Admin dashboard tiles and Employees table, employee live status, person setup card, organization figures, employee PC card): a failed refresh shows nothing, and after the session ends the redirect puts the sign-in page inside the panel, or removes the section where `hx-select` finds no match. *Why:* stale figures stay under "Live", or the page breaks with no words and no way back. *Rule:* ui-ux-standard §3 (error: what went wrong and what to do). *Found:* grep `hx-trigger="every` (6 hits), grep `htmx:responseError` (only `gallery.js`), grep `HX-Redirect|HX-Request` (0 hits), read of `accounts/permissions.py:20-24`, 2026-12-07. Needs a live check. *Fix:* one handler in `app.js` for HTMX errors that shows a message, and send `HX-Redirect` to sign-in when an HTMX request has no session.
- [ ] **UX-112** `P1` `S` Employee page (Admin), Screenshots tab: the status is a `.badge` with no category class, so it is white text with no background on a white card and cannot be read in the light theme; on the Timeline tab "Idle" is white on grey (about 2.6:1) and "Active" white on green (about 3.8:1). *Why:* the state of a screenshot is invisible and the idle state is hard to read. *Rule:* ui-ux-standard §6 (contrast 4.5:1), §7; ui-components: Status pill. *Found:* grep `class="badge` (`_employee_admin.html:291,318`), read of `base.html:424-446`, 2026-12-07. *Fix:* use `.status` with `.ok`, `.wait` or `.bad` and the words.
- [ ] **UX-113** `P1` `S` Employee page (Admin): the template redefines the four category colours (`_employee_admin.html:112-113`), so Neutral is grey and Unclassified amber in the bar and badges but blue and purple in the chart on the same page, and the white badge text is about 2.6:1 (Neutral) and 2.1:1 (Unclassified). *Why:* one category has two colours on one screen, and two badges cannot be read. *Rule:* ui-components: Tokens (`--cat-*` only); ui-ux-standard §2, §6. *Found:* grep of hex colours in `_employee_admin.html` against `base.html:50-53,446-451`, 2026-12-07. UX-5 counts the hex values; this is the visible defect. *Fix:* delete the local `.cat-*` rules.
- [ ] **UX-114** `P1` `S` Employee page (Admin): its own status pills (`.pill`, `.live-chip`, `.live-state`) use `--c-success` and `--c-danger` as text on the tint, the pairs UX-11 fixed in `.status` (about 3.3:1 and 4.0:1 light, 3.2:1 dark for green). *Why:* "PC online", "Monitoring on" and "Active" are hard to read, and the shared fix did not reach the copies. *Rule:* ui-ux-standard §6 (contrast); ui-components: Status pill, Shared pieces. *Found:* read of `_employee_admin.html:16-22,70-81`, 2026-12-07. Needs the live auditor to confirm the ratios. *Fix:* use `.status` and delete the three local components.
- [ ] **UX-115** `P1` `S` Team report, My teams, Teams list, person page, Screenshot settings and every Applications and Websites table (7 templates): `.data-table` cells have no `data-label`, so on a phone the rows stack as bare values with no column name, and where there is no `<thead>` the header row is left over the stack. *Why:* the person cannot tell productive share from activity. *Rule:* ui-ux-standard §7; ui-components `.data-table` (the defect UX-14 fixed on the Super Admin pages). *Found:* grep `data-label=` and `<thead` against `class="data-table"`: `_items`, `team`, `teams`, `team_list`, `person_detail` (2 tables), `screenshots/settings`, 2026-12-07. *Fix:* add `<thead>` and `data-label` to each, or put the labelling in one shared table include.
- [x] **UX-116** `P1` `S` **Status: done (AL-20261207-35).** Admin dashboard and Deployment: both show "Total employees", but the dashboard counts active and deactivated employees (`analytics/services.py:618`) and Deployment counts active ones only (`devices/views.py:311`). *Why:* one label gives two numbers, so the Admin cannot trust either; "Monitoring active" is also worked out twice in two places. *Rule:* ui-ux-standard §0.3 (one figure, one definition and source). *Found:* read of `_live.html:6-24`, `deployment.html:58-65` and the two sources, 2026-12-07. Related: UX-57. *Fix:* use one service for both figures, or label the Deployment tile "Active employees".
- [ ] **UX-117** `P1` `S` Person page (Admin): "Devices" and "Agent status" are two tables of the same PCs, and the second prints raw values (monitoring state codes, session type, error codes, "Queue", a "Rules version" that is the settings version, a differently formatted upload time). *Why:* the Admin joins two lists by PC name and reads developer codes. *Rule:* ui-ux-standard §0 (one home per object), §1 (no developer terms). *Found:* read of `workforce/person_detail.html:44-92`, 2026-12-07. Related: X9, UX-107. *Fix:* one device table with plain status words, and the technical fields behind a "Details" disclosure.
- [ ] **UX-118** `P1` `M` Employee page (Admin): the Overview repeats the header and itself (name 3 times, email 3 times, account state twice, "Monitoring on" 3 times, PC online twice, active time twice), and the Screenshots tab is a second, thumbnail-less list beside the "Screenshots" button that opens the real one. *Why:* the first screen is mostly repeats, and there are two doors to one list. *Rule:* ui-ux-standard §0 (one home per object), §0.4 (answer first). *Found:* read of `_employee_admin.html:162-302` and `_employee_live.html`, 2026-12-07. *Fix:* remove the profile card, keep one monitoring and PC status in the header or the live card, and replace the Screenshots tab with the one link and its count.
- [ ] **UX-119** `P2` `S` workforce/person_detail.html:49, analytics/employee_index.html:35, screenshots/exclusions.html:9: the action column header is an empty `<th>`. *Why:* a screen reader announces an unnamed column over Revoke, View and Remove (UX-1 was closed with these left). *Rule:* ui-ux-standard §6 (names). *Found:* grep `<th scope="col"></th>`, 3 hits, 2026-12-07. *Fix:* add `<span class="visually-hidden">Actions</span>`.
- [ ] **UX-120** `P2` `S` Employee page (Admin), Attendance tab: the table is built from `div` and `span` rows, and on a phone the header row is hidden, leaving two times and a count with no labels. *Why:* a screen reader or phone user cannot tell "First" from "Last". *Rule:* ui-ux-standard §6 (tables use `th` with `scope`), §7. *Found:* read of `_employee_admin.html:330-343,153-155`, 2026-12-07. *Fix:* use a `<table class="data-table">` with `scope` and `data-label`.
- [ ] **UX-121** `P2` `S` Admin dashboard, "Screenshot activity" chart: it has only a canvas label, with no values for a screen reader and nothing at all when the chart script does not load, while the trend chart has "Show as table". *Why:* the daily counts are available by sight only. *Rule:* ui-ux-standard §6 (labels and names); ui-components: Scripts (works without JavaScript). *Found:* read of `organization.html:411-414` and `app.js:200-226`, 2026-12-07. Related: UX-91. *Fix:* add the same table disclosure as `_trend.html`.
- [ ] **UX-122** `P2` `S` base.html, every page with HTMX requests: the shared loading bar can never show, because it is outside every element that sends a request and no template sets `hx-indicator="#loading"`. *Why:* search, sort and paging give no sign that anything is happening on a slow link. *Rule:* ui-ux-standard §3 (loading within 300 ms; HTMX requests show the loading bar). *Found:* grep `hx-indicator` (1 hit, the gallery's own), read of `base.html:407-410,564`, 2026-12-07. Needs a live check. *Fix:* set `hx-indicator="#loading"` on `body`, and keep the timed refreshes off it.
- [ ] **UX-123** `P2` `S` screenshots/list.html: `<a class="button secondary">` has no shared style (only `button.secondary` exists), so "Previous", "Reset filters" and "Open screenshot settings" render as filled primary buttons. *Why:* two filled buttons side by side, and each page that needs a secondary link writes its own rule. *Rule:* ui-components: Primary and secondary buttons; ui-ux-standard §1 (one primary action). *Found:* grep `button secondary` (5 links) against `base.html:342`, 2026-12-07. *Fix:* add `.button.secondary` to `base.html` and delete the page copies.
- [ ] **UX-124** `P2` `S` audit log (Admin and Super Admin): the Description column still prints the record type and number ("User #26"), although UX-47 is closed. *Why:* the reader cannot use an internal ID and wants to know who or what was changed. *Rule:* ui-ux-standard §1 (no developer terms). *Found:* read of `audit/log_list.html:115` and `audit/views.py:98`, 2026-12-07. Related: X3. *Fix:* show the person or organization name, or nothing, and keep the reference in the CSV export only.
- [ ] **UX-125** `P2` `S` audit log: the detail text is cut to one line of 320 px and the rest is only in a hover tooltip. *Why:* a keyboard or touch user cannot read the full entry in the record that exists to be read. *Rule:* ui-ux-standard §6 (keyboard), §0.1 (Log). *Found:* read of `audit/log_list.html:33,114`, 2026-12-07. *Fix:* let the detail wrap.
- [ ] **UX-126** `P2` `S` Admin dashboard: the `?group=` filter and its "Showing: … Show all employees" line are unreachable, because no template links to it since UX-49 removed the Monitoring status section. *Why:* dead markup and code, and a filtered view nobody can open. *Rule:* ui-ux-standard §0.1 (numbers link to the filtered list); beginner-friendly-style. *Found:* grep `group=` in templates (0 links; used by `dashboards.py:287-301` and tests), 2026-12-07. Related: UX-57, UX-108. *Fix:* link the "Monitoring active" tile to it, or remove the filter.
- [ ] **UX-127** `P2` `S` dates and times across the web app: at least six formats (with and without year, seconds or comma; 12-hour on the audit log; "n minutes ago" on the person page), although UX-16 was closed with one shared filter that is not in the code. *Why:* the same moment looks different on each page. *Rule:* ui-ux-standard §1 (one date format). *Found:* grep `|date:` in templates (about 25 hits), grep `format_datetime` in Python (0 hits), 2026-12-07. The time zone itself is X2. *Fix:* one filter, used everywhere, built with X2.
- [ ] **UX-128** `P2` `S` Screenshots, People, Admins, Deployment and Audit log search: the typed name or email goes into the page address, and so into browser history and server request logs. *Why:* personal data stays on shared PCs and in logs. *Rule:* ui-ux-standard §5 (no personal data in URLs). *Found:* read of `_list_bar.html:2`, `screenshots/list.html:94-102`, `deployment.html:131`, `log_list.html:64` (GET search forms), 2026-12-07. *Fix:* ask the owner whether search terms are an accepted exception (then write it in the rule); if not, stop pushing the term to the address.
- [ ] **UX-129** `P2` `S` forms and filters: buttons read only "Create", "Save" or "Show" (organization, department, person, team, monitoring settings, rule rows, Unclassified rows, date filters). *Why:* the label does not say what happens, and rows of "Save" are alike to a screen reader. *Rule:* ui-ux-standard §8 (verbs that say the result). *Found:* grep button text `Save|Create|Show`, 10 hits, 2026-12-07. *Fix:* "Create department", "Save team", "Show these dates", and an `aria-label` with the item name on row buttons.
- [ ] **UX-130** `P2` `S` Deployment page: the sidebar, title and breadcrumb say "Deployment" while the heading says "Deploy WinAgent to PCs". *Why:* two names for one place. *Rule:* ui-ux-standard §0 (one name per place). *Found:* read of `devices/deployment.html:2-3,50`, 2026-12-07. *Fix:* heading "Deployment", with the WinAgent sentence below it.
- [ ] **UX-131** `P1` `S` base.html, keyboard focus ring on links and buttons (seen on the Admin dashboard's "Open Monitoring settings" and "Monitoring: …" links): the ring is the primary colour at 40% opacity, about 1.9:1 against the background in both themes; the later rule at `base.html:344` overrides the solid ring at line 225. *Why:* a keyboard user can barely see where focus is. *Rule:* ui-ux-standard §6 (UI controls 3:1, visible focus). *Seen:* 1024 px, light and dark, Admin, Tab key, computed outline read and ratio worked from it, 2026-12-07. *Fix:* use the solid `var(--c-primary)` outline for `a`, `button`, `.button` and `.preset`.
- [ ] **UX-132** `P1` `S` Admin dashboard, "Needs attention" count pill ("21 open"), light theme: amber text on the amber tint is 4.43:1 for 13 px bold text, just under 4.5:1 (dark theme passes at 5.8:1). *Why:* the count that says whether anything needs the Admin is below the readable minimum. *Rule:* ui-ux-standard §6 (contrast 4.5:1). *Seen:* light theme, computed colours, 2026-12-07. Related: UX-86 (the header badge, a different element). *Fix:* a lighter tint or a darker warning text token for the pill.
- [ ] **UX-133** `P2` `S` Admin dashboard at 375 px, "Needs attention" row "Monitoring is turned off, so nothing is being collected.": the link "Open Monitoring settings" does not wrap and takes 174 px, so the sentence is squeezed into a 99 px column over five lines. *Why:* the most serious warning on the page is the hardest one to read on a phone. *Rule:* ui-ux-standard §7 (design for 375 px first). *Seen:* 375 px, dark theme, Admin, monitoring off, 2026-12-07. *Fix:* under 600 px, stack each attention row's link below its text.
- [ ] **UX-134** `P2` `S` Admin dashboard, bottom "Monitoring: On, …" line: every day is listed and run into "On" with commas ("On, Mon, Tue, Wed, Thu, Fri 09:00–18:00"), and the zone is the raw identifier (for example "America/Argentina/Buenos_Aires"), so with seven days the line wraps on a phone. *Why:* the Admin has to read a list to learn "every day" or "weekdays". *Rule:* ui-ux-standard §1 (plain language); the UX-53 fix asked for "Mon–Fri". *Seen:* 375, 768 and 1024 px, monitoring on, weekdays and all seven days, 2026-12-07. Related: X2 (which time zone is shown; this ticket is the wording). *Fix:* group consecutive days ("Mon–Fri", "Every day"), separate "On" from the days with a full stop or dot, and show the zone with spaces or its short name.
- [ ] **UX-135** `P1` `S` Screenshot exclusions (Admin): after an excluded employee transfers to another organization, the old organization's exclusion row stays, and the page and its remove dialog show the account's current full name. *Why:* the old organization still sees a person who left, including later name changes. *Rule:* tenant-isolation; ui-ux-standard §5 (no employee data the viewer may not see). *Found:* adversarial test run for UX-95, read of the exclusions page and transfer flow, 2026-12-07; older than UX-95. *Where:* `screenshots/views.py` (`exclusions_page`), `accounts/transfers.py` (`finish_transfer`). *Fix:* remove the old organization's exclusions for the account when the transfer finishes, with an audit entry, in the same transaction. Check other records that read the person's name live after a transfer.
- [ ] **UX-136** `P2` `S` Admin dashboard, header "Attention" link (`#attention-title`): the jump lands with the "Needs attention" title at the top edge, under the 60 px sticky top bar, so the view shows "Monitoring overview", and the keyboard focus goes to the page body. *Why:* the one link that promises the exceptions list shows another card, and a keyboard user loses their place. *Rule:* ui-ux-standard §6 (a focused element is never covered by a sticky header, WCAG 2.2 2.4.11; focus stays where the user was). *Seen:* 1440 px, light theme, Admin, Enter on the link, 2026-12-07. *Fix:* give `#attention-title` a `scroll-margin-top` larger than the top bar, and move focus to the panel summary after the jump. Severity is P2 because the panel is one scroll above; raise it if the owner counts the focus rule as Major.
- [ ] **UX-137** `P2` `S` Admin dashboard, "Needs attention" panel: its title is a `span` inside the `summary`, not a heading, so the most important section is missing from the heading outline, while the other cards are `h2`. *Why:* a screen-reader user who moves by heading never reaches the exceptions list, and the outline starts at "Monitoring overview". *Rule:* ui-ux-standard §6 (structure: headings in order, one `h1` per page). *Seen:* 1440 px, light theme, Admin, accessibility tree and the `h2` list, 2026-12-07. *Fix:* put a heading (`h2`) inside the `summary` for the title text, and keep the count pill out of the heading name.
- [ ] **UX-138** `P2` `S` Admin dashboard, "Needs attention" toggle: the summary says "View details" in both states, so with the panel open it still offers to view details. *Why:* the label names an action that is already done, and a screen-reader user cannot tell the panel's state from the label. *Rule:* ui-ux-standard §8 (button labels say the result), §6 (state is announced). *Seen:* 1440 px, light theme, Admin, panel closed and then open, 2026-12-07. *Fix:* show "Hide details" while the panel is open, in the same summary element.
- [ ] **UX-139** `P2` `S` Admin dashboard, Employees card buttons "Export CSV" and "View an employee's monitoring" (the shared `button.secondary` style, also used on other pages): the button edge is 1.23:1 against the card in light theme and 1.38:1 in dark. *Why:* the outline is the only shape that shows where each control is, and a low-vision user may not see the edge. *Rule:* ui-ux-standard §6 (UI controls 3:1). The label text is 17.7:1, so this is not a text contrast fail. *Seen:* 1440 and 375 px, light and dark, Admin (Northwind), 2026-12-07. *Fix:* set the secondary border token in `base.html` so the edge reaches 3:1 against the card in both themes.
- [ ] **UX-140** `P1` `S` Admin dashboard, Needs attention and the "Monitoring active" tile: seven PCs show "Installed – Pending approval" in the Employees table and the tile reads "0 of 10 active employees", but no exception row asks the Admin to start monitoring for them, and the tile links nowhere. *Why:* the next step for these people is missing from the list meant to show what needs attention, so the figure has no decision behind it. *Rule:* ui-ux-standard §0.1 (dashboard: exceptions first, every number links to the list it counts), §0.3 (one figure, one definition). *Seen:* 1440 and 375 px, Admin (Northwind), 2026-12-07; the four Needs attention rows are the only exceptions shown. *Related:* UX-57, UX-58. *Fix:* add an exception row "n PCs installed, waiting for monitoring to start" linking to Deployment filtered to that state, and link the tile to the same filter. If the start rule is open in architecture §9.3, add only the row and the link, not the rule.
- [ ] **UX-141** `P2` `S` Deployment page (Admin), "Connection failed" filter, empty state at 375 px: the message and its one action "Clear search and filters" sit in the 860 px table, so the link is cut off at the edge of the scroll box and reached only by sideways scroll. *Why:* on a phone the only way out of an empty filtered list is hidden. *Rule:* ui-ux-standard §3 (empty state has one action), §7 (works at 375 px without hidden controls). *Seen:* 375 px, light, Admin (Northwind demo), 2026-12-07; the same empty row is used for every filter. *Fix:* let the empty row take the box width so the message and action wrap inside view, instead of spanning the 860 px table.
- [ ] **UX-142** `P2` `S` Deployment page (Admin), Connection filter at 375 px: the selected label prints "Connection fail", so the active filter reads as cut off. *Why:* the Admin cannot read which filter is on. *Rule:* ui-ux-standard §7 (works at 375 px), §1 (plain language). *Seen:* 375 px, light, Admin (Northwind demo), 2026-12-07; the full label shows at 768 px. *Fix:* put the Connection select on its own full-width row below 480 px, as the search box already is.
- [x] **UX-143** `P1` `S` **Committed (2538ea5). Acceptance passed at 1024 px, light theme (AL-20261207-25). 375 px, 768 px and dark theme not checked.** Deployment page (Admin), failed PC row (ZARA-LAPTOP): the action cell says only "Fix on the PC" in a muted span with no error text and no link, and the next step ("Reinstall WinAgent on this PC, or check the PC with IT.") sits under the Monitoring column beside an "Error" pill. *Why:* the Admin sees that a PC failed but cannot act on it from this row. *Rule:* ui-ux-standard §3 (error: what went wrong, what the user can do, a way back), §1 (most important status first); ui-components (row action). *Seen:* Admin (Contoso demo), 1440, 768 and 375 px, light and dark, 2026-12-07; the span is `devices/deployment.html:187`. *Related:* A19, UX-60. *Fix:* put the next step in the Action cell as a text action (for example "Reinstall WinAgent", linking to the install command) and "Check with IT" in plain words; keep the Monitoring column for monitoring state only.
- [x] **UX-144** `P1` `S` **Committed (6f01124). Acceptance passed (AL-20261207-25). UX-147 (monitoring state on two pages) still open.** Deployment page and Person page (Admin), the same PC: Deployment shows "Connection failed" and monitoring "Error", while the Person page for that employee shows "PC online" and "Monitoring on" with the same last-seen time. *Why:* the Admin cannot tell whether the PC is broken, and the two pages point to different decisions. *Rule:* ui-ux-standard §0.3 (one figure, one definition, the same number on two pages must match), §0.2 (cross-links go to one home). *Seen:* Admin (Contoso demo, employee account Zara Ahmed), 1440 px, light, 2026-12-07; Deployment "Last seen 7 Dec 15:37", Person page "Last seen 7 Dec, 15:37:34". *Related:* UX-72, UX-117. *Fix:* compute the PC connection state once and use the same words and source on both pages, and show the error on the Person page PC status.
- [ ] **UX-145** `P2` `S` Deployment page (Admin), Person column at 375 px: the email breaks inside a word ("zara.ahmed@contos" then "o.demo") because the cell has no break point. *Why:* the address is harder to read and looks broken. *Rule:* ui-ux-standard §7 (works at 375 px), §1 (clear presentation). *Seen:* 375 px, light and dark, Admin (Contoso demo), 2026-12-07. *Fix:* allow the email line to wrap at the "@" or break at the domain, without breaking in the middle of the local part.
- [x] **UX-146** `P2` `S` **Done (AL-20261207-23, live check AL-20261207-24).** Deployment page (Admin), failed-PC row at 375 px: the Action cell with "Reinstall WinAgent on this PC, or check the PC with IT." sits off-screen to the right inside the table box, so the only next step is reached by sideways scroll. *Why:* on a phone the Admin cannot see what to do about a failed PC without scrolling a table. *Rule:* ui-ux-standard §7 (works at 375 px, no hidden controls), §3 (error: what the user can do). *Seen:* 375 px, light, Admin (Contoso demo), 2026-12-07; the link starts at about 671 px in a 375 px viewport. *Fix:* on narrow widths, show the Action text under the Person and PC cells in the same row, instead of as the last column of the scroll box.
- [ ] **UX-147** `P2` `S` Deployment page (Admin), failed-PC row: the Monitoring column reads "Device offline" while the Connection cell reads "Connection failed" and the Person page for the same PC reads "PC reported an error" with "Monitoring on". *Why:* the Admin gets three different words for one PC, and the monitoring state on the Deployment page does not match the Person page. *Rule:* ui-ux-standard §0.3 (one figure, one definition, the same label on two pages), §1 (plain status). *Seen:* 1440 and 375 px, light, Admin (Contoso demo), 2026-12-07; related to UX-144 (live check). Severity P2 chosen because the meaning of "monitoring" in the column is unclear, so the lower level is used. *Fix:* define the Monitoring column as the monitoring state the Person page uses (on, off or no data) and keep the device connection only in the Connection column.

---

## 10. Epic P2: polish

- [ ] **X11** `M` ⌘K command palette and global search for people, teams and pages.
- [ ] **X12** `M` Mobile (375 px) and accessibility pass: keyboard-only use, focus order in HTMX live regions. *Why:* Managers check dashboards on their phones, and this was never checked on screen.
- [ ] **SA9** `S` Confirm on organization Activate, explaining the consequences.
- [ ] **SA10** `S` (obsolete once UX-30 removes the UI delete) Audit-deletion safety: require a filter before "delete all matching", show the count and organizations, record the filters in `AuditDeletion`.
- [ ] **SA11** `M` Invite another Super Admin from the UI (re-enter password).
- [ ] **SA12** `M` 🔒 Transfers: wire up (verify page, Admin role screen, `transfer_verify` URL) or delete (CLN-1).
- [ ] **A5** `S` Exclusions in the nav, confirm on Remove.
- [ ] **A12** `M` Remove a person, and re-invite an ended membership (`open_invitation` supports it, but the form blocks it).
- [ ] **A21** `S` Per-person setup progress ("8 of 12 people have monitoring active").
- [ ] **A27** `S` Remember the last date range. "This week" preset.
- [ ] **A28** `S` Tooltips explaining "Productive share" and "Activity".
- [ ] **M6** `M` 🔒 Weekly team digest email.
- [ ] **E1b** `L` 🔒 SSO (Microsoft or Google) and MFA. The agent may *suggest* an employee from the UPN, and the server always confirms.
- [ ] **E11** `S` "What's running" panel: agent version, last upload, state, Troubleshoot link.
- [ ] **E15** `S` A revoked agent stops retrying (today it retries every 10 min forever) and says "Reinstall from your dashboard".
- [ ] **E16** `S` Name the uninstall path (Settings → Apps → WinAgent) in the tray About and on the dashboard.

---

## 11. Epic ROAD: product modules not built yet

**Why this epic:** these are the PRD capabilities the platform does not have yet. They come after onboarding is smooth, because a feature nobody reaches has no value. Each needs tenant and role tests and audit where sensitive.

- [ ] **ROAD-1** `L` **Notifications app.** Delivered by X6. Extend to screenshot failure and sync failure alerts.
- [ ] **ROAD-2** `L` **Reports app:** permission-aware CSV exports for every list, scheduled daily, weekly and monthly reports, export jobs run outside web requests. *Acceptance:* exports contain only permitted rows. Tenant test for every export.
- [ ] **ROAD-3** `M` **Usage trends, search and filters** across dashboards (first-release P1). Partly built (trend charts, list search).
- [ ] **ROAD-4** `L` **Software utilization and license ROI.** Depends on DEC-15.
- [ ] **ROAD-5** `L` **Attendance and breaks** (proper `AttendanceRecord` and `BreakRecord`, not only first and last activity) and **productivity goals**. After the first-release P1 (DEC-18).
- [ ] **ROAD-6** `L` 🔒 **Website tracking** via a Chrome extension or an approved method. Replaces `StubWebsiteMonitor`. Depends on DEC-03. Needs `website_visit` to go live in `contracts/event-schema.json`.
- [ ] **ROAD-7** `L` **Integrations** (providers to be chosen). Deferred by the product owner.
- [ ] **ROAD-8** `L` **Advanced analytics and alerts** (P2).
- [ ] **ROAD-9** `M` **Agent auto-update.** Depends on DEC-08.

---

## 12. Done (recent)

How this section works: a ticket moves here on the day it is done, and stays for two weeks. After that it is deleted, because the action log is the record (see [action-log.md](action-log.md)). Newest entries are at the bottom.

- [x] **2026-12-05** Docs restructured into three files, contracts moved to `contracts/` (AL-20261205-07).
- [x] **2026-12-05** Five superseded docs deleted (AL-20261205-06).
- [x] **2026-12-05** Agent moved into `agent/`, stale ADRs and contract fixed, both suites green (AL-20261205-04).
- [x] **2026-12-05** `.env` Brevo key name fixed (AL-20261205-03). Sending is still unverified: ENV-1.
- [x] **2026-12-06** ENV-1 done: Brevo delivers the invitation email (AL-20261206-03). ngrok installed for ENV-6.

### Moved here on 2026-12-07 (completed tickets)

#### ENV-1 · Confirm Brevo can send transactional email
`P0` · `Ops` · `S` · `Done` (2026-12-06, see AL-20261206-03) · Owner: Irfan
- **Why:** the `.env` typo is fixed (`BREVO_API_KEY`), but nobody had seen an email arrive. Brevo returned 403 on read-only lookups, so the restricted key might not be allowed to send.
- **What:** check the key's permissions and the sender, then send a real invitation.
- **Acceptance:**
  - [x] The restricted API key has permission to send transactional email. (Proven by delivery on 2026-12-06.)
  - [x] `DEFAULT_FROM_EMAIL` is a verified sender (Brevo → Senders, Domains & Dedicated IPs → Senders).
  - [x] On the organization's Add Admin page, **Send a new code** delivers an email to the test inbox. Verified 2026-12-06 with org "nisha", admin invite to the test inbox.
- **Where:** `.env`, `monitoring-platform/config/brevo_email.py`.

#### ENV-6 · Activation link works from other devices (ngrok)
`P1` · `Ops` · `S` · `Done` (2026-12-06, see AL-20261206-04 to -07) · Owner: Irfan · Depends on: ENV-1 (done)
- **Why:** the invitation email links to `SITE_URL`, which is `http://127.0.0.1:8000`. A phone cannot open that address, so the activation flow cannot be tested on a phone. Also, the PC needs a public HTTPS address for the email link to work from any device.
- **What:**
  - Install ngrok (done 2026-12-06, winget package `Ngrok.Ngrok`; updated to 3.39.13 with `ngrok update`).
  - Start a tunnel to the dev server: `ngrok http 8000`.
  - Each time ngrok restarts, Irfan updates `SITE_URL` in `monitoring-platform/.env` by hand, then restarts the Django server.
  - The tunnel host must also be accepted by Django. Add it to `DJANGO_ALLOWED_HOSTS` in `.env`. Without this, Django rejects the request.
  - The tunnel address must be trusted for form posts. Done 2026-12-06: `DJANGO_CSRF_TRUSTED_ORIGINS` in `.env` (comma-separated, with scheme) feeds `CSRF_TRUSTED_ORIGINS` ([config/settings.py](monitoring-platform/config/settings.py)). Render's variable still works.
- **Acceptance:**
  - [x] Email links use `SITE_URL` (fixed 2026-12-06, AL-20261206-05): the activation, employee sign-in and transfer emails no longer use the request address.
  - [x] Invitation email link opens over HTTPS from a phone (not on the PC). Confirmed 2026-12-06.
  - [x] The activation code and password form submit without a CSRF error. Server log 2026-12-06 shows successful activation posts.
  - [x] After activation, the new admin can log in. Server log 2026-12-06 shows the admin dashboard after activation.
  - [x] Tests cover the new env setting: empty default, spaces removed, missing scheme refused, ngrok host in `ALLOWED_HOSTS` (`accounts/tests/test_email_settings.py`, 27 pass; full backend suite 1020 pass).
- **Where:** `monitoring-platform/.env`, `monitoring-platform/config/settings.py`.
- **Note:** ngrok's free URL changes on each restart. A stable address needs a paid ngrok domain or Tailscale. That is a separate decision. The real fix is the Render deployment, where `SITE_URL` is set once.

#### ENV-5 · Local dev server and agent venv
`P2` · `Ops` · `S` · `Done` (agent venv created 2026-12-05, 220 passed; see AL-20261205-09)
- **Why:** the dev server was stopped, and `agent/` has no `.venv`, so the agent tests could not run on 2026-12-05.
- **What:**
  - Start the server: `cd monitoring-platform && .venv/bin/python manage.py runserver`
  - Create the agent venv: `cd agent && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
- **Acceptance:**
  - [x] `agent/.venv/bin/python -m pytest -q` passes (expected 220). Verified again 2026-12-06 on Windows (`agent\.venv\Scripts\python -m pytest -q` from `agent/`): 225 passed, 6 deselected (see AL-20261206-12).
  - [x] The agent venv exists. The dev server is started by hand when needed (it is not left running).

- [x] **UX-1** `P1` `S` All pages with a `<table>` (about 20 templates, including organizations/list, organizations/detail, organizations/admin_list, analytics/platform, audit/log_list, screenshots/exclusions): no `<th>` has `scope="col"`, and some tables have empty `<th></th>` cells (audit/log_list.html action column, screenshots/exclusions.html). *Why:* screen readers cannot tie a cell to its column, and an empty header is read as nothing. *Rule:* ui-ux-standard §6. *Found:* grep `scope=` in templates, 0 hits, many `<th>`; 2026-12-06. *Fix:* add `scope="col"` in `includes/_list_head.html` and in each hand-written header, and give action columns a visually hidden "Actions" label. **Done 2026-12-06:** `scope="col"` on every column header in all templates; the empty audit header now has a hidden "Actions" label.

- [x] **UX-2** `P1` `S` audit/log_list.html (Super Admin): the confirm dialog submits with `form.requestSubmit()` and no submitter (`static/js/app.js:170`), so the per-row Delete button's `name="single"` value is probably not sent. *Why:* a row Delete may post with nothing selected, or fall through to the wrong delete path, on the most dangerous page in the product. *Rule:* ui-ux-standard §5 (destructive action does what the dialog said). *Found:* read of `log_list.html:172` and `app.js:167-171`; needs a live check by `ui-ux-auditor`; 2026-12-06. *Fix:* call `form.requestSubmit(originalSubmitter)` (remember the clicked button) and add a test that a single-row delete removes exactly that entry. **Done 2026-12-06:** `openConfirm` now passes the pressed button to `requestSubmit`. Seen in the browser: the confirmed submit carries `single=<row id>`.

- [x] **UX-3** `P1` `S` analytics/employee.html (`.approve-link`), analytics/organization.html (`.notif`, `.card-actions a`, `.ra-pager a`): `outline: none` on `:focus-visible` with no replacement or only a faint colour change (a brightness filter or a 1 px border colour). *Why:* keyboard users lose track of focus on the approve and pager links. *Rule:* ui-ux-standard §6 (visible focus). *Found:* grep `outline: none`, 5 page-level hits (the `base.html` crumb and input hits have a replacement and are fine); 2026-12-06. *Fix:* delete the page overrides so the shared `a:focus-visible` outline from `base.html` applies. **Done 2026-12-06:** page-level `outline: none` removed so the shared focus ring applies.

- [x] **UX-6** `P2` `S` base.html (sidebar button), registration/login.html (title, heading, button): the UI says "Log in" and "Log out", while the glossary says "Sign out" and activate.html and the login hint already say "Sign in". *Why:* three words for one action on the first screen every person sees. *Rule:* ui-ux-standard §8 glossary. *Found:* grep `Log in|Log out|Sign in` in templates, 5 hits in 3 templates; 2026-12-06. *Fix:* use "Sign in" and "Sign out" everywhere in the UI.

- [x] **UX-7** `P2` `S` Every page that uses `data-confirm` (audit/log_list, organizations/list, organizations/detail, organizations/admin_list, workforce/person_detail): the shared dialog always has the title "Are you sure?", does not trap focus, and the audit page rewrites `form.dataset.confirm` from script. *Why:* the contract asks for the action in words as the title ("Delete 12 audit entries?"), and Tab can leave the dialog. *Rule:* ui-components: Confirmation dialog contract. *Found:* read of `static/js/app.js:142-175`; 2026-12-06. *Fix:* add `data-confirm-title`, keep Tab inside the dialog, and return focus to the real trigger.

- [ ] **UX-8** `P2` `S` analytics/platform.html, screenshots/exclusions.html, organizations/admin_list.html: tables have no `<thead>` or `<tbody>` (the rows sit directly in `<table>`), and exclusions.html puts the `<h1>` inside a `.card` with no `.page-header`. *Why:* assistive tools see no header group, and the page looks different from the other Super Admin pages. *Rule:* ui-components: Shared pieces (`.page-header`); ui-ux-standard §6. *Found:* read of the Super Admin templates, 5 tables in 3 files; 2026-12-06. *Fix:* wrap header and body rows, and use `.page-header` on exclusions. **Partly done 2026-12-06:** partly: the shared list header (`_list_head.html`) now has `<thead>`. `platform.html` and `exclusions.html` are still open. **Reopened 2026-12-07 (AL-20261207-14):** `platform.html` and `admin_list.html` are fixed; `screenshots/exclusions.html` still has no `<thead>`, `<tbody>` or `.page-header`.

- [x] **UX-9** `P2` `S` organizations/list, organizations/detail, organizations/admin_list, analytics/platform, audit/log_list, screenshots/exclusions, workforce/*: empty states are a muted table cell or a page-local `.al-empty` or `.uc-empty` block, and `base.html` has no shared `.empty` block with a sentence and one action. *Why:* the first Super Admin sees "Nothing yet." or "Nobody is excluded." with no next step. *Rule:* ui-ux-standard §3; ui-components: Empty state. *Found:* grep `{% empty %}` (30 hits in 20 files), no `.empty` in `base.html`; 2026-12-06. *Fix:* add `.empty` to `base.html` and an include, then use it on each list.

- [x] **UX-10** `P2` `S` analytics/platform.html (Recent administrative activity), audit/log_list.html: the Action column shows the raw code (`{{ entry.action }}`, `{{ row.action }}` in a monospace span), and the audit table shows a permanent "Not recorded" IP column. *Why:* a Super Admin has to decode `membership.invited`. *Rule:* ui-ux-standard §1, §8. *Found:* grep `row.action|entry.action`, 2 hits in the Super Admin pages; 2026-12-06. *Fix:* use the label from X3 when it is built; this ticket adds only the platform page to X3.

- [x] **UX-11** `P1` `S` All Super Admin pages (sidebar, platform dashboard, organizations list and detail, Admins list, audit log): measured contrast fails in both themes. Light: `.status.ok` Active pill green #059669 on #D1FAE5 is 3.3:1 at 12.5 px, the sidebar "Super Admin" role pill (#06B6D4 on pale cyan) is about 2:1, "Resend invitation" is 3.5:1, red "Deactivate" and "Deactivate organization" are 3.95:1. Dark: the Active pill is 3.2:1, the selected "All" chip on the dashboard is white on #8F97FF at 2.6:1, the red row "Delete" on the audit log is 2.8:1, and the sortable column links on the Admins list are 4.1:1. *Why:* small status words and the destructive buttons are hard to read for low-vision users. *Rule:* ui-ux-standard §6 (text 4.5:1). *Seen:* Super Admin, 1440 px, light and dark, read with `getComputedStyle`, 2026-12-06. *Fix:* darken the text tokens of `.status.ok`, `.role-pill`, `.btn-view`, `.btn-deactivate` and the dark chip and `.danger`; check each pair again. **Done 2026-12-06:** re-audit measured every item at 4.5:1 or more in both themes.

- [x] **UX-12** `P1` `S` base.html (every signed-in page, Super Admin seen): there is no "Skip to main content" link, so a keyboard user presses Tab 14 times (brand, two group headings, 3 nav links, profile, collapse, theme, account menu, breadcrumb) before the page content, on every page. *Why:* keyboard and screen-reader users repeat the whole sidebar on each page. *Rule:* ui-ux-standard §6 (Keyboard; WCAG 2.4.1 Bypass Blocks). *Seen:* Super Admin, 1440 px, Tab from page load on /platform/organizations/, 2026-12-06. *Fix:* add a visually hidden link as the first focusable element that becomes visible on focus and jumps to `<main id="main">`. **Done 2026-12-06:** skip link added as the first focusable element; `#main` is its target.

- [x] **UX-13** `P1` `S` base.html mobile drawer (below 900 px, Super Admin seen): opening the menu leaves focus on the menu button, and the next Tab goes to the theme toggle behind the scrim instead of the drawer links; the button keeps `aria-label="Open menu"` while `aria-expanded="true"`. Escape does close it. *Why:* a keyboard or screen-reader user cannot reach the navigation on a phone or tablet. *Rule:* ui-ux-standard §6 (Keyboard, no trap, focus into dialogs); ui-ux-review §7 (drawer). *Seen:* Super Admin, 375 px, 2026-12-06. *Fix:* move focus to the first drawer link on open, keep focus inside while open, return it to the button on close, and change the label to "Close menu" when open. **Done 2026-12-06:** focus moves into the drawer, Tab stays inside it, Escape and close return focus to the button, label switches to "Close menu".

- [x] **UX-14** `P1` `M` organizations/list, organizations/detail, organizations/admin_list, audit/log_list at 375 px (Super Admin): the stacked-row layout drops the column names, so the organizations list shows a bare "1" and the Admins list shows "Pending" and "6 Dec 2026" with no label. The Admins list also keeps a cut-off header row (NAME, EMAIL, ORGANIZATION, STATUS) above the stacked rows and scrolls both ways in a box 314 px wide. The audit log table box is capped at 340 px high for 795 px of content, so it scrolls inside the page scroll and the row Delete button is out of view. *Why:* on a phone the Super Admin cannot tell what a value is, and has to scroll twice. *Rule:* ui-ux-standard §7 (tables scroll in their box or stack, not both); ui-components `.data-table`. *Seen:* Super Admin, 375 px, light, 2026-12-06. *Fix:* in the stacked layout print `data-label` before each cell, hide the header row, and remove the max-height on `.table-wrap` below 600 px. Related to X12. **Done 2026-12-06:** root cause was the missing `<thead>` on tables built with `includes/_list_head.html`; the header now sits in `<thead>` and is hidden on phones. Other 375 px checks passed in the re-audit; the Admins list was not re-checked live after this last change.

- [x] **UX-15** `P1` `S` organizations/list and organizations/detail (Super Admin): the "Deactivate" and "Deactivate organization" dialogs say only "Deactivate this organization? Its people will be signed out and cannot use their devices." They do not name the organization, say how many people and devices are affected, or say whether it can be undone, while the Admin dialogs on the same pages name the person and organization and say "until reactivated". *Why:* this is the most damaging action on the platform and the list has two near-identical rows, so a mis-click on the wrong row is easy to confirm. *Rule:* ui-ux-standard §5; ui-components: Confirmation dialog contract. *Seen:* Super Admin, 1440 px, light, dialog opened and cancelled, 2026-12-06. *Fix:* build the text as "Deactivate Northwind Analytics? 11 people are signed out and 10 devices stop sending data. You can reactivate it later." (confirm the reactivation rule first). **Done 2026-12-06:** dialog now names the organization and says how many employees and devices are affected and that it can be reactivated. Counts are per organization (tests in `organizations/tests/test_ui_standard.py`).

- [x] **UX-16** `P2` `S` platform dashboard, organization detail, audit log (Super Admin): three date formats for the same kind of value: "6 Dec 2026 19:06" (24 h, no zone) on the dashboard, "06 Dec 2026, 09:11:49 PM" (zero-padded day, seconds, 12 h) on the organization page, and "6 Dec 2026" over "07:06 PM (IST)" on the audit log. *Why:* the same event looks like a different time on each page. *Rule:* ui-ux-standard §1 (one date format, zone when it matters). *Seen:* Super Admin, 1440 px, 2026-12-06. *Fix:* one `format_datetime` filter ("6 Dec 2026, 7:06 PM IST") used on all three.

- [x] **UX-17** `P2` `S` platform dashboard and Admins list (Super Admin): the dashboard header has two filled primary buttons ("Manage organizations", "Manage Admins"), and the Admins page has one filled button that only navigates ("Manage organizations") while the page has no "Add Admin" action. *Why:* the user cannot tell the main action, and the Admin list has no obvious way to create an Admin. *Rule:* ui-ux-standard §1 (one primary action, filled only for it). *Seen:* Super Admin, 1440 and 375 px, 2026-12-06. *Fix:* make "Manage Admins" and "Manage organizations" secondary links (or drop them, the sidebar has them), and give the Admins page its real primary ("Add Admin", choosing the organization first).

- [x] **UX-18** `P2` `S` registration/login.html and the other auth pages (signed-out): the theme toggle at the top right is an empty white square because the `#i-moon` icon symbol is not in the page (`document.getElementById('i-moon')` is null); on the login page the button also has no visible name. *Why:* the control looks broken on the first screen anyone sees. *Rule:* ui-ux-standard §2 (shared pieces); ui-components. *Seen:* signed-out, 1440 and 375 px, light, 2026-12-06. *Fix:* include the icon sprite in the auth base layout. Not sure if the Major level applies; the page still works, so P2.

- [x] **UX-19** `P2` `S` registration/login.html: a failed sign-in shows the message in a plain `<p class="field-error">` between the intro and the Email field, with no `role="alert"`, no `aria-invalid` on the fields and no `aria-describedby`; focus returns to Email, so a screen reader says nothing about the failure. The text is Django's default ("Please enter a correct email and password. Note that both fields may be case-sensitive."). *Why:* a blind user cannot tell the sign-in failed. *Rule:* ui-ux-standard §3 (Error), §4 (Validation names the field), §8. *Seen:* signed-out, 1440 px, wrong credentials for a non-existent test address, 2026-12-06. *Fix:* put `role="alert"` on the message, set `aria-invalid` and `aria-describedby` on both fields, and use "The email or password is not right. Check both and try again."

- [x] **UX-20** `P2` `S` audit/log_list.html at 768 px (Super Admin): the filter bar squeezes the Action and Status selects to "All actior" and "All statu" and clips the From and To date fields beside the Apply button, and the Status and row Delete columns sit off-screen behind a horizontal scroll bar inside the table box. *Why:* the person cannot read the chosen filter, and the delete control is hidden. *Rule:* ui-ux-standard §7 (768 px). *Seen:* Super Admin, 768 px, light, 2026-12-06. *Fix:* let the filter bar wrap to two rows below 1000 px and hide the IP address column (see X3) so the row action fits.

- [x] **UX-21** `P2` `S` audit/log_list.html, organizations/list.html (Super Admin): every row repeats the same accessible name, so a screen reader hears "Delete", "Delete", and "Deactivate", "Deactivate", plus "Select this entry" for each checkbox; only the organization "View" links carry the name ("View Contoso Logistics"). *Why:* on a list of destructive buttons the user cannot tell which row they are on. *Rule:* ui-ux-standard §6 (Labels and names). *Seen:* Super Admin, 1440 px, read with `read_page`, 2026-12-06. *Fix:* add `aria-label="Delete entry 6 Dec 2026 07:06 PM"`, `aria-label="Deactivate Contoso Logistics"` and a row-specific checkbox label.

- [x] **UX-22** `P2` `S` base.html header, dashboard, Admins list, login at 375 px (Super Admin and signed-out): touch targets are smaller than 44 px: menu, theme and account buttons 36 px, the All, Active and Deactivated chips 34 px, the search boxes 34 px, the row actions menu (three dots) 30 px, "Show password" 34 px, and the sidebar group headings 30 px high. *Why:* mis-taps on a phone, and the row menu is the only way to edit or delete an Admin. *Rule:* ui-ux-standard §6 (Targets 44 px on touch layouts). *Seen:* 375 px, 2026-12-06, sizes read with `getBoundingClientRect`. *Fix:* set `min-height: 44px; min-width: 44px` on `.icon-btn`, `.plat-chip`, `.row-menu summary` and inputs under 600 px.

- [x] **UX-23** `P2` `S` accounts change-password page (Super Admin): the three password fields have no show/hide button, although the login page has one and the rule asks for it on password fields; the password rules sit as four unstyled lines between the new-password field and its confirmation, in a larger size than the other help text. *Why:* typing a new password blind is error prone, and the page looks different from the profile form. *Rule:* ui-ux-standard §6 (Authentication), §2. *Seen:* Super Admin, 1440 px, light, 2026-12-06. *Fix:* reuse the `data-password-toggle` script and put the rules in a `.help` list under the label.

- [x] **UX-24** `P2` `S` organizations/admin_list.html (Admins list, Super Admin): the last column header is an empty `<th scope="col"></th>` with no accessible name (the organizations list and audit log already use a hidden "Actions" label). *Why:* a screen reader announces an unnamed column over the row menu and Resend invitation controls. *Rule:* ui-ux-standard §6 (names for controls); ui-components `.data-table` (UX-1 follow-up). *Seen:* Super Admin, 1440 px, 2026-12-06, read from the served page. *Fix:* put `<span class="visually-hidden">Actions</span>` in that `<th>`. **Done 2026-12-06:** the empty action header now has a hidden "Actions" label (test in `organizations/tests/test_ui_standard.py`).

- [x] **UX-25** `P2` `S` All filled primary buttons ("New organization", "Manage organizations", "Apply"; Super Admin): white text on the gradient `#4F46E5` to `#6366F1` is 6.3:1 at the dark end but 4.47:1 at the light end, under 4.5:1 at 16 px (measured, light theme; the dark theme uses the same gradient). *Why:* the right end of the label is slightly low contrast for low-vision users. Unsure: the miss is 0.03, so severity is the lower one. *Rule:* ui-ux-standard §6 (text 4.5:1). *Seen:* Super Admin, 1440 px, both themes, 2026-12-06. *Fix:* end the gradient at `#5B5FEE` or darker, or use a solid primary.

- [x] **UX-26** `P1` `M` platform dashboard (Super Admin): it repeats pages that already have a sidebar item: the Organizations table, the "Admins across all organizations" table, and the buttons "Manage organizations" and "Manage Admins". *Why:* the first screen shows an inventory that the menu already gives, so it adds no decision and hides what needs attention. *Rule:* ui-ux-standard §0 (one home per object, no inventory without action). *Seen:* Super Admin, 1440 px, owner review of the screenshot, 2026-12-06. *Fix:* drop both tables and both buttons; show "Organizations needing attention" (no active Admin, invitation older than 3 days, agents offline, summaries stale), each row linking to its organization. Same as SA5; do them together.

- [x] **UX-27** `P1` `M` *(Decided 2026-12-06, owner asked Claude to decide: the Super Admin's decisions are four exceptions, each shown on the dashboard and the organization page by one shared rule: no active Admin; invitation unanswered for 3 days or more; people but no PC connected; PCs connected but none online. Tiles stay at three linked counts as context. Reasons and the 3-day limit are defaults and can change by a later decision.)* platform dashboard tiles (Super Admin): the six tiles (organizations, total Admins, active Admins, pending invitations, employees, agents online) are counts with no link and no threshold, so they do not help the Super Admin decide anything. *Why:* a dashboard should answer "what needs me now"; today it answers "how big is the platform". *Rule:* ui-ux-standard §0 (decision test). *Seen:* owner review, 2026-12-06. *Fix:* ask the product owner which decisions the Super Admin makes (for example: onboarding stuck, organization silent, invitation unanswered). Keep only figures that map to one, and make each tile a link to the filtered list. Needs a short product decision before building.

- [x] **UX-28** `P2` `S` platform dashboard (Super Admin): three labels for one place: top bar "Platform dashboard", breadcrumb "Dashboard / Platform", title "Platform overview". *Why:* the same words three times, in different forms. *Rule:* ui-ux-standard §0 (one name per place). *Seen:* 1440 px, 2026-12-06. *Fix:* one title ("Platform overview"); top bar shows no second title on pages that have a visible `h1`; breadcrumb ends at the parent ("Dashboard"), not at the page itself.

- [x] **UX-31** `P1` `M` Admins list, organization detail, new-Admin page (Super Admin): Merge. Admin accounts are listed on four pages (dashboard table, organization detail, Admins list, and the "not activated yet" table on the new-Admin page) and managed on three: Activate, Deactivate and Resend invitation exist on organization detail and the Admins list, Resend also on the new-Admin page, while Edit and permanent Delete exist only in the Admins list row menu, and the "Cancel" on the new-Admin page goes to the organizations list, not to the organization. *Why:* the Super Admin has to remember which page can do which action, and the organization page that owns the Admins cannot edit one. *Rule:* ui-ux-standard §0 (one home per object, other pages count or link). *Seen:* read of `organizations/detail.html`, `admin_list.html`, `admin_create.html`, `urls.py`, 2026-12-06. *Fix:* make the organization detail the home for its Admins (add Edit there, one row menu, the same on both pages), drop the pending table on the new-Admin page (the detail page already shows it), send Cancel back to the organization, and keep the Admins list as a find-by-email directory that links to the organization. Do together with UX-29 and SA4.

- [x] **UX-32** `P1` `S` platform dashboard (Super Admin): Remove "Recent administrative activity". It lists audit entries (when, who, action, organization), which the Audit logs page already lists with filters, and it shows the raw code (UX-10). *Why:* a second, weaker audit list on the landing page; it is not a decision, and a table of past events is not "what needs me now". *Rule:* ui-ux-standard §0 (one home per object). *Seen:* read of `analytics/platform.html:106-123` against `audit/log_list.html`, 2026-12-06. *Fix:* remove the card. If an exception is wanted, show only "failed sign-ins" or "organization deactivated this week" as a count linking to the audit page with that filter set (ask the owner which events matter).

- [x] **UX-33** `P1` `S` audit log (Super Admin and Admin): Remove the four summary cards (Total events, Today's activities, User activities, Security events). "Total events" is printed twice (header line and first card), and none of the four leads to a filtered list or supports a decision. *Why:* the figures push the filters and the table down and the person cannot act on them. *Rule:* ui-ux-standard §0 (decision test). *Seen:* read of `audit/log_list.html:73-93`, 2026-12-06. *Fix:* delete the cards and keep one "n events recorded" line; or make "Security events" a link that sets the Action filter, if the owner names a decision for it.

- [x] **UX-34** `P2` `S` audit log and organization detail (Super Admin): Move. The audit view already supports an Organization filter for the Super Admin (`filters.2` in `audit/views.py`), but the page shows only Action and Status selects, so the filter cannot be used (it is only carried as a hidden field); and the organization detail page has no link to that organization's entries. *Why:* the Super Admin's question "what happened in this organization" has no path, in a log that mixes every organization. *Rule:* ui-ux-standard §0 (role question); §1. *Seen:* read of `log_list.html:96-122` and `views.py:144-155`, 2026-12-06; the live page needs a check by `ui-ux-auditor`. *Fix:* add the Organization select to the filter bar for the Super Admin, and add "View audit entries" on the organization detail linking to `audit_log_list?organization=<id>`.

- [x] **UX-35** `P1` `S` organization detail (Super Admin): Merge. The "Total Admins" tile repeats the "Admins (n)" heading and table directly below it (with an active/pending/inactive split the table already shows per row); the Employees and Agents online tiles have no link and no threshold. *Why:* the page spends its first screen on counts that either repeat the page or lead nowhere, so "is this organization healthy?" is not answered. *Rule:* ui-ux-standard §0 (decision test). *Seen:* read of `organizations/_figures.html`, `detail.html`, 2026-12-06. *Fix:* drop the Admins tile (keep the count in the heading), and replace the two other tiles with one health line ("no active Admin", "invitation older than 3 days", "agents offline since ...") shown only when true. Needs the same owner answer as UX-27.

- [x] **UX-36** `P2` `S` organizations list (Super Admin): Keep, but fix the entry point and the columns. The organization name is not a link and a separate "View" button repeats it in every row, and the only figure is the Admins count, so the list cannot show which organization needs attention. *Why:* an extra control per row, and the Super Admin must open each organization to find a problem. *Rule:* ui-ux-standard §0 (list is the home; other pages link); §1. *Seen:* read of `organizations/list.html`, 2026-12-06. *Fix:* make the name the link, remove "View", and add columns that map to a decision (people, agents online, pending Admin invitations); this list then replaces the dashboard table in UX-26.

- [x] **UX-37** `P2` `S` profile (Super Admin and all roles): the page is called "My profile" (title, breadcrumb), "Your profile" (sidebar block title, account menu), and the same page has two entry points that show the same email and avatar (the sidebar footer and the top-right account menu); "Change password" is reachable from the menu and from the profile form. The intro says "Email, role and organization are set by your administrator. Contact them", which has no meaning for the Super Admin (no administrator above, organization "None (platform)"). *Why:* repeated labels, two doors to one page, and a hint that sends the top role to nobody. *Rule:* ui-ux-standard §0 (one name per place, one entry point); §8. *Seen:* read of `base.html:649-672` and `accounts/profile.html`, 2026-12-06. *Fix:* one name ("Your profile"), keep the account menu only (or the sidebar footer only), and show the "contact your administrator" line only to roles that have one.

- [x] **UX-39** `P2` `S` Admins list (Super Admin): Remove the "Manage" button. Each row links to the same organization page twice (the organization name and "Manage"), the same repeat UX-36 removed from the organizations list. *Why:* an extra control per row that goes where the name already goes. *Rule:* ui-ux-standard §0 (no inventory without action; one entry point); §1. *Seen:* read of `organizations/admin_list.html:28,38`, 2026-12-06. *Fix:* drop the Manage column and its header; keep the organization name as the link (the page text already says to open the organization).

- [x] **UX-40** `P2` `S` new organization flow (Super Admin): Move. After "New organization" is saved the Super Admin lands on the organizations list, while the next step (Add Admin) lives on the new organization's page, so onboarding needs two extra clicks and the new organization shows "0 Admins" with no pointer. *Why:* the one flow the Super Admin repeats for every customer ends on a page that cannot continue it. *Rule:* ui-ux-standard §0.2 (cross-links go to the object's home); §3 (success leads to the next action). *Seen:* read of `organizations/views.py:107-114` (`redirect("organization_list")`) and `organizations/detail.html:95`, 2026-12-06. *Fix:* redirect to the organization's detail page after create, where "Add the first Admin" is already offered.

- [x] **UX-42** `P2` `S` base.html and every page without breadcrumbs (platform dashboard, login, password reset pages, too_many_attempts): `<nav class="crumbs" aria-label="Breadcrumb">` is printed empty on every page, and the top-bar `<p class="crumb" id="crumb">` is dead markup because no template fills `{% block crumb %}`. *Why:* a screen reader lists an empty "Breadcrumb" landmark on the first screen of each of these pages. *Rule:* ui-ux-standard §6 (Structure, landmarks); ui-components: Breadcrumb trail. *Found:* read of `base.html:665,696`; grep `block crumb %}` in templates, 0 hits; 2026-12-06. *Fix:* print the `<nav>` only when the `crumbs` block has content (wrap it in a block of its own) and delete the unused `crumb` paragraph and its CSS.

- [x] **UX-43** `P2` `S` profile, change password, organizations list, new organization, Admins list, organization detail (Super Admin): the last breadcrumb item repeats the page title shown directly below it ("Dashboard / Organizations" over "Organizations", "Dashboard / My profile" over "My profile"); only the audit log and the platform dashboard follow the rule. *Why:* the same words twice in a row, and the trail does not show where "up" is. *Rule:* ui-ux-standard §0 (one name per place). *Found:* read of `accounts/profile.html:3`, `accounts/password_change.html:3`, `organizations/list.html:3`, `create.html:3`, `admin_list.html:3`, `detail.html:3`; 2026-12-06. *Fix:* end the trail at the parent link (for the list pages "Dashboard" only); same change as UX-28's rule.

- [x] **UX-44** `P2` `S` change password and reset-password-confirm pages: `includes/_form_fields.html:10` prints help text inside `<p class="help">...|safe</p>`, and Django's password rules are a `<ul>`. A `<ul>` closes the open `<p>`, so the `.help ul` style in `base.html:329` never applies and an empty paragraph is left. *Why:* the password rules stay in default list style and size (the layout problem UX-23 describes), and the HTML is invalid. *Rule:* ui-components: Forms (`.help` paragraph); ui-ux-standard §2. *Found:* read of `_form_fields.html:10`, `accounts/views.py:73` (stock `PasswordChangeForm`); 2026-12-06. Needs a live check by `ui-ux-auditor`. *Fix:* use `<div class="help">` in the include.

- [x] **UX-45** `P2` `S` organization detail, organizations list (Super Admin): the figures say "Employees" and "Agents online / connected PCs" (`organizations/_figures.html:20,24`) while the organizations list and dashboard say "PCs online", and the deactivate dialogs say "employees" (`list.html:38`, `detail.html:27`). *Why:* the glossary says "People" and "Device" or "PCs"; two names for one count. *Rule:* ui-ux-standard §8 glossary, §2 (same word). *Found:* grep `Employees|Agents online` in the Super Admin templates, 4 hits; 2026-12-06. *Fix:* "People" and "PCs online of connected PCs" in both places (same wording as the list column); keep the dialog counts.

- [x] **UX-46** `P2` `S` registration/login.html, accounts/activate.html, devices/deployment.html: page-local `<script>` blocks (login double-submit guard at `login.html:17-24`) instead of `static/js/app.js`. *Why:* the busy state exists only on sign-in, so other forms still allow a double press, and behaviour sits in three places. *Rule:* ui-components: Scripts; ui-ux-standard §3 (busy state on every data-changing button). *Found:* grep `<script` in templates, 3 page-level hits besides `base.html` and `_employee_admin.html`; 2026-12-06. *Fix:* add a `data-busy-text` attribute handled once in `app.js` and use it on all forms.

- [x] **UX-47** `P2` `S` audit log (Super Admin and Admin): the Description column prints the internal record type and number under the text ("role employee" over "accounts.User #26"). *Why:* a developer term and an ID the reader cannot use; the person wants to know who was invited, not a table name. *Rule:* ui-ux-standard §1 (no developer terms), §8; privacy: no ID beyond what is needed. *Seen:* Super Admin, 1440, 768 and 375 px, light and dark, 2026-12-06. *Fix:* show the person or organization name (or nothing) instead of `app.Model #id`; keep the raw reference only in an export.

- [x] **UX-48** `P2` `S` audit log and Admins list (Super Admin): when a search or filter finds nothing, the column header row stays above the "No entries match..." / "No Admins match..." block, so it looks like an empty table with only headers. *Why:* the empty state is a sentence and one action, not a table skeleton. *Rule:* ui-ux-standard §3 (Empty: never an empty table with only headers). *Seen:* Super Admin, 1440 px, light, searched for a text that matches nothing, 2026-12-06. *Fix:* when the list is empty, print the `.empty` block instead of the table (header included), in `includes/_list_head.html` or each list.

- [x] **UX-81** `P1` `S` Closed 2026-12-07: duplicate of UX-61 (the Delete form on `screenshots/detail.html:21`). The owner decided option B, so the open decision is gone and the details are merged into UX-61.
