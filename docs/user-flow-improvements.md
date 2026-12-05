# User flow improvements

> A UX review of every flow in [user-flows.md](user-flows.md). The goal is a frictionless self-serve SaaS: a new customer gets from sign-up to its first monitored employee in one sitting, and each persona always knows what is happening and what to do next.
>
> Written 2026-12-05, from reading the code. Nothing was run.

## How to read this

- **P0:** broken or misleading today. Fix before anyone outside the team uses the product.
- **P1:** the biggest friction. These items decide whether onboarding works without a support call.
- **P2:** polish that makes the product feel finished.
- **🔒 Needs decision:** changes product policy, privacy or consent, or depends on an open item in TAD section 13 or `docs/open-decisions.md`. The project rules (`CLAUDE.md`, `.claude/rules/project-scope-and-architecture.md`) say these need explicit approval before they are built. They are proposals, not instructions.
- **Effort:** S is under a day, M is 1–3 days, L is more.

Every proposal keeps the non-negotiables:
- no keystroke, clipboard, webcam, microphone or continuous screen capture;
- the server decides organization ownership;
- sensitive actions are audited;
- the employee's password stays required to approve a PC (decided in `docs/employee-pairing-plan.md`).

---

## 0. Design principles for this product

1. **One next step, always visible.** Every persona's home page answers "what do I do now?" with a single primary button. Empty states are onboarding, not dead ends.
2. **Push, don't poll.** When the next step belongs to someone else, that person is notified by email and in the app. Nobody has to come back and check.
3. **Ask once, explain once.** Consent, settings and approvals are asked for at the moment they matter, with a plain-language reason. They are not repeated every few hours.
4. **Transparency is a feature.** The monitored person sees exactly what is collected, when, and who can see it. That builds trust, and it is what makes customers comfortable buying.
5. **Same words everywhere.** One name per concept, human-readable audit text, and one time zone rule.
6. **Recoverable by default.** Destructive actions say what they will break, and recovery never needs the CLI or the Super Admin.

---

## 1. Cross-cutting improvements (all personas)

| # | Pri | Improvement | Why | Effort |
|---|---|---|---|---|
| X1 | P0 | **Fix the confirm dialog so it keeps the clicked button.** Call `form.requestSubmit(submitter)` in `static/js/app.js:170` and store the submitter when the dialog opens. | Single-row audit Delete is broken today, and so is every `data-confirm` form that relies on a named submit button. | S |
| X2 | P0 | **One time zone rule.** Every page shows times in the organization's time zone, not a hardcoded IST. Ask for the time zone when the organization is created, with a picker instead of free text, defaulting to the browser's zone. Remove the hardcoded "IST" and `Asia/Kolkata` from templates. | The policy defaults to UTC while reports say IST, so the default 09:00–18:00 actually means 14:30–23:30 IST, labelled as IST. | M |
| X3 | P1 | **Human-readable audit text.** Map each action code to a sentence ("Priya invited Raj as Employee"). Drop the always-empty IP column. Give the Super Admin an Organization filter. | Raw codes such as `membership.invited` appear on four pages. | S |
| X4 | P1 | **Branded 403 and 404 pages.** Say why access was refused and give a "Go to your dashboard" button. | Today they are Django's plain pages. The Manager "Profile" button lands on one. | S |
| X5 | P1 | **Explain system sign-outs.** Pass a reason to `/login/` ("Your organization was deactivated", "Your access ended", "You signed out"). | Today the user is silently dropped at login. | S |
| X6 | P1 | **Notification layer: email plus an in-app bell.** Notify for "PC ready to start", "Monitoring request waiting for you", "Employee approved", "Invitation accepted", "Agent offline more than 24 h". | This removes every handoff where someone has to notice something. It is the biggest single cut to time-to-value. The `notifications` app is already in the TAD app list. | M |
| X7 | P1 | **One form style.** Move every `form.as_p` page (organization, Admin, department, team, person, monitoring, screenshot and exclusion forms) to `includes/_form_fields.html` with help text under each field. | Half the forms look unfinished next to the styled ones. | S |
| X8 | P1 | **One confirmation pattern.** Use the app modal everywhere, including screenshot delete and exclusion Remove. Confirm every action that revokes devices or resets setup, and say what it breaks. | Activate (which revokes PCs) has no confirm today, and Deactivate's confirm hides the side effect. | S |
| X9 | P1 | **A terminology pass.** Use "People" in the nav, breadcrumbs and buttons. Use "Classification rules" or "Rules", not both. Show "WinAgent" with a one-line explanation the first time an employee sees it. Remove developer text from user messages ("AGENT_BASE_URL", "build.ps1 and ISCC", "The server terminal shows the reason"). | Today the same thing has different names on different pages, and some messages are written for developers. | S |
| X10 | P1 | **Operations run themselves.** Schedule `build_summaries` and `cleanup_screenshots` as part of the deployment. Show "Data last updated N min ago" on dashboards, and a warning to the Super Admin if summaries are stale. | Dashboards and the Unclassified list are empty without a CLI job. Screenshot retention is promised but not enforced. | M |
| X11 | P2 | **Command palette (⌘K) and global search** for people, teams and pages. | The Admin's nav has 11 items, and the employee monitoring index is not in the nav at all. | M |
| X12 | P2 | **Mobile and accessibility pass.** Test the dashboards at 375 px, keyboard-only use, and focus order in the HTMX live regions. | Managers check dashboards on their phones. | M |

---

## 2. Super Admin

### North star
> Create the organization and invite its first Admin in **one form, one click**, then land on that organization with its status visible.

| # | Pri | Improvement | Effort |
|---|---|---|---|
| SA1 | P0 | **Fix the wrong copy** on Add Admin: it says "a link to choose a password", but the email has an 8-digit code. | S |
| SA2 | P1 | **One-step "New customer" form:** organization name, time zone, first Admin's email and name, then Create. The Admin is invited in the same transaction, and the Super Admin lands on the new organization's detail page. Today this takes 5 actions on 4 screens, and the result lands on lists. | M |
| SA3 | P1 | **Stay in context after actions.** Create Admin, Resend and Cancel return to where the user was (the organization detail or the Admins list), not the Add Admin page or the organization list. | S |
| SA4 | P1 | **All actions in one place.** The organization detail page gets Edit and Delete for Admins, and the Admins list gets "New Admin" with an organization picker. | S |
| SA5 | P1 | **Make the platform dashboard clickable:** organization names link to their detail page, and the Employees and Agents tiles open filtered lists. Replace the duplicate read-only Admins table with an "Organizations needing attention" list: no active Admin, invitation pending for more than 3 days, agents offline, summaries stale. | S |
| SA6 | P1 | **Rename an organization in the UI** (audited) instead of through `/admin/`. | S |
| SA7 | P1 | **Notify affected Admins** when their organization is deactivated or reactivated, or when their own account is edited or deactivated. | S |
| SA8 | P1 | **Show invitation health:** "Invited 3 days ago, not activated". Offer Resend inline, and show the code expiry. | S |
| SA9 | P2 | **Add a confirm for Activate**, with what happens: "Its people can sign in again. Devices must reconnect." | S |
| SA10 | P2 | **Audit-deletion safety:** require a filter before "delete all matching", and show the count plus the organizations affected in the confirm. Record the filters in `AuditDeletion`. Fix the "UTC" label on Deletion history. | S |
| SA11 | P2 | **Invite another Super Admin from the UI**, behind re-entering the password. | M |
| SA12 | 🔒 | **Transfers:** either wire up the existing `accounts/transfers.py` flow (it needs a verify page, an Admin role-assignment screen and the missing `transfer_verify` URL) or delete the code. Decide whether transfers are in scope. | M |

---

## 3. Admin

### North star
> **"Monitoring live in 10 minutes."** After activating, the Admin sees a 4-step Getting Started checklist: confirm the hours, invite people, choose screenshots (optional), install the agent. Inviting an employee *is* setting up their monitoring. The Admin's next touch is a notification that says "Raj's PC is active".

### 3.1 First run and policy

| # | Pri | Improvement | Effort |
|---|---|---|---|
| A1 | P1 | **Getting Started checklist** on the organization dashboard until it is complete: ① confirm the time zone and hours, ② invite people, ③ screenshots (on or off), ④ install on the first PC, ⑤ the first data arrives. Each step has one button, and the checklist can be dismissed. Fix the empty dashboard that says "All systems are running smoothly" for a brand-new organization. | M |
| A2 | P0 | **Correct the time zone (see X2).** The first-run step ① pre-fills the browser's zone and shows the hours in plain words: "Mon–Fri, 9:00–18:00 India Standard Time". | S |
| A3 | P1 | **Make screenshots an explicit choice with presets.** Show three buttons that each fill in all three values, while the Admin still makes an explicit choice (the policy of "no silent defaults" stays): *Off* · *Light* (every 30 min, kept 30 days) · *Standard* (every 10 min, kept 90 days). Each preset writes the values visibly into the form, and Save is still required. Blur stays labelled "not applied by the current agent" until the agent supports it. 🔒 The preset values need product approval (screenshot retention is an open TAD 13 item). | S |
| A4 | P1 | **Move "Monitoring duration after approval"** from Screenshot settings to Monitoring settings. It controls all monitoring. | S |
| A5 | P2 | **Put Exclusions in the nav** (or as a tab on Screenshot settings), with a confirm on Remove. | S |

### 3.2 People and teams

| # | Pri | Improvement | Effort |
|---|---|---|---|
| A6 | P0 | **Fix the New person copy** (it says "link to choose a password"; the email has a code). Catch the `ValueError` from `open_invitation` so a race returns a form error instead of a 500. | S |
| A7 | P1 | **Bulk invite:** paste emails or upload a CSV (email, name, role, team, department), preview the rows with their errors, then Invite all. Add a "Set up monitoring after they activate" checkbox (see A13). | M |
| A8 | P1 | **Team on the person form**, and "Add to team" on the person page. Today the only way to place someone in a team is the Teams multi-select. | S |
| A9 | P1 | **Change role** (Employee ↔ Manager) on the person page. The change is audited, and devices are revoked when someone leaves the Employee role. | M |
| A10 | P1 | **Rename and delete departments and teams.** Deleting asks where the members should go. Show member and manager counts on the Teams list. | M |
| A11 | P1 | **Make the device side effects explicit:** "Deactivating Raj signs him out and disconnects 1 PC. He will need to set up again." **Activate should not revoke devices** when there is nothing to revoke (it currently always calls `revoke_devices_for`). | S |
| A12 | P2 | **Remove person and re-invite:** wire up `remove_person`, and let New person re-invite an email whose membership ended (`open_invitation` already supports this, but the form blocks it). | M |

### 3.3 Getting PCs monitored (the critical flow)

| # | Pri | Improvement | Effort |
|---|---|---|---|
| A13 | P1 🔒 | **Collapse "Send setup link" and "Start monitoring" into one Admin action: "Set up monitoring".** The Admin's monitoring request is created up front. The employee then sees one combined screen: notice → install → approve this PC (with password) → monitoring starts. This removes one Admin step and one handoff. The employee still consents explicitly, on the same screen as the PC approval. Needs approval because it changes the consent sequence in `devices/start.py`. | M |
| A14 | P1 🔒 | **Replace the 8-hour consent expiry with a standing consent** that lasts until revoked, or until the monitoring policy changes in a way the employee must see again (a policy-version bump). Monitoring then follows the scheduled hours automatically, and the employee can pause or withdraw from their dashboard. Today keeping one person monitored for a week takes 10 extra Admin and employee actions. This is a product, legal and privacy decision: decide the consent model before changing it. If the expiry stays, at least let the employee renew on their own without a new Admin request, and email both people before it expires. | M |
| A15 | P0 | **Fix "Resend link":** `open_setup_window` should reuse or extend the employee's own open window instead of failing with "another setup is open". | S |
| A16 | P1 | **Per-employee setup windows instead of one per organization.** The install token already identifies the employee who downloaded the installer. Bind each pairing request to that token, so the "Approve this PC?" card shows only *that employee's* PC. This removes the "Another employee is connecting" block, makes onboarding parallel (20 people at once instead of one at a time), and closes the "employee sees every pending PC in the org" privacy gap. IT installs that use the organization token keep the hostname list, but only during a window the Admin opened for that person. | L |
| A17 | P0 | **The token page must not be re-postable.** After "Make a new token", redirect to a GET page (post/redirect/get) and show the token once from the session. Today the filters return 405, and a refresh silently replaces the token. | S |
| A18 | P0 | **Revoking one PC should expire only that employee's pairing requests**, not every request in the organization (`devices/services.py:146-148`). | S |
| A19 | P1 | **Make Deployment the single setup surface,** with one primary action per row: Invite pending → Send reminder · Not installed → Send setup link · Ready → (automatic with A13) · Monitoring active → ✓. Give the person page's setup card the same actions and link it to Deployment. Fix its "Next:" text, which today is a past-tense step label. | S |
| A20 | P1 | **Admin notification when a PC is ready** or an employee approves (X6), and a weekly email summary of the setup state ("3 of 12 PCs not connected"). | S |
| A21 | P2 | **Count setup progress per person.** Show "8 of 12 people have monitoring active" with a progress bar. Today a step only counts as done when everyone has finished it. | S |

### 3.4 Daily review

| # | Pri | Improvement | Effort |
|---|---|---|---|
| A22 | P0 | **The employee "Monitoring on" pill must show the employee's own state** (Active, Paused, Waiting for employee, Not set up), not the organization policy. | S |
| A23 | P0 | **Fix the "Needs attention" counts.** "Invitation pending" should count `is_active=False` pending memberships, and "activated, never signed in" should be a separate item. | S |
| A24 | P1 | **Put Employees in the nav** (`/dashboard/employees/`). The Deployment row links go to the person page, where the actions are, with the monitoring page one click away. | S |
| A25 | P1 | **Screenshot gallery thumbnails** should come from a small thumbnail view that is not counted as a "view", or the gallery should be audited once as "viewed gallery page". Today 24 thumbnails write 24 audit rows and download 24 full images. 🔒 Whether a thumbnail counts as a view is an audit-policy decision. | M |
| A26 | P1 | **Rules:** add a Delete button (the URL exists), and let Unclassified create a team-level rule. Add a bulk classify ("Mark these 12 as Productive"). | S |
| A27 | P2 | **Saved ranges:** keep the last date range per user. Add a "This week" preset. | S |
| A28 | P2 | **Explain the numbers** with a tooltip on "Productive share" and "Activity" that shows how they are calculated. | S |

---

## 4. Manager

### North star
> The Manager opens the app and sees **their team right now**: who is active, who is offline, today's focus, and anything unusual. Every link they can see works, and anything they cannot do is explained.

| # | Pri | Improvement | Effort |
|---|---|---|---|
| M1 | P0 | **Remove or fix the "Profile" button** on the employee page. It is a 403 for Managers today. Show a read-only profile panel instead. | S |
| M2 | P0 | **Show the Screenshots nav item only when the Manager is allowed.** If it is shown but not allowed, say "Your organization has not given Managers access to screenshots." Fix the bug where Managers cannot view when the organization never saved Screenshot settings, although "Managers can view" defaults to on. | S |
| M3 | P1 | **A team roster as the landing page:** each employee with a live state (Active, Idle, Offline, Paused, Not set up), the app now in use (no window titles, see M7), today's active time and productive share. Clicking a row opens the employee. | M |
| M4 | P1 | **A helpful empty state:** "You're not in a team yet. Ask {Admin name} to add you." Notify the Admin (X6) the first time a Manager signs in with no teams. | S |
| M5 | P1 | **Context-aware breadcrumbs:** Dashboard / {Team} / {Employee} when the employee page was opened from a team. Use the same quick ranges (Today, 7 days, 30 days) on every dashboard. | S |
| M6 | P2 | **Weekly team digest email:** totals, trends, and agents offline. 🔒 Notifications and reports are P1 or roadmap scope, so confirm the content against the privacy rules. | M |
| M7 | 🔒 | **Window titles in the live view.** The heartbeat's `focus_title` is shown to Admins and Managers, although ingestion deliberately drops titles because they can hold mail subjects and document names. Decide whether Managers should see titles at all (TAD 13 lists window titles as open). Until then, show only the application name. | S |

---

## 5. Employee (web and desktop)

### North star
> The employee clicks the invitation, sets a password, reads a **one-page plain-language notice** of what is collected, runs the installer, and approves *their* PC with their password. Monitoring follows the agreed hours from then on. The employee can always see their status, what is collected and who looked at it, and is never asked to do the same thing twice.

### 5.1 Onboarding

| # | Pri | Improvement | Effort |
|---|---|---|---|
| E0 | P1 🔒 | **Let the personal installer identify the employee, and drop the separate "Approve this PC?" step.** The installer downloaded from `/dashboard/me/` already carries an install token issued to that signed-in employee, but `organization_for_token` (`devices/pairing.py:100-121`) only resolves it to the *organization* and throws the identity away. That is why a second, password-protected approval is needed. Resolve the token to the employee who downloaded it, make it single-use and short-lived, and pair the PC to that employee directly. Consent is given on the download page (notice plus checkbox, E2), and the employee sees "DESKTOP-ABC12 connected · Disconnect" afterwards. Needs approval: it reverses the "password required to approve" decision in `docs/employee-pairing-plan.md`. The org-token IT install path keeps the approval step. | M |
| E1 | P1 | **Activation in one click from the email:** put the code in the link (it already carries a signed ID), so the page asks only for a password. Keep the manual code field as a fallback. Add "Activate your account" to the login page, and make password reset tell pending accounts to use their invitation instead. | S |
| E2 | P1 🔒 | **Monitoring notice page** (`/dashboard/me/notice/`), shown before the download and always reachable from the nav. It covers what is collected (apps, websites, active and idle time, screenshots yes or no and how often), what is **never** collected, the monitoring days and hours, who can see the data (and whether that includes screenshots), how long data is kept, and how to pause or withdraw. All of it comes from the live policy. The setup email already refers to this notice, and the PRD lists the notice text as an open decision. | M |
| E3 | P0 | **Correct the misleading copy:** the toast after approving says "Monitoring starts in the background" (it does not). Change "Admin Approval Required" to "Your approval needed". Tick step 4 "PC connected" when the PC is connected. | S |
| E1b | P2 🔒 | **Sign in with Microsoft or Google (SSO)** instead of codes and passwords. The invitation becomes "Sign in with your work account", with no code, no password and no reset flow. On PCs joined to Entra ID or Active Directory, the agent can *suggest* the employee from the signed-in UPN during an IT install, but the server confirms the match against a verified sign-in, never the agent's claim alone. SSO and MFA are open decisions. | L |
| E4 | P1 | **Show only the employee's own PC** in "Approve this PC?", matched by their install token (A16). Say "Your PC **DESKTOP-ABC12** is ready", so nobody has to guess their hostname. | (with A16) |
| E5 | P1 | **Make the installer resilient:** don't depend on the file name for the token. Embed it in a small sidecar or a signed download URL, or fall back to a pairing step where the dashboard shows the PC to approve. If the token is missing, show a plain message: "Download the installer again from your dashboard." | M |
| E6 | P1 🔒 | **Code-sign the installer** (an open item in TAD 13 and the pairing plan) and add a one-screen "Installing WinAgent… done ✓" finish, so the employee knows it worked even before the browser opens. | M |
| E7 | P1 | **One combined consent** when the Admin's request is already waiting (A13): approving the PC and starting monitoring happen on the same screen, with one password entry. | (with A13) |

### 5.2 Ongoing use

| # | Pri | Improvement | Effort |
|---|---|---|---|
| E8 | P1 🔒 | **Standing consent with self-service pause and withdraw** (A14). The dashboard shows "Monitoring: on during Mon–Fri 9–18 · Pause for 15 min · Withdraw consent". Pause and withdraw notify the Admin. If the 8-hour expiry stays, let the employee renew on their own and email them before it ends. | M |
| E9 | P1 | **"My data" transparency:** the Audits page shows who viewed or downloaded the employee's screenshots and dashboard, and Admin actions on their account, as sentences, defaulting to the last 30 days. The current page text promises this but the code excludes it. 🔒 Showing screenshot views to employees is a privacy and policy decision. Until it is decided, fix the page text so it matches what is shown. | M |
| E10 | P1 | **Explain disruptions:** after a revoke or deactivation, the card says "Your Admin disconnected this PC on 3 Dec. If this is unexpected, contact {Admin}." | S |
| E11 | P2 | **"What's running" panel** on the dashboard: the agent version, last upload, and the current state in plain words, with a "Troubleshoot" link (restart the agent, reinstall). | S |

### 5.3 Desktop agent (tray)

> The agent code is in `agent/winagent/`. Agent changes go through the `agent-reviewer` agent. These are proposals for the next agent version.

| # | Pri | Improvement | Effort |
|---|---|---|---|
| E12 | P1 | **Show the tray from the moment of install,** including while it waits for pairing ("Waiting for you to approve this PC in your browser"). Add a menu item to open the dashboard. Today there is no icon at the very step where the employee most needs feedback. | S |
| E13 | P1 | **Status-coloured icon:** green when active, grey when paused or outside hours, amber when it needs action, red on error. Use plain-language labels: "Re-registration required" becomes "Disconnected by your Admin". "Connected" should follow the heartbeat, not the first event upload. | S |
| E14 | P1 | **Tray menu:** Open dashboard · What is collected (the notice) · Pause (🔒 with E8) · About and version · Quit. | S |
| E15 | P2 | **Stop the endless retries after a revoke:** a revoked agent stops retrying, says "This PC was disconnected. Reinstall from your dashboard to reconnect", and stops opening the browser. | S |
| E16 | P2 | **Name the uninstall path** in the tray About and on the dashboard ("Settings → Apps → WinAgent"). | S |

---

## 6. What this buys: target metrics

| Journey | Today | Target | Main changes |
|---|---|---|---|
| Super Admin: new customer ready | 5 actions, 4 screens | **1 form, 1 action** | SA2, SA3 |
| Admin: first login to a correct policy | Time zone wrong by default, no guidance | **Checklist step ①, about 30 s** | A1, A2, X2 |
| Admin: invite to monitoring active | about 5 actions, 2 handoffs, no notifications | **2 actions** (invite with "set up monitoring" ticked), notified when live | A7, A13, A20, X6 |
| Employee: invite email to monitoring active | about 6 actions, 2 web visits plus a return trip | **3 actions** (activate, run the installer, approve with password and consent); **2 with E0** (activate, then consent and run the installer) | E0, E1, E2, E7, A13 |
| Keeping one person monitored for a week | 10 extra actions | **0** | A14 / E8 🔒 |
| Onboarding 20 people | Sequential, up to 30 min each | **Parallel** | A16 |

### Suggested order

1. **P0 sweep, about 2 days:** X1, X2, SA1, A6, A15, A17, A18, A22, A23, M1, M2, E3. These are broken or misleading today.
2. **Decisions to take to the product owner:** A13 (combined start), A14/E8 (consent model), E2 (notice text), A3 (screenshot presets), A25 (how thumbnails are audited), M7 (window titles), E9 (showing screenshot views to employees), E6 (code signing).
3. **Onboarding sprint:** A1 checklist, SA2 one-step customer, A7 bulk invite, A16 per-employee pairing, X6 notifications, E1 one-click activation.
4. **Polish:** the remaining P1 and P2 items.
