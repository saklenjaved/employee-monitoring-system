# To-do

> Collected on 2026-12-05 from three working sessions: **Persona user flows and UX improvements**, **Admin invitation email failure** and **Local Django server setup**.
> Detail lives in [user-flows.md](user-flows.md) (how the product works today) and [user-flow-improvements.md](user-flow-improvements.md) (every proposal, with IDs such as `A15`). This file is the action list.

Legend: **P0** broken or misleading today · **P1** biggest friction · **P2** polish · 🔒 needs your decision before anyone builds it (product, privacy, consent, or an open TAD 13 item).

---

## 1. Do now (environment and email)

- [ ] **Confirm Brevo can send.** The `.env` typo (`BREVO_API_Key` → `BREVO_API_KEY`) is fixed and the server uses `config.brevo_email.BrevoEmailBackend`. Still unverified:
  - [ ] The restricted API key has permission to send transactional email (Brevo refused read-only account lookups with 403).
  - [ ] `DEFAULT_FROM_EMAIL` is a verified sender in Brevo (Senders, Domains & Dedicated IPs → Senders).
  - [ ] Click **Send a new code** for irfan.harunk@gmail.com on the organization's Add Admin page and confirm the email arrives. If it fails, the server log shows Brevo's status (401/403 = key can't send, 400 = unverified sender).
- [ ] **Fix the Mac hostname** (only matters for the Gmail SMTP fallback). macOS `HostName` is `Irfan's-MacBook-Pro`; the apostrophe makes Gmail drop the `EHLO`. Run yourself (needs sudo): `sudo scutil --set HostName Irfans-MacBook-Pro`.
- [ ] **Restart the Django dev server** when needed. It was stopped from outside; nothing listens on port 8000:
  `cd monitoring-platform && .venv/bin/python manage.py runserver`
- [ ] **Agent work now happens in `agent/`.** `cd agent` and create its own `.venv` there.

## 2. Code fixes from the email investigation

- [ ] **Safe SMTP EHLO name.** Add a small SMTP backend in `monitoring-platform/config/` (next to `brevo_email.py`) that strips invalid characters from the hostname or uses an optional `EMAIL_LOCAL_HOSTNAME` setting. Use it when Brevo isn't configured, document it in `.env.example`, and add a test for a hostname with an apostrophe or spaces. Render production is not affected (Brevo uses HTTPS, no EHLO).
- [ ] **Better failure message.** Change "…the email could not be sent. Send a new code." to also say "The server log shows the reason", matching `devices/views.py:89`.

## 3. Repo cleanup leftovers

The cleanup moved the agent into `agent/`, removed `requirements.txt` and `start_winagent.bat`, fixed stale ADRs (0003, 0004, 0005, 0007, 0008), `api-contract.yaml`, `it-deployment.md` and `employee-pairing-plan.md`. Both suites passed (220 agent, 1,012 platform). Still open:

- [ ] **Try the Windows scripts on Windows:** `agent/build.ps1`, the installer (`agent/installer/winagent.iss`), and `monitoring-platform/scripts/*.ps1` incl. `make_demo_cert.ps1`. They could not be run on the Mac after the path changes.
- [ ] **Remove dead code** (needs code changes):
  - [ ] The unused `/SCREENSHOTS` switch in the installer, `build.ps1` and `config.py`.
  - [ ] Dead platform features: monitoring PIN, the old registration-code page, and transfers (see SA12 🔒: wire up or delete).
- [ ] **Add CI** (run both test suites on every push).
- [ ] **Add a Dockerfile and the Render config** for deployment.

---

## 4. User flow: what the journey looks like today

```
Super Admin ──(CLI)── account
   │ New organization → View → Add Admin → Create        (5 actions, 4 screens, lands on lists)
   ▼ email: 8-digit code
Admin
   │ /activate/ (code + password) → empty dashboard ("All systems running smoothly")
   │ Must find Monitoring settings and fix time zone (default UTC, UI says IST)
   │ People → New person
   ▼ email: 8-digit code
Employee
   │ /activate/ → /dashboard/me/ → tick consent → download WinAgentSetup-<token>.exe
   │ Run unsigned installer (no wizard, no tray icon yet)
   │ "Approve this PC?" lists EVERY pending PC in the org + password
   │ Card: "Waiting for Admin Approval"         ← Admin is not notified
Admin
   │ Has to notice → Deployment → Start monitoring
Employee                                        ← employee is not notified
   │ "Approve & Start Monitoring" → Monitoring Active
   ▼
After 8 h the consent expires → Admin Start + employee approve again (10 extra actions per week)
Dashboards stay empty unless `build_summaries` runs from the CLI.
```

**Main pain points:** 4 handoffs with no notifications, one setup window per organization (onboarding is sequential), the installer token lives in the file name, the 8-hour consent loop, a wrong time zone by default, and no monitoring notice for the employee.

## 5. User flow: the target journey

```
Super Admin:  "New customer" form (org name, time zone, first Admin) → 1 click → lands on the org   (SA2)
Admin:        Getting Started checklist (A1):
                ① confirm time zone + hours  ② invite people (bulk/CSV, "set up monitoring" ticked)
                ③ screenshots Off / Light / Standard  ④ install on first PC  ⑤ first data arrives
              Next touch: notification "Raj's PC is active"                                      (X6, A20)
Employee:     click invite link → choose password (code already in link)                         (E1)
              read one-page monitoring notice → tick → download                                  (E2)
              run installer → PC paired to *this* employee via the personal token                (E0 / A16)
              monitoring follows the agreed hours; pause / withdraw from the dashboard           (A14 / E8)
Manager:      lands on a live team roster (Active / Idle / Offline / Paused / Not set up)         (M3)
```

| Journey | Today | Target |
|---|---|---|
| Super Admin: new customer ready | 5 actions, 4 screens | 1 form, 1 action |
| Admin: first login to correct policy | wrong time zone, no guidance | checklist step ①, ~30 s |
| Admin: invite to monitoring active | ~5 actions, 2 handoffs | 2 actions, notified when live |
| Employee: invite email to monitoring active | ~6 actions, 2 web visits + return trip | 3 actions; 2 with E0 |
| Keep one person monitored for a week | 10 extra actions | 0 |
| Onboard 20 people | sequential, up to 30 min each | parallel |

**Why activation can't just use the PC's Windows user (answered in the persona session):** the Windows account name is unverified (anyone could pair as "raj"), personal PCs have no work identity, Admins and Managers never install anything, and employees still need a web login for consent and their own data. The friction comes from the server throwing away the employee identity in the install token (`devices/pairing.py:100-121`); E0 fixes that, and E1b (SSO) is the longer-term answer.

---

## 6. P0: broken or misleading today (~2 days)

- [ ] **X1** Confirm dialog drops the clicked button (`static/js/app.js:170`): use `form.requestSubmit(submitter)`. Breaks single-row audit Delete.
- [ ] **X2 / A2** One time zone rule: org time zone everywhere, picker at org creation (browser default), remove hardcoded IST / `Asia/Kolkata`.
- [ ] **SA1** Add Admin copy says "link to choose a password"; the email has a code.
- [ ] **A6** Same wrong copy on New person; catch `ValueError` from `open_invitation` (race → form error, not 500).
- [ ] **A15** "Resend link" always fails: `open_setup_window` must reuse the employee's own open window.
- [ ] **A17** Token page re-posts on refresh and filters return 405: post/redirect/get, show token once from session.
- [ ] **A18** Revoking one PC expires every pairing request in the org (`devices/services.py:146-148`): limit to that employee.
- [ ] **A22** Employee "Monitoring on" pill shows the org policy, not the employee's state.
- [ ] **A23** "Needs attention" counts pending invitations wrongly; split out "activated, never signed in".
- [ ] **M1** Manager "Profile" button is a 403: show a read-only profile panel.
- [ ] **M2** Screenshots nav for Managers: hide when not allowed or explain; fix default `managers_can_view` when policy never saved.
- [ ] **E3** Misleading employee copy: "Monitoring starts in the background", "Admin Approval Required" → "Your approval needed", tick step 4 when connected.

## 7. Decisions to take to the product owner 🔒

- [ ] **E0** Personal installer identifies the employee; drop the separate "Approve this PC?" step (reverses the password-to-approve decision in `employee-pairing-plan.md`).
- [ ] **A13 / E7** One "Set up monitoring" Admin action and one combined employee consent screen.
- [ ] **A14 / E8** Consent model: standing consent with pause/withdraw instead of 8-hour expiry.
- [ ] **E2** Monitoring notice text (open in the PRD).
- [ ] **A3** Screenshot presets (Light 30 min / 30 days, Standard 10 min / 90 days) — retention is open in TAD 13.
- [ ] **A25** Whether gallery thumbnails count as audited "views".
- [ ] **M7** Whether Managers/Admins see window titles in the live view (show app name only until decided).
- [ ] **E9** Whether employees see who viewed their screenshots (until then, fix the Audits page text).
- [ ] **E6** Code-sign the installer.
- [ ] **E1b** SSO with Microsoft/Google (and MFA).
- [ ] **SA12** Transfers: wire up or delete.
- [ ] **M6** Weekly team digest email content.

## 8. P1: onboarding sprint and friction

**Onboarding sprint first:** A1, SA2, A7, A16, X6, E1.

Cross-cutting
- [ ] **X3** Human-readable audit text, drop empty IP column, Organization filter for Super Admin.
- [ ] **X4** Branded 403/404 pages with "Go to your dashboard".
- [ ] **X5** Explain system sign-outs on `/login/`.
- [ ] **X6** Notifications: email + in-app bell (PC ready, request waiting, employee approved, invite accepted, agent offline > 24 h).
- [ ] **X7** One form style (`includes/_form_fields.html`) for every `form.as_p` page.
- [ ] **X8** One confirmation modal everywhere; say what revokes/resets break.
- [ ] **X9** Terminology pass; remove developer text from user messages.
- [ ] **X10** Schedule `build_summaries` and `cleanup_screenshots`; "data last updated" on dashboards.

Super Admin
- [ ] **SA2** One-step "New customer" form.
- [ ] **SA3** Stay in context after create/resend/cancel.
- [ ] **SA4** Edit/Delete Admins on org detail; "New Admin" on the Admins list.
- [ ] **SA5** Clickable platform dashboard; "Organizations needing attention".
- [ ] **SA6** Rename organization in the UI (audited).
- [ ] **SA7** Notify Admins on org deactivate/reactivate and own-account changes.
- [ ] **SA8** Invitation health ("invited 3 days ago"), inline resend, code expiry.

Admin
- [ ] **A1** Getting Started checklist; fix empty-dashboard copy.
- [ ] **A4** Move "Monitoring duration after approval" to Monitoring settings.
- [ ] **A7** Bulk invite (paste / CSV) with preview.
- [ ] **A8** Team on the person form; "Add to team".
- [ ] **A9** Change role Employee ↔ Manager (audited).
- [ ] **A10** Rename/delete departments and teams; member counts.
- [ ] **A11** Explicit device side effects; Activate should not revoke when there is nothing to revoke.
- [ ] **A16** Per-employee setup windows bound to the install token (parallel onboarding, privacy fix).
- [ ] **A19** Deployment as the single setup surface; fix "Next:" text.
- [ ] **A20** Notify Admin when a PC is ready; weekly setup summary.
- [ ] **A24** Employees in the nav.
- [ ] **A26** Rules: Delete button, team-level rule from Unclassified, bulk classify.

Manager
- [ ] **M3** Live team roster as landing page.
- [ ] **M4** Helpful "not in a team yet" empty state; notify Admin.
- [ ] **M5** Context-aware breadcrumbs; same quick ranges everywhere.

Employee (web)
- [ ] **E1** One-click activation (code in link); "Activate your account" on login; reset tells pending accounts to use the invite.
- [ ] **E4** Show only the employee's own PC ("Your PC DESKTOP-ABC12 is ready") — with A16.
- [ ] **E5** Installer doesn't depend on the file name for the token.
- [ ] **E10** Explain revokes/deactivations on the card.

Employee (desktop agent, `agent/winagent/`, review with `agent-reviewer`)
- [ ] **E12** Tray from the moment of install, incl. "waiting for approval"; "Open dashboard".
- [ ] **E13** Status-coloured icon, plain labels; "Connected" follows the heartbeat.
- [ ] **E14** Tray menu: Open dashboard · What is collected · Pause (🔒) · About · Quit.

## 9. P2: polish

- [ ] **X11** ⌘K command palette and global search.
- [ ] **X12** Mobile (375 px) and accessibility pass.
- [ ] **SA9** Confirm for Activate with consequences.
- [ ] **SA10** Audit-deletion safety: require a filter, show count + orgs, record filters, fix "UTC" label.
- [ ] **SA11** Invite another Super Admin from the UI (re-enter password).
- [ ] **A5** Exclusions in the nav; confirm on Remove.
- [ ] **A12** Remove person and re-invite an ended membership.
- [ ] **A21** Per-person setup progress bar.
- [ ] **A27** Saved date ranges; "This week".
- [ ] **A28** Tooltips explaining "Productive share" and "Activity".
- [ ] **E11** "What's running" panel with troubleshoot link.
- [ ] **E15** Revoked agent stops retrying forever.
- [ ] **E16** Name the uninstall path.

## 10. Continue the flow review

- [ ] Keep going through [user-flows.md](user-flows.md) section by section (3.1 Activation is done; next 3.2 Login onward) and keep the P0/P1 lists in [user-flow-improvements.md](user-flow-improvements.md) and this file in step.
