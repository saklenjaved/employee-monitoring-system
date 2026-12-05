# User flows by persona

> How each of the four personas actually moves through the product today, traced from the code on 2026-12-05 (`monitoring-platform/` and `agent/winagent/`, branch `feature/explore`). Nothing was run; every step comes from views, templates, services and the installer script. Paths are relative to `monitoring-platform/` unless they start with `agent/` or `docs/`. (Before 2026-12-05 the agent folders `winagent/` and `installer/` were at the repo root; read any older `winagent/` or `installer/` path as `agent/winagent/` or `agent/installer/`.)
>
> The companion document [user-flow-improvements.md](user-flow-improvements.md) lists the UX improvements for each flow.

## Contents

1. [Personas at a glance](#1-personas-at-a-glance)
2. [The end-to-end journey (all personas)](#2-the-end-to-end-journey-all-personas)
3. [Shared flows: sign-in and account](#3-shared-flows-sign-in-and-account)
4. [Super Admin](#4-super-admin)
5. [Admin](#5-admin)
6. [Manager](#6-manager)
7. [Employee (web and desktop)](#7-employee-web-and-desktop)
8. [Flow metrics today](#8-flow-metrics-today)

---

## 1. Personas at a glance

| | Super Admin | Admin | Manager | Employee |
|---|---|---|---|---|
| Who | Platform operator | A customer organization's administrator | Team lead in a customer organization | The person being monitored |
| How they get an account | CLI only (`createsuperuser` or `create_initial_superadmin`) | Invited by the Super Admin | Invited by an Admin | Invited by an Admin |
| Lands on | `/dashboard/platform/` | `/dashboard/organization/` | `/dashboard/teams/` | `/dashboard/me/` |
| Sidebar | Dashboard · Organizations · Admins · Audit logs | Dashboard · People · Teams · Departments · Screenshots · Rules · Unclassified · Deployment · Monitoring settings · Screenshot settings · Audit logs | Dashboard · Screenshots | Dashboard · Attendance · Audits |
| Sees monitoring data | No, counts only (by design) | The whole organization | Only employees in their teams | Their own usage only, never screenshots |
| Main job | Onboard tenants and their Admins | Set up people, PCs and policy, then review activity | Review team activity | Install the agent, consent, see own data |

The landing pages come from `HOME_BY_ROLE` (`analytics/dashboards.py:59-64`). The sidebar is in `templates/base.html` and is cosmetic only. Real access is enforced by `access_control/permissions.py: role_required` and the scoped querysets in `workforce/services.py`.

---

## 2. The end-to-end journey (all personas)

This is what has to happen before a first employee shows up on a dashboard. It crosses four people and three systems: the web app, email and the Windows PC.

```mermaid
sequenceDiagram
    autonumber
    actor SA as Super Admin
    actor AD as Admin
    actor EM as Employee
    participant PC as Employee PC (WinAgent)
    participant OPS as Ops / CLI

    OPS->>SA: createsuperuser / create_initial_superadmin
    SA->>SA: Create organization (lands on list)
    SA->>SA: View org → Add Admin
    SA-->>AD: Email: 8-digit code + /activate/ link
    AD->>AD: /activate/ (code + password) → org dashboard (empty)
    AD->>AD: (fix time zone: default UTC) /monitoring/settings/
    AD->>AD: People → New person
    AD-->>EM: Email: 8-digit code + /activate/ link
    EM->>EM: /activate/ → /dashboard/me/
    EM->>EM: Tick consent → Download WinAgentSetup-<token>.exe
    EM->>PC: Run installer (unsigned, no wizard)
    PC->>PC: Pairing request, poll every 15 s (no tray icon yet)
    EM->>EM: Dashboard: "Approve this PC?" + password
    PC->>PC: Gets credential → tray appears
    EM->>EM: Dashboard: "Waiting for Admin Approval"
    AD->>AD: Deployment or person page → Start monitoring
    EM->>EM: Dashboard: "Approve & Start Monitoring"
    PC->>PC: Heartbeat confirms start → collecting (8 h by default)
    OPS->>OPS: build_summaries must be running
    AD->>AD: Dashboards fill in
    Note over AD,EM: After 8 h the start expires.<br/>Admin must click Start again and the employee must approve again.
```

**Handoffs:** Super Admin → Admin (email), Admin → Employee (email), Employee → Admin (no notification: the Admin has to notice the PC is ready), Admin → Employee (no email: the employee has to come back to the dashboard). Both of the last two handoffs repeat every monitoring period.

---

## 3. Shared flows: sign-in and account

### 3.1 Activation (every invited Admin, Manager and Employee)

1. **Email** (`templates/accounts/activation_email.txt`). Subject: "Your Employee Monitoring activation code". It gives the organization, the role, an **8-digit code** (valid 24 h, locks after 5 wrong tries) and a link to `/activate/?invite=<signed id>`.
2. **`/activate/`** (`accounts/views.py:32-51`, `templates/accounts/activate.html`).
   - Fields: Email (pre-filled and editable), Activation code, Choose a password ("only if you are new"), Confirm password.
   - The button "Activate account" changes to "Activating…" while it submits.
   - Errors: wrong code with the tries left, expired, locked, already used, "Choose a password to finish activation", password validators, and a rate limit.
3. **Success**
   - If a password was typed and it matches the account, the person is signed in, sees the toast "Your account is active." and lands on their role's dashboard.
   - Otherwise the toast says "Sign in with your email and password." and the person is sent to `/login/`. An existing user's wrong or new password is ignored without any message.
4. **New code:** only the inviter can send one ("Send a new activation code" or "Resend invitation"). The old code stops working.

### 3.2 Login (`/login/`)

- Fields: Email and Password. A hidden Organization picker appears only when the same email and password match accounts in more than one organization. When it does, the password has to be typed again.
- Specific messages for a pending invitation, a deactivated account, ended access, and a deactivated organization (`accounts/forms.py:72-143`).
- Rate limit: 10 failures per email or 30 per IP in 15 min, then the "Too many attempts" page (HTTP 429, no wait time shown).
- **There is no link to `/activate/`** on the login page.

### 3.3 Password reset

`/password-reset/` → "Check your email" → `/password-reset/<uid>/<token>/` → "Password changed" → log in again by hand.
- The link is valid for 72 h. It sends 3 emails per address per hour and allows 10 requests per IP per hour.
- Pending (not yet activated) accounts silently get no email. The page still says "check your email".

### 3.4 Profile, password change and logout

- **`/account/`:** Email, Role and Organization are read-only. Only the full name can be edited, and a name change is audited as `user.name_changed`.
- **`/account/password/`:** the current session is kept and other sessions are signed out.
- **Log out:** a POST from the profile menu, then `/login/` with no "signed out" message.
- Being signed out by the system (organization deactivated, membership ended, user deactivated) also lands on `/login/` with no explanation.
- **Errors:** 403 and 404 are Django's plain default pages. There are no custom templates.

---

## 4. Super Admin

### 4.0 Getting the account
CLI only: `python manage.py createsuperuser`, or `create_initial_superadmin` with the `INITIAL_SUPERADMIN_*` environment variables. There is no UI to add a second Super Admin except the unlinked Django `/admin/`.

### 4.1 Platform dashboard: `/dashboard/platform/`
- "Platform overview: Counts only. Employee monitoring data is not shown here." Buttons: Manage organizations, Manage Admins.
- **Tiles:** Organizations (active/inactive), Total Admins, Active Admins, Pending invitations, Employees, Agents online. The last two are not links.
- **Organizations table:** client-side search and status chips. **Organization names do not link to their detail page.**
- **"Admins across all organizations":** a read-only copy of the Admins list.
- **Recent administrative activity:** the last 15 audit rows, shown as **raw codes** such as `membership.invited`.

### 4.2 Onboard a new customer (the main job)

| Step | Screen | What happens |
|---|---|---|
| 1 | Organizations → **New organization** (`/platform/organizations/new/`) | Name only (unstyled `form.as_p`). Then "Organization 'X' created." and a return to the **list**, not the new organization. |
| 2 | List → **View** (`/platform/organizations/<pk>/`) | Status, live figures (refresh every 30 s), Admins table. |
| 3 | **Add Admin** (`/platform/organizations/<pk>/admins/new/`) | Email and Full name. The page says the Admin "receives an email with a link to choose a password", which is wrong: the email has an 8-digit code. |
| 4 | Submit | Pending Admin plus code email, then "Admin invitation created…" and a return to the **organization list**, not the organization. |
| 5 | (If needed) **Resend invitation** | Available on three pages, but it always redirects to the Add Admin page. |

The time zone and monitoring defaults are not set here. The Admin has to find them later.

### 4.3 Manage Admins: `/platform/organizations/admins/`
- Search, Status and Organization filters, sortable columns, 25 per page.
- Row actions:
  - **Resend invitation** (pending only).
  - A kebab menu with **Edit**, **Deactivate** (confirm) or **Activate** (no confirm), and **Delete** (danger confirm).
- There is **no "New Admin" button**. Inviting only works from inside an organization.
- **Edit** (email, name) says "changes take effect at next sign-in", but the Admin is not signed out or notified.
- The organization detail page has Resend, Deactivate and Activate, but not Edit or Delete. Actions are split across two pages.

### 4.4 Organization lifecycle
- **Deactivate** (confirm modal) signs every user out on their next request and blocks login. The organization's Admins get no email. Devices are not revoked.
- **Activate:** no confirmation.
- **Rename:** only through `/admin/`. **Delete:** not possible.

### 4.5 Audit logs: `/audit/`
- Tiles: Total, Today, User activities, Security events. They count the whole log and ignore the filters.
- Filters: Search, Action (raw codes), Status, From and To. The server also supports an **Organization** filter, but **the form has no field for it**.
- **Table:** a checkbox, Date & time (IST), User and organization, Action (raw code), Description, "IP address" (always "Not recorded"), Status, and Delete.
- **Deleting entries:** Delete selected, select all matching, or a per-row Delete. Each deletion writes a permanent `AuditDeletion` row.
  - ⚠️ **The per-row Delete loses which row was clicked.** The confirm dialog calls `form.requestSubmit()` without the button (`static/js/app.js:170`), so the `single` value is never sent.
- **Deletion history:** the times are labelled "UTC" but are rendered in IST.

### 4.6 Transfers (designed, not reachable)
`accounts/transfers.py` and `workforce/lifecycle.py` hold a full transfer flow: Super Admin starts it, the person enters a code, then the destination Admin assigns a role. **No view or URL exposes it**, and the `transfer_verify` URL name it reverses does not exist.

---

## 5. Admin

### 5.1 First login
Activation (section 3.1) leads straight to the **full organization dashboard with zeros everywhere**. There is no getting-started checklist, and the status bar says "All systems are running smoothly." The only checklist is the Deployment page's 4-step "Setup progress", and it counts a step done only when *every* employee has finished it.

### 5.2 Organize the workforce

| Area | URL | What the Admin can do | What is missing |
|---|---|---|---|
| Departments | `/workforce/departments/` | List, plus a "New department" card (Name only) | Rename, delete |
| Teams | `/workforce/teams/`, `/new/`, `/<pk>/` | Name, Department, **Managers** (multi-select), **Employees** (multi-select) | Delete, member counts. **This is the only place to give a Manager their teams.** |
| People list | `/workforce/people/` | Search; filters for Role, Status and Department; New person | Bulk invite, CSV import |
| New person | `/workforce/people/new/` | Email, Full name, Role (Employee or Manager), Employee code, Department. Sends the activation email and opens the person page. | Team assignment, "set up monitoring now" option |
| Person detail | `/workforce/people/<pk>/` | Edit name, code and department; resend the code; Deactivate (confirm) or Activate (no confirm); see teams (read-only); setup card; devices with Revoke; agent status | Role change, add to team, remove person, "Send setup link" (only on Deployment) |

Both **Deactivate and Activate revoke all the person's PCs** and reset their setup (`workforce/services.py:201-214`). Neither the confirm text nor the toast says so.

### 5.3 Set policy

1. **Monitoring settings** (`/monitoring/settings/`, unstyled form):
   - Enabled, days (default Mon–Fri), start and end (09:00–18:00).
   - Sample interval 30 s, idle threshold 300 s, upload interval 60 s.
   - **Time zone: free text, default `UTC`.** Reports are all shown in IST, so the default hours mean 14:30–23:30 IST, and the dashboard labels them "IST".
2. **Screenshot settings** (`/screenshots/settings/`):
   - Capture on or off.
   - Interval, retention and blur, with **no defaults** on purpose. Capture cannot be switched on until all three are chosen. Blur is stored but the current agent cannot apply it.
   - **"Monitoring duration after the employee approves" (default 480 min).** It controls *all* monitoring, not just screenshots, but it lives on this page.
   - Managers can view (on) and Managers can download (off).
   - A per-PC table shows whether each PC has applied the settings.
3. **Exclusions** (`/screenshots/exclusions/`): exclude a team or an employee. The page is reachable only from a link in the settings text, and Remove has no confirmation.

### 5.4 Get an employee's PC monitored

There are two places to do it, the **Deployment page** and the **person page**, and they offer different actions.

| # | Who | Where | Action |
|---|---|---|---|
| 1 | Admin | Deployment → **Send setup link** (optional) | Opens a 30-minute setup window and emails the employee a sign-in link. **Only one window can be open per organization.** |
| 2 | Employee | `/dashboard/me/` | Consent → download → install → "Approve this PC?" with password (section 7.3) |
| 3 | Admin | Has to notice that the PC is ready. There is no notification. | Deployment row or person-page setup card → **Start monitoring** (confirm on Deployment, none on the person page). This creates a request that waits for the employee and lasts 24 h. |
| 4 | Employee | `/dashboard/me/` | **Approve & Start Monitoring**. The agent confirms on its next heartbeat (about a minute). |
| 5 | Every 8 h | Both | The start expires, and steps 3–4 have to be repeated. |

**The Deployment page** (`/devices/deployment/`):
- **Tiles:** employees, installed, connected, pending, monitoring active.
- **Setup progress** across the organization.
- **Installer token card:** "Make a token", shown once, for IT installs.
- **Install command card:** the command, plus downloads of `WinAgentSetup.exe` and `Deploy-WinAgent.ps1`.
- **Employees and devices table:** each row has the next step and one action.

Known breakages:
- **"Resend link" always fails.** It is shown only while that employee's window is open. `open_setup_window` has no case for "this employee already has the open window", so it hits the one-per-organization constraint and shows "Another setup is still open in your organization."
- **After "Make a new token" the filters break.** The page is rendered at a POST-only URL, so the filter GET returns 405. Refreshing re-posts and silently replaces the token that was just copied.
- **Revoking one PC expires every pending pairing request in the organization** (`devices/services.py:146-148`), so other employees' "Approve this PC?" cards disappear.

### 5.5 Day-to-day review

- **Organization dashboard** (`/dashboard/organization/`):
  - Range picker, live KPI tiles (refresh every 10 s), and a "Needs attention" panel. Its "not signed in (invitation pending)" count actually counts *activated* people who never logged in.
  - Trend chart, device donut, top apps, team performance, live activity.
  - Employees table (refreshes every 30 s), with CSV export (audited).
  - Departments, websites, screenshot activity, recent events and recent screenshots.
  - "Monitoring settings in effect" is labelled IST but shows the policy's own time zone.
- **Employee monitoring** (`/dashboard/employees/<pk>/`, not in the nav):
  - Pills, ranges, 5 KPIs.
  - Tabs: Overview with live status, Screenshots, Timeline, Attendance, Apps & Websites.
  - The **"Monitoring on" pill shows the organization's policy**, not this employee's state.
- **Screenshots** (`/screenshots/`):
  - Filters, a 24-per-page grid, and a preview dialog.
  - Detail page with Download (audited) and Delete (native `confirm()`, unlike the rest of the app).
  - Each gallery thumbnail goes through the audited full-image view, so one page of the gallery writes 24 `screenshot.viewed` rows.
- **Classification:**
  - **Rules** (`/productivity/rules/`): add a rule and change a rule's category inline. There is **no delete button**, though the URL exists.
  - **Unclassified** (`/analytics/unclassified/`): classify each item with one click, but only as an organization-wide rule. It is empty unless `build_summaries` is running.
- **Audit logs:** read-only. Raw action codes, an IP column that is always empty, IST times.

### 5.6 Off-boarding
Deactivate the person, which revokes their PCs. There is no Remove, and no transfer. A removed person cannot be re-invited, because New person rejects any email that already exists in the organization.

---

## 6. Manager

### 6.1 Getting access
Same invitation and activation as section 3.1 (the email says "with the Manager role"). **The Manager sees nothing until an Admin adds them to a team** on the Teams form. Until then the landing page says "You are not assigned to any team yet." with no next step.

### 6.2 My teams: `/dashboard/teams/`
- Quick ranges are Today and Last 7 days, plus From/To. A note says the totals lag a few minutes.
- **Table:** Team (link), Employees, Application time, Productive share, Activity. There is no online or monitoring status.

### 6.3 Team detail: `/dashboard/teams/<pk>/`
- **Header:** team name and department. Five tiles: App time, Productive share, Activity, Active, Idle.
- **Charts:** the category split and app time per day.
- **Employees table:** links to each employee page.
- **Top apps and top websites.**
- A team the Manager is not in returns 404.

### 6.4 Employee detail: `/dashboard/employees/<pk>/`
- The same page Admins see: pills, ranges (Today, 7 days, 30 days, custom), 5 KPIs.
- **Tabs:** Overview (live status every 10 s), Screenshots (if allowed), Timeline, Attendance, Apps & Websites.
- **The "Profile" button leads to a 403**, because `person_detail` is Admin-only.
- Breadcrumbs go Dashboard / Employees / Name, not back to the team.

### 6.5 Screenshots: `/screenshots/`
- **Viewing** needs a saved screenshot policy with `managers_can_view`. If the Admin never saved Screenshot settings, Managers cannot view, even though the default is "on".
- **Download** needs `managers_can_download` as well, and the Manager only sees employees in their own teams.
- The **Screenshots** link is always in the Manager's sidebar. When the Manager is not allowed, the page shows the empty state "No screenshots yet… after an employee PC with screenshots turned on uploads them". It does not say "you don't have permission".

---

## 7. Employee (web and desktop)

### 7.1 Activation
Same as section 3.1. The person lands on `/dashboard/me/`.

### 7.2 Home: `/dashboard/me/`
- "Hello, {name}", the date (hardcoded Asia/Kolkata), an Account card, and the **PC connection card**. The card polls every 4 s while setup is in progress and every 20 s otherwise.
- **"My usage":** five tiles, category split, app time per day, applications, websites.
- Other pages:
  - **Attendance** (`/dashboard/me/attendance/`): first and last activity per day.
  - **Audits** (`/dashboard/me/audits/`): only the employee's own actions, shown as raw codes. The page text says admin actions and screenshot actions are included, but the code excludes them.

### 7.3 Connect the PC

| # | Where | What the employee sees | Notes |
|---|---|---|---|
| 1 | PC card: **Not connected** | 4-step stepper (Download, Install, Approve, Connected), "Install WinAgent on this PC?", the checkbox "I agree to install WinAgent on this PC", and **Download WinAgent setup** | Blocked with "Another employee is connecting a PC right now" if anyone else's window is open |
| 2 | Browser download | `WinAgentSetup-<token>.exe`. **The install token is in the file name.** | Renaming the file breaks setup |
| 3 | Run the installer | No wizard, unsigned (SmartScreen warning likely). Installs per user, enables autostart, starts the agent hidden, and opens `/dashboard/me/` | Errors are CLI-style: "needs /ORGTOKEN=… from your administrator" |
| 4 | PC | The agent sends a pairing request and polls every 15 s. **No tray icon yet.** | The tray appears only after pairing |
| 5 | PC card: **Approve this PC?** | Lists **every pending PC in the organization** by hostname, a password field and **Approve this PC** | The employee has to recognize their own hostname |
| 6 | Toast | "{PC} is connected. Monitoring starts on it in the background." | Not true: monitoring still needs the Admin and the employee |
| 7 | PC card: **Connecting**, then **Waiting for Admin Approval** | Steps 1–3 ticked, step 4 "PC connected" still current, plus a sync line | The tray says "Waiting for start from the dashboard" |

### 7.4 Consent and monitoring
1. The Admin clicks Start, and an amber banner appears: "Approve monitoring to start." The card pill says **"Admin Approval Required"**, although it is the *employee* who has to approve.
2. **Approve & Start Monitoring** (no password) → "Starting" → "Monitoring Active" once the agent confirms.
3. **Other states:**
   - Paused: outside monitoring hours or a remote session.
   - PC offline: not seen for 15 min.
   - Error: "Ask your administrator to start monitoring again."
4. **After 8 h** the start expires and the card goes back to "Waiting for Admin Approval". The employee cannot restart monitoring alone.

### 7.5 Desktop (tray)
- A plain blue circle, with the tooltip "Workplace monitoring agent".
- **Menu:** a disabled status line ("<state> | Connected/Not connected") and **Quit agent**. There is no status window and no "Open dashboard".
- "Connected" needs a successful event upload, so a PC that is waiting for a start shows "Not connected" even though its heartbeats succeed.
- Some labels are jargon: "Re-registration required", "Session type not supported", "Monitoring paused by policy".
- Uninstall is through Windows Settings → Apps. Nothing in the product says so.

### 7.6 When things change
- **The Admin revokes the PC:**
  - The card silently goes back to "Not connected".
  - The agent wipes its credential, opens the dashboard and retries pairing. Its old token was cleared, so it retries every 10 min forever.
- **Deactivated:** signed out on the next request, then "Your account has been deactivated…" at login.
- **Reactivated:** every PC was revoked, so the employee has to do a full reinstall, approval and consent again.

### 7.7 What the employee is told about monitoring
- **Told:** the install line "never what you type", the paused text, the tray state.
- **Not told:**
  - the monitoring days and hours;
  - whether screenshots are on, how often they are taken and how long they are kept;
  - who can view their screenshots;
  - that websites are tracked;
  - how long a consent lasts.
- The setup email refers to "your organization's monitoring notice". **No such page exists.**

---

## 8. Flow metrics today

Counted from the flows above. "Actions" means deliberate clicks or submits, not page loads.

| Journey | Actions | Screens | Handoffs | Waits with no notification |
|---|---|---|---|---|
| Super Admin: new organization with its first Admin invited | 5 (New org, Create, View, Add Admin, Create Admin) | 4 | 1 (email) | none |
| Admin: first login to a correct policy | 2+ (find Monitoring settings, fix the time zone) | 2 | none | The UTC default is not flagged anywhere |
| Admin: invite the first employee to monitoring active | about 5 (New person, Create, Deployment, Start monitoring, confirm) | 3–4 | 2 | "PC ready" is not pushed to the Admin |
| Employee: invite email to monitoring active | about 6 (activate, consent, download, run the installer, approve the PC with password, approve monitoring) | 2 web + installer | 2 | "Admin started" is not pushed to the employee |
| Keeping one employee monitored for a 5-day week | 10 extra (Admin Start plus employee approve, every 8 h) | n/a | 10 | Every cycle |
| Onboarding 20 employees | Sequential, because of one setup window per organization, up to 30 min each | n/a | 40 | n/a |
