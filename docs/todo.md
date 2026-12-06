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
| Status | `Todo` · `In progress` · `Blocked` · `In review` · `Done` · `Won't do` |
| 🔒 | Needs a product-owner decision before anyone builds it |

**Workflow rules**

1. Pick from the **Now** column first (section 2). Set the status to `In progress` and put your name as owner.
2. A 🔒 ticket stays `Blocked` until its DEC ticket is `Done`. Write the decision into the DEC ticket and into the architecture file §9.
3. When done: tick the box, set the status to `Done`, add an action-log entry with the ticket ID, and move the ticket to section 12 "Done" at the next grooming.
4. Backend changes need tenant-isolation and role tests (skill `tenant-isolation-tests`). Agent changes go through the `agent-reviewer` agent. Endpoint changes update `contracts/` in the same change.
5. New idea? Add it as `Todo` under the right epic with a **Why** line. No Why, no ticket.

**ID prefixes:** `X` cross-cutting UX · `SA` Super Admin · `A` Admin · `M` Manager · `E` Employee (web and agent) · `DEC` decisions · `ENV` environment · `REL` agent release · `OPS` platform operations · `CLN` cleanup · `DOC` docs · `ROAD` roadmap features. The UX IDs (X, SA, A, M, E) come from the 2026-12-05 flow review and are kept so older notes still match.

---

## 2. Board: Now / Next / Later

| Now (this week) | Next (onboarding sprint) | Later |
|---|---|---|
| ENV-6 Activation link via ngrok | A1 Getting Started checklist | Remaining P1 (section 9) |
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

#### ENV-1 · Confirm Brevo can send transactional email
`P0` · `Ops` · `S` · `Done` (2026-12-06, see AL-20261206-03) · Owner: Irfan
- **Why:** the `.env` typo is fixed (`BREVO_API_KEY`), but nobody had seen an email arrive. Brevo returned 403 on read-only lookups, so the restricted key might not be allowed to send.
- **What:** check the key's permissions and the sender, then send a real invitation.
- **Acceptance:**
  - [x] The restricted API key has permission to send transactional email. (Proven by delivery on 2026-12-06.)
  - [x] `DEFAULT_FROM_EMAIL` is a verified sender (Brevo → Senders, Domains & Dedicated IPs → Senders).
  - [x] On the organization's Add Admin page, **Send a new code** delivers an email to the test inbox. Verified 2026-12-06 with org "nisha", admin invite to the test inbox.
- **Where:** `.env`, `monitoring-platform/config/brevo_email.py`.

#### ENV-2 · Fix the Mac hostname for the SMTP fallback
`P2` · `Ops` · `S` · `Todo` · Owner: Irfan (needs sudo)
- **Why:** macOS `HostName` is `Irfan's-MacBook-Pro`. The apostrophe makes Gmail drop the `EHLO`, so the SMTP fallback fails locally.
- **What:** `sudo scutil --set HostName Irfans-MacBook-Pro`
- **Acceptance:** `scutil --get HostName` shows no apostrophe. The SMTP fallback sends a test email.

#### ENV-3 · Safe SMTP EHLO name
`P2` · `Tech-debt` · `S` · `Won't do` (2026-12-06, see AL-20261206-09) · Depends on: none
- **Why:** any developer machine with an odd hostname breaks SMTP. We should not depend on everyone renaming their computer.
- **What:** a small SMTP backend in `monitoring-platform/config/`, next to `brevo_email.py`. It strips invalid characters from the hostname, or uses an optional `EMAIL_LOCAL_HOSTNAME`. Use it when Brevo is not configured. Document it in `.env.example`.
- **Acceptance:** a test with a hostname containing an apostrophe and spaces produces a valid EHLO name. Brevo (HTTPS) is unaffected.

#### ENV-4 · Clearer email failure message
`P2` · `Bug` · `S` · `Done` (2026-12-06, see AL-20261206-10; the plain-words rewrite stays with X9)
- **Why:** "…the email could not be sent. Send a new code." gives the Admin no clue what to do.
- **What:** add "The server log shows the reason", matching `devices/views.py:89`. Then (with X9) rewrite it for non-developers.
- **Acceptance:** the message appears on every invitation-send failure path.

#### ENV-4.1 · Commit gate works on Windows and macOS
`P1` · `Bug` · `S` · `Done` (2026-12-06, see AL-20261206-11 and AL-20261206-13) · Depends on: none
- **Why:** one developer uses a Mac and another uses Windows. On Windows the gate blocked every commit that changes backend or agent code, with "not found in the coverage data", because `coverage json` writes file keys with backslashes and the gate looked them up with `/`. Also, `.githooks/pre-commit` picked `python3`, which on Windows can be the Microsoft Store stub, so the hook failed before the gate started.
- **What:** `scripts/check_change_coverage.py` changes the separators of the coverage file keys to `/` before the lookup. `.githooks/pre-commit` uses the first of `python3`, `python` or `py -3` that runs `--version`. The 90% limit and every other check are unchanged. Tests in `scripts/tests/`.
- **Acceptance:**
  - [x] A test feeds the gate coverage data with backslash keys and with `/` keys, and both find the changed file.
  - [x] A commit that changes `monitoring-platform/` code passes the gate on Windows and on macOS when its tests cover the changed lines, and is still blocked when they do not. *Windows: confirmed 2026-12-06 by the ENV-4 commit (100% of 3 changed lines, gate passed). macOS: confirmed 2026-12-06 (AL-20261206-13): a covered change passed, an untested one was blocked.*
  - [x] The pre-commit hook skips a `python3` that does not run (tested with a fake stub) and fails with a clear message when no Python runs.
  - [x] The commit-coverage-gate skill says the gate works on both systems.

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

---

## 10. Epic P2: polish

- [ ] **X11** `M` ⌘K command palette and global search for people, teams and pages.
- [ ] **X12** `M` Mobile (375 px) and accessibility pass: keyboard-only use, focus order in HTMX live regions. *Why:* Managers check dashboards on their phones, and this was never checked on screen.
- [ ] **SA9** `S` Confirm on organization Activate, explaining the consequences.
- [ ] **SA10** `S` Audit-deletion safety: require a filter before "delete all matching", show the count and organizations, record the filters in `AuditDeletion`.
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

Kept for two weeks after completion, then the action log is the record.

- [x] **2026-12-05** Docs restructured into three files, contracts moved to `contracts/` (AL-20261205-07).
- [x] **2026-12-05** Five superseded docs deleted (AL-20261205-06).
- [x] **2026-12-05** Agent moved into `agent/`, stale ADRs and contract fixed, both suites green (AL-20261205-04).
- [x] **2026-12-05** `.env` Brevo key name fixed (AL-20261205-03). Sending is still unverified: ENV-1.
- [x] **2026-12-06** ENV-1 done: Brevo delivers the invitation email (AL-20261206-03). ngrok installed for ENV-6.
