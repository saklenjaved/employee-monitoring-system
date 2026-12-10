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

**ID prefixes:** `X` cross-cutting UX · `SA` Super Admin · `A` Admin · `M` Manager · `E` Employee (web and agent) · `DEC` decisions · `UX` UI/UX audit findings (written by the audit agents) · `ENV` environment · `REL` agent release · `OPS` platform operations · `CLN` cleanup · `DOC` docs · `ROAD` roadmap features · `DEMO` client demo validation on one PC · `FIELD` hosted server (on hold) · `PC` demo on two PCs with no hosting. The UX IDs (X, SA, A, M, E) come from the 2026-12-05 flow review and are kept so older notes still match.

---

## 2. Board: Now / Next / Later

**Client demo:** do the PC tickets in sequence (PC-1 and PC-2 are done; PC-4 is dropped; PC-17 is done). The FIELD tickets wait until you decide to host the product.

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

## Epic DEMO: validate the product before the client demo

**Why this epic:** the client demo must show a workflow that works. Do the tickets in sequence. Do not start a ticket before the ticket before it passes. Written in ASD-STE100 style (AL-20261210-14).

**Scope of this plan:** one Windows PC runs the server, the tunnel and WinAgent. This PC is also the employee PC.

**If a step fails:** stop. Write down the ticket number, the step, the result and the time. Do not continue until the defect is fixed.

**Words:** *Admin window* = a browser window for the Admin. *Employee window* = a different browser profile for the employee. *Manager window* = a private window for the Manager. *Tunnel address* = the `SITE_URL` value in `monitoring-platform/.env`.

#### DEMO-1 · Protect the demo server
`P0` · `Ops` · `Done` (AL-20261210-16)
- **Why:** The tunnel makes the development server public. The server uses a secret key that is in the source code.
- **Tasks:**
  1. Make a secret key: `python -c "import secrets; print(secrets.token_urlsafe(50))"`.
  2. Add `DJANGO_SECRET_KEY=<the key>` to `monitoring-platform/.env`.
  3. Add `DEMO_PASSWORD=<a strong password>` to the same file.
  4. Do not commit `.env`. Do not show `.env` on a shared screen.
  5. Set `DJANGO_DEBUG=0` and `SETUP_WINDOW_MINUTES=10` in the same file.
  6. Start the server again with `start_local.ps1`.
- **Acceptance:**
  - [x] `.env` contains `DJANGO_SECRET_KEY` and `DEMO_PASSWORD`.
  - [x] `git status` does not show `.env`.
  - [x] Debug mode is off. An unknown address shows only "Not Found".

#### DEMO-2 · Make clean demo data
`P0` · `Ops` · `Done` (AL-20261210-16)
- **Why:** The current `demo.sqlite3` has 34 users, 16 devices, 0 activity events and 0 screenshots. Its dashboards are empty.
- **Tasks:**
  1. In `.env`, set `SQLITE_PATH=client_demo.sqlite3`.
  2. Go to `monitoring-platform`.
  3. Run `.venv\Scripts\python manage.py migrate`.
  4. In PowerShell, run `$env:DJANGO_DEBUG='1'`. Then run `.venv\Scripts\python manage.py seed_demo`.
  5. Close that terminal. It keeps debug mode on.
- **Acceptance:**
  - [x] Both commands finish with no error.
  - [x] You can sign in as `admin@northwind.demo` with your `DEMO_PASSWORD`.
  - [x] The Northwind dashboard shows activity for the last 30 days.

#### DEMO-3 · Start the demo services
`P0` · `Ops` · `Todo`
- **Why:** The demo needs the web server, the summary job and the tunnel. If one stops, the product looks broken.
- **Tasks:**
  1. Stop the server that uses port 8000.
  2. Run `.\monitoring-platform\scripts\start_local.ps1`. It also starts the summary job.
  3. In a second terminal, run `ngrok http 8000 --url=<tunnel host name>`.
  4. Open the tunnel address in each browser window. If ngrok shows a warning page, click **Visit Site**.
  5. Make sure that the PC does not go to sleep.
- **Acceptance:**
  - [ ] The sign-in page opens at the tunnel address.
  - [ ] The server terminal shows no error.
  - [ ] You use only the tunnel address in the browser, not `127.0.0.1`.

#### DEMO-4 · Remove the old WinAgent and check the installer
`P0` · `Ops` · `Done` (AL-20261210-16)
- **Why:** The installed WinAgent cannot connect. The server answers `http_400`: its token is not valid. It tries again and shows no message.
- **Tasks:**
  1. Quit WinAgent from the tray icon.
  2. Uninstall WinAgent in Windows **Settings → Apps**.
  3. Delete the folder `%LOCALAPPDATA%\WinAgent`.
  4. If the tunnel address changed after the last build, run `agent\build.ps1`.
- **Acceptance:**
  - [x] Task Manager shows no `winagent.exe`.
  - [x] The folder `%LOCALAPPDATA%\WinAgent` does not exist.
  - [x] `monitoring-platform\agent_dist\WinAgentSetup.exe` exists and is newer than your last change in `agent/winagent/`.

#### DEMO-5 · Create the organization and its Admin
`P0` · `Validation` · `Todo`
- **Why:** This is the first step of the customer workflow. It also tests real email.
- **Tasks:**
  1. Get three email inboxes that you can open: Admin, Manager and employee.
  2. Sign in as `super@platform.demo`.
  3. Create an organization for the live demo.
  4. Add an Admin to this organization.
  5. In the Admin window, open the link in the email. Enter the code and a password.
- **Acceptance:**
  - [ ] The email arrives in less than 2 minutes. Look also in the spam folder.
  - [ ] The link opens at the tunnel address.
  - [ ] The Admin sees the dashboard of the new organization only.
  - [ ] Known defect SA1: the page says "link to choose a password". The email contains a code.

#### DEMO-6 · Set the monitoring and screenshot policies
`P0` · `Validation` · `Todo`
- **Why:** Set the policies before you install WinAgent. WinAgent reads a changed policy only after some minutes.
- **Tasks:**
  1. Open **Monitoring settings**. Set the time zone to `Asia/Kolkata`.
  2. Set all demo days and hours that include the demo time.
  3. Set the sample interval to 5, the idle threshold to 60 and the upload interval to 30.
  4. Open **Screenshot settings**. Turn on screenshots.
  5. Set the interval to 60, the retention to 30 days and select a blur level.
  6. Turn on **Managers can view screenshots**.
- **Acceptance:**
  - [ ] Both pages show a success message.
  - [ ] The pages show the new values after you reload them.
  - [ ] You know that blur does not work yet. Screenshots show the full screen.

#### DEMO-7 · Add a Manager, an employee and a team
`P0` · `Validation` · `Todo`
- **Why:** The Manager sees only the persons in the assigned teams.
- **Tasks:**
  1. In **People**, add the employee.
  2. In **People**, add the Manager.
  3. Activate each account with the code from its email.
  4. Create a team. Select the Manager and the employee.
- **Acceptance:**
  - [ ] Each person receives one email.
  - [ ] The employee sees the employee dashboard.
  - [ ] The Manager sees only the new team.
  - [ ] Known defect A6: the page says "link". The email contains a code.

#### DEMO-8 · Install WinAgent and approve the PC
`P0` · `Validation` · `Todo`
- **Why:** This is the most fragile step. The installer is not signed. The setup window is open for `SETUP_WINDOW_MINUTES` (10 for the demo, 2 by default).
- **Tasks:**
  1. In the Employee window, select the consent box and download WinAgent.
  2. Do not change the name of the file. The name contains the token.
  3. Run the file. If Windows SmartScreen shows, select **More info → Run anyway**.
  4. Wait for the **Approve this PC?** card. Enter the employee password and approve.
  5. If the card does not show, the Admin starts monitoring setup again on the person page. Do not download again.
- **Acceptance:**
  - [ ] The installation shows no command window.
  - [ ] You complete download, installation and approval in less than 10 minutes.
  - [ ] The tray icon shows.
  - [ ] The employee dashboard shows that the PC is connected.
  - [ ] The Admin sees the PC on the **Deployment** page.

#### DEMO-9 · Start monitoring
`P0` · `Validation` · `Todo`
- **Why:** WinAgent collects no data before the Admin starts monitoring.
- **Tasks:**
  1. In the Admin window, open the employee page.
  2. Click **Start monitoring** and confirm.
  3. Wait 90 seconds.
- **Acceptance:**
  - [ ] The state changes to **Monitoring active** for the Admin and for the employee.
  - [ ] The tray status line shows that monitoring is active and connected.
  - [ ] The audit log shows the start request with the name of the Admin.

#### DEMO-10 · Check activity data
`P0` · `Validation` · `Todo`
- **Why:** The client will compare the screen with the numbers.
- **Tasks:**
  1. Use Notepad for 2 minutes. Then use a browser for 2 minutes.
  2. Do not touch the mouse or the keyboard for 3 minutes.
  3. Move the mouse.
  4. In **Rules**, give a category to Notepad and to the browser.
- **Acceptance:**
  - [ ] The employee page shows both applications.
  - [ ] Application time agrees with your clock to within 1 minute.
  - [ ] Idle time increases during the 3 minutes. Active time increases again after you move the mouse.
  - [ ] The productive share changes after you set the rules.

#### DEMO-11 · Check screenshots
`P0` · `Validation` · `Todo`
- **Why:** Screenshots are the most sensitive data. The demo shows your real screen.
- **Tasks:**
  1. Close all private applications and messages.
  2. Wait 3 minutes.
  3. In the Admin window, open **Screenshots**. Open one image. Download it.
  4. In the Manager window, open the same image.
- **Acceptance:**
  - [ ] At least two screenshots have the status **Uploaded**.
  - [ ] The images show your screen at the correct time.
  - [ ] The Admin can view and download. The Manager can view but cannot download.
  - [ ] The audit log shows each view and each download.

#### DEMO-12 · Check the dashboards of all roles
`P0` · `Validation` · `Todo`
- **Why:** The same number must be the same on all pages.
- **Tasks:**
  1. Open the Admin dashboard.
  2. Open the Manager dashboard and the employee page.
  3. Open the employee dashboard.
  4. Compare application time, active time and idle time.
  5. Export the CSV file from the Admin dashboard.
- **Acceptance:**
  - [ ] The three roles see the same values for the same employee and day.
  - [ ] Each link on the Admin dashboard opens the list that it counts.
  - [ ] The charts show data.
  - [ ] The CSV values agree with the page.

#### DEMO-13 · Check access limits
`P0` · `Validation` · `Todo`
- **Why:** A client asks who can see the data.
- **Tasks:**
  1. In the Employee window, open `<tunnel address>/screenshots/`.
  2. In the Manager window, open `<tunnel address>/audit/`.
  3. Sign in as `admin@northwind.demo` and search for the live employee.
  4. Sign in as `super@platform.demo` and try to open the employee page.
- **Acceptance:**
  - [ ] The employee gets "forbidden".
  - [ ] The Manager gets "forbidden".
  - [ ] The Northwind Admin cannot find or open the live employee.
  - [ ] The Super Admin cannot see the activity or the screenshots.

#### DEMO-14 · Check privacy controls
`P0` · `Validation` · `Todo`
- **Why:** The product must not collect data outside the policy.
- **Tasks:**
  1. Open KeePass, or a test program with the name `KeePass.exe`, for 1 minute.
  2. Lock the PC for 2 minutes. Then unlock it.
  3. In **Monitoring settings**, set hours that do not include the current time. Wait 6 minutes. Then set the demo hours again.
- **Acceptance:**
  - [ ] No KeePass time shows.
  - [ ] No screenshot has a time during the lock.
  - [ ] No new activity and no new screenshot show outside the hours.
  - [ ] The employee can always see the tray icon and the monitoring state.

#### DEMO-15 · Check recovery after an error
`P0` · `Validation` · `Todo`
- **Why:** A network problem can occur during the demo.
- **Tasks:**
  1. Stop ngrok for 2 minutes. Then start it again.
  2. Wait 2 minutes.
  3. Quit WinAgent from the tray. Then start it from `%LOCALAPPDATA%\WinAgent\app\winagent.exe`.
  4. Restart Windows and sign in.
- **Acceptance:**
  - [ ] The activity from the offline time shows, with no double records.
  - [ ] WinAgent starts again with no new approval.
  - [ ] After the restart, the tray icon shows with no action from you.
  - [ ] You know that the dashboard can show **PC online** for up to 90 seconds after WinAgent stops.

#### DEMO-16 · Do a full practice demo
`P0` · `Validation` · `Todo`
- **Why:** You must know the time that the demo needs and the limits that you must tell.
- **Tasks:**
  1. Do DEMO-2 to DEMO-12 again, with a timer.
  2. Make a copy of `client_demo.sqlite3` that you can restore.
  3. Prepare short answers for the limits in the acceptance list.
- **Acceptance:**
  - [ ] The full workflow passes two times in sequence.
  - [ ] You do not tell the client that the product tracks websites. This function is not built.
  - [ ] You do not tell the client that the product blurs screenshots.
  - [ ] You do not show reports, attendance records or notifications as complete functions. They are not built.
  - [ ] You tell the client that remote desktop sessions are not monitored.
  - [ ] After the demo, you stop ngrok.

---

## Epic PC: demo on two PCs, with no hosting

**Why this epic:** the client demo uses two Windows PCs. The server and the tunnel run on PC 1. Nothing is hosted or deployed. Do the tickets in sequence. Written in ASD-STE100 style (AL-20261210-18).

**Words:** *PC 1* = your development PC. It is the server and the PC of employee 1. *PC 2* = a Windows PC with no source code and no Python. It is the PC of employee 2.

**Connection:** use the ngrok tunnel. PC 2 then needs no certificate file and no manual configuration. The data goes through a third-party service, so use test data only. A local network without the tunnel needs a certificate file on PC 2.

**If a step fails:** stop. Write down the ticket number, the PC, the step, the result and the time. Fix the defect before you continue.

### Phase A: fix the defects and add the missing functions

#### PC-1 · WinAgent uses the Admin's sample interval and idle threshold
`P0` · `Bug` · `Done` (AL-20261210-20)
- **Why:** `bootstrap.py` gives both monitors the local values (30 s and 300 s). A sample interval of 5 s records 30 s for each sample: the test recorded 1260 s of events in 240 s. An interval of more than 30 s records too little. The idle threshold on the web page has no effect.
- **Checked with:** tests that run the real launcher and monitors with simulated Windows calls. PC-12 checks it on the two PCs.
- **Tasks:**
  1. Give the policy values to the two monitors after each policy refresh.
  2. Add tests for 5 s, 30 s and 120 s.
- **Acceptance:**
  - [x] The duration of each sample is equal to the policy sample interval.
  - [x] Idle state starts after the policy idle threshold.
  - [x] The sum of application time agrees with the clock to within 10 percent.

#### PC-2 · Decide how consent and stop work
`P0` · `Decision` · `Done` (AL-20261210-19)
- **Decision (owner, 2026-12-10):** keep the current behaviour. The Admin starts monitoring. The employee is not asked and cannot reject a start (AL-20261208-05).

#### PC-3 · The Admin can stop monitoring
`P0` · `Feature` · `Todo` · Owner: Claude
- **Why:** No button stops monitoring for one person. The Admin can only revoke the PC, or turn monitoring off for all persons.
- **Tasks:**
  1. Add **Stop monitoring** on the person page, with a confirmation.
  2. Send the stop to WinAgent in the heartbeat reply.
  3. Write an audit entry.
  4. Add tests.
- **Acceptance:**
  - [ ] WinAgent stops data and screenshots in less than 90 seconds.
  - [ ] The PC stays connected.
  - [ ] The other PC continues.
  - [ ] The Admin can start again with no new installation.

#### PC-4 · The employee can approve or reject monitoring
`P0` · `Feature` · `Dropped` (PC-2, AL-20261210-19)
- The owner decided not to build this.

#### PC-5 · Fix the defects that show with two PCs
`P0` · `Bug` · `Todo` · Owner: Claude
- **Why:** A revoke removes the pairing requests of all employees (A18). Two pages show wrong email text (SA1, A6). A page refresh replaces the token (A17).
- **Tasks:**
  1. Fix A18, SA1, A6 and A17.
  2. Add tests.
- **Acceptance:**
  - [ ] Each ticket passes its acceptance lines.

#### PC-6 · WinAgent continues when the user is away
`P0` · `Bug` · `Todo` · Owner: Claude and you
- **Why:** In one of three test runs, the real WinAgent stopped after approximately 70 seconds and wrote no error. The cause is not known. Possibly Windows suspended it while the screen was off.
- **Tasks:**
  1. Install WinAgent. Do not touch PC 1 for 30 minutes. Let the screen go off.
  2. Look at the times of the data in the Admin window.
  3. If data stops, give Claude `agent.log` and `health.json`.
  4. Repeat on PC 2 with the lid closed and then open.
- **Acceptance:**
  - [ ] Data continues while the screen is off and the PC does not sleep.
  - [ ] After sleep, data starts again with no action.
  - [ ] The cause of the stop is recorded.

#### PC-7 · Build the new installer
`P0` · `Ops` · `Todo` · Owner: Claude
- **Why:** PC-1 and PC-6 change WinAgent. The old installer does not have the changes.
- **Tasks:**
  1. Make sure that `AGENT_BASE_URL` and `SITE_URL` contain the tunnel address.
  2. Run `agent\build.ps1`.
- **Note:** the installer was built on 2026-12-10 with PC-1 and PC-17 (AL-20261210-20). Build it again after PC-6.
- **Acceptance:**
  - [ ] `monitoring-platform\agent_dist\WinAgentSetup.exe` has a new date.
  - [ ] All agent tests pass.

#### PC-17 · The installer upgrades a PC where WinAgent runs
`P0` · `Bug` · `Done` (AL-20261210-22)
- **Why:** On the second PC, setup showed "DeleteFile failed; code 32" because WinAgent still held its files.
- **Tasks:**
  1. Before setup replaces files, stop WinAgent and wait until its files are free (about 20 seconds at most).
  2. If Windows refuses to stop WinAgent, ask for administrator permission once.
  3. If a file stays in use, stop setup with a message that gives the reason and the stop result.
- **Acceptance:**
  - [x] A file that is locked for a short time does not stop setup.
  - [x] A file that stays locked gives the message, and no file changes.
  - [x] The new installer works on the second PC (reported by the owner, 2026-12-10).

### Phase B: set up the two PCs

#### PC-8 · Start the demo server on PC 1
`P0` · `Ops` · `Todo` · Owner: you
- **Why:** Both PCs need the server and the tunnel.
- **Tasks:**
  1. Do DEMO-3.
  2. Set PC 1 to never sleep while it has power.
  3. Make a new organization. Do DEMO-5 to DEMO-7 with two employees.
  4. Check the request limit of your ngrok plan.
- **Acceptance:**
  - [ ] The sign-in page opens on PC 2 from the tunnel address.
  - [ ] Each person can sign in.

#### PC-9 · Install WinAgent on PC 1
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** The real installer was not tested with the new database. The automated test started `winagent.exe` directly.
- **Tasks:**
  1. Do DEMO-8 for employee 1. Finish this before you start PC 2.
- **Acceptance:**
  - [ ] The tray icon shows.
  - [ ] The Admin sees PC 1 for employee 1.

#### PC-10 · Install WinAgent on PC 2
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** PC 2 shows if the product needs the development environment. Only one setup window can be open at a time.
- **Tasks:**
  1. Sign in on PC 2 as employee 2 at the tunnel address.
  2. Download and run the installer. Do not install other software.
  3. Record each Windows or antivirus warning.
  4. Approve the PC.
- **Acceptance:**
  - [ ] Installation needs no Python, no configuration file and no administrator password.
  - [ ] The tray icon shows.
  - [ ] The **Deployment** page shows both PCs, each with the correct employee.

### Phase C: prove the workflow

#### PC-11 · Start and stop monitoring on both PCs
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** This is the main part of the demo. Tell the client that the employee approves the PC once, and is not asked at each start.
- **Tasks:**
  1. Start monitoring for employee 1.
  2. Start monitoring for employee 2.
  3. Stop monitoring for employee 1. Then start it again.
  4. Do these steps with a timer.
- **Acceptance:**
  - [ ] Each state shows correctly for the Admin and the employee in less than 90 seconds.
  - [ ] A stop on one PC has no effect on the other.
  - [ ] The audit log shows each action.

#### PC-12 · Check the accuracy of the data
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** The client compares the screen with the numbers.
- **Tasks:**
  1. On each PC, use Notepad for 3 minutes, then a browser for 3 minutes.
  2. Then do not touch the PC for 3 minutes.
  3. Write down your start and end times.
- **Acceptance:**
  - [ ] Application time agrees with your times to within 1 minute.
  - [ ] Idle time agrees to within 1 minute.
  - [ ] Each application is correct.

#### PC-13 · Check screenshots from both PCs
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Screenshots through the tunnel were not tested. WinAgent captures the primary screen only.
- **Tasks:**
  1. Close private applications.
  2. Turn on screenshots with an interval of 60 seconds.
  3. Open images from both PCs.
- **Acceptance:**
  - [ ] Both PCs upload images.
  - [ ] Each image belongs to the correct employee.
  - [ ] The images are not cut.
  - [ ] The audit log shows each view.

#### PC-14 · Check the dashboards
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Each employee must see only their own data.
- **Tasks:**
  1. Do DEMO-12 and DEMO-13 with both employees.
- **Acceptance:**
  - [ ] The data of each employee is correct on all pages.
  - [ ] An employee cannot open the data of the other employee.

#### PC-15 · Check recovery on both PCs
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** A restart or a network problem can occur during the demo.
- **Tasks:**
  1. Restart each PC.
  2. Disconnect the network of PC 2 for 3 minutes.
  3. Stop ngrok for 2 minutes.
- **Acceptance:**
  - [ ] WinAgent starts again with no approval of the PC.
  - [ ] The data from the offline time shows, with no double records.

#### PC-16 · Do the full demo two times
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** You must know the time and the limits.
- **Tasks:**
  1. Uninstall WinAgent on both PCs. Make a new organization.
  2. Do PC-9 to PC-14 two times with a timer.
- **Acceptance:**
  - [ ] Both runs pass with no workaround.
  - [ ] You tell the client the limits: no website tracking, no blur, primary screen only, remote desktop is not monitored.

---

## Epic FIELD: the product works on other PCs

**Why this epic:** the client demo must work away from the development PC. Epic DEMO proves the workflow on one PC. This epic puts the server on the internet and WinAgent on other PCs. Do the tickets in sequence. Written in ASD-STE100 style (AL-20261210-17).

**If a step fails:** stop. Write down the ticket number, the PC, the step, the result and the time. Fix the defect before you continue.

**Words:** *Server* = the hosted web application. *Test PC* = a Windows PC that does not have the source code, Python or developer tools. *Client PC* = a PC that the client owns.

**Privacy:** use test persons and test data only. Do not monitor a real person of the client before the client gives written approval and the person gets a notice.

### Phase A: base and decisions

#### FIELD-1 · Pass the workflow on one PC
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** A defect that shows on one PC also shows on all PCs.
- **Tasks:**
  1. Do DEMO-3 and DEMO-5 to DEMO-15.
- **Acceptance:**
  - [ ] All these tickets pass.
  - [ ] You recorded each defect.

#### FIELD-2 · Make the demo decisions
`P0` · `Decision` · `Todo` · Owner: you
- **Why:** The next tickets need these answers. Claude must not select them.
- **Tasks:**
  1. Select the server host. Recommendation: Render with a paid web service and PostgreSQL. A free service can stop or sleep.
  2. Select the server address (host name).
  3. Select the screenshot storage. Recommendation: a private Amazon S3 bucket. Select the region (DEC-14).
  4. Select the email provider and the sender address (DEC-13). Recommendation: Brevo.
  5. Decide if you buy a code-signing certificate (DEC-02). Recommendation: buy it if the client PCs are company managed.
  6. Ask the client: Windows version, 32 or 64 bit, antivirus, proxy, who can install software (DEC-01).
  7. Decide the number of test PCs. Recommendation: two or more.
- **Acceptance:**
  - [ ] Each answer is in this ticket.
  - [ ] Architecture §9 shows the decisions.

### Phase B: hosted server

#### FIELD-3 · Complete the production settings
`P0` · `Feature` · `Todo` · Owner: Claude, you approve
- **Why:** `settings.py` has no host name, site address, agent address or database. The server cannot start on a host (OPS-2).
- **Tasks:**
  1. Add the values from FIELD-2 to the production settings or to host environment variables.
  2. Add a deployment configuration to the repository.
  3. Add the scheduled jobs: `build_summaries` each minute and `cleanup_screenshots` each day.
  4. Add tests.
- **Acceptance:**
  - [ ] `manage.py check --deploy` shows no error with the production settings.
  - [ ] No secret value is in the repository.
  - [ ] All tests pass.

#### FIELD-4 · Make the screenshot storage
`P0` · `Ops` · `Todo` · Owner: you
- **Why:** The production server uses S3. Real S3 has not been tested.
- **Tasks:**
  1. Make a private S3 bucket and an access key with access to this bucket only.
  2. Add the `S3_*` values to the host.
  3. Run `manage.py init_storage`.
- **Acceptance:**
  - [ ] The bucket blocks all public access.
  - [ ] A link without a signature returns "Access Denied".

#### FIELD-5 · Set up production email
`P0` · `Ops` · `Todo` · Owner: you
- **Why:** Without email, no person can activate an account.
- **Tasks:**
  1. Make the sender address and verify it with the provider.
  2. Add the key and the sender to the host.
  3. Send a test invitation to two different mail services.
- **Acceptance:**
  - [ ] Each email arrives in less than 2 minutes.
  - [ ] The email does not go to the spam folder.
  - [ ] The link opens the server address.

#### FIELD-6 · Deploy the server and check it
`P0` · `Ops` · `Todo` · Owner: you
- **Why:** The client demo uses this server.
- **Tasks:**
  1. Deploy the application.
  2. Make the first Super Admin. Then delete the initial password from the host.
  3. Open the server address on a phone with mobile data.
- **Acceptance:**
  - [ ] The pages open with HTTPS and no certificate warning.
  - [ ] Styles and charts show.
  - [ ] An unknown address shows no internal details.
  - [ ] The dashboard totals change in less than 2 minutes after new data.
  - [ ] The server stays on after 1 hour with no use.

### Phase C: installer

#### FIELD-7 · Fix the defects that show with more than one PC
`P0` · `Bug` · `Todo` · Owner: Claude, you approve
- **Why:** One revoke removes the pairing requests of all employees (A18). Two pages show wrong email text (SA1, A6). A page refresh replaces the installer token (A17).
- **Tasks:**
  1. Fix A18, SA1, A6 and A17.
  2. Add tests.
- **Acceptance:**
  - [ ] Each of these four tickets passes its acceptance lines.

#### FIELD-8 · Sign the installer (only if FIELD-2 says yes)
`P1` · `Ops` · `Todo` · Owner: you
- **Why:** Windows can block an unsigned file (REL-2).
- **Tasks:**
  1. Get the certificate.
  2. Set `PFX_PATH`, `PFX_PASSWORD` and `TIMESTAMP_URL` before the build.
- **Acceptance:**
  - [ ] Windows shows the publisher name for the installer and for `winagent.exe`.

#### FIELD-9 · Build the installer for the server and publish it
`P0` · `Ops` · `Todo` · Owner: you and Claude
- **Why:** The installer contains the server address. The current installer points to your tunnel. Git does not include `agent_dist`, so a new server has no installer.
- **Tasks:**
  1. Set `WINAGENT_API_URL` to `https://<server>/api/agent/v1`.
  2. Do not set `WINAGENT_CA_FILE`.
  3. Run `agent\build.ps1`.
  4. Add a repeatable method that puts the installer on the server. Claude must show the options first.
- **Acceptance:**
  - [ ] The employee download gives the new installer after a server restart and after a new deployment.
  - [ ] The installed `config.toml` shows the server address and no `ca_bundle`.

### Phase D: other PCs

#### FIELD-10 · Install on a clean Windows 11 PC
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** A developer PC has files that a client PC does not have. This also completes REL-1 and check M19.
- **Tasks:**
  1. Use a Test PC with a standard user account, not an administrator.
  2. Do DEMO-8 and DEMO-9 against the server.
  3. Record each Windows or antivirus warning.
  4. Restart the PC.
- **Acceptance:**
  - [ ] Installation needs no administrator password and no Python.
  - [ ] No command window shows.
  - [ ] The tray icon shows after the restart.
  - [ ] Monitoring continues with no new approval.

#### FIELD-11 · Check the data from the Test PC
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Screen size, scale and number of screens are different on each PC.
- **Tasks:**
  1. Do DEMO-10, DEMO-11 and DEMO-14 on the Test PC.
  2. Repeat the screenshot check at 150% or 200% scale.
  3. Repeat it with two screens.
- **Acceptance:**
  - [ ] Times agree with your clock to within 1 minute.
  - [ ] The screenshot shows the full primary screen and is not cut.
  - [ ] Screenshots upload to S3.
  - [ ] You know that WinAgent captures the primary screen only.

#### FIELD-12 · Install on Windows 10 (only if the client uses it)
`P1` · `Validation` · `Todo` · Owner: you
- **Why:** The product was tested on Windows 11 only.
- **Tasks:**
  1. Do FIELD-10 and FIELD-11 on a Windows 10 64-bit PC.
- **Acceptance:**
  - [ ] All acceptance lines pass.
  - [ ] If the client uses 32-bit Windows, you tell the client that it is not supported.

#### FIELD-13 · Use two PCs and two employees
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Only one setup window can be open for each organization. An employee can see the pending PCs of other employees (A16).
- **Tasks:**
  1. Set up the first employee. Then set up the second employee.
  2. Give the two PCs different Windows names.
  3. Revoke one PC. Then check the other PC.
- **Acceptance:**
  - [ ] Each PC shows for the correct employee only.
  - [ ] Each employee sees only their own data.
  - [ ] The revoke does not stop the other PC.
  - [ ] You set up the PCs one at a time, with a written procedure.

#### FIELD-14 · Check the client network
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** A company proxy, a firewall or TLS inspection can stop WinAgent. WinAgent does not use the Windows certificate store.
- **Tasks:**
  1. Ask the client to open the server, the S3 address and `cdnjs.cloudflare.com`.
  2. Install on one Test PC in the client network, or in a network with the same rules.
  3. If WinAgent cannot connect, read `%LOCALAPPDATA%\WinAgent\logs\agent.log`.
- **Acceptance:**
  - [ ] The PC connects, sends activity and uploads a screenshot.
  - [ ] If a certificate or proxy error shows, you have a ticket and a solution before the demo.

#### FIELD-15 · Check recovery on the Test PC
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Laptops sleep and networks change.
- **Tasks:**
  1. Put the PC to sleep for 30 minutes.
  2. Change from Wi-Fi to a phone hotspot.
  3. Disconnect the network for 10 minutes.
  4. Sign out and sign in with a second Windows user.
- **Acceptance:**
  - [ ] Activity continues with no double records.
  - [ ] WinAgent needs no new installation.
  - [ ] Data of the second Windows user does not show for the employee.

#### FIELD-16 · Run one full working day
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** Some defects show only after hours.
- **Tasks:**
  1. Use one Test PC for 8 hours or more.
  2. Run `agent\scripts\measure_usage.py`, or record processor and memory use from Task Manager.
- **Acceptance:**
  - [ ] WinAgent does not stop.
  - [ ] Memory stays less than 150 MB.
  - [ ] The dashboard totals are correct.
  - [ ] You know that monitoring stops after 480 minutes until the Admin starts it again.

### Phase E: release for the demo

#### FIELD-17 · Review security and privacy
`P0` · `Validation` · `Todo` · Owner: Claude, you approve
- **Why:** The server is on the public internet.
- **Tasks:**
  1. Run the security review, the backend permission review and the agent review.
  2. Do DEMO-13 on the server.
- **Acceptance:**
  - [ ] No review shows a blocker.
  - [ ] No person can see data of another organization.

#### FIELD-18 · Write the install and support sheet
`P1` · `Docs` · `Todo` · Owner: Claude
- **Why:** You must solve a problem while the client waits.
- **Tasks:**
  1. Write one page: install, approve, start, check, uninstall, and the log location.
  2. Include the common errors and their solutions.
  3. Put it in `agent/README.md`.
- **Acceptance:**
  - [ ] A person who does not know the product installs it with this page only.
  - [ ] Uninstall removes the start-up entry.

#### FIELD-19 · Do a full practice demo and freeze the version
`P0` · `Validation` · `Todo` · Owner: you
- **Why:** A change after the test can break the demo.
- **Tasks:**
  1. Do the full demo two times from an empty organization, with a timer.
  2. Tag the tested version in Git. Keep the installer file.
  3. Prepare a recorded video or screenshots as a backup.
  4. Do not deploy a change after this ticket.
- **Acceptance:**
  - [ ] The two practice demos pass with no workaround.
  - [ ] You have a backup network (phone hotspot).
  - [ ] You tell the client the limits in DEMO-16.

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
`P0` · `Bug` · `S` · `Done` (AL-20261210-15)
The dialog now passes the clicked button (`static/js/app.js`, `requestSubmit(submitter)`). The first Acceptance line no longer applies: the audit Delete was removed (AL-20261206-20). The other `data-confirm` forms were not clicked by hand.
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
`P0` · `Bug` · `S` · `Done` (AL-20261210-49)
- **Why:** the page promises "a link to choose a password", but the email contains an 8-digit code. The new Admin is confused at their very first step.
- **Acceptance:** the copy matches the email ("an email with an 8-digit activation code").

#### A6 · New person copy and a 500 on a race
`P0` · `Bug` · `S` · `Todo`
- **Why:** the same wrong copy as SA1. A double submit can also raise a `ValueError` from `open_invitation`, which shows a 500 page.
- **Acceptance:** the copy is fixed. A double submit shows a form error, not a 500 (test).

#### A15 · "Resend link" always fails
`P0` · `Bug` · `S` · `Done (AL-20261208-04)`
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
`P0` · `Bug` · `S` · `Done` (AL-20261207-41, `0cf56ba`). Uses the same state words as the People list, not the four words below.
- **Why:** an Admin reads "Monitoring on" for someone who has never installed the agent. This is a false statement about a person.
- **Acceptance:** the pill shows the employee's own state: Active, Paused, Waiting for employee, Not set up.

#### A23 · "Needs attention" counts are wrong
`P0` · `Bug` · `S` · `Done` (AL-20261209-10, not committed)
- **Why:** "not signed in (invitation pending)" actually counts activated people who never logged in. The Admin chases the wrong people.
- **Acceptance:** "Invitation pending" counts memberships with `is_active=False`, and "Activated, never signed in" is a separate item (tests).

#### M1 · Manager "Profile" button is a 403
`P0` · `Bug` · `S` · `Done`
Done (`13df075`): no Profile button for Managers.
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
- **Partly decided 2026-12-08 (owner):** no employee approval when the Admin starts monitoring (AL-20261208-05). Standing authorization, expiry, pause and withdraw are still open.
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
`P1` · `Feature` · `M` · `Done` (AL-20261210-49). Without the time zone field (owner, 2026-12-10); X2 adds it.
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
- [x] **X4** `S` Branded 403 and 404 pages with the reason and a "Go to your dashboard" button. *Why:* today they are Django's plain pages.
  - A signed-in person without permission sees a page in the product design with a plain reason and "Go to your dashboard". The status stays 403.
  - An unknown address, or a record outside the person's scope, shows the same kind of page with status 404. A visitor who is not signed in gets "Go to sign in".
  - Neither page shows the address, the exception text or any record detail. A rejected form (CSRF) also uses this design.
- [x] **X5** `S` Explain system sign-outs on `/login/` (organization deactivated, access ended, signed out). *Why:* today users are dropped silently.
  - After the system ends a session, `/login/` says why, once: organization deactivated, access ended, or signed out (for example after a password change on another device).
  - No message appears for a person who pressed Sign out, a first-time visitor, or an address typed by hand. A link cannot choose the message.
  - A session that only expired with time shows no message (the browser drops the cookie).
- [ ] **X7** `S` One form style (`includes/_form_fields.html`) for every `form.as_p` page: organization, Admin, department, team, person, monitoring, screenshot, exclusion. *Why:* half the forms look unfinished.
- [ ] **X8** `S` One confirmation modal everywhere (including screenshot delete and exclusion Remove). Confirm every action that revokes devices or resets setup, and say what it breaks. *Why:* Activate revokes PCs without a confirm.
- [ ] **X9** `S` Terminology pass: "People" everywhere, one name for rules, explain "WinAgent" the first time, remove developer text ("AGENT_BASE_URL", "build.ps1 and ISCC", "server terminal").

### Super Admin
- [x] **SA3** `S` **Done (AL-20261210-49).** Stay in context after create, resend and cancel (no bounce to lists or Add Admin).
- [x] **SA4** `S` **Done (AL-20261210-49).** No Delete (UX-38). Edit and Delete Admins on the organization detail page. "New Admin" with an organization picker on the Admins list.
- [x] **SA5** `S` **Done (AL-20261210-49).** Clickable platform dashboard (org names link, tiles filter). Replace the duplicate Admins table with "Organizations needing attention": no active Admin, invitation older than 3 days, agents offline, summaries stale.
- [x] **SA6** `S` **Done (AL-20261210-49).** Rename an organization in the UI (audited), not through `/admin/`.
- [x] **SA7** `S` **Done (AL-20261210-49).** Plain email, X6 not needed. Email affected Admins on organization deactivate or reactivate and on edits to their own account. Depends on X6.
- [x] **SA8** `S` **Done (AL-20261210-49).** Invitation health ("Invited 3 days ago, not activated"), inline Resend, show code expiry.

### Admin
- [ ] **A3** `S` 🔒 Screenshot presets (Off, Light, Standard) that fill the form visibly. Save is still required. Blur labelled "not applied by the current agent". Depends on DEC-17e.
- [ ] **A4** `S` Move "Monitoring duration after approval" from Screenshot settings to Monitoring settings. *Why:* it controls all monitoring.
- [ ] **A8** `S` Team field on the person form and "Add to team" on the person page.
- [ ] **A9** `M` Change role Employee ↔ Manager (audited). Revoke devices when leaving the Employee role.
- [ ] **A10** `M` Rename and delete departments and teams (ask where the members go). Member and manager counts.
- [ ] **A11** `S` Say the device side effects ("disconnects 1 PC"). **Activate must not revoke** when there is nothing to revoke (`workforce/services.py:201-214` always calls `revoke_devices_for`).
- [ ] **A13** `M` 🔒 One "Set up monitoring" action. Depends on DEC-17b.
- [ ] **A14** `M` 🔒 Standing consent. Depends on DEC-17a.
- [ ] **A19** `S` Setup actions (send link, resend, start monitoring) live on the person page setup card only (UX-60 moved them off Deployment). The Deployment page is the PC table. Person-page setup card and its "Next:" text must match each other.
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
- [x] **UX-57** `P2` `S` **Done (AL-20261208-24).** Admin dashboard, KPI tiles ("Total employees", "Active devices", "Monitoring active", "Attention required"): Keep the figures, add links. None of the four links to the filtered list it counts; "Attention required" links only to the collapsed panel. *Why:* a number the Admin cannot open is one they cannot act on. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts). *Seen:* read of `templates/analytics/_live.html:3-34`, 2026-12-07. *Fix:* link "Total employees" to People, "Monitoring active" to People filtered by monitoring, "Active devices" to Deployment filtered to online, and "Attention required" to the attention list; use one name for PCs ("PCs online", see X9).
- [x] **UX-58** `P2` `S` **Done (AL-20261209-01).** Admin dashboard, "Attention" badge and "Attention required" count against the Needs attention list: they disagree. The count adds approvals, not-signed-in people and offline devices, while the list also shows active people with no PC, devices with errors and unclassified items. *Why:* the badge says 3 and the list shows 5 rows, so the Admin cannot trust either. *Rule:* ui-ux-standard §0.3 (one figure, one definition). *Seen:* read of `analytics/services.py:586-634` and `organization.html:279-299`, 2026-12-07. Related to A23 (the wording and definition of the not-signed-in item); this ticket is the count and list mismatch only. *Fix:* count the rows the list shows, or state the definition in the panel, and add a test that the badge equals the number of list rows.
- [x] **UX-59** `P2` `S` **Done (AL-20261208-25, AL-20261209-04, -08).** Admin dashboard, Needs attention links: the label and the target differ. "Show employees" opens the Deployment page's "Employees and devices" table, and "Investigate" jumps to the dashboard table. *Why:* the link promises one place and opens another. *Rule:* ui-ux-standard §8 (say what the button does), §0.2 (cross-links go to the object's home). *Seen:* read of `analytics/organization.html:283-296`, 2026-12-07. *Fix:* link each row to the list it names, with the same label as its target.
- [x] **UX-60** `P1` `S` **Done (AL-20261208-03).** Deployment page (Admin), "Employees and devices" table (`devices/deployment.html:126-192`): Merge. It is a second list of People with install state, beside the People list (the home) and the dashboard's Employees table. *Why:* a person's setup state now lives in three places and the Admin does not know which one to trust. *Rule:* ui-ux-standard §0 (one home per object). *Seen:* read of `devices/deployment.html`, 2026-12-07. Related to A19 (single setup surface); this ticket is the list, A19 is the actions. *Fix:* keep the PC table on Deployment, and show each person's setup state as a column or a link on the People list.
- [x] **UX-62** **Done (AL-20261209-36).** `P2` `S` Admin dashboard, name: the browser title is "Organization dashboard", the heading is "Welcome back, <name>", and the sidebar says "Dashboard". *Why:* three names for one place, and the title does not match the menu. *Rule:* ui-ux-standard §0 (one name per place), §8. *Seen:* read of `analytics/organization.html:3,240`, 2026-12-07. *Fix:* one title, "Dashboard", in the title and the sidebar; keep the greeting as a line below the heading, not as the heading.
- [~] **UX-63** `P2` `S` *(partly done 2026-12-09, AL-20261209-11: the chart shows exactly the selected dates; the hourly chart for Today is still open)* Admin dashboard, period selector: "Today" always charts 14 days ("No application time was recorded from 24 Nov to 7 Dec"), while "Last 30 days" charts 8 Nov to 7 Dec correctly. *Why:* the chart and the selected period disagree, so the Admin reads two weeks as today. *Rule:* ui-ux-standard §0.3 (one figure, one definition), §1. *Seen:* 1440 px, dark theme, organization with no data, 2026-12-07. *Fix:* chart the selected range (Today shows the hours of today).
- [ ] **UX-64** `P2` `S` Admin dashboard: the breadcrumb landmark is printed empty (`nav aria-label="Breadcrumb"` with no items), the defect UX-42 closed for other pages. *Why:* a screen reader announces an empty landmark on the landing page. *Rule:* ui-ux-standard §6 (landmarks); regression of UX-42. *Seen:* 1440 px, DOM read, 2026-12-07. *Fix:* render the nav only when the crumbs block has content, in the Admin dashboard template too.
- [x] **UX-65** `P2` `S` **Done (AL-20261209-23).** Admin pages Rules and Unclassified: the Rules title and breadcrumb say "Classification rules" while the sidebar says "Rules", and the glossary bans that term; the Unclassified title ("Unclassified items") is a third name for the sidebar "Unclassified", and its breadcrumb points to "Classification rules". *Why:* three names for one place, one of them a term the glossary bans. *Rule:* ui-ux-standard §8 (glossary), §0 (one name per place). *Seen:* 1440 and 375 px, DOM read, 2026-12-07. *Fix:* title "Rules" with its one-line purpose below, title "Unclassified" on the second page, and breadcrumb "Rules" on Unclassified.
- [ ] **UX-66** `P2` `S` Admin pages People, Teams, Departments, Rules, Monitoring settings and Screenshot settings: the last breadcrumb item repeats the `h1` directly below ("Dashboard / People" over "People"). The rule of UX-43 closed only the Super Admin pages. *Why:* the same words twice, and the trail does not show where "up" is. *Rule:* ui-ux-standard §0 (one name per place). *Seen:* 1440 px, dark theme, DOM read, 2026-12-07. *Fix:* end each trail at "Dashboard" (or the parent), as UX-43 does.
- [ ] **UX-67** `P2` `S` Admin, Monitoring settings page: the text "Policy version 1" is an internal counter, and the glossary names this page "Monitoring settings" (not "policy"). *Why:* the Admin reads a developer term on a settings page. *Rule:* ui-ux-standard §1 (no developer terms), §8 (glossary). *Seen:* 1440 px, DOM read, 2026-12-07. *Fix:* replace it with "Last saved <date and time>", and keep the version number for the agent only.
- [x] **UX-68** `P2` `S` (done 2026-12-09, AL-20261209-24) Admin People, Teams and Rules lists, and dashboard links at 375 px ("Create a team", "Add an employee", "Show as table"): sort headers are 17 px high and text actions 20 to 22 px. *Why:* small targets are hard to tap, and the sort control is the only way to re-order a list on a phone. *Rule:* ui-ux-standard §6 (targets 24 px minimum, 44 px on touch layouts); extends UX-22, which covers buttons only. *Seen:* 375 px, dark theme, `getBoundingClientRect`, 2026-12-07. *Fix:* 44 px minimum height for sort links and inline text actions under 600 px, in `base.html`.
- [x] **UX-70** `P2` `S` **Done (AL-20261209-27).** Admin audit log, User column: **Decided 2026-12-07 (owner): option A. Show the name only, hide the Super Admin's email for Super Admin actions.** The audit entry keeps the user ID. *Rule:* audit-sensitive-actions (no personal details beyond the record ID); ui-ux-standard §5.
- [x] **UX-69** `P2` `S` Admin dashboard at 768 px: the "Top applications" and "Team performance" cards, and the "Employees" and "Teams" cards, sit side by side at about 352 px each, so the Teams table scrolls sideways inside a 352 px box (433 px of content). *Why:* at tablet width the tables need sideways scrolling to read. *Rule:* ui-ux-standard §7 (two-column layouts collapse to one column below 800 px); ui-components, layout rules. *Seen:* 768 px, dark theme, `getBoundingClientRect`, 2026-12-07. *Fix:* collapse `.grid-2` and `.row-three` to one column below 800 px. **Done (checked 2026-12-07, AL-20261207-14):** `.row-two` is one column at 1100 px and below, `.row-three` is gone, and the Employees and Teams cards were removed by UX-49.
- [x] **UX-71** `P1` `S` **Done (AL-20261207-38 to -40): fixed. The earlier "closed as moot" note (AL-20261207-29) was wrong, because the Employees table is still on the dashboard.** Admin dashboard, Employees table (`.emp-scroll`): the table sits in a box 340 px high with sideways scrolling, so at 1440 px the "Activity" column is cut off (it ends at 1448 px, the box at 1376 px), 11 rows show as about 6, and at 375 px a 1,148 px table scrolls inside a 314 px box. The box has no `tabindex`, role or name, so a keyboard-only user cannot scroll it to the hidden columns, and the Employee name is not fixed, so after scrolling right a row has no name. *Why:* part of the table is unreachable without a mouse, and the Admin loses which row is which. *Rule:* ui-ux-standard §6 (keyboard, labels and names), §7 (wide tables scroll inside their own box); ui-components, Scripts and states. *Seen:* 1440 px light theme and 375 px dark theme, DOM read and screenshot, 2026-12-07. Related to UX-56 (moving the table to its home) and UX-68; this ticket is the scroll box. *Fix:* give the box `tabindex="0"`, `role="region"` and an `aria-label`, fix the Employee column while scrolling, drop the 340 px height limit for this table, and cut columns so the table fits at 1440 px.
- [x] **UX-72** `P2` `S` **Done (AL-20261209-33).** Admin dashboard, Employees table, "Monitoring" and "Agent" columns: two status columns describe one PC in different words, so a row reads "Installed – Pending approval" beside "Online", and a person who has not activated their account reads "Not connected" in both columns (People calls this state "Pending activation"). *Why:* the Admin cannot tell whether the PC is working or waiting, and the same state has three names. *Rule:* ui-ux-standard §0.3 (one figure, one definition), §8 (same word, same thing). *Seen:* 1440 px, light and dark theme, demo organization, 2026-12-07. Severity P2 because the data is correct and only the wording conflicts. *Fix:* one "Status" column with one set of words (for example Waiting for approval, Monitoring, Offline, Not installed, Not activated) shared with People and Deployment.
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
- [x] **UX-86** `P2` `S` **Closed, not needed (AL-20261209-15):** the header count (`.notif-count`) is removed by UX-254. Admin dashboard, header "Attention" count (`.notif-count`): white text (`#fff`) on amber `#f59e0b` is about 2.1:1, below the 4.5:1 minimum, in both themes. *Why:* the count that tells the Admin how many items need attention is hard to read. *Rule:* ui-ux-standard §6 (contrast 4.5:1); ui-components: Tokens. *Found:* read of `organization.html:22`, contrast worked by hand, 2026-12-07. Needs the live auditor to confirm. *Fix:* use a warning token pair (`--c-warn` text on a light tint, or dark text on amber) with a dark-theme value.
- [x] **UX-87** **Done (AL-20261209-36).** `P2` `S` Admin dashboard (`organization.html`, `_live.html`): the words "Employees", "Open Employees", "Add employee", "Total employees", "Employee" (column) and "employees" (rank rows, Needs attention) are used for the page the glossary and sidebar call "People". *Why:* one place, two names; UX-45 fixed this only for the Super Admin pages. *Rule:* ui-ux-standard §8 (glossary: People), §2 (same word). *Found:* grep `Employees|employee` in the two templates (about 14 hits), 2026-12-07. *Fix:* "People" for the card, link and count labels; "Add person" for the action; keep "employee" only where the glossary allows. Do after UX-55 and UX-72, which remove or rename some of these.
- [x] **UX-88** `P1` `M` **Done, committed in `13df075` and pushed.** Admin, People list (`person_list`), dashboard "Employees" card and "Employees" index (`/dashboard/employees/`, `dashboard_employees`, reached from "View an employee's monitoring"): Merge. Three lists of the same people, each with search or a table, and the index is also the breadcrumb parent of the employee dashboard and the person page. *Why:* the Admin does not know which list is the home, and the monitoring numbers sit in a different place from the name list. *Rule:* ui-ux-standard §0 (one home per object), §0.1 (List: no second list of the same records). *Seen:* read of `organization.html:327-374`, `analytics/dashboard_urls.py:8`, `base.html:613`, 2026-12-07. Related to UX-56, UX-60 and A24 (A24 would add a second nav item for the same people; decide it together with this). *Fix:* make People the one list, add the monitoring columns (status, last seen, productive %) or a "Monitoring" tab to it, point the employee breadcrumbs at People, and drop the index page and its dashboard link.
- [ ] **UX-89** `P1` `S` Admin dashboard, "Top applications", "Top websites" and "Departments" cards: 🔒 Decide. The cards rank names and times, but no decision is written for them, and each name is plain text with no link to a filtered list or to Rules. *Why:* the Admin sees what exists, not what to do, and the figures cannot be opened. *Rule:* ui-ux-standard §0 (decision test), §0.1 (every number links to the filtered list it counts). *Seen:* read of `organization.html:273-292` and `:376-411`, 2026-12-07. UX-56 moves Departments and Top websites but names no decision for Top applications. *Options for the owner:* (A) remove the three cards from the dashboard and keep the data on the employee and team pages; (B) keep Top applications only, with each row linking to Rules when unclassified, and move Departments and Top websites to a tab; (C) keep all three and state the decision each supports. Do not pick one without the owner.
- [x] **UX-90** `P2` `S` **Done (AL-20261209-31).** Admin sidebar (`base.html:609-639`): "Unclassified" sits beside "Rules" although it is the queue that feeds Rules, "Monitoring" holds Screenshots and Rules while the Monitoring settings sit under "Setup" (with Screenshot settings in another place from Screenshots), and "Compliance" is a group of one item. *Why:* the menu follows the tables, not the job, so the Admin looks for a setting in two groups, and the Unclassified count is already an attention item that links there. *Rule:* ui-ux-standard §0.2 (sidebar grouped by job; a child is reached from its parent), §0 (hierarchy matches the data). *Seen:* read of `base.html:609-639`, 2026-12-07. Related to A4. *Fix:* reach Unclassified from a tab or link on Rules (the dashboard attention row already links to it), put Monitoring settings and Screenshot settings together under one "Settings" group, and move Audit logs into it or next to Screenshots as "Records".
- [ ] **UX-91** `P2` `S` Admin dashboard, "Screenshot activity" card, empty state: the card is 357 px high, the chart area is 240 px of blank space and the one sentence "No screenshots were captured in this range." sits at its bottom edge, with no reason and no action although screenshots are Off and the interval, retention and blur are "Not set". *Why:* the Admin sees a large empty box and cannot tell "switched off" from "nothing captured", or what to do. *Rule:* ui-ux-standard §3 (empty: one sentence and the one action that fills it). *Seen:* 1440 px, light and dark, demo organization with screenshots off, 2026-12-07. *Fix:* when there are no captures show only the `.empty` block ("Screenshots are off. Turn them on in Screenshot settings.") and no chart box; when on but empty, say "None captured in this range".
- [ ] **UX-92** `P2` `S` Admin dashboard, "Top applications" card (`.card-body.scroll-y`): the ranking sits in a 340 px box that scrolls inside the page (about 5 of 10 rows visible, scroll height 628 px), the box has no `tabindex`, name or "see all" link, and the rows are not links. *Why:* a scroll box inside a scrolling page hides ranks 6 to 10, and a keyboard-only user may not be able to scroll it (not confirmed here; same defect as UX-71 for the Employees box). *Rule:* ui-ux-standard §6 (keyboard, names), §0.4 (answer first). *Seen:* 1440 px, light and dark, Last 30 days, 2026-12-07. *Fix:* show the top 5 with no inner scroll, or give the box `tabindex="0"` and a label. Links on the rows: see UX-89.
- [ ] **UX-93** `P2` `S` Admin dashboard, "Top applications" and "Team performance" row: the two cards are stretched to the same height (448 px), so Team performance with three teams leaves 192 px (43% of the card) blank under its table, while Top applications scrolls inside its own box. *Why:* a half-empty card beside a crowded one looks unfinished and pushes "Employees" down the page. *Rule:* ui-ux-standard §0.4 (whitespace separates groups, not fills cards), ui-components: Layout. *Seen:* 1440 px, light theme, Last 30 days, 2026-12-07. *Fix:* cap the application list so both cards fit their content (see UX-92), or align the cards to the top without stretching.
- [x] **UX-94** `P2` `S` **Closed, not needed (AL-20261209-12): UX-56 removed the "Device status" card from the dashboard. Counts now link to the filtered Deployment list from the live tiles and Needs attention rows (`?connection=online|offline|pairing_pending|...`). No code change.** Admin dashboard, "Device status" card: the legend counts (Online 6, Offline 4, Pending approval 0) and the centre total "10 devices" are plain text, and the only link is "Manage devices", which opens the Deployment page unfiltered. *Why:* the Admin sees 4 offline PCs but cannot open those 4 devices. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts). *Seen:* 1440 px, light and dark, 2026-12-07. *Fix:* make each legend count a link to the devices list filtered by state. Depends on a status filter on Deployment; UX-55 plans to remove the "Manage devices" button, so these links become the entry point.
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
- [x] **UX-105** `P2` `S` **Done (AL-20261209-06).** Admin dashboard: the key-number tiles refresh every 10 s, but the "Needs attention" panel and the header "Attention" badge are drawn once, so after a change the "Attention required" tile can show 1 while the panel still says "All clear" (or the reverse). *Why:* one figure shows two values on one screen, and a new problem has no row to act on until a reload. *Rule:* ui-ux-standard §0.3 (the same number must match). *Found:* read of `organization.html:185-235` (outside the polled `#live-panel`) and `dashboards.organization_live` (renders `_live.html` only), 2026-12-07. *Related:* UX-58 (definition of the count), UX-76 (announcing the refresh). *Fix:* refresh the badge, the panel and the tiles from one partial, keeping the panel's open or closed state.
- [x] **UX-106** `P2` `S` **Closed as not applicable 2026-12-07 (owner), nothing was built (AL-20261207-15):** the screenshot settings form and `update_policy` refuse to save screenshots on without a complete setup, so this state cannot happen. screenshots/settings.html, incomplete setup (screenshots switched on with the interval, retention or blur missing): the "Finish setup" link from the dashboard lands on a page that marks no missing field; the only hint is a muted sentence, "Screenshots are off until you choose ...", above a ticked "Capture screenshots" box. *Why:* the Admin is sent to fix something and is not shown what. *Rule:* ui-ux-standard §0.1 (Settings: current value and what it affects), §4 (name each bad field), ui-components (`.status` pill, `.field-error`). *Found:* read of `settings.html:7-15`, `forms.py:38-49` and `services.py:81-82`, 2026-12-07. The form and the service refuse to save this state, so it comes only from data written another way. *Fix:* show the state as a `.status.bad` pill with words and list the missing settings next to their fields (do with X7); no default values (DEC-05). *Note:* the dashboard "Finish setup" link was removed (AL-20261207-11); the form refuses to save this state.
- [x] **UX-107** `P2` `S` **Done (AL-20261209-30). Failed-upload wording checked by tests only; not checked in the browser: both themes and 375 px.** screenshots/settings.html, "Which PCs have these settings": a PC with screenshots off, excluded or not set up reads "Monitoring disabled", although activity monitoring may be on, and a failed upload shows its raw error code. *Why:* the Admin reads that all monitoring stopped for that person, and cannot act on a code. *Rule:* ui-ux-standard §1 (no raw codes), §8 (same word, same thing). *Found:* read of `screenshots/views.py:46-53` and `settings.html:31`, 2026-12-07. *Fix:* say "Screenshots off", "Excluded" or "Setup not finished", and map error codes to plain words.
- [ ] **UX-108** `P2` `S` analytics/services.py, Admin dashboard data that nothing renders: `live_status` today figures (`active_today_seconds`, `idle_today_seconds`, `people_active_today`, per-row `app_seconds_today` and `activity_percent_today`), `command_center` `employees`, `monitoring`, the `registered`, `online`, `revoked` and `pending_approval` device counts and the uploaded and failed screenshot counts, and the `people` names in `employees_to_connect`. *Why:* queries run for no screen, the live ones again on every 10 s poll, and a second set of the same counts can drift from the shown ones. *Rule:* ui-ux-standard §0.3 (one figure, one source); beginner-friendly-style. *Found:* grep of each key in templates, views and `static/js` (0 uses; some are read by tests), 2026-12-07. *Related:* UX-84 (activity feeds, not repeated here). *Fix:* remove the keys and their queries and update the tests that read them.
- [x] **UX-109** `P2` `S` **Done (AL-20261209-09).** Admin dashboard wording for a count of one: the attention row reads "1 unclassified app or website need a category", and the header link is named "1 items need attention", which also does not contain its visible text "Attention". *Why:* broken sentences look unfinished, and a voice-control user who says "Attention" may not reach the link. *Rule:* ui-ux-standard §8 (short, correct sentences), §6 (labels and names). *Found:* read of `organization.html:186,227`, 2026-12-07. *Fix:* pluralize the verb and noun, and name the link "Attention: 1 item".
- [ ] **UX-110** `P1` `S` Employee dashboard (own view): the PC connection area is replaced every 4 or 20 seconds, so a ticked "I agree to install WinAgent" box is cleared and keyboard focus is lost before the person presses "Download WinAgent setup"; the Admin dashboard Employees table (30 s) and the person page setup card (10 s) lose focus and scroll position the same way. *Why:* the employee has to race the refresh to give consent, and a `role="alert"` banner inside the same area is inserted again on each refresh. *Rule:* ui-ux-standard §6 (focus is not moved unexpectedly), §4 (typed values stay in the form). *Found:* read of `employee.html:79-87` (the pause condition checks only the password field), `_monitoring_card.html:43-50`, `organization.html:320`, `_setup_card.html:1`, 2026-12-07. Needs a live check. Related: UX-76. *Fix:* refresh only the status text, or skip the refresh while focus or a ticked box is inside the area, and move the alert outside the refreshed region.
- [x] **UX-111** `P1` `S` (done 2026-12-07, AL-20261207-44) Every self-refreshing panel (Admin dashboard tiles and Employees table, employee live status, person setup card, organization figures, employee PC card): a failed refresh shows nothing, and after the session ends the redirect puts the sign-in page inside the panel, or removes the section where `hx-select` finds no match. *Why:* stale figures stay under "Live", or the page breaks with no words and no way back. *Rule:* ui-ux-standard §3 (error: what went wrong and what to do). *Found:* grep `hx-trigger="every` (6 hits), grep `htmx:responseError` (only `gallery.js`), grep `HX-Redirect|HX-Request` (0 hits), read of `accounts/permissions.py:20-24`, 2026-12-07. Needs a live check. *Fix:* one handler in `app.js` for HTMX errors that shows a message, and send `HX-Redirect` to sign-in when an HTMX request has no session.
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
- [x] **UX-124** `P2` `S` **Done (AL-20261209-29).** audit log (Admin and Super Admin): the Description column still prints the record type and number ("User #26"), although UX-47 is closed. *Why:* the reader cannot use an internal ID and wants to know who or what was changed. *Rule:* ui-ux-standard §1 (no developer terms). *Found:* read of `audit/log_list.html:115` and `audit/views.py:98`, 2026-12-07. Related: X3. *Fix:* show the person or organization name, or nothing, and keep the reference in the CSV export only.
- [ ] **UX-125** `P2` `S` audit log: the detail text is cut to one line of 320 px and the rest is only in a hover tooltip. *Why:* a keyboard or touch user cannot read the full entry in the record that exists to be read. *Rule:* ui-ux-standard §6 (keyboard), §0.1 (Log). *Found:* read of `audit/log_list.html:33,114`, 2026-12-07. *Fix:* let the detail wrap.
- [ ] **UX-126** `P2` `S` Admin dashboard: the `?group=` filter and its "Showing: … Show all employees" line are unreachable, because no template links to it since UX-49 removed the Monitoring status section. *Why:* dead markup and code, and a filtered view nobody can open. *Rule:* ui-ux-standard §0.1 (numbers link to the filtered list); beginner-friendly-style. *Found:* grep `group=` in templates (0 links; used by `dashboards.py:287-301` and tests), 2026-12-07. Related: UX-57, UX-108. *Fix:* link the "Monitoring active" tile to it, or remove the filter.
- [ ] **UX-127** `P2` `S` dates and times across the web app: at least six formats (with and without year, seconds or comma; 12-hour on the audit log; "n minutes ago" on the person page), although UX-16 was closed with one shared filter that is not in the code. *Why:* the same moment looks different on each page. *Rule:* ui-ux-standard §1 (one date format). *Found:* grep `|date:` in templates (about 25 hits), grep `format_datetime` in Python (0 hits), 2026-12-07. The time zone itself is X2. *Fix:* one filter, used everywhere, built with X2.
- [ ] **UX-128** `P2` `S` Screenshots, People, Admins, Deployment and Audit log search: the typed name or email goes into the page address, and so into browser history and server request logs. *Why:* personal data stays on shared PCs and in logs. *Rule:* ui-ux-standard §5 (no personal data in URLs). *Found:* read of `_list_bar.html:2`, `screenshots/list.html:94-102`, `deployment.html:131`, `log_list.html:64` (GET search forms), 2026-12-07. *Fix:* ask the owner whether search terms are an accepted exception (then write it in the rule); if not, stop pushing the term to the address.
- [ ] **UX-129** `P2` `S` forms and filters: buttons read only "Create", "Save" or "Show" (organization, department, person, team, monitoring settings, rule rows, Unclassified rows, date filters). *Why:* the label does not say what happens, and rows of "Save" are alike to a screen reader. *Rule:* ui-ux-standard §8 (verbs that say the result). *Found:* grep button text `Save|Create|Show`, 10 hits, 2026-12-07. *Fix:* "Create department", "Save team", "Show these dates", and an `aria-label` with the item name on row buttons.
- [ ] **UX-130** `P2` `S` Deployment page: the sidebar, title and breadcrumb say "Deployment" while the heading says "Deploy WinAgent to PCs". *Why:* two names for one place. *Rule:* ui-ux-standard §0 (one name per place). *Found:* read of `devices/deployment.html:2-3,50`, 2026-12-07. *Fix:* heading "Deployment", with the WinAgent sentence below it.
- [ ] **UX-312** `P2` `S` audit log: "Screenshot exclusion removed" rows show the Description "exclusion 1" (a bare internal row number), and their CSV Record cell is empty. *Why:* the reader cannot use an internal ID, the same problem UX-124 fixed for User and Organization. *Rule:* ui-ux-standard §1 (no developer terms). *Found:* acceptance check of UX-124, 2026-12-09; `screenshots/services.py:122` writes `detail=f"exclusion {exclusion_id}"`. Related: UX-124. *Fix:* write the excluded app or site name in the detail (check it holds no personal data) or leave the detail empty; do not change old entries, they are immutable.
- [ ] **UX-315** `P1` `S` audit log Description (Admin and Super Admin): "Screenshot policy changed" rows print the raw change text, for example "version 10; enabled: True->False; interval_seconds: 300->None; retention_days: 30->None; blur_level: none->" (code field names, Python True/None, an empty value after the arrow, a version number). The text is also cut to one line and the rest is only in a tooltip (UX-125). *Why:* the most sensitive setting change in the product cannot be read by the person it is written for. *Rule:* ui-ux-standard §1 (no developer terms), §8. *Seen:* Admin and Super Admin, 1440 and 375 px, dark, 2026-12-09. Related: UX-124, UX-125. *Fix:* write a sentence per change ("Screenshots turned off. Interval was every 5 min. Blur was none."); show "not set" for an empty value; do not change old entries, they are immutable.
- [ ] **UX-316** `P2` `S` audit log Description (Admin and Super Admin): small wording slips in the column: "1 entries" for a one-row export (no singular), "role employee" and "role admin" in lower case code words on "Membership invited" rows, and a bare "-" for rows with no detail (exclusion added, approval requested, department created) while "exclusion removed" shows "exclusion 3" (UX-312). *Why:* the same column reads three different ways. *Rule:* ui-ux-standard §1, §8 (plain language), §2 (same word, same form). *Seen:* Admin and Super Admin, 1440 px, dark, 2026-12-09. *Fix:* "1 entry" and "N entries", "Role: Employee", and a short plain sentence or the object name in place of "-"; old entries are immutable, so format at display time.
- [x] **UX-317** **Done (AL-20261209-36).** `P2` `S` Admin dashboard, "Attention required" tile (`analytics/_live.html:34`): the line under the number says "kinds of issue, not people or PCs", which tells the Admin what the number is not, and the bar below says "5 open", so tile and bar give two units for one figure. At about 800 px the line wraps to three lines and the tile grows taller than its neighbours. *Why:* a negative, technical line takes longer to read than saying what to do, and "5 open" next to "5 kinds of issue" reads as two different counts. *Rule:* ui-ux-standard §1 (plain language), §8 (short, active sentences), §0.3 (a label says what the number counts). *Seen:* 800 px (pane width), light and dark, Admin (Contoso demo copy), 2026-12-09; contrast of the line is fine (about 5.9:1 dark). *Related:* UX-281, UX-286, UX-290. *Fix:* word the line as "problems to fix" (one problem per kind, the row list below has the sizes), and use the same noun in the bar pill ("5 to fix").
- [x] **UX-131** `P1` `S` base.html, keyboard focus ring on links and buttons (seen on the Admin dashboard's "Open Monitoring settings" and "Monitoring: …" links): the ring is the primary colour at 40% opacity, about 1.9:1 against the background in both themes; the later rule at `base.html:344` overrides the solid ring at line 225. *Why:* a keyboard user can barely see where focus is. *Rule:* ui-ux-standard §6 (UI controls 3:1, visible focus). *Seen:* 1024 px, light and dark, Admin, Tab key, computed outline read and ratio worked from it, 2026-12-07. *Fix:* use the solid `var(--c-primary)` outline for `a`, `button`, `.button` and `.preset`.
- [x] **UX-132** `P1` `S` Admin dashboard, "Needs attention" count pill ("21 open"), light theme: amber text on the amber tint is 4.43:1 for 13 px bold text, just under 4.5:1 (dark theme passes at 5.8:1). *Why:* the count that says whether anything needs the Admin is below the readable minimum. *Rule:* ui-ux-standard §6 (contrast 4.5:1). *Seen:* light theme, computed colours, 2026-12-07. Related: UX-86 (the header badge, a different element). *Fix:* a lighter tint or a darker warning text token for the pill. **Status:** Done (AL-20261208-07).
- [x] **UX-133** `P2` `S` Admin dashboard at 375 px, "Needs attention" row "Monitoring is turned off, so nothing is being collected.": the link "Open Monitoring settings" does not wrap and takes 174 px, so the sentence is squeezed into a 99 px column over five lines. *Why:* the most serious warning on the page is the hardest one to read on a phone. *Rule:* ui-ux-standard §7 (design for 375 px first). *Seen:* 375 px, dark theme, Admin, monitoring off, 2026-12-07. *Fix:* under 600 px, stack each attention row's link below its text.
- [ ] **UX-134** `P2` `S` Admin dashboard, bottom "Monitoring: On, …" line: every day is listed and run into "On" with commas ("On, Mon, Tue, Wed, Thu, Fri 09:00–18:00"), and the zone is the raw identifier (for example "America/Argentina/Buenos_Aires"), so with seven days the line wraps on a phone. *Why:* the Admin has to read a list to learn "every day" or "weekdays". *Rule:* ui-ux-standard §1 (plain language); the UX-53 fix asked for "Mon–Fri". *Seen:* 375, 768 and 1024 px, monitoring on, weekdays and all seven days, 2026-12-07. Related: X2 (which time zone is shown; this ticket is the wording). *Fix:* group consecutive days ("Mon–Fri", "Every day"), separate "On" from the days with a full stop or dot, and show the zone with spaces or its short name.
- [x] **UX-135** `P1` `S` **Done, committed in `cec811e` (AL-20261208-18). The check of other records that read the person's name live was not done.** Screenshot exclusions (Admin): after an excluded employee transfers to another organization, the old organization's exclusion row stays, and the page and its remove dialog show the account's current full name. *Why:* the old organization still sees a person who left, including later name changes. *Rule:* tenant-isolation; ui-ux-standard §5 (no employee data the viewer may not see). *Found:* adversarial test run for UX-95, read of the exclusions page and transfer flow, 2026-12-07; older than UX-95. *Where:* `screenshots/views.py` (`exclusions_page`), `accounts/transfers.py` (`finish_transfer`). *Fix:* remove the old organization's exclusions for the account when the transfer finishes, with an audit entry, in the same transaction. Check other records that read the person's name live after a transfer.
- [x] **UX-136** `P2` `S` **Done (AL-20261209-15).** Admin dashboard, header "Attention" link (`#attention-title`): the jump lands with the "Needs attention" title at the top edge, under the 60 px sticky top bar, so the view shows "Monitoring overview", and the keyboard focus goes to the page body. *Why:* the one link that promises the exceptions list shows another card, and a keyboard user loses their place. *Rule:* ui-ux-standard §6 (a focused element is never covered by a sticky header, WCAG 2.2 2.4.11; focus stays where the user was). *Seen:* 1440 px, light theme, Admin, Enter on the link, 2026-12-07. *Fix:* give `#attention-title` a `scroll-margin-top` larger than the top bar, and move focus to the panel summary after the jump. Severity is P2 because the panel is one scroll above; raise it if the owner counts the focus rule as Major.
- [x] **UX-137** `P2` `S` **Done (AL-20261209-19).** Admin dashboard, "Needs attention" panel: its title is a `span` inside the `summary`, not a heading, so the most important section is missing from the heading outline, while the other cards are `h2`. *Why:* a screen-reader user who moves by heading never reaches the exceptions list, and the outline starts at "Monitoring overview". *Rule:* ui-ux-standard §6 (structure: headings in order, one `h1` per page). *Seen:* 1440 px, light theme, Admin, accessibility tree and the `h2` list, 2026-12-07. *Fix:* put a heading (`h2`) inside the `summary` for the title text, and keep the count pill out of the heading name.
- [ ] **UX-138** `P2` `S` Admin dashboard, "Needs attention" toggle: the summary says "View details" in both states, so with the panel open it still offers to view details. *Why:* the label names an action that is already done, and a screen-reader user cannot tell the panel's state from the label. *Rule:* ui-ux-standard §8 (button labels say the result), §6 (state is announced). *Seen:* 1440 px, light theme, Admin, panel closed and then open, 2026-12-07. *Fix:* show "Hide details" while the panel is open, in the same summary element.
- [ ] **UX-139** `P2` `S` Admin dashboard, Employees card buttons "Export CSV" and "View an employee's monitoring" (the shared `button.secondary` style, also used on other pages): the button edge is 1.23:1 against the card in light theme and 1.38:1 in dark. *Why:* the outline is the only shape that shows where each control is, and a low-vision user may not see the edge. *Rule:* ui-ux-standard §6 (UI controls 3:1). The label text is 17.7:1, so this is not a text contrast fail. *Seen:* 1440 and 375 px, light and dark, Admin (Northwind), 2026-12-07. *Fix:* set the secondary border token in `base.html` so the edge reaches 3:1 against the card in both themes.
- [x] **UX-140** `P1` `S` **Done (AL-20261208-10).** Admin dashboard, Needs attention and the "Monitoring active" tile: seven PCs show "Installed – Pending approval" in the Employees table and the tile reads "0 of 10 active employees", but no exception row asks the Admin to start monitoring for them, and the tile links nowhere. *Why:* the next step for these people is missing from the list meant to show what needs attention, so the figure has no decision behind it. *Rule:* ui-ux-standard §0.1 (dashboard: exceptions first, every number links to the list it counts), §0.3 (one figure, one definition). *Seen:* 1440 and 375 px, Admin (Northwind), 2026-12-07; the four Needs attention rows are the only exceptions shown. *Related:* UX-57, UX-58. *Fix:* add an exception row "n PCs installed, waiting for monitoring to start" linking to Deployment filtered to that state, and link the tile to the same filter. If the start rule is open in architecture §9.3, add only the row and the link, not the rule.
- [ ] **UX-223** `P2` `S` Start monitoring with two PCs (Admin): the click starts the PC seen most recently (`devices/start.py` `_pc_for`), which may not be the one listed as "Ready to start", for example when the other PC has an error and was seen later. *Why:* the Admin clicks Start and the listed PC stays unstarted. *Rule:* ui-ux-standard §0.3. *Found:* backend-permission-reviewer reading the code for UX-140, 2026-12-08; reproduced by the adversarial-tester the same day: after the click the listed PC also drops off the count without having started. *Fix:* decide whether Start should prefer a ready PC.
- [x] **UX-224** `P1` `S` **Done (AL-20261208-20).** Admin dashboard, Needs attention: when a monitoring start is not confirmed within its 10 minutes, the employee's row reads "Error" but the panel can read "All clear", with no row and no link. *Why:* the Admin has to start monitoring again and is not told. *Rule:* ui-ux-standard §0.1 (exceptions first), §0.3. *Found:* reproduced by the adversarial-tester on UX-140, 2026-12-08. *Fix:* add timed-out starts to Needs attention, linking to the PCs concerned.
- [ ] **UX-238** `P3` `S` Monitoring start with two PCs (Admin): a start that timed out on one PC stays open when the retry goes to the other PC, so the old timeout returns to Needs attention once the other PC's monitoring ends. A timed-out PC beside a ready PC also counts in both rows. *Why:* the Admin is asked to act on an old attempt, or twice for one click. *Rule:* ui-ux-standard §0.3. *Found:* backend-permission-reviewer reading the code for UX-224, 2026-12-08; not reproduced. Also (adversarial-tester, read from the code): a start waiting for an offline PC does not make the person busy for "Ready to start", so the dashboard can ask for a start while the person page has no button. *Fix:* decide together with UX-223 which PC Start should use.
- [ ] **UX-239** `P3` `S` Deployment page (Admin), "What to do next": the line shows one hint, and "send a setup link" and "waiting for approval" rank above "start monitoring again". So with the list filtered to timed-out starts, the line can talk about something else. *Why:* the Admin arrives from the dashboard row and the page's own advice does not match the list. *Rule:* ui-ux-standard §0.3, §1. *Found:* acceptance-verifier on UX-224, 2026-12-08. *Fix:* when a filter is applied, give the hint for that filter first.
- [ ] **UX-141** `P2` `S` Deployment page (Admin), "Connection failed" filter, empty state at 375 px: the message and its one action "Clear search and filters" sit in the 860 px table, so the link is cut off at the edge of the scroll box and reached only by sideways scroll. *Why:* on a phone the only way out of an empty filtered list is hidden. *Rule:* ui-ux-standard §3 (empty state has one action), §7 (works at 375 px without hidden controls). *Seen:* 375 px, light, Admin (Northwind demo), 2026-12-07; the same empty row is used for every filter. *Fix:* let the empty row take the box width so the message and action wrap inside view, instead of spanning the 860 px table.
- [x] **UX-142** `P2` `S` **Done (AL-20261208-10).** Deployment page (Admin), Connection filter at 375 px: the selected label prints "Connection fail", so the active filter reads as cut off. *Why:* the Admin cannot read which filter is on. *Rule:* ui-ux-standard §7 (works at 375 px), §1 (plain language). *Seen:* 375 px, light, Admin (Northwind demo), 2026-12-07; the full label shows at 768 px. *Fix:* put the Connection select on its own full-width row below 480 px, as the search box already is.
- [x] **UX-143** `P1` `S` **Committed (2538ea5). Acceptance passed at 1024 px, light theme (AL-20261207-25). 375 px, 768 px and dark theme not checked.** Deployment page (Admin), failed PC row (ZARA-LAPTOP): the action cell says only "Fix on the PC" in a muted span with no error text and no link, and the next step ("Reinstall WinAgent on this PC, or check the PC with IT.") sits under the Monitoring column beside an "Error" pill. *Why:* the Admin sees that a PC failed but cannot act on it from this row. *Rule:* ui-ux-standard §3 (error: what went wrong, what the user can do, a way back), §1 (most important status first); ui-components (row action). *Seen:* Admin (Contoso demo), 1440, 768 and 375 px, light and dark, 2026-12-07; the span is `devices/deployment.html:187`. *Related:* A19, UX-60. *Fix:* put the next step in the Action cell as a text action (for example "Reinstall WinAgent", linking to the install command) and "Check with IT" in plain words; keep the Monitoring column for monitoring state only.
- [x] **UX-144** `P1` `S` **Committed (6f01124). Acceptance passed (AL-20261207-25). UX-147 (monitoring state on two pages) still open.** Deployment page and Person page (Admin), the same PC: Deployment shows "Connection failed" and monitoring "Error", while the Person page for that employee shows "PC online" and "Monitoring on" with the same last-seen time. *Why:* the Admin cannot tell whether the PC is broken, and the two pages point to different decisions. *Rule:* ui-ux-standard §0.3 (one figure, one definition, the same number on two pages must match), §0.2 (cross-links go to one home). *Seen:* Admin (Contoso demo, employee account Zara Ahmed), 1440 px, light, 2026-12-07; Deployment "Last seen 7 Dec 15:37", Person page "Last seen 7 Dec, 15:37:34". *Related:* UX-72, UX-117. *Fix:* compute the PC connection state once and use the same words and source on both pages, and show the error on the Person page PC status.
- [ ] **UX-145** `P2` `S` Deployment page (Admin), Person column at 375 px: the email breaks inside a word ("zara.ahmed@contos" then "o.demo") because the cell has no break point. *Why:* the address is harder to read and looks broken. *Rule:* ui-ux-standard §7 (works at 375 px), §1 (clear presentation). *Seen:* 375 px, light and dark, Admin (Contoso demo), 2026-12-07. *Fix:* allow the email line to wrap at the "@" or break at the domain, without breaking in the middle of the local part.
- [x] **UX-146** `P2` `S` **Done (AL-20261207-23, live check AL-20261207-24).** Deployment page (Admin), failed-PC row at 375 px: the Action cell with "Reinstall WinAgent on this PC, or check the PC with IT." sits off-screen to the right inside the table box, so the only next step is reached by sideways scroll. *Why:* on a phone the Admin cannot see what to do about a failed PC without scrolling a table. *Rule:* ui-ux-standard §7 (works at 375 px, no hidden controls), §3 (error: what the user can do). *Seen:* 375 px, light, Admin (Contoso demo), 2026-12-07; the link starts at about 671 px in a 375 px viewport. *Fix:* on narrow widths, show the Action text under the Person and PC cells in the same row, instead of as the last column of the scroll box.
- [ ] **UX-147** `P2` `S` Deployment page (Admin), failed-PC row: the Monitoring column reads "Device offline" while the Connection cell reads "Connection failed" and the Person page for the same PC reads "PC reported an error" with "Monitoring on". *Why:* the Admin gets three different words for one PC, and the monitoring state on the Deployment page does not match the Person page. *Rule:* ui-ux-standard §0.3 (one figure, one definition, the same label on two pages), §1 (plain status). *Seen:* 1440 and 375 px, light, Admin (Contoso demo), 2026-12-07; related to UX-144 (live check). Severity P2 chosen because the meaning of "monitoring" in the column is unclear, so the lower level is used. *Fix:* define the Monitoring column as the monitoring state the Person page uses (on, off or no data) and keep the device connection only in the Connection column.
- [x] **UX-148** `P1` `S` **Done (AL-20261208-13; checked in the running app, AL-20261208-15).** Admin dashboard, Employees table: PC state was read for the first 200 names only, while the table lists every employee, so everyone from the 201st name showed "Not connected", "never" and no current window, even with a collecting PC. The `?group=` views from the monitoring counts used the same rows, so they listed or left out the wrong people. *Why:* the Admin is told a monitored PC is not connected. *Rule:* ui-ux-standard §0.3 (one figure, one definition and source). *Found:* code read (AL-20261207-31), reproduced with 202 employees, 2026-12-07. *Acceptance:* with more than 200 employees, every row shows that employee's real PC state, and the active and inactive group views include the right people. *Fix:* remove `LIVE_ROW_LIMIT` in `analytics/services.py`. Paging the table was not done: it changes the screen, and the table's future home is UX-88.
- [ ] **UX-160** `P2` `S` Admin dashboard, Employees card: the section and the table's scroll box inside it are both region landmarks named "Employees". *Why:* a screen-reader user hears two nested "Employees" regions and cannot tell the card from the scrolling table. *Rule:* ui-ux-standard §6 (landmarks, labels and names). *Found:* read of `analytics/organization.html:299,311` (both `aria-labelledby="employees-title"`), 2026-12-07; noted without a ticket in AL-20261207-31. *Fix:* give the scroll box its own name, for example `aria-label="Employees table"`.
- [ ] **UX-161** `P2` `S` Admin dashboard, Employees table: since the UX-71 fix removed the height limit, the table adds one row per employee to the page with no row limit or paging, and its column headings scroll out of view. *Why:* in a large organization the Admin scrolls past every person to reach the end of the dashboard and loses which column is which. *Rule:* ui-ux-standard §0.1 (dashboard: no full lists; a list has paging), §0.4. *Found:* read of `analytics/organization.html:128,317` and `analytics/dashboards.py:255-257`, 2026-12-07. Related: UX-88 (People is the one list), UX-56 (owner kept this table on the dashboard), UX-73 (no count in the title). *Fix:* keep the table, show a short worst-first set of rows, and link to People for the full list.
- [ ] **UX-162** `P2` `S` Admin dashboard, Employees table: the pinned name cell has its own solid background, so the row hover highlight stops before the name. *Why:* the highlight that helps follow a row across eight columns does not reach the cell that says whose row it is. *Rule:* ui-ux-standard §2 (tables look and behave the same). *Found:* read of `analytics/organization.html:132` against `base.html:308`, 2026-12-07; needs a live check. *Fix:* give the name cell the same tint on `tr:hover`, mixed over `--c-surface` so it stays solid.
- [x] **UX-163** `P2` `S` (done 2026-12-08, AL-20261208-06) Admin dashboard, Employees table, "Current window" column: a long application name is cut at 150 px and the full text is only in a hover tooltip. *Why:* a keyboard or touch user cannot read which application it is. *Rule:* ui-ux-standard §6 (keyboard). *Found:* read of `analytics/organization.html:142,329`, 2026-12-07. *Fix:* let the name wrap, as the Employee and Monitoring columns do.
- [x] **UX-150** `P2` `S` (done 2026-12-08, AL-20261208-06) Admin dashboard, Employees table at 1280 and 768 px: the table is 971 px wide in a 915 or 691 px box, so "Activity" (and at 768 px more columns) is out of view, and since the UX-71 fix removed the height limit the sideways scrollbar sits under the last row, below the visible screen at 1280 by 800. *Why:* a mouse user sees a cut column with no control to reach it until they scroll past every employee. *Rule:* ui-ux-standard §7 (wide tables scroll inside their own box), §1. *Seen:* 1280 by 800 (light and dark) and 768 px (dark), Admin (Northwind demo, 11 rows), 2026-12-07; no sideways scroll at 1440 px. Related: UX-161. *Fix:* make the table fit the box at 1280 px (the 960 px minimum width and wide cell padding keep it from shrinking), or keep the scrollbar reachable (stacked rows on narrow boxes).
- [x] **UX-151** `P2` `S` (done 2026-12-08, AL-20261208-04) Admin dashboard, Employees table scrolled sideways: fragments of the scrolled cells (parts of letters and dots) show in a thin strip to the left of the pinned name column. *Why:* the pinned column added by the UX-71 fix looks broken. *Rule:* ui-ux-standard §7 (wide tables), §9. *Seen:* 375 px light and 768 px dark, Admin (Northwind demo), screen scale 1.5, 2026-12-07. *Fix:* cover the left edge of the pinned cells (for example `border-collapse: separate` with zero spacing on this table) and check again at 100% and 150% scale.
- [x] **UX-152** `P2` `S` **Done (AL-20261209-16), checked live at 1280 by 800 and 375 px (AL-20261209-18).** Admin dashboard, Employees table, keyboard: Shift+Tab to a name that is above the view leaves the focused link fully under the 60 px sticky top bar, and the page does not scroll. *Why:* a keyboard user moving back up the list cannot see which name has focus. *Rule:* ui-ux-standard §6 (focus not hidden, WCAG 2.2 2.4.11). *Seen:* 1280 by 800, dark, Admin (Northwind demo), 2026-12-07; the cause is page-wide (`scroll-padding-top` is not set) and older than UX-71. Related: UX-136. *Fix:* set `scroll-padding-top` to the top bar height in `base.html`.
- [ ] **UX-153** `P2` `S` Admin dashboard, Employees card at 375 px: the "Add employee" and "Export CSV" links are 35 px high. *Why:* the two actions of the card are smaller than the touch minimum, while buttons elsewhere grow to 44 px on a phone. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts). *Seen:* 375 px, light, Admin (Northwind demo), 2026-12-07. Related: UX-68 (the 20 px name and text links). *Fix:* give `.card-actions a` a 44 px minimum height below 640 px.
- [x] **UX-164** `P1` `S` (done 2026-12-07, AL-20261207-44) Admin dashboard tiles (Admin) and organization figures (Super Admin), failed refresh (UX-111): the "Live. Updated" and "Live · updated" lines stay on screen under the "Live updates have stopped" note, because the rule that hides them is no longer in `templates/base.html` (it hid the line at the start of this audit and was gone after the file was rewritten the same day). *Why:* one panel says both that it is live and that it has stopped. *Rule:* ui-ux-standard §3 (error state) and §0.3 (a label says what is true). *Seen:* 375 and 768 px, light and dark, Admin and Super Admin, 2026-12-07. *Fix:* restore `.refresh-note ~ .live-note, .refresh-note ~ .org-fig-foot { display: none; }` and rerun `analytics/tests/test_panel_refresh_sign_in.py`.
- [x] **UX-165** `P2` `S` (done 2026-12-07, AL-20261207-44) Every self-refreshing panel, failed refresh note (UX-111): it says "Live updates have stopped" and "Reload the page to try again", but the panel keeps retrying and the note clears by itself when the server returns; a reload while the connection is still down replaces the page with an empty error page. It also gives no time for the figures on screen. *Why:* the user is told to do something that is not needed and can lose the last figures, and cannot tell how old they are. *Rule:* ui-ux-standard §8 (say what happened and what to do) and §1 (time zone and time when it matters). *Seen:* organization figures and employee PC card recovering without a reload, Super Admin and Employee, 2026-12-07. *Fix:* say that the panel could not update, shows the last figures received and will keep trying, and keep the last successful time next to it.
- [ ] **UX-166** `P2` `S` (the late text fill is built, AL-20261207-44; not tested with a screen reader) Every self-refreshing panel, failed refresh note (UX-111), screen readers: the `role="status"` paragraph is created with its text already inside and no live region exists before it, its removal on recovery is silent, and the Admin dashboard adds two identical ones. *Why:* many screen readers do not announce a live region that arrives already filled, so the user may never learn the figures are old. *Rule:* ui-ux-standard §6 (live updates announce through `aria-live`), WCAG 4.1.3. *Seen:* DOM of all five pages with the server stopped, 2026-12-07; not tested with a screen reader, so rated low. *Fix:* keep one empty `role="status"` region in `base.html`, write the failure and the recovery into it once, and leave the visible notes without a role.
- [ ] **UX-167** `P2` `S` Employee monitoring page and Profile (Admin): the breadcrumb says People but the sidebar marks Dashboard. *Rule:* ui-ux-standard §2.
- [ ] **UX-168** `P2` `S` Employee monitoring page (Manager): the breadcrumb has no step back to the team. *Rule:* ui-ux-standard §0.1 (Detail).
- [ ] **UX-169** `P2` `S` People list: Managers' rows show "-" under Monitoring, Last seen and Productive today with no explanation. *Rule:* ui-ux-standard §1.
- [ ] **UX-170** `P2` `S` People list: Monitoring, Last seen and Productive today cannot be sorted or filtered. *Rule:* ui-ux-standard §0.1 (List).
- [ ] **UX-171** `P2` `S` Employee monitoring page at 375 px: "Screenshots" and "Profile" are 31 to 32 px high. *Rule:* ui-ux-standard §6 (targets).
- [ ] **UX-172** `P2` `S` base.html, checkboxes with keyboard focus: `input:focus` sets `outline: none`, leaving only an 18% shadow (about 1.3:1), for example on the consent checkbox in `devices/_monitoring_card.html`. *Why:* a keyboard user cannot see which box is focused. *Rule:* ui-ux-standard §6 (visible focus, 3:1). *Found:* adversarial-tester on UX-131, computed styles in headless Edge, 2026-12-07. *Fix:* give checkboxes and radios the solid `var(--c-primary)` outline.
- [ ] **UX-180** `P1` `S` base.html, closed mobile menu, keyboard (every signed-in page below 900 px): the menu is only moved off screen, so its links and group headings stay in the Tab order and take focus where the ring cannot be seen. *Why:* a keyboard user presses Tab many times with no visible focus before reaching the page, unless they use the skip link. *Rule:* ui-ux-standard §6 (visible focus, keyboard), §7 (375 px). *Seen:* 375 px, Admin (Northwind demo), 2026-12-07: the fourth Tab on Screenshots focuses "Dashboard" left of the screen; older than UX-131. Related: UX-13 (the open menu). *Fix:* set `visibility: hidden` (or `inert`) on the closed menu below 900 px and remove it when the menu opens.
- [ ] **UX-190** `P2` `S` base.html, text fields, selects and text areas in a Windows contrast theme (forced colours): `input:focus, select:focus, textarea:focus` sets `outline: none`, and the replacement is only a border colour and a `box-shadow`, which forced colours override or drop. *Why:* a keyboard user of a contrast theme cannot see which field has focus. *Rule:* ui-ux-standard §6 (visible focus on every focusable element). *Found:* read of `base.html:316`, grep `forced-colors` in templates (0 hits), 2026-12-07; not checked in a browser. Related: UX-172 (checkboxes, all themes). *Fix:* use `outline: 2px solid transparent` instead of `outline: none`.
- [ ] **UX-191** `P2` `S` Screenshots gallery, thumbnail with keyboard focus: the card draws the ring, but the button inside still takes the shared outline, which the card cuts off on three sides, so its lower edge should show as a second line under the image. *Why:* the focused card looks like it has a stray divider. *Rule:* ui-components (one look for the same state). *Found:* read of `screenshots/list.html:24-46` and `base.html:347` after UX-131, 2026-12-07; worked out from the CSS, not seen in a browser. *Fix:* add `.shot-thumb:focus-visible { outline-color: transparent; }` inside `@supports selector(:has(*))`.
- [ ] **UX-192** `P2` `S` Focus ring thickness: links and buttons get 3 px from the shared rule, but menu summaries and the password toggle get 2 px, and `productivity/rule_list.html` has its own 2 px rule that also overrides the shared ring on its links and buttons. *Why:* the same state looks different from page to page, and the copies can drift again, as in UX-131. *Rule:* ui-components (a page never invents its own version). *Found:* grep `focus-visible` in templates, `base.html:228,323,347` and `rule_list.html:80-81`, 2026-12-07. *Fix:* keep one shared ring rule in `base.html` and delete the page copy.
- [ ] **UX-193** `P2` `S` Admin dashboard live panel: `live_status` builds a row for every employee, with today's app and activity figures, and the 10-second refresh (`organization_live`) never shows them. *Why:* each open Admin dashboard repeats this work for the whole organization every 10 seconds, and it grows with headcount now that UX-148 removed the 200 limit. *Found:* `backend-permission-reviewer` on UX-148, 2026-12-08. *Fix:* build the employee rows in `organization_dashboard` only, outside `live_status`.
- [ ] **UX-213** `P2` `S` Person setup card against the People "Setup" column: the card marks "Sign-in link emailed" Done for any setup window ever (after a revoke, a failed email or the employee's own download), while People then says "Not set up", or says "Setup link sent" although no email left. *Why:* the Admin cannot tell whether the person has a link, and may wait instead of sending one. *Rule:* ui-ux-standard §0.3. *Seen:* read of `devices/services.py:218,260-269`, `devices/views.py:79-90`, 2026-12-08; the People label is new with UX-60, the card step is older. Related: A19 (the "Next:" text). *Fix:* use one rule for both places and say "link sent" only when the email was sent.
- [ ] **UX-214** `P2` `S` People "Set up" and Deployment "Open setup" links (Admin): both open the top of the person page, where the setup card is the third card, and "Open setup" also shows on PCs that are already monitored. *Why:* the Admin has to scroll to find the button, and healthy rows seem to need setup. *Rule:* ui-ux-standard §8 (say what the link does), §0.2 (cross-links go to the object's home). *Seen:* read of `person_list.html:22`, `deployment.html:175`, `person_detail.html:5-42`, 2026-12-08; introduced by UX-60. Not seen live. *Fix:* link to `#setup-status`, and show the setup wording only where there is a setup action (otherwise "Open profile").
- [ ] **UX-215** `P2` `S` Person page after "Send setup link" or "Start monitoring" (Admin): the page stays on the person with a People breadcrumb, so there is no way back to the filtered list the Admin was working through ("PCs waiting to start", "Not connected now"). *Why:* each next person means finding the list and filter again. *Rule:* ui-ux-standard §0.1 (Detail: breadcrumb to the parent), §0.2. *Seen:* read of `devices/views.py:95,555`, `person_detail.html:3`, 2026-12-08; introduced by UX-60 (setup actions moved off the list). *Fix:* a "Back to the list" link that keeps the filter, like the existing `?from=monitoring` link; no setup buttons on the lists.
- [ ] **UX-218** `P1` `S` Deployment page (Admin), tiles and "Setup progress": Remove one. The four steps repeat the tile numbers (active employees, with a PC, connected, monitoring active) on the same screen, and no tile links anywhere. *Why:* the same figures twice, with no list to act on, push the PC table far down. *Rule:* ui-ux-standard §0 (decision test), §0.1 (every number links to its list). *Seen:* read of `deployment.html:69-91`, `devices/views.py:429-442`, 2026-12-08; older than UX-60, which left these person figures on a PC page. Related: UX-202. *Fix:* keep the "What to do next" line with a link, and drop the tiles.
- [x] **UX-219** `P2` `S` Admin dashboard, "Needs attention": an offline PC of an active employee is counted in "n devices disconnected" and again in "n active employees with no connected PC", and both are added to the badge. *Why:* one problem reads as two. *Rule:* ui-ux-standard §0.3. *Seen:* read of `analytics/services.py:651-661`, `organization.html:241-246`, 2026-12-08; older than UX-60. Related: UX-58, UX-59. *Fix:* split the rows so they do not overlap (never set up, and PC offline with a link to Deployment filtered to offline).
- [ ] **UX-220** `P2` `S` Deployment page (Admin), failed-PC row: the row has no link to the person page, where Revoke and Start monitoring are; the name opens the monitoring view. *Why:* the Admin has to go through another page to act on the broken PC. *Rule:* ui-ux-standard §0.2 (cross-links go to the object's home). *Seen:* read of `deployment.html:168,174-175`, 2026-12-08; not confirmed whether UX-60 or UX-143 left it out. Related: UX-207 (the installer link on the same row). *Fix:* add "Open profile" to the row when the person can be opened.
- [ ] **UX-221** `P2` `M` 🔒 Deployment page (Admin): Decide. Since UX-60 it is the home of the PC list, but the menu calls it "Deployment" under Setup, the list sits under the install token and command, and revoking a PC is only on the person page. *Why:* an Admin looking for a PC has no menu item that says so. *Rule:* ui-ux-standard §0 (one name per place; one home that lists and manages), §0.1 (one archetype per screen). *Seen:* read of `base.html:647`, `deployment.html:59-186`, `person_detail.html:44-69`, 2026-12-08. *Options for the owner:* (A) a "Devices" list page and a separate "Install WinAgent" page; (B) one page named "Devices", table first and install steps below; (C) keep it as it is and accept the person page as the place that manages a PC.
- [ ] **UX-222** `P2` `S` Deployment page (Admin), "What to do next": it never mentions failed or offline PCs (it can say "nothing" or "wait for the PCs to connect"), and it ignores waiting PCs when no setup window is open although the table and dashboard show them. *Why:* the page's advice contradicts its own table. *Rule:* ui-ux-standard §0.1 (worst first; "All clear" only when true). *Seen:* read of `deployment.html:89`, `devices/views.py:240-241,295-299`, 2026-12-08; older than UX-60. *Fix:* build the sentence from the table rows, errors first, with a link to that filter.
- [ ] **UX-200** `P1` `S` 🔒 Employee PC card, consent box (`devices/_monitoring_card.html:47`) and "Approve this PC?" card (`:7-13`): the only description at the point of consent is "It shows only status and app or window names, never what you type", with no word on websites or screenshots, and the approve card does not say what is collected. *Why:* the Admin can now start monitoring without asking again, so this is the employee's last choice, and it names less than the product can collect. *Rule:* ui-ux-standard §5 (the employee can see what is collected), §8 (say what is done with the data where it is collected). *Found:* read of the card and of `analytics/employee.html`, 2026-12-08. *Related:* E2, E3, DEC-17d. *Fix:* the owner approves the wording (DEC-17d); then say on both cards what can be collected under the organization's settings.
- [x] **UX-201** `P2` `S` **Fixed with UX-60 (AL-20261208-13), committed in `6e94d35`.** People list (`workforce/person_list.html:22,24`): the "Setup" and "Monitoring" columns describe the same PC in different words ("Offline" beside "Connection lost"; "Error" with two definitions), Setup is plain text while Monitoring is a status pill, and Setup reads the newest PC while Monitoring reads the collecting one, so a person with two PCs can show "Error" beside "Monitoring active". *Why:* the Admin cannot tell whether the PC works. *Rule:* ui-ux-standard §0.3 (one figure, one definition and source), §2; ui-components (status pill). *Found:* read of `devices/services.py` (`people_setup_states`) and `devices/start.py` (`latest_pc_statuses`), 2026-12-08. *Related:* UX-72, UX-147. *Fix:* let Setup answer only "is a PC set up" (Not set up, Setup link sent, PC set up) and leave the PC's state to the Monitoring pill.
- [ ] **UX-202** `P2` `S` Deployment page tiles (`devices/deployment.html:73-74`): "Devices connected" and "Devices pending setup" count people (one latest PC each), while the table below lists every PC. *Why:* a person with two PCs makes the tile and the table disagree. *Rule:* ui-ux-standard §0.3 (a label says what the number counts). *Found:* read of `devices/views.py` (`_deployment_summary` over `person_rows`, table from `_pc_rows`), 2026-12-08. *Fix:* label them "Employees with a connected PC" and "Employees not yet monitored", or count PCs.
- [ ] **UX-203** `P2` `S` Person page setup card (`workforce/_setup_card.html:15-29,37-42`): there is no text for a PC that is offline, so the pill says "Connection lost" and the line under it says "Click Start monitoring to turn it on". *Why:* the Admin starts a PC that is off, and the start runs out after 10 minutes. *Rule:* ui-ux-standard §3 (every state is designed). *Found:* states in `devices/start.py` against the card's branches, 2026-12-08. *Fix:* add a `device_offline` branch that says to turn the PC on first.
- [ ] **UX-204** `P2` `S` People list, Setup column: Deployment tells the Admin to find "each person marked Not set up", but the People list cannot filter or sort by setup state, and the row's "Set up" link opens the same page as the name and is a small inline target on a phone, also after "Setup link sent". *Why:* in a long list the Admin pages through everyone to find who is left. *Rule:* ui-ux-standard §0.1 (List: filter and sort), §6 (targets). *Found:* read of `person_list.html:22`, `workforce/views.py` (`PERSON_COLUMNS`, filters) and `deployment.html:89`, 2026-12-08. *Related:* UX-68, UX-170. *Fix:* add a "Setup" filter, link the Deployment sentence to it, and give the row link the `.monitoring-link` target size.
- [ ] **UX-205** `P2` `S` Setup email (`devices/setup_invitation.txt:5-7`): the steps are "sign in" and then "approve when your computer asks to connect", with no step to download and install WinAgent. *Why:* an employee waits for a request that never comes if nothing is installed. *Rule:* ui-ux-standard §1, §8 (say what to do). *Found:* read of the email against `_setup_card.html:33` and `_monitoring_card.html:34`, 2026-12-08. *Fix:* add "Download and install WinAgent from your dashboard" as step 2.
- [ ] **UX-206** `P2` `S` Deployment page, PC waiting for approval (`devices/deployment.html:176`): the row says "Not approved yet" yet its action says to send a setup link "from the employee's page", with no employee and no link. *Why:* the Admin does not know whose page to open. *Rule:* ui-ux-standard §8, §3 (what the user can do). *Found:* read of `devices/views.py` (`_waiting_pc_rows`), 2026-12-08. *Fix:* "Ask the owner of this PC to sign in and approve it", with a link to People.
- [ ] **UX-207** `P2` `S` Deployment page, failed PC row (`devices/deployment.html:174`): "Reinstall WinAgent" links to the installer download even when the installer is not on the server, and that address then returns "not found". *Why:* the one recovery action leads to a dead end. *Rule:* ui-ux-standard §3 (error: a way back). *Found:* read of `:131` (link guarded by `installer_ready`), `:174` (not guarded) and `deployment_installer`, 2026-12-08. *Fix:* use the same `installer_ready` check and show plain text otherwise.
- [ ] **UX-208** `P2` `S` Employee PC card, connection steps (`devices/_monitoring_card.html:36-37`): before the download, steps 1 and 2 are both marked as the current step. *Why:* a screen reader hears two current steps, and the employee sees two highlighted. *Rule:* ui-ux-standard §6 (state is announced correctly). *Found:* read of the template, 2026-12-08. *Fix:* mark step 2 current only when `setup_open`.
- [ ] **UX-209** `P2` `S` Deployment page, "Make a new token" (`devices/deployment.html:111`): the confirm dialog's button says "Continue" and is not styled as a danger action, although the old token stops working. *Why:* the button does not say what it does. *Rule:* ui-components (confirmation dialog contract), ui-ux-standard §8. *Found:* read of the form against `app.js` (`openConfirm`), 2026-12-08. *Fix:* add `data-confirm-label="Make new token"` and `data-confirm-danger` when a token exists.
- [ ] **UX-210** `P2` `M` Deployment page, PC table (`devices/deployment.html:5-57,143-185`): it has its own table and filter-bar styles instead of `.data-table`, `_list_bar.html` and `_list_footer.html`, and has no sort or paging. *Why:* the PC list behaves unlike other lists and renders every PC at once. *Rule:* ui-ux-standard §0.1 (List: sort, paging), §2; ui-components (list page). *Found:* read of the template, 2026-12-08. *Related:* UX-4. *Fix:* move it to the shared list pieces.
- [x] **UX-230** `P1` `S` **Fixed with UX-60 (AL-20261208-13), committed in `99844c6`.** Deployment page (Admin), "Employees with a PC" tile and "WinAgent installed (n of m)": a person with an open setup link is counted as having a PC as soon as any PC waits for approval (9 shown while 8 people have a PC and the People list says "Setup link sent"). *Why:* the Admin believes the person has installed, although nobody has approved that PC and it may belong to someone else. *Rule:* ui-ux-standard §0.3 (a label says what the number counts; the same figure on two pages must match). *Seen:* 1440 px, light, Admin (Northwind demo copy), 2026-12-08; the "Employees with a PC" label is new with UX-60. *Related:* UX-202, UX-218. *Fix:* count only people with an active PC record.
- [x] **UX-231** `P2` `S` **Fixed with UX-60 (AL-20261208-13), committed in `ea7ed84`.** Person setup card (Admin), "Start requested" state: "Start monitoring" is still offered, but while a start is pending it creates nothing, and the toast still says the PC must check in within 10 minutes. *Why:* the Admin thinks a new 10 minutes began, although the earlier start keeps running down and then fails. *Rule:* ui-ux-standard §3 (success says what changed), §8. *Seen:* 1440 px, light, Admin (Northwind demo copy), 2026-12-08; one pending start before and after the click, with 576 s left after it; introduced with the direct start (AL-20261208-05). *Fix:* hide the button while a start is pending, or say how long the pending start has left.
- [ ] **UX-232** `P2` `S` Deployment page (Admin), "Start sent, PC offline" row: the line under it says only "Waiting for the PC to come online", while the person card, the toast and the employee card say the start ends after 10 minutes. *Why:* the Admin waits for a start that has already run out. *Rule:* ui-ux-standard §8, §2 (the same words for the same state). *Seen:* 1440 px, light, Admin (Northwind demo copy), 2026-12-08. *Related:* UX-203. *Fix:* for this state show the 10-minute limit, or the time the start ends.
- [ ] **UX-233** `P2` `S` People list (Admin) at 1440 px: the new "Setup" column makes the table 1148 px wide in a 1075 px box, so "Productive today" is cut off and needs sideways scroll (with the column hidden the table fits). *Why:* a figure is out of view on a normal desktop screen. *Rule:* ui-ux-standard §7 (works at 1440 px), §0.4. *Seen:* 1440 by 900, light, Admin (Northwind demo copy), 2026-12-08; introduced by UX-60. *Related:* UX-201. *Fix:* merge Setup into the Monitoring cell, or let the name and email share one cell.
- [ ] **UX-234** `P2` `S` Deployment page (Admin), PC table at 768 px: the table keeps a 860 px minimum width in a 691 px box, so the Action column ("Open setup", "Reinstall WinAgent") is cut off. *Why:* the only action of each row is reached by sideways scroll, with the scrollbar under the last row. *Rule:* ui-ux-standard §7 (works at 768 px). *Seen:* 768 px, dark, Admin (Northwind demo copy), 2026-12-08. *Related:* UX-145, UX-146, UX-210. *Fix:* use the stacked rows up to the width where the table fits, or drop the minimum width now that a column is gone.
- [ ] **UX-235** `P2` `S` Deployment page (Admin) at 375 px: the "Open setup" row link is 25 px high. *Why:* the row's only action is hard to tap. *Rule:* ui-ux-standard §6 (targets 44 px on touch layouts). *Seen:* 375 px, dark, Admin (Northwind demo copy), 2026-12-08; introduced by UX-60. *Related:* UX-204, UX-214. *Fix:* give the link the same touch height as the shared row actions.
- [ ] **UX-236** `P2` `S` Person setup card (Admin), installed PC: two lines in a row say it is installed and registered ("WinAgent is installed and registered. Click Start monitoring..." and "Their PC is installed and registered..."), and the second also shows under the Error, Connection lost and Start requested texts. *Why:* the repeated text hides the one line that differs, the actual state. *Rule:* ui-ux-standard §1, §8 (short sentences). *Seen:* 1440 px, light, Admin (Northwind demo copy), 2026-12-08. *Related:* UX-203, A19. *Fix:* keep one state line, and reduce the help under the button to "The employee is not asked."
- [ ] **UX-237** `P2` `S` "Start monitoring?" dialog (Admin): it says "To stop it before the monitoring time ends, revoke the PC", but neither the dialog nor the card says how long the monitoring time is. *Why:* the Admin confirms without knowing how long collection will run. *Rule:* ui-ux-standard §4 (show the consequence before a risky action), ui-components (confirmation dialog contract). *Seen:* 1440 and 375 px, light, Admin (Northwind demo copy), 2026-12-08; introduced with the direct start (AL-20261208-05). *Related:* A4. *Fix:* name the organization's configured duration in the dialog.
- [x] **UX-240** `P2` `S` **Done (AL-20261209-34).** Admin dashboard and Deployment page, a timed-out monitoring start: one state has three names. The Needs attention row says "monitoring start not confirmed in time", the Deployment filter says "Start timed out", and the Monitoring pill on the filtered rows (and in the dashboard Employees table) says only "Error". *Why:* the Admin follows the row to a list where every PC reads "Error" and cannot tell a start that ran out from a broken agent. *Rule:* ui-ux-standard §2 (one word for one thing), §3 (never the word "error" alone). *Found:* read of `analytics/organization.html:236`, `devices/views.py:181,203` (UX-224 change), 2026-12-08; the "Error" pill was also seen live in AL-20261208-22. *Related:* UX-147. *Fix:* give the timed-out state its own label ("Start timed out") in `MONITORING_LABELS` and use the same words in the dashboard row.
- [ ] **UX-241** `P2` `S` Deployment page (Admin), "What to do next" for timed-out starts: it says "Open that person's page", with no person named and no link, and in the singular when several starts ran out; the setup-link branch of the same line links to its list. *Why:* the Admin has to find the people in the table without being shown the filter. *Rule:* ui-ux-standard §8 (say what to do), §0.1 (a figure links to the list it counts). *Found:* read of `devices/deployment.html:89` (UX-224 change), 2026-12-08. *Related:* UX-222, UX-239. *Fix:* "Start monitoring again for the PCs listed under Start timed out", linking to `?connection=start_timed_out#employees`.
- [x] **UX-242** `P2` `S` Admin dashboard, Needs attention: the new timed-out row (`bad`) sits below "waiting for an employee to approve" and between two plain rows, and the older `bad` rows (no connected PC, disconnected, errors) also follow plain rows. *Why:* the rows that need action most are not read first. *Rule:* ui-ux-standard §0.1 (dashboard: exceptions worst first). *Found:* read of `analytics/organization.html:229-254` (UX-224 change added line 235), 2026-12-08. *Fix:* list every `bad` row before the plain and `info` rows.
- [ ] **UX-243** `P2` `S` Deployment page (Admin), filter select: it is named "Connection" and starts with "All connection states", but "Ready to start" (UX-140) and now "Start timed out" (UX-224) are monitoring states. With "Start timed out" chosen, every row reads "Device connected" in the Connection column, and the state the filter names is in the Monitoring column. *Why:* one control mixes two kinds of state, so the Admin cannot tell which column the filter matches, and each new monitoring state adds to the mix. *Rule:* ui-ux-standard §0 (one name per place; a label says what it holds), §0.1 (List: filter). *Found:* read of `devices/views.py:173-182` (`CONNECTION_FILTERS`) and `devices/deployment.html:145-146,170-171`, 2026-12-08. *Related:* UX-210 (shared list bar), UX-240 (the pill word). *Fix:* name the select "Status" with two option groups, "Connection" and "Monitoring", or add a second "Monitoring" select. Keep the `connection=` values so the dashboard links keep working.
- [x] **UX-244** `P3` `S` **Done (AL-20261208-23).** Deployment page (Admin), "What to do next" with two PCs: the hint counts timed-out starts from each person's one latest PC (`devices/views.py` `_deployment_summary`), while the dashboard row and the filter count every PC (`timed_out_start_ids`). So when the person's other PC has an agent error and was seen later, the row and the list show a timed-out start and the hint does not mention it. *Why:* the page's advice can disagree with the row that sent the Admin there. *Rule:* ui-ux-standard §0.3 (one figure, one definition and source). *Found:* read of `devices/views.py:302,311-326,383` and `devices/start.py:37-82` (UX-224 change), 2026-12-08; not reproduced. *Related:* UX-222, UX-223, UX-238, UX-239. *Fix:* count the hint from the PC rows with the shared rule, together with UX-222.
- [ ] **UX-245** `P2` `S` Deployment page (Admin), a person with two PCs, an old timed-out start on one while the other is monitored or has a start waiting: the old PC's row keeps the red "Error" pill, and the line under it says only "Monitoring is on or starting on this person's other PC." *Why:* the row signals a fault and then gives no fault and nothing to do, so the Admin may reinstall or chase a healthy person. *Rule:* ui-ux-standard §3 (error: what went wrong and what to do; never "error" alone), §2 (status colour matches the words). *Found:* read of `devices/views.py:390-395` (`old_timeout`, UX-224 change) and `devices/deployment.html:171`, 2026-12-08; not reproduced. *Related:* UX-238, UX-240. *Fix:* for this row show a muted pill ("Not started") in place of the red "Error".
- [x] **UX-246** `P2` `S` Admin dashboard, Deployment page and person page, a start that ran out while the PC is offline: it leaves the "not confirmed in time" row and the "Start timed out" filter, the PC row reads only "Device offline. Waiting for the PC to come online.", and the person page reads "Connection lost" with no word about the earlier start. The timeout shows only after the PC comes back. *Why:* the Admin can believe the start is still waiting and will be delivered, so nobody plans to start again. *Rule:* ui-ux-standard §3 (what went wrong and what the user can do), §0.3. *Seen:* 375 and 1440 px, Admin (Northwind demo copy), 2026-12-08; leaving it to the "disconnected" row is deliberate in the UX-224 tests, so confirm before changing the count. *Related:* UX-224, UX-232, UX-238. *Fix:* keep the dashboard count as it is, and on the offline PC row and the person page add "The last start ran out. Start again when the PC is online."
- [ ] **UX-247** `P2` `S` Deployment page (Admin), PC table at 1440 px: a long line under the Monitoring pill (seen with the timed-out text) widens that column from about 300 to 480 px, so "Open setup" breaks onto two lines and email addresses break in the middle of the domain. *Why:* the rows the Admin was sent to act on are harder to read and look unfinished. *Rule:* ui-ux-standard §7 (works at 1440 px), §2 (the same table looks the same). *Seen:* 1440 px, light, Admin (Northwind demo copy), 2026-12-08; with the "Device offline" filter the same table keeps the link on one line. *Related:* UX-234. *Fix:* give the Monitoring text a maximum width and stop the action link from wrapping.
- [x] **UX-248** **Done (AL-20261209-35).** `P3` `S` Admin dashboard: the "PCs online" tile counts PCs of active employees, but the "devices disconnected" row and the attention count use every active PC of the organization. *Why:* with a Manager's PC offline, the tile and the row do not add up to the same PCs. *Rule:* ui-ux-standard §0.3 (one figure, one definition). *Found:* read of `analytics/services.py` (`live_status`, `agent_status`) during UX-57, 2026-12-08. *Fix:* use one set of PCs for both, and give the row a link to those PCs.
- [ ] **UX-249** `P2` `S` Deployment page (Admin), Connection filter: Merge. "PC online" (added by UX-57) sits beside "Device connected", and the two differ only in whether a PC with an agent error is listed; no row ever reads "PC online" (they read "Device connected" or "Connection failed"). *Why:* the Admin cannot tell which of two near-same options to pick, and the list from the "PCs online" tile uses other words than the tile. *Rule:* ui-ux-standard §0 (one name per place), §2 (one word for one thing). *Found:* read of `devices/views.py` (`CONNECTION_FILTERS`, `STAGE_LABELS`, `_matches_connection`), 2026-12-08. *Related:* UX-243, UX-248. *Fix:* offer only "PC online" in the select (the `connected` value may keep working for old addresses), and say on a failed row that the PC is online but reported an error.
- [x] **UX-250** `P2` `S` **Done (AL-20261209-34).** Admin dashboard "Monitoring active" tile and the People list it opens: the link says "Show monitored people", the filter says "Being monitored now", and the rows say "Monitoring active". *Why:* one state has three names, so the Admin cannot be sure the filtered list is the number they clicked. *Rule:* ui-ux-standard §2, §0.3 (same figure, same label). *Found:* read of `analytics/_live.html` and `workforce/views.py` (`MONITORING_CHOICES`), 2026-12-08, UX-57 change. *Related:* UX-72, UX-87. *Fix:* label the filter option "Monitoring active".
- [x] **UX-251** **Done (AL-20261209-35).** `P2` `S` "PCs online" on the Admin dashboard and on the Super Admin dashboard and Organizations list: the same label now has two definitions. The Admin tile (renamed by UX-57) counts PCs of active employees; the Super Admin figures count every active PC of the organization. *Why:* the two roles can read different numbers for one organization under one label. *Rule:* ui-ux-standard §0.3 (a figure has one definition and one source). *Found:* read of `analytics/services.py` (`live_status`, platform `online_count`), `analytics/platform.html` and `organizations/list.html`, 2026-12-08. *Related:* UX-248 (the same split inside the Admin dashboard). *Fix:* settle with UX-248 on one set of PCs and use it in all three places, or give the Admin tile a label that names its set ("Employee PCs online").
- [x] **UX-252** `P2` `S` **Done (AL-20261209-16), checked live at 1280 by 800 and 375 px (AL-20261209-18).** Deployment page (Admin), arriving from the "Show online PCs" tile link or any other `#employees` link from the dashboard: the jump target card has no `scroll-margin-top`, so its top, with the "PCs" heading and the "n shown" count, lands under the 60 px sticky top bar. *Why:* the Admin clicks a number and the count that confirms it is covered. *Rule:* ui-ux-standard §6 (content is never covered by a sticky header), §0.1 (every number links to the list it counts). *Found:* grep `scroll-margin|scroll-padding` in templates and static (only `.attn-title` and `.live-name a`), `devices/deployment.html:137`, 2026-12-08; needs a live check. *Related:* UX-136 (the same on `#attention-title`). *Fix:* give `#employees` the same `scroll-margin-top: 80px`, or set `scroll-padding-top` once in `base.html`.
- [ ] **UX-253** `P2` `S` Admin dashboard at 375 px, the links in the four key-number tiles (`.kpi-link`): they are 24 px high, with no 44 px rule for touch layouts, and the "Monitoring active" tile can stack two of them 4 px apart. *Why:* the way from a number to its list is easy to miss or mis-tap on a phone. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts). *Found:* read of `analytics/organization.html:63` and the phone media query in `base.html:393-399` (UX-57 change), 2026-12-08. *Related:* UX-68, UX-153. *Fix:* give `.kpi-link` `min-height: 44px` under 640 px.
- [x] **UX-254** `P1` `S` **Done (AL-20261209-15).** Admin dashboard, header "Attention n" button and the "Attention required" tile's "Show the list" link: both show the same count and jump to the same place (`#attention-title`), on one screen, directly above a list that is open by default. *Why:* two doors to one list and the same figure repeated add noise to the first screen. *Rule:* ui-ux-standard §0 (one entry point per object; no repeats). *Found:* grep `#attention-title` in templates, 2 links (`analytics/_live.html:37`, `analytics/organization.html:207`), 2026-12-08. *Related:* UX-58, UX-86, UX-105, UX-136. *Fix:* remove the header "Attention" button and keep the tile link, which is the one tied to the number.
- [ ] **UX-255** `P2` `S` People list (Admin), filter bar with the fifth select added by UX-57: at 1440 px "Being monitored now" and "Clear" drop alone to a second row, and at 375 px the search box and five selects stack in five rows of different widths, so the first record starts about 700 px down an 812 px screen. *Why:* the Admin taps "Show monitored people" or "Show employees" and sees filters, not the people they asked for. *Rule:* ui-ux-standard §0.4 (answer first, detail on demand), §7 (375 px first). *Seen:* 1440 and 375 px, light and dark, Admin (Northwind demo copy), 2026-12-09; 768 px fits in two tidy rows, and no width scrolls sideways. *Related:* UX-170, UX-250. *Fix:* in the shared list bar, lay the selects in two equal columns under 640 px (or put them behind one "Filters" button), and size them so five fit one row on desktop.
- [x] **UX-260** `P2` `S` Admin dashboard, Needs attention links: five rows have a link named "Show PCs" and two have "Show people", each opening a different filtered list. *Why:* in a screen reader's link list, or on a quick scan, the Admin cannot tell which link opens which problem. *Rule:* ui-ux-standard §6 (names), §8 (labels say the result). *Found:* read of `analytics/_attention_list.html` (UX-59 change, uncommitted), 2026-12-09. *Related:* UX-96. *Fix:* name the set in each link ("Show offline PCs", "Show PCs with errors", "Show people not signed in"), or add that text for screen readers only.
- [x] **UX-261** `P2` `S` **Done (AL-20261209-34).** Admin dashboard, offline and error rows against the page they open: the rows say "devices disconnected" and "devices reported an error", their links say "Show PCs", and the Deployment filter says "Device offline" and "Connection failed". *Why:* one state has two nouns and two names, so the Admin cannot be sure the list is the one counted. *Rule:* ui-ux-standard §0.3 (same label for the same figure), §2 (same word for the same thing). *Found:* read of `analytics/_attention_list.html:23-27` and `devices/views.py` `CONNECTION_FILTERS`, 2026-12-09. *Related:* UX-240, UX-250, UX-251. *Fix:* use one noun and one state name in the row, the link and the filter.
- [ ] **UX-262** `P2` `S` Admin dashboard, "Team performance" Monitored column and the bottom "Monitoring: On/Off" line: both are drawn once, while the tiles and Needs attention above them now refresh every 10 s. *Why:* after monitoring is switched off or a PC starts, one screen can say both "Monitoring is turned off" and "Monitoring: On", or show team counts that do not add up to the tile. *Rule:* ui-ux-standard §0.3 (the same figure must match). *Found:* read of `analytics/organization.html:239-267,337-339` and `analytics/_live_refresh.html`, 2026-12-09; needs a live check. *Related:* UX-105, UX-76, UX-134. *Fix:* send these two in the same refresh response, or remove the bottom line and leave the Needs attention row as the one statement that monitoring is off.
- [ ] **UX-270** `P2` `S` Deployment page (Admin), "Device offline" list: a Manager's row shows "Open setup" (`devices/deployment.html:175`), but the person page has a setup card for Employees only. *Why:* the link promises a setup action that is not there. *Rule:* ui-ux-standard §8 (say what the link does), §0.1 (a row offers actions for its own record). *Found:* read of `devices/views.py` (`_every_owner_rows`, `offline`) against `workforce/person_detail.html:41`, 2026-12-09; came with the UX-59 change, which added other people's PCs to this list. Not seen live. *Related:* UX-214. *Fix:* show "Open setup" only for an active Employee's PC; other rows keep the name link.
- [ ] **UX-271** `P2` `S` Deployment page (Admin), first column of the PC table: its heading is "Employee", but "Person" under the "Connection failed" and "Device offline" filters (`devices/deployment.html:158,168`). *Why:* one column changes its name when a filter changes, and the template repeats the condition twice. *Rule:* ui-ux-standard §8 (same word, same thing), §2. *Found:* read of the template, 2026-12-09; the "Device offline" case came with the UX-59 change. *Related:* X9, UX-87. *Fix:* use "Person" under every filter.
- [x] **UX-274** `P2` `S` Admin dashboard at 375 px, the links in the Needs attention rows (`.attn-list a.go`): they are plain inline text, with no 44 px height for touch layouts. *Why:* these are the main actions of the page and are easy to miss on a phone. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts). *Found:* read of `analytics/organization.html:85-88`, 2026-12-09; older than the UX-59 and UX-105 changes; needs a live measure. *Related:* UX-133, UX-253. *Fix:* when stacking the rows for UX-133, give the link a 44 px minimum height.
- [ ] **UX-275** `P2` `S` Deployment page (Admin), Connection pill: the sentence that explains the state is only in a hover tooltip (`title="{{ row.stage_help }}"`, `devices/deployment.html:170`). *Why:* keyboard and touch users cannot read it. *Rule:* ui-ux-standard §6 (keyboard), §4 (help is not in a tooltip only). *Found:* grep `title=` in the template, 2026-12-09; older than the current changes. *Fix:* remove the tooltip where the next-step line already says it, or show the sentence as small text.
- [ ] **UX-280** `P2` `S` Admin dashboard, 10 second refresh: when the Needs attention row whose link has keyboard focus clears, focus drops to the page body, and the next Tab goes past the whole panel to the chart's "Show as table". *Why:* a keyboard user loses their place without being told and has to go back for the other rows. *Rule:* ui-ux-standard §6 (focus is not moved unexpectedly). *Seen:* 1440 px, dark, Admin (throwaway demo copy), 2026-12-09; came with the UX-105 change (focus is kept while the row stays). *Related:* UX-76. *Fix:* when the focused link is gone after a swap, move focus to the "Needs attention" summary.
- [x] **UX-281** `P2` `S` Admin dashboard, "Attention required" tile, header badge and "n open": the number now counts kinds of problem (rows), but no label says so, and it reads 6 above rows such as "10 employees" and "5 devices". *Why:* the Admin can take 6 for six people or PCs, and the figure does not move when one problem grows from 1 PC to 50. *Rule:* ui-ux-standard §0.3 (a label says what the number counts). *Seen:* 1440, 768 and 375 px, light and dark, Admin (throwaway demo copy), 2026-12-09; the new count came with the UX-58 change. *Related:* UX-219, UX-254. *Fix:* word it as "6 kinds of issue", or say so in the tile's line under the number.
- [ ] **UX-283** `P2` `S` Admin dashboard, "Needs attention" list (`organization.html` `.attn-list a.go`): the 44 px link and the stacked layout start at 600 px, but the shared touch layout in `base.html` starts at 640 px. *Why:* between 601 and 640 px the buttons and inputs are 44 px and the link is not, and the touch-target rule sits in one page instead of the shared selector list (the same drift as UX-253 and UX-254 style one-offs). *Rule:* ui-components: Tokens and shared pieces (one place per need); ui-ux-standard §6 (targets). *Found:* read of the UX-133/UX-274 change against `base.html:393-399`, 2026-12-09. *Fix:* use 640 px, and add `.attn-list a.go` to the 44 px selector list in `base.html` (the page keeps only the column layout).
- [x] **UX-282** `P2` `S` **Closed, not needed (AL-20261209-15):** the header link is removed by UX-254. Admin dashboard at 375 px, header "Attention" link: it is 38 px high, beside "Apply" and "Refresh" at 44 px. *Why:* a smaller target, and the row of controls looks uneven. *Rule:* ui-ux-standard §6 (targets 44 px on touch layouts). *Seen:* 375 px, light, Admin (throwaway demo copy), 2026-12-09; older than the current changes. *Related:* UX-253, UX-254, UX-274. *Fix:* give `.notif` the same 44 px minimum as the buttons on touch layouts, unless UX-254 removes it.
- [ ] **UX-284** `P2` `S` Admin dashboard at 375 px, header controls: the period select and "Apply" share the first row and "Refresh" drops alone onto a second row, left-aligned under the select. *Why:* the three controls look unfinished and the Refresh button sits apart from the period it refreshes. *Rule:* ui-ux-standard §2 (consistency), §7 (375 px). *Seen:* 375 px, light and dark, Admin (throwaway demo copy), 2026-12-09; select 235 px and Apply 104 px at the same top, Refresh 104 px 52 px lower. *Fix:* let the select take the full first row and put Apply and Refresh side by side on the second, or put the three in one grid.
- [x] **UX-285** `P1` `S` **Closed, not a bug (AL-20261209-15):** `static/js/app.js:314` (UX-57) already opens a closed `<details>` when a `#` link into it is clicked. Found by code read; a live test with the panel closed was not run. Admin dashboard, "Attention required" tile "Show the list" link (`analytics/_live.html:37`): Keep the link, fix the target. It jumps to the `<summary>` of a `<details open>`, and nothing opens the panel on arrival, so if the Admin closed "Needs attention" earlier, the one remaining door lands on a closed bar with the rows hidden. *Why:* after UX-254 this is the only entry point to the list, and it can show nothing. *Rule:* ui-ux-standard §0.1 (every number links to the list it counts), §6 (no unexpected state). *Found:* read of `analytics/organization.html:218-225` and `_live.html:37`; grep finds no script that opens `.attn-details` on `#attention-title`, 2026-12-09; needs a live check. *Related:* UX-136, UX-254, UX-280. *Fix:* open the panel when the link is used (small handler in `app.js` or a `:target` rule), or make the panel not collapsible.
- [x] **UX-286** **Done (AL-20261209-36).** `P2` `S` Admin dashboard, "Attention required" tile and "Needs attention" bar directly below it: the same count is drawn twice (`6` and `6 open`) under two names. *Why:* one thing, two labels and two figures one scroll apart (the tile name also appears as the "Attention" word the owner removed from the header). *Rule:* ui-ux-standard §0 (one name per place), §0.3 (one figure, one label). *Found:* read of `analytics/_live.html:34` and `analytics/organization.html:220-221`, 2026-12-09. *Related:* UX-254, UX-281. *Fix:* name the tile "Needs attention" like the bar, and drop the count pill from the bar (or the tile), after UX-281 fixes the unit.
- [x] **UX-288** `P1` `S` **Done (AL-20261209-21).** Admin dashboard, "Monitoring active" tile: Remove its second link "n PCs waiting to start" (`analytics/_live.html:28`, `kpi-ready-link`). It opens `deployment?connection=ready_to_start`, the same list and count as the Needs attention row "PCs installed, waiting for monitoring to start" (`_attention_list.html:15`), on the same screen. *Why:* after UX-254 removed one duplicate door to the attention list, this is a second door to one problem, and it stacks two links in one tile (UX-253 adds that they are close together). *Rule:* ui-ux-standard §0 (one entry point per object; no repeats), §0.1 (a dashboard first row is exceptions, once). *Found:* grep of `ready_to_start` in `analytics` templates, 2026-12-09. *Related:* UX-254, UX-253, UX-286. *Fix:* delete the link and keep the Needs attention row as the one door.
- [x] **UX-289** `P1` `S` **Done (AL-20261209-22). Owner chose: remove the line; the tile counts active people only.** Admin dashboard, "Total employees" tile line "n inactive" (`analytics/_live.html:8`): a figure with no link and no decision. *Why:* the Admin cannot open the people it counts, and "inactive" (deactivated, archive-only people) needs no action from the dashboard. *Rule:* ui-ux-standard §0.1 (every number links to the filtered list it counts; a figure that supports no decision is removed or moved), §0.3. *Found:* read of `_live.html:6-9`; the other tile lines are linked or are counts of a list the tile opens, 2026-12-09. *Related:* UX-116, UX-57. *Fix:* link it to People filtered to deactivated people, or remove it and let "Total employees" count active people only (confirm with the owner which one).
- [ ] **UX-287** `P2` `S` Admin dashboard (`analytics/organization.html` page `<style>`): four more CSS blocks have no user left, beyond the ones UX-83 lists: `.row-chart` (and its 1100 px rule), `.section-title`, `.chart-small` (two rules) and the whole `.plain-table` group (5 rules). *Why:* about 10 unused rules in a 180-line block that a reader must scan, and the page-level `.section-title` is a copy of a shared class in `base.html:557`. *Rule:* ui-components: Shared pieces (no page-level copies); beginner-friendly-style. *Found:* greps of each class name in `templates/**` and `static/**` (hits only in the style block itself), 2026-12-09. *Related:* UX-83, UX-75. *Fix:* delete the unused rules together with UX-83.
- [ ] **UX-290** `P2` `S` Admin dashboard at 375 px, order of the first screen: four key-number tiles stacked two by two take about 800 px, so the "Needs attention" panel starts at 829 px, below the first 812 px screen, and the "Attention required" tile that leads to it is the last tile, bottom right. *Why:* on a phone the exceptions are not first, and the Admin sees four counts before any problem (unsure of severity, so P2). *Rule:* ui-ux-standard §0.1 (a dashboard starts with exceptions, worst first), §7 (375 px first). *Seen:* 375 px, dark, Admin (Northwind demo), 2026-12-09; tiles measured 167 px wide, 180 and 266 px high. *Related:* UX-253, UX-288 (the second "Monitoring active" link makes that tile 86 px taller). *Fix:* under 640 px show the Attention tile first, or drop the tile icons and the long tile sentence so the panel starts inside the first screen.
- [ ] **UX-291** `P2` `S` Shared CSS (`base.html:262`), Admin dashboard (`analytics/organization.html:70,150`), Deployment (`devices/deployment.html:13`): the new shared rule `.content :is(a, button, ..., summary, [tabindex]) { scroll-margin-top: 80px }` makes the per-page `scroll-margin-top: 80px` on `.attn-summary` (a `summary`) and `.live-table .live-name a` (an `a`) dead copies, and the value 80 px (60 px bar plus 20 px) is typed in four places while the bar height 60 px is a bare number at `base.html:178`, not a token. *Why:* a second place to change if the top bar height changes, and the two page rules mislead a reader into thinking the page needs its own offset. *Rule:* ui-components: Tokens (no one-off values) and Shared pieces (one place per need). *Found:* grep `scroll-margin-top` in `templates/**`, 4 hits in 3 files, 2026-12-09. *Related:* UX-136, UX-152, UX-252 (the changes that added them). *Fix:* add `--topbar-h: 60px` and `--jump-offset: calc(var(--topbar-h) + 20px)` to `:root`, use them in `.topbar` and the shared rule, delete the two page rules, keep `#employees` using the variable.
- [x] **UX-292** `P2` `S` **Done (AL-20261209-20), checked live; the Employee link click was not.** Admin dashboard (`analytics/organization.html:293`, link at 303) and Employee dashboard (`analytics/employee.html`, `#monitoring`, link at 83): in-page jump targets that are not a link, button or input (`#employee-monitoring` section, `#monitoring` section) have no `scroll-margin-top`, so the shared UX-152 rule does not reach them and the section heading can land under the 60 px sticky top bar, as UX-252 did for `#employees`. *Why:* the user clicks "Show all employees" or "Review and approve" and the heading that confirms the jump is covered. *Rule:* ui-ux-standard §6 (content never covered by a sticky header). *Found:* grep of `href="...#id"` in `templates/**` against the targets' markup, 2 targets, 2026-12-09; needs a live check. *Related:* UX-152, UX-252, UX-291. *Fix:* one shared class or selector for jump-target sections (for example `.content [id]:is(section, div) { scroll-margin-top: var(--jump-offset) }`) in `base.html`, replacing the per-id rule for `#employees`.
- [x] **UX-293** `P3` `S` **Done (AL-20261209-32).** Admin dashboard, Needs attention row: the link text "Show unclassified items" (`analytics/_attention_list.html:33`) is a fourth name for the page the sidebar, title and breadcrumb call "Unclassified". *Why:* one name per place; found while closing UX-65. *Rule:* ui-ux-standard §0 (one name per place), §8. *Seen:* adversarial-tester read of the template, 2026-12-09. *Fix:* label it "Show Unclassified" (or similar using the page name) and update `test_ux59_attention_links_adversarial.py`, which checks this text.
- [ ] **UX-294** `P3` `S` Admin Rules page: the page `h1` "Rules" is followed directly by a card `h2` "Rules" (`#rules-title`). *Why:* the same word twice in a row adds nothing for heading navigation and looks repeated. *Rule:* ui-ux-standard §0 (one name per place), §1 (clarity). *Seen:* adversarial-tester and acceptance-verifier, 2026-12-09. *Fix:* name the card for what it holds (for example "All rules") or remove the redundant card heading while keeping an accessible name for the table.
- [ ] **UX-295** `P2` `S` Admin Rules and Unclassified (`productivity/rule_list.html:101`, `analytics/unclassified.html:53`): the page title block is a page-local `<header class="rl-head">` / `<header class="uc-head">` instead of the shared `.page-header`. *Why:* spacing, wrapping and the place of a primary action drift from the other pages, and a token change to `.page-header` does not reach these two. *Rule:* ui-components: Shared pieces (`.page-header`). *Found:* read of the 2 templates, 2 hits, 2026-12-09; not covered by UX-4 (badges, tiles, tables). *Fix:* use `.page-header` with the same `h1` and subtitle and delete `.rl-head` and `.uc-head`.
- [ ] **UX-296** `P2` `S` Admin Rules (`productivity/rule_list.html:138` row Save forms, `:172` Create rule form): the forms have no busy state, although `app.js` offers `data-busy-text` (and Unclassified disables its button with `hx-disabled-elt`). *Why:* a slow save can be pressed twice and gives no sign of work. *Rule:* ui-ux-standard §3 (every button that changes data shows a busy state and cannot be pressed twice). *Found:* read of the template, 2 form types (one per rule row plus the New rule form), 2026-12-09. *Fix:* add `data-busy-text="Saving..."` to the row forms and `data-busy-text="Creating..."` to the New rule form.
- [x] **UX-297** `P1` `S` **Done (AL-20261209-26).** Only the Unproductive badge failed (4.01:1); the other figures below were a measuring error. Fixed with `--c-danger-text`. Admin Rules and Unclassified (light theme): the Type pills ("Application" 3.3:1, "Website" 3.9:1; `.rl-pill`, `.uc-type`) and the Rules category badges ("Productive" 3.8:1, "Unproductive" 4.3:1; `.rl-cat`) are 12 px text under 4.5:1. Dark theme passes (7.4 to 14.5:1). *Why:* small coloured labels are hard to read for low-vision users. *Rule:* ui-ux-standard §6 (contrast 4.5:1). *Seen:* 1024 px, light, `getComputedStyle` ratios, Admin of the demo organization, 2026-12-09. *Fix:* darker text tokens for the light pills and badges (same fix as UX-113 and UX-4).
- [ ] **UX-298** `P2` `S` Admin Unclassified, row category select: the select is preselected on "Productive" with no "Choose a category" option, so pressing Save at once classifies the item as Productive. *Why:* a rule that changes productivity figures can be created by accident, and a wrong guess looks like a decision. *Rule:* ui-ux-standard §4 (forms: default to the intended case, consequence visible), §5. *Seen:* 375 px, light, Admin of the demo organization, 2026-12-09 (the save itself was not run, see report). *Fix:* start the select on an empty "Choose category" option and refuse Save until one is picked.
- [ ] **UX-299** `P2` `S` Admin Rules at 375 px: the table is 850 px wide inside a 346 px box, so the page shows only Type and Name; "Applies to", the current category and the change-category select with Save are off screen to the right, with no cue. Unclassified on the same width stacks each row as a card with select and Save visible. *Why:* the main action of the page is hidden on a phone, and the two sister pages behave differently. *Rule:* ui-ux-standard §7 (wide tables scroll or stack), §2. *Seen:* 375 px, light, 2026-12-09. *Fix:* stack the Rules rows like Unclassified below 600 px.
- [ ] **UX-300** `P2` `S` Admin Rules, table sort links (`Type`, `Name`, `Applies to`, `Current category`): 17 px high at 375 px and at 1024 px, although UX-68 is marked done (changes in the working tree, not committed). *Why:* under the 24 px minimum on desktop and the 44 px touch size on a phone. *Rule:* ui-ux-standard §6 (targets). *Seen:* 375 and 1024 px, `getBoundingClientRect`, 2026-12-09; the running server may predate UX-68, so re-measure after it is committed and give the sort links a 24 px floor at every width. *Fix:* padding on `th a` in `base.html`.
- [ ] **UX-301** `P3` `S` Admin Rules and Unclassified at 375 px: the in-sentence link ("Unclassified", "rule") in the page subtitle is 44 px high (inline-flex, UX-68), which opens a visibly larger gap between subtitle lines. *Why:* the sentence looks broken. *Rule:* ui-ux-standard §6 (targets: inline links in a sentence are exempt), §2. *Seen:* 375 px, light, 2026-12-09. *Fix:* keep sentence links inline and give the touch height with padding that does not change the line box.
- [ ] **UX-302** `P2` `S` Admin Unclassified list at 375 px (`analytics/unclassified.html`, `.uc-table`): the header row is hidden on phones, so its sort links are 0 px and cannot be reached. *Why:* the sort links are the only way to re-order the list on a phone. *Rule:* ui-ux-standard §0.1 (List: sort), §6. *Found:* browser check of UX-68, 375 px, 2026-12-09. *Related:* UX-68. *Fix:* keep the sort links visible on phones, as the shared `.data-table` lists now do.
- [ ] **UX-303** `P2` `S` Admin Rules list at 375 px (`productivity/rule_list.html`): the page scrolls sideways (scroll width 633 px); `.rl-table` has `min-width: 760px` and the box `.rl-scroll` is wider than the screen. It fits when a search matches nothing. *Why:* the whole page must not scroll horizontally at 375 px. *Rule:* ui-ux-standard §7. *Found:* browser check of UX-68, 375 px, 2026-12-09; not checked whether it predates UX-68. *Fix:* let the table scroll inside its own box, or stack the rows like the other lists.
- [ ] **UX-304** `P2` `S` Person detail (`workforce/person_detail.html`, two `.data-table` tables: devices and agent status; also `department_list.html`, `team_list.html`): the cells have no `data-label`, so at 640 px and below the header row is hidden and values print with no column name ("Online", "never", "none", "0", "unknown"). *Why:* a phone reader cannot tell what each value is. *Rule:* ui-ux-standard §7 (stacked rows), §6 (tables have names). *Found:* grep `<td` without `data-label` in `.data-table` templates, 3 templates, 2026-12-09, against the UX-68 phone block in `base.html`. *Fix:* add `data-label` to every `td` of these tables, as `organizations/list.html` does.
- [ ] **UX-305** `P2` `S` Every page with a toast (`base.html`, `.toast button`): the phone block sets `button { min-height: 44px }`, but the toast close button keeps `padding: 0 4px` and no width, so it is about 44 px high and under 24 px wide. *Why:* the close target is narrow and makes each toast taller on a phone. *Rule:* ui-ux-standard §6 (targets 24 px, 44 px on touch). *Found:* code read of the UX-68 block, 2026-12-09; not measured in a browser. *Fix:* give `.toast button` an explicit 44 px by 44 px size on phones, or exclude it from the broad rule.
- [ ] **UX-306** `P2` `S` Phone lists (`analytics/unclassified.html` `.uc-table`, `devices/deployment.html` `.dep-table`, `productivity/rule_list.html` `.rl-table`, `audit/log_list.html`): each page keeps its own copy of the table and its own stacking rule at a different width (600, 640 or 760 px), while the shared `.data-table` stacks at 640 px with the UX-68 sort links, labels and 44 px targets. Between 641 and 760 px these pages stack but the shared 44 px rules do not apply. *Why:* the same fix (UX-299, UX-302, UX-303) has to be made once per page and drifts. *Rule:* ui-components (Shared pieces: list page uses `.data-table`; do not copy a block), ui-ux-standard §2. *Found:* grep `\.(rl|uc|dep)-table` and `max-width` in templates, 4 templates, 2026-12-09. *Fix:* move these lists to `.data-table` with `data-label`, and use one phone breakpoint.
- [ ] **UX-307** `P2` `S` Admin Rules list at 375 px, search that matches nothing (`productivity/rule_list.html`): the page still scrolls sideways (scroll width 633 px, the same as with results), and the empty state's one action "Clear search and filters" sits at x = 442 px, outside the 375 px screen. UX-303 says the page fits in this case; it does not. *Why:* the user who found nothing cannot see the way back without scrolling sideways. *Rule:* ui-ux-standard §3 (empty state with one action), §7. *Seen:* 375 px, light and dark, Admin of Northwind, 2026-12-09. *Fix:* fixed together with UX-303; also check the empty state after the table is made to fit.
- [x] **UX-308** `P1` `S` **Done (AL-20261209-31): the tabs now come after the page heading.** Rules (`productivity/rule_list.html`) and Unclassified (`analytics/unclassified.html`): the new tab bar (`includes/_rules_tabs.html`) sits above the page header, so it comes before the `h1` in reading order, and each page also links to the other one inside its intro text, so two links to the same URL sit on one page. *Why:* a screen-reader user hears two links before the page title, and the repeated link is an inventory duplicate. *Rule:* ui-ux-standard §0 (one entry point per place), §6 (structure); ui-components (shared pieces). *Found:* code read of the UX-90 diff, 2 templates, 2026-12-09. *Fix:* put the tab bar directly under the header and remove the in-text link to the tab page.
- [ ] **UX-309** `P2` `S` `productivity/rule_list.html`, `analytics/unclassified.html`, `analytics/organization.html`: the same `.sr-only` rule is copied into the `<style>` block of each page instead of living in `base.html`. *Why:* copies drift and a fourth page will copy it again. *Rule:* ui-components (Shared pieces: do not copy a block into a second template). *Found:* grep `\.sr-only` in templates, 3 hits, 2026-12-09. *Fix:* add `.sr-only` once to `base.html` and delete the three copies.
- [ ] **UX-310** `P3` `S` Admin Rules and Unclassified (`includes/_rules_tabs.html`, breadcrumbs): the tab bar shows Rules and Unclassified as peers, but the Rules breadcrumb reads "Dashboard / Rules" and the Unclassified one reads "Rules / Unclassified" (no Dashboard, Unclassified shown as a child of Rules). *Why:* two different maps of the same two pages. *Rule:* ui-ux-standard §0 (hierarchy matches the data, one name per place), §2. *Seen:* Admin, 1440 px, dark and light, 2026-12-09. *Related:* UX-66, UX-90. *Fix:* use one trail for both ("Dashboard / Rules" and "Dashboard / Rules / Unclassified", or the same trail on both).
- [ ] **UX-311** `P3` `S` Admin Unclassified at 375 px (`.uc-stat`): the tile value "264h 01m" wraps onto two lines ("264h" over "01m") because the icon and the two tiles leave 87 px for the figure. *Why:* a duration split in the middle reads as two numbers. *Rule:* ui-ux-standard §1 (durations read as one unit), §7. *Seen:* Admin, 375 px, dark, 2026-12-09. *Fix:* stack the icon above the value on phones or keep the figure on one line with a smaller size.
- [ ] **UX-313** `P2` `S` Super Admin Audit logs, "Removal history" table (`audit/log_list.html`): the "By" column shows the actor's raw email address (`item.actor_email`), while the main log rows now show a name (UX-70). *Why:* two rules for the same person on one page, and an email is personal data the page does not need. *Rule:* ui-ux-standard §5 (personal data), §2 (same thing looks the same). *Found:* read of `log_list.html`, 1 hit, 2026-12-09. *Related:* UX-70. *Fix:* show the same display name as the log rows and fall back to "Platform" or "-".
- [ ] **UX-314** `P2` `S` Audit logs (`audit/log_list.html`): the event total is shown twice, as "N events recorded" in the header and as "Showing x to y of N" in the footer, each with different wording. *Why:* one figure should have one label and one place. *Rule:* ui-ux-standard §0.3 (a figure has one definition, one label). *Found:* read of `log_list.html` and `includes/_list_footer.html`, 2026-12-09. *Fix:* keep the footer count and drop the header total, or use the shared header pattern for both.
- [x] **UX-319** **Done (AL-20261209-36).** `P2` `S` Admin dashboard, "Attention required" tile with a count of 0 (`analytics/_live.html:29-35`): the tile reads "0 kinds of issue, not people or PCs" with the link "Show the list", while the bar below says "All clear" and has no list. *Why:* the tile has no "All clear" state of its own and the link leads to an empty panel, so the same moment is worded two ways. *Rule:* ui-ux-standard §0.1 (an "All clear" state; every number links to the list it counts), §0.3. *Found:* read of `_live.html` and `_attention_count.html`, 2026-12-09. *Related:* UX-281, UX-286. *Fix:* when the count is 0 show "All clear" in the tile and drop the link.
- [ ] **UX-318** `P2` `S` Admin dashboard, key-number tiles (`analytics/_live.html:7,15,24,33`): `{{ live.active_count }}` and the other counts print without thousand separators. *Why:* an organization over 999 people reads "1200" here and "1,200" elsewhere. *Rule:* ui-ux-standard §1 (numbers use thousands separators). *Found:* read of `_live.html`, 4 hits, 2026-12-09. *Fix:* use `intcomma` (or the shared number filter) on the four values and the two "of N" context lines.
- [ ] **UX-320** `P2` `S` Admin dashboard Employees table, Status column (`analytics/organization.html:319`) and `devices/_monitoring_badge.html`: the "no PC" state is worded "Not installed" in the dashboard row, "Not connected" in the badge fallback and in `devices/_monitoring_card.html:32`. *Why:* one state has two names across pages, and the badge fallback is never reached from this table. *Rule:* ui-ux-standard §2 (same word for the same thing), §0.3. *Found:* grep "Not connected|Not installed" in templates, 3 hits, 2026-12-09. *Fix:* pick one label (owner to confirm) and use it in all three places.
- [ ] **UX-321** `P2` `S` Admin dashboard Employees table, Status column (`analytics/organization.html:319`): the Deactivated, Pending activation and Not installed pills are written inline in a long one-line `{% if %}` chain, while the other states come from `_monitoring_badge.html`, so the People list and the person page cannot show them. *Why:* one status pill is built in two places and will drift. *Rule:* ui-components (Shared pieces: do not copy a block into a second template; Status pill). *Found:* read of both templates, 2026-12-09. *Fix:* move the account states into the shared badge (or a sibling include) and call it from the row.
- [ ] **UX-322** `P2` `S` Admin dashboard (`analytics/organization.html:48,61,62`): `#fff` and `#f59e0b` are hard-coded in the page style block (the attention tile border and icon tint) and no dark value is set. *Why:* the colour will not follow a token change or the dark theme. *Rule:* ui-components (Tokens: no hard-coded colour), ui-ux-standard §7. *Found:* grep for hex colours in the template, 3 hits, 2026-12-09. *Fix:* use `--c-warn` (or add a token in `base.html`) and the on-primary text token.
- [ ] **UX-323** `P2` `S` Status pills (`devices/_monitoring_badge.html:2-9`, `analytics/organization.html:319`): the explanation of each state is only in a `title` attribute. *Why:* keyboard and touch users cannot read it, and it is the only place the "why" lives. *Rule:* ui-ux-standard §6 (keyboard; names not hover-only), §1. *Found:* read of both templates, 12 hits, 2026-12-09. *Fix:* show the explanation as visible help text on the detail page, or add visually hidden text next to the pill.
- [ ] **UX-324** `P2` `S` Admin dashboard (`analytics/organization.html:191`): the page title block is a page-local `<header class="dash-head">` with its own date-range bar instead of the shared `.page-header`. *Why:* spacing, wrapping and the place of the actions drift from the other pages, and a `.page-header` token change does not reach the dashboard. *Rule:* ui-components: Shared pieces (`.page-header`). *Found:* read of the template, 1 hit, 2026-12-09; UX-295 covers only Rules and Unclassified. *Fix:* use `.page-header` for the `h1`, subtitle and range form, and delete `.dash-head`.
- [ ] **UX-325** `P3` `S` Admin dashboard (`analytics/organization.html:6-189`): the page `<style>` block carries rules no markup on the page uses (`.row-chart`, `.grid-2`, `.section-title`, `.list-plain`, `.plain-table`, left from removed Departments and charts), and `.grid-2` and `.section-title` use the same names as the shared classes in `base.html:284,573` with different values. *Why:* dead copies mislead the next editor, and on this page the shared `.grid-2` and `.section-title` would be silently overridden. *Rule:* ui-components: Shared pieces and Tokens (change the shared piece, do not copy it). *Found:* grep of each class in `templates/`, 5 unused rules, 2026-12-09. *Fix:* delete the unused rules; keep the other page rules until UX-4 moves them to shared pieces.
- [x] **UX-326** **Done (AL-20261209-36).** `P2` `S` Admin dashboard, first tile (`analytics/_live.html:6-8`): the tile is labelled "Total people" but shows `live.active_count` (active people only), and its link says "Show active people". The third tile then says "of N active people". *Why:* the label says what the table is, not what the number counts, so an Admin with deactivated people reads a total that is too low. *Rule:* ui-ux-standard §0.3 (a label says what the number counts: "Active people"). *Found:* read of `_live.html`, 1 hit, 2026-12-09. Related: UX-116 (done, fixed the count, not the label). *Fix:* label it "Active people".
- [x] **UX-327** `P3` `S` Admin dashboard Needs attention (`analytics/_attention_list.html:9-30`): the link text "Show PCs" appears 5 times and "Show people" 3 times with different targets, and the only difference is the sentence before each link. *Why:* a screen-reader user listing links hears the same name for different pages. *Rule:* ui-ux-standard §6 (labels and names). *Found:* read of the template, 8 hits, 2026-12-09. *Fix:* add a visually hidden suffix or `aria-label` that names the issue ("Show PCs waiting for approval").
- [ ] **UX-328** `P2` `S` Admin dashboard, People card "Export CSV" (`/dashboard/organization/monitoring.csv`, `analytics/dashboards.py:301`): the file has the headings "Employee" and "Agent status" and fills the last column with internal codes (`device_offline`, `ready_to_start`, `not_connected`), while the table beside it says "Person", "Device offline", "Not started" and "Pending activation"; a person waiting for activation reads `not_connected` in the file. *Why:* the Admin hands the file to someone else and it uses a second vocabulary with developer terms; UX-87 renamed the screen but not the export. *Rule:* ui-ux-standard §1 (no raw codes), §8 (glossary, same word same thing). *Seen:* 768 px, Northwind Admin, demo data, file read, 2026-12-09. *Fix:* headings "Person", "Team", "Monitoring", "Status", and the same status words as the table (one shared mapping); keep the file name and columns otherwise.
- [ ] **UX-329** `P2` `S` Admin dashboard, time zones: "Live. Updated 22:06 IST" and the "Last seen" column (for example "9 Dec, 22:01") carry no zone or a different one from the footer line "Monitoring: On ... 09:00–18:00 (UTC)", which is the organization's zone, so one screen mixes the viewer's zone and the organization's with nothing to say which is which. *Why:* the Admin cannot tell whether "Last seen 22:01" is before or inside the monitoring hours. *Rule:* ui-ux-standard §1 (time zone shown when it matters), §0.1 (Log: time zone shown). *Seen:* 1440 px light and 768 px dark, Northwind Admin (organization zone UTC, viewer zone IST), 2026-12-09. Related to UX-134 (the footer line only) and X2. *Fix:* show the zone once in the People card header ("Times in IST") and name both zones in the footer ("your time zone" and "organization time zone: UTC").
- [ ] **UX-330** `P2` `S` Admin dashboard, header "Period" select with "Apply" and "Refresh": the controls sit above the four tiles and "Needs attention", but those are live now figures that ignore the period; only the charts, Team performance, Top applications and the usage columns of the People table use it. *Why:* the Admin picks "Last 30 days" and sees the top of the page unchanged, so cannot tell what the range covers. *Rule:* ui-ux-standard §1 (clarity), §0.1 (Dashboard). *Seen:* 768 and 1440 px, light and dark, Admin of the demo organization, 2026-12-09. *Fix:* move the period controls to the row of the usage cards, or label the tiles "Now" and the cards "In the selected range".
- [ ] **UX-331** `P2` `S` Admin dashboard, People table, "Current window" column: it shows "—" in all 11 rows (and "Current window: —" in every phone card), because no PC is monitoring now. *Why:* a whole column and a line per person that carry no information, on a dashboard that must show only what supports a decision. *Rule:* ui-ux-standard §0.4 (density), §3 (empty states say why). *Seen:* 1440 px light, 375 px dark, demo data, 2026-12-09. *Fix:* show the column only when at least one person is being monitored, or drop it and leave the window on the person page.
- [ ] **UX-332** `P2` `S` Admin dashboard at 375 px, People table: the person name links (the only way into a person) are 20 px high, in cards where the other controls are 44 px. UX-153 covers the "Add person" and "Export CSV" buttons only. *Why:* a mis-tap on a phone opens the wrong person, and rows are about 150 px tall so there is room. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts). *Seen:* 375 px, dark, demo data, 2026-12-09. *Fix:* give the name link a 44 px tall target in the stacked layout.
- [ ] **UX-333** `P2` `S` Admin dashboard, "Needs attention" with 0 rows (`_live.html` tile, `_attention_count.html` pill, `_attention_list.html`): "All clear" is said three times on one screen, in the tile ("All clear"), in a pill in the bar ("All clear") and in the open bar body ("Nothing needs your attention right now."), and the bar still shows a "Details" toggle that opens only that sentence. *Why:* one fact, three statements and a control with nothing to reveal; it pushes the charts down for no new information. *Rule:* ui-ux-standard §0.1 (an "All clear" state), §0.3 (one figure, one label), §0.4 (show the answer first, detail on demand). *Seen:* 1440 px, light and dark, Admin (Northwind demo copy), 2026-12-09; the zero state was drawn by rendering the real templates with a zero count and placing the result in the page (no data written); contrast of the pill is fine (5.5:1 light, 7.4:1 dark). *Related:* UX-286, UX-319. *Fix:* with 0 rows keep the tile's "All clear" and the one sentence in the bar, drop the pill and the "Details" toggle.
- [ ] **UX-334** `P2` `S` Admin dashboard, Needs attention, offline row: it reads "3 devices with status Device offline." with the link "Show Device offline" (capital D inside the phrase). *Why:* the sentence repeats itself and borrows a filter label, so it reads like a code value, not plain words; UX-261 asked for "devices disconnected" wording. *Rule:* ui-ux-standard §8 (short active sentences, say the result), §1 (plain language). *Seen:* 375 and 1440 px, light and dark, Admin (Northwind demo copy), 2026-12-09. *Related:* UX-261. *Fix:* "3 PCs are offline." with the link "Show offline PCs".
- [ ] **UX-336** `P3` `S` Admin dashboard Needs attention (`analytics/organization.html:77`, `analytics/_attention_count.html`): the rule `.attn-count.has` is dead, because since UX-286 the pill is drawn only for the all-clear case and never gets the class `has`; the pill include is a 1-line file that says only "All clear". *Why:* a warning-coloured style that can never show misleads the next editor, and UX-325 does not list it. *Rule:* ui-components: Shared pieces and Tokens (no copies, no leftovers). *Found:* grep `attn-count` in `templates/`, 1 unused rule, 2026-12-09. *Related:* UX-325, UX-333 (which removes the pill; delete the rule, the include and the `#attn-state` swap together then). *Fix:* delete `.attn-count.has` now.
- [ ] **UX-335** `P3` `S` Deployment page (Admin), "Device offline" list: the Connection and Monitoring cells of one row both show a "Device offline" pill, one under the other (at 375 px as "Connection:" and "Monitoring:" lines). *Why:* the same status twice reads as two problems and adds nothing. *Rule:* ui-ux-standard §0.3 (one definition per figure), §2. *Seen:* 375 and 1440 px, light and dark, Admin (Northwind demo copy), 2026-12-09. *Related:* UX-147 (same column pair on a failed row). *Fix:* show the pill once in Connection and leave the Monitoring cell for its own text ("Waiting for the PC to come online.").
- [ ] **UX-337** `P1` `S` Employee PC card, waiting for WinAgent (`devices/_monitoring_card.html:41-43`): add a "Still waiting?" help message. *Why:* when the installed WinAgent cannot reach the server, the card says "Waiting for WinAgent" and keeps showing the download step, with no hint that anything is wrong or what to do (seen 2026-12-10: the agent API was not running and the agent logged a connection error on every try). *Rule:* ui-ux-standard §3 (error: what went wrong, what to do), §1 (plain language).
  - **Acceptance:**
    - [ ] When a setup window has been open for 2 minutes (proposed) and no PC is waiting for approval, the card says the PC has not reached the server yet, and lists: check the PC is online, run WinAgent setup again, ask your administrator.
    - [ ] The message does not claim a cause the server cannot know, and uses no developer terms (no port, address or setting name).
    - [ ] It is not shown before a download, while a PC waits for approval, or after the PC is approved.
    - [ ] It appears on the self-refreshing card without a page reload and is announced to screen readers once, not on every refresh.
- [x] **UX-362** `P1` `S` **Done (AL-20261210-25).** Admin dashboard, People table: show each person's active time (hours, minutes, seconds) beside application time. *Why:* the Admin saw only the active share in percent, not the working time (owner, 2026-12-10).
- [x] **UX-365** `P1` `M` **Done (AL-20261210-29).** Show "No data" time to the Admin or Manager on a person's page and to the employee on their dashboard. Acceptance: gaps of 5 minutes or more inside monitoring hours, since the first PC was connected; total and periods; never added to active, idle or application time; other organizations and unassigned managers get "not found". *Why:* a sleeping or shut-down PC left no trace (owner, 2026-12-10).
- [x] **UX-364** `P1` `M` **Done (AL-20261210-27).** Daily chart and table: idle beside the used time on the same scale, minutes for short days, the table fits its card, and the usage pages refresh by themselves. *Why:* the idle line had its own scale and looked larger than work, and person and team pages stayed old (owner, 2026-12-10).
- [x] **UX-363** `P1` `S` **Done (AL-20261210-26).** Local server: build the dashboard totals with no manual step. *Why:* with plain `manage.py runserver` the totals never updated (owner, 2026-12-10).
- [x] **UX-338** `P1` `M` **Done (AL-20261210-04, -05, -08).** Admin dashboard: show up-to-date activity time. *Why:* the totals came only from `build_summaries`; when it was not running the dashboard showed old or no time, with nothing saying so, and times over an hour hid the seconds (owner, 2026-12-10). *Rule:* ui-ux-standard §0.3 (one definition per figure), §3 (feedback).
  - **Acceptance:**
    - [x] Activity times show hours, minutes and seconds (for example `2h 05m 09s`), the same on every page.
    - [x] The Admin dashboard shows when the totals were last updated, in the dashboard's display time zone (IST, as other dashboard times).
    - [x] It warns when the totals are more than 2 minutes old, or were never built.
    - [x] The People table, Top applications and Team performance refresh on an open dashboard without a reload.
    - [x] The local start script and the scheduled task keep the totals updating with no manual command, within 2 minutes.
- [x] **UX-339** `P2` `S` **Done (AL-20261210-23).** Admin dashboard, "Totals updated" / "Totals may be out of date" line (`analytics/organization.html:302-306`): Move; the line sits in the People card header, the last card, but the same totals feed Monitoring overview, Team performance and Top applications above it, and its wording is close to the "Live. Updated" time under the tiles. *Why:* the Admin reads team and application figures before reaching the warning, may think it covers People only, and sees two "Updated" times with no word on which figures each one dates. *Rule:* ui-ux-standard §0.3 (a label says what it covers), §0.4 (show the answer first). *Seen:* read of the template and `analytics/dashboards.py`, 2026-12-10; introduced by UX-338. *Fix:* show the line once, above the first card that uses the totals, and name them ("Usage totals for the charts, teams, applications and people updated ...").
- [x] **UX-340** `P2` `S` **Done (AL-20261210-23).** Admin dashboard, "Monitoring overview" chart after the 30 second refresh (`analytics/organization.html:298`): the swap replaces People, Team performance and Top applications but not the chart or its data table, which keep the values from page load. *Why:* after a few minutes the chart disagrees with the cards beside it while "Totals updated" shows a new time, so the Admin cannot tell which figure is right. *Rule:* ui-ux-standard §0.3 (the same number on two places must match). *Seen:* read of the template (`hx-select-oob` lists two ids) and `static/js/app.js` (a trend box is fetched once), 2026-12-10; the difference from Team performance and Top applications is introduced by UX-338. *Related:* UX-76 (the "Refresh" button, today the only way to redraw the chart). *Fix:* reload the chart data when the totals time changes.
- [x] **UX-341** `P2` `S` **Done (AL-20261210-24).** Admin dashboard, stale totals against "Needs attention" (`analytics/services.py` `live_status`, `row_figures`): when the totals are old or were never built, the tile can still say "All clear" while the People card says "Totals may be out of date", and the warning names no next step. *Why:* the top row says nothing is wrong when every usage figure below may be, and the Admin cannot tell whether to wait or whom to tell. *Rule:* ui-ux-standard §0.1 (Dashboard: needs attention, "All clear" only when true), §3 (error: what the user can do). *Seen:* read of `row_figures` and the template, 2026-12-10; introduced by UX-338. *Related:* X10 and SA5 (warning the Super Admin about stale summaries). *Fix:* ask the owner whether stale totals are an Admin attention row or only a platform operator's problem; either way, say in the warning who can fix it and do not show "All clear" beside it without that sentence.
- [x] **UX-349** `P2` `S` **Done (AL-20261210-23).** Admin dashboard, failed 30 second refresh (`static/js/app.js` `showRefreshFailure`, `analytics/organization.html`): the "Live updates are not working" note is added only inside the People card, although the same request also refreshes Team performance and Top applications. *Why:* those two cards, higher on the page, keep old figures with no sign beside them. *Rule:* ui-ux-standard §3 (error: what went wrong, where it applies). *Found:* read of the script and `hx-select-oob`, 2 cards, 2026-12-10; introduced by UX-338; not tried in a browser. *Related:* UX-339 (placement of the totals time). *Fix:* show the note once above the first card the request refreshes.
- [x] **UX-350** `P2` `S` Admin dashboard, 30 second refresh that gets an error status (`static/js/app.js:23-51`): the scroll and focus positions are saved before the swap and cleared only after a swap, so after a 4xx or 5xx answer the next 10 second tile refresh applies them. *Why:* a list can jump back to where it was, and keyboard focus can be pulled to a link the Admin had already left. *Rule:* ui-ux-standard §6 (focus is not moved unexpectedly). *Found:* read of the `htmx:beforeSwap` and `htmx:afterSettle` handlers (no check of `shouldSwap` or of the settled target), 2026-12-10; introduced by UX-338; not reproduced in a browser. *Fix:* save only when the response will be swapped, and restore only when the settled element is `#employee-monitoring`.
- [ ] **UX-351** `P2` `S` Pages with usage totals other than the Admin dashboard (`analytics/_filters.html:12-13` on Teams, Team, My dashboard, My attendance and My audit log; `analytics/_employee_admin.html`): they show no "last updated" time and no old-totals warning; the filter pages print the fixed line "Totals are built on a schedule, so the newest activity may not show yet", also on the audit log, and the person page prints nothing. *Why:* a Manager or Employee cannot tell current figures from ones that stopped updating, and the audit log line is about figures it does not show. *Rule:* ui-ux-standard §0.3 (one definition per figure), §2, §3. *Found:* grep `_filters.html` (5 templates) and read of `_employee_admin.html`, 2026-12-10; the gap is older than UX-338, which fixed it on the Admin dashboard only. *Fix:* move the totals time and warning into one include, use it wherever stored totals are shown, and drop the line from the audit log.
- [x] **UX-359** `P2` `S` **Done (AL-20261210-23).** Admin dashboard, 30 second refresh of People, Team performance and Top applications (`analytics/organization.html`, `base.html` `.card` animation): each swapped card starts again at zero opacity and fades and rises in over 0.45 s. *Why:* the card the Admin is reading blinks out every 30 seconds although its figures have usually not changed. *Rule:* ui-ux-standard §3 and §6 (live updates must not disturb the reader). *Seen:* running app, 1440 px, Admin of the demo organization, light theme, all three new cards at opacity 0 with the `rise` animation running right after the swap, 2026-12-10; People already did this, UX-338 introduced it for Team performance and Top applications. *Fix:* turn the entrance animation off for cards that arrive by a refresh.
- [x] **UX-360** `P2` `S` **Done (AL-20261210-23).** Admin dashboard, "Top applications" scroll list with keyboard focus (`static/js/app.js`, focus is kept only for links): the list is a Tab stop, and the 30 second refresh drops focus from it to the top of the document. *Why:* a keyboard user scrolling the list with the arrow keys loses their place within 30 seconds and has to Tab back through the page. *Rule:* ui-ux-standard §6 (live updates: focus is not moved unexpectedly). *Seen:* running app, 1440 px, Admin of the demo organization, focus on the list before the refresh and on the page body after it, 2026-12-10; introduced by UX-338 (the list was not refreshed before). *Related:* UX-350. *Fix:* also remember that the scroll list itself had focus and give it back after the swap.
- [x] **UX-366** `P1` `S` **Done (AL-20261210-31).** Admin and Manager person page, 30 second refresh (`analytics/_employee_admin.html:213-217,287-364`): the top tiles, "Where the time went" and "No data" refresh, but the Applications and Websites tab, Timeline, Attendance, Screenshots and the tab counts keep the values from page load. *Why:* after a few minutes one page shows two sets of figures, for example more application time in the tile than the application list adds up to. *Rule:* ui-ux-standard §0.3 (the same number must match). *Found:* read of `data-live` markers against `static/js/app.js` `refreshUsage`, 5 stale parts, 2026-12-10; came with the refresh in 1eab2cc. *Related:* UX-364 (done). *Fix:* mark these parts `data-live` with ids (and apply the timeline filter again after a swap).
- [x] **UX-367** `P1` `S` **Done (AL-20261210-31).** "No data" card on the person page and My dashboard (`analytics/_no_data.html:3-5`): with no gaps it says "0s with no data in monitoring hours" and still lists why the PC may have been off, also on a day with no monitoring hours or before the first PC was connected, and a longer range does not say that counting starts when the first PC was connected. *Why:* a reader takes zero as "fully recorded" when nothing may have been measured, and reads causes for a gap that does not exist. *Rule:* ui-ux-standard §3 (empty state), §0.3 (a label says what the number counts), §1. *Found:* read of `_no_data.html` and `analytics/no_data.py:93-121`, 2026-12-10; introduced by UX-365. *Fix:* return whether any monitoring time was checked and from which date; show "No gaps found" or "No monitoring hours to check in these dates", and the causes only when there is a gap.
- [ ] **UX-368** `P2` `S` "No data" periods table (`analytics/_no_data.html:7-14`, `static/js/app.js:128`): the 30 second refresh replaces the whole block, so when a gap is still growing the scrolling table jumps back to the top, and keyboard focus on the scroll box is lost. *Why:* a reader of the older periods loses their place every 30 seconds. *Rule:* ui-ux-standard §6 (live updates: focus is not moved unexpectedly). *Found:* read of `refreshUsage` and `.table-wrap` in `base.html:496` (340 px high, up to 20 rows), 2026-12-10; not tried in a browser. *Related:* UX-360 (the same fault on the Admin dashboard). *Fix:* keep `scrollTop` and focus of scroll boxes across the swap.
- [ ] **UX-369** `P2` `S` Self-refreshing usage pages (person, team, My dashboard), failed refresh (`static/js/app.js:135-145`): the "Live updates are not working" note is inserted with its text already in it. *Why:* screen readers often do not announce a status region that arrives already filled, so the reader does not learn the figures are old. *Rule:* ui-ux-standard §6 (live updates announce through `aria-live`). *Found:* read of `showStaleNote` against `showRefreshFailure` (`app.js:377-393`), which adds the words after the box is on the page, 1 hit, 2026-12-10; came with the refresh in 1eab2cc. *Fix:* insert the empty note first and set its text a moment later, in one shared helper.
- [x] **UX-373** `P1` `S` **Done (AL-20261210-46).** Person page (Admin and Manager), Timeline tab filter (`analytics/_employee_admin.html:317,321-333,404-409`): when nothing on the page matches, only the header row is left, with no message, while the pager still says "Showing 1 to 200 of N". *Why:* the reader can take it that the application was never used, although it may be on another page of the dates. *Rule:* ui-ux-standard §3 (never an empty table with only headers). *Found:* read of the filter script, 1 hit, 2026-12-10; the filter is older, and UX-370 limited it to one page of many; not tried in a browser. *Fix:* show "No match on this page. Other pages may have it." when every row is hidden, and run the same check after a refresh.
- [ ] **UX-374** `P2` `S` Person page, Timeline pager (`analytics/_employee_admin.html:320,334`): the count and the Previous and Next links sit inside the `.table-wrap` scroll box, which is 340 px high above 760 px wide, below up to 200 rows. *Why:* the reader does not see that there are more pages without scrolling to the end of the inner box. *Rule:* ui-ux-standard §0.4 (answer first), §2 (lists look the same). *Found:* read of the template and `base.html:496,528`, 1 hit, 2026-12-10; came with UX-370; not tried in a browser. *Fix:* move the pager include outside the scroll box and keep a separate `data-live` wrapper around both.
- [ ] **UX-375** `P2` `S` Person page, Screenshots and Timeline tabs, 30 second refresh (`analytics/_employee_admin.html:287,320`, `static/js/app.js:128`): when new records arrive the whole screenshot panel or the timeline box is rebuilt, so keyboard focus on a screenshot, Previous or Next is lost. *Why:* a keyboard user is sent back to the top of the document while a person's PC is active. *Rule:* ui-ux-standard §6 (live updates: focus is not moved unexpectedly). *Found:* read of `refreshUsage`, 2 parts, 2026-12-10; UX-371 and UX-370 added the pager links inside them; not tried in a browser. *Related:* UX-368, UX-360 (the same fault elsewhere). *Fix:* remember the focused link by its address and give it focus again after the swap, in `refreshUsage`.
- [ ] **UX-376** `P2` `S` Person page, page 2 and later of Screenshots and Timeline (`analytics/_employee_admin.html:287,320`, `analytics/dashboards.py:190-193`): pages count from the newest record and refresh every 30 seconds, so new records push the rows being read onto the next page. *Why:* the reader sees rows move away, and can see some twice or miss some when paging while the PC is active. *Rule:* ui-ux-standard §6 (live updates must not disturb the reader); UX-370 and UX-371 Acceptance (every record once across the pages). *Found:* read of the paginators and `refreshUsage`, 2 lists, 2026-12-10; not tried in a browser. *Fix:* do not refresh a list that is past page 1, or hold the newest time of page 1 in the pager links.
- [ ] **UX-377** `P2` `S` Person page, Previous and Next on Screenshots and Timeline (`includes/_list_footer.html:9-11`, `analytics/_employee_admin.html:308,334`): each click loads the whole page, and `#screenshots` and `#timeline` match no element, so the view starts at the top and not at the tab. *Why:* the reader scrolls past the header and tiles again for every page, most on a phone. *Rule:* ui-ux-standard §3, §7. *Found:* grep of element ids against the two anchors, 2026-12-10; came with UX-370 and UX-371; not tried in a browser. *Fix:* after opening the tab from the address, scroll the tab bar into view.
- [ ] **UX-378** `P2` `S` Person page, Screenshots tab (`analytics/_employee_admin.html:214,290,308`): the same total is written three times (tab count, "N in these dates, newest first." and "Showing 1 to 25 of N."), and with none the tab also says "0 in these dates" above the empty text. *Why:* repeated figures add noise and make the reader look for a difference. *Rule:* ui-ux-standard §0, §0.3 (one figure, one place). *Found:* read of the template and `includes/_list_footer.html`, 2026-12-10; the third copy came with UX-371. *Fix:* keep the tab count and the footer, and make the header line "Newest first."
- [ ] **UX-379** `P2` `S` Shared list footer and person page tab counts (`includes/_list_footer.html:4,10`, `analytics/_employee_admin.html:214-215,290`): counts print without thousands separators. *Why:* a long date range reads "Showing 1 to 200 of 12480". *Rule:* ui-ux-standard §1 (numbers use thousands separators). *Found:* grep `intcomma|USE_THOUSAND_SEPARATOR`, no hits, 2026-12-10; the footer is shared by 8 pages, and UX-370 took the timeline total past 200. *Fix:* format the counts with `intcomma` in the include and the tab counts.

---

- [x] **UX-380** `P1` `S` **Done (AL-20261210-45).** A PC that is shut down shows as offline within 1 to 2 minutes. *Why:* it took 10 to 15 minutes (owner, 2026-12-10). *Acceptance:* every place that says online or offline reads offline 91 s after the last agent request; one lost heartbeat does not mark the PC offline; a local config cannot slow the heartbeat past 30 s.
- [x] **UX-395** `P1` `S` **Done (AL-20261211-05).** Platform dashboard and organization page (Super Admin): Keep, but "All clear" says things that can be false: the dashboard says every active organization has "PCs sending data" although one with no people and no PC raises no reason, and the organization page says "every Admin, invitation and PC is where it should be" while PCs are offline (flagged only when all are) or an invitation is pending for under 3 days. *Why:* a stuck onboarding reads as healthy, and "All clear" can sit beside "1 of 5 PCs online". *Rule:* ui-ux-standard §0.1 (All clear only when true), §0.2 (onboarding stuck). *Seen:* read of `organizations/services.py` `attention_reasons`, `analytics/platform.html:42`, `organizations/_figures.html:18`, 2026-12-11. *Fix:* word both from the rule that was checked ("No organization has a problem we check for") or add the missing reason (ask the owner whether "active, no people yet" is one).
- [ ] **UX-396** `P1` `S` 🔒 Organization page, pending Admin invitation (Super Admin): Decide. A pending Admin offers only Edit and Resend, with no way to cancel the invitation, so one sent to the wrong person keeps its row and, after 3 days, keeps the organization under "Needs attention" until someone activates it. *Why:* the exception list holds a row the Super Admin cannot clear. *Rule:* ui-ux-standard §0.3 (lifecycle class), §0.1 (a Detail page has the actions for its record). *Seen:* read of `organizations/detail.html:68-73`, `organizations/urls.py`, `set_organization_admin_active` (refuses a pending one), 2026-12-11. *Options for the owner:* (A) "Cancel invitation" that ends the pending membership, keeps the record and is audited; (B) let Deactivate apply to a pending Admin; (C) keep as it is and correct the email with Edit only. UX-38 (no Delete) stays.
- [ ] **UX-397** `P1` `S` "New Admin" from the Admins list (`admins/new/`) and from an organization (`<pk>/admins/new/`), Super Admin: Merge. Two pages and two templates do one job, with different field order from "New organization" ("Full name" first there, "Email" first here), the buttons say "Add Admin" and "New Admin", and the list's picker silently omits deactivated organizations and is a dead end when none is active. *Why:* one action has two screens that can drift. *Rule:* ui-ux-standard §0 (one home per object), §2. *Seen:* read of `admin_new.html`, `admin_create.html`, `organizations/forms.py`, 2026-12-11. *Fix:* keep both buttons (SA4) but open one page, with the organization preselected from the organization page; one button label; full name before email; a line saying only active organizations are listed, with a link when there is none.
- [x] **UX-386** `P1` `S` **Done (AL-20261211-05).** Platform dashboard, first tile (Super Admin): "· n deactivated" is a figure with no link and no decision (the tile opens active organizations only). *Why:* the Super Admin cannot open what it counts and has nothing to do about it. *Rule:* ui-ux-standard §0.1 (every number links to the list it counts), §0 (decision test). *Seen:* read of `analytics/platform.html:12`, 2026-12-11. *Related:* UX-289 (same pattern on the Admin dashboard). *Fix:* remove it; the Organizations status filter already finds deactivated ones.
- [ ] **UX-387** `P2` `S` Platform dashboard "PCs online" tile and the Organizations "Some PCs offline" filter (Super Admin): both include PCs of deactivated organizations, which cannot send data, while "Needs attention" skips those organizations. *Why:* the tile can show offline PCs that are expected to be offline, and the list it opens mixes them with real ones. *Rule:* ui-ux-standard §0.3 (one figure, one definition). *Seen:* read of `analytics/services.py` `platform_report`, `organizations/views.py` `_filter_by_pcs`, `set_organization_active` (devices unchanged), 2026-12-11. *Fix:* count and filter PCs of active organizations only.
- [ ] **UX-388** `P2` `S` Organizations list, "Admins" column (Super Admin): it counts pending and deactivated Admins too, so an organization the dashboard flags "No active Admin" can show 1 or more here. *Why:* the list and the dashboard seem to disagree. *Rule:* ui-ux-standard §0.3 (a label says what the number counts: "Active Admins"). *Seen:* read of `organizations/views.py:94`, `organizations/list.html:34`, 2026-12-11. *Fix:* count active Admins and label the column "Active Admins".
- [ ] **UX-389** `P2` `S` Organization page and the Deactivate dialogs (Super Admin): "n people" counts Employee accounts only (deactivated included, Managers and Admins left out), and the dialogs call the same figure "employees" after "Everyone in it is signed out". *Why:* the number does not say what it counts and does not match the Admin's People list. *Rule:* ui-ux-standard §0.3, §8 (glossary: People). *Seen:* read of `organization_figures`, `_figures.html:20`, `detail.html:29`, `list.html:38`, 2026-12-11. *Related:* UX-45 (done, the wording only). *Fix:* define one count (active people of every non-platform role, or label it "employees accounts" as what it is) and use it in all three places.
- [ ] **UX-390** `P2` `S` Organization page (Super Admin): the live figures refresh every 30 seconds but the Admins table and the "Admins (n)" heading do not, so after an Admin activates the page can read "All clear" beside a row that still says "Pending". *Why:* two states of one Admin on one screen. *Rule:* ui-ux-standard §0.3 (the same figure must match). *Seen:* read of `_figures.html:2` and `detail.html:46-101`, 2026-12-11; not tried in a browser. *Fix:* refresh the Admins card in the same request, or stop refreshing and show the time of the figures.
- [ ] **UX-391** `P2` `S` Sidebar (Super Admin): Rename organization, Edit Admin and the Admins "New Admin" page mark no menu item as current (`organization_edit`, `organization_admin_edit`, `admin_new` are missing from the lists). *Why:* the menu stops showing where the user is. *Rule:* ui-ux-standard §2 (current item has `aria-current="page"`). *Seen:* read of `templates/base.html:685-686`, 2026-12-11. *Fix:* add the three names (`admin_new` under Admins, the other two under Organizations).
- [ ] **UX-392** `P2` `S` Platform dashboard (Super Admin): the sidebar says "Dashboard" while the browser title and heading say "Platform overview". *Why:* two names for one place. *Rule:* ui-ux-standard §0 (one name per place). *Seen:* read of `base.html:642`, `analytics/platform.html:2,6`, 2026-12-11. *Related:* UX-28 (done, kept "Platform overview"), UX-62 (Admin uses "Dashboard"). *Fix:* use "Dashboard" as title and heading, with the cross-organization line below.
- [ ] **UX-393** `P2` `S` Platform dashboard (Super Admin): Move. Three context counts and the totals warning come before "Needs attention", the only part that answers which organization needs the Super Admin. *Why:* the answer is not first, mostly on a phone where the tiles stack. *Rule:* ui-ux-standard §0.1 (first row of exceptions, worst first), §0.2. *Seen:* read of `analytics/platform.html:11-46`, 2026-12-11; phone height not measured. *Fix:* put "Needs attention" first and the tiles below it.
- [ ] **UX-394** `P2` `S` Admins list with no Admin (Super Admin): the header offers "New Admin" while the empty state says "Open an organization and add its first Admin" with a second filled button, "Open organizations". *Why:* two instructions and two primary buttons for one next step. *Rule:* ui-ux-standard §3 (empty: the one action that fills the list), §1 (one primary action). *Seen:* read of `organizations/admin_list.html:15-17,47`, 2026-12-11; came with SA4. *Fix:* the empty state offers "New Admin", or "New organization" when there is no organization.
- [x] **UX-402** `P1` `S` **Done (AL-20261211-05).** Organization page, "Deactivate" on an Admin (Super Admin): the dialog says only "They cannot sign in until reactivated", also when this is the organization's only active Admin. *Why:* one click can leave a customer with nobody to manage it, and the dialog does not say so. *Rule:* ui-ux-standard §5 (say what breaks), §4 (consequence before a risky save). *Found:* read of `organizations/detail.html:75-77` and `set_organization_admin_active` (no last-Admin check), 2026-12-11. *Fix:* when no other Admin is active, add "No one else can manage this organization until another Admin is active." to the dialog.
- [x] **UX-403** `P1` `S` **Done (AL-20261211-05).** Organization page (Super Admin): "Add Admin" sits in the organization's own button row beside "Rename" and "Deactivate organization", and with no Admin the Admins card links to the same address again. *Why:* an action for a child record reads as an action on the organization, and one page has two doors to one form. *Rule:* ui-ux-standard §0 (hierarchy matches the data), §0.1 (Detail). *Found:* grep `organization_admin_create`, 2 hits in `detail.html`, 2026-12-11. *Related:* UX-397. *Fix:* move "Add Admin" into the Admins card heading and keep one link there.
- [ ] **UX-404** `P2` `S` Forms built with `includes/_form_fields.html`, seen on "New organization" ("Admin email"): Django points the input at `<id>_helptext`, but the include gives the help text no id. *Why:* a screen reader does not read the line that says where the activation code is sent. *Rule:* ui-ux-standard §6 (labels and names). *Found:* read of the include and Django `boundfield.py` `aria_describedby`; grep `helptext` in templates, 0 hits, 2026-12-11; not tried with a screen reader. *Fix:* give the help block `id="{{ field.auto_id }}_helptext"`, and make `setUpFormErrors` add the error id to `aria-describedby` instead of replacing it.
- [ ] **UX-405** `P2` `S` Super Admin forms (New organization, Rename, both New Admin pages, Edit Admin): no field is marked as required in its label and there is no legend. *Why:* the person learns it only when the form is refused. *Rule:* ui-ux-standard §4 (required fields are marked). *Found:* read of `includes/_form_fields.html` and `organizations/forms.py`; the include is shared, so other forms have it too, 2026-12-11. *Fix:* mark required fields in the include, for example "Name (required)".
- [ ] **UX-406** `P2` `S` New organization form (Super Admin): the organization name and the first Admin's two fields run as one list with no group headings. *Why:* the form creates two records and does not show where the second begins. *Rule:* ui-components (Forms: `fieldset` and `legend`). *Found:* read of `organizations/create.html` and `NewCustomerForm`, 2026-12-11. *Fix:* group them as "Organization" and "First Admin".
- [ ] **UX-407** `P2` `S` "Needs attention" reasons (Super Admin): the same reason is an amber pill with the reason inside on the platform dashboard, and a red "Needs attention" pill followed by the reason on the organization page. *Why:* one problem looks like two levels of urgency. *Rule:* ui-ux-standard §2 (the same kind of thing looks the same). *Found:* read of `analytics/platform.html:33` and `organizations/_figures.html:15`, 2026-12-11. *Fix:* use one pill colour and layout in both places.
- [ ] **UX-408** `P2` `S` Platform dashboard, "Totals out of date" card (Super Admin): it says "Check that the summary job is running". *Why:* "summary job" is a developer term and the page gives no way to check it. *Rule:* ui-ux-standard §1 (no developer terms), §3 (what the user can do). *Found:* read of `analytics/platform.html:19`, 2026-12-11. *Fix:* say what is affected and who can restart it, in plain words.
- [ ] **UX-409** `P2` `S` "New Admin" from the Admins list (Super Admin): the breadcrumb reads "Dashboard / Organizations / Admins", although Admins is its own menu item and not inside Organizations. *Why:* the trail shows a hierarchy that does not exist. *Rule:* ui-ux-standard §0 (hierarchy matches the data), §2 (breadcrumb shows where the user is). *Found:* read of `organizations/admin_new.html:3`, 2026-12-11. *Related:* UX-391, UX-397. *Fix:* "Dashboard / Admins".
- [ ] **UX-410** `P2` `S` Organizations list and organization page (Super Admin): page `<style>` blocks define their own count pill (`.org-count`) and header action row (`.org-head`, `.org-head-actions`). *Why:* copies drift from the shared pieces. *Rule:* ui-components (Shared pieces). *Found:* grep `<style>` in `organizations/`, 2026-12-11. *Related:* UX-4 (`_figures.html`), UX-78 (`admin_list.html`). *Fix:* use the shared classes, or add the missing one to `base.html`.
- [x] **UX-411** `P2` `S` **Done (AL-20261211-05).** Organization page, Admins table (Super Admin): the two row actions are always stacked one above the other ("Edit" over "Deactivate" or "Resend invitation"), also at 1440 px where the table has room. *Why:* rows are twice as tall, the buttons do not line up, and this table looks unlike every other list. *Rule:* ui-ux-standard §2 (the same kind of thing looks the same). *Seen:* 1440 and 768 px, light and dark, 2026-12-11; came with `.org-admins .actions-cell { flex-wrap: wrap }` in `organizations/detail.html` (the actions column shrinks to its narrowest button). *Fix:* wrap only on narrow screens.
- [ ] **UX-412** `P2` `S` New organization, Rename, New Admin and Edit Admin at 375 px (Super Admin): the "Cancel" link beside the primary button is 47 by 25 px. *Why:* it is hard to tap next to a button twice its height. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts), §4 (secondary "Cancel" beside the primary). *Seen:* 375 px, dark, 2026-12-11. *Related:* UX-382, UX-235. *Fix:* give the link in `.actions` the shared touch height.
- [ ] **UX-413** `P1` `S` Text fields and selects on the Super Admin forms and list filters (New organization, Rename, New Admin, Edit Admin, Organizations, Admins; shared `--c-border` in `base.html`, so other pages too): the field edge is 1.23:1 against the card in light theme and 1.38:1 in dark. *Why:* the edge is what shows where to type, and a low-vision user may not see it. *Rule:* ui-ux-standard §6 (UI controls 3:1). *Seen:* computed colours, 1440 and 375 px, light and dark, 2026-12-11. *Related:* UX-139 (the same ratios on secondary buttons). *Fix:* add a field border token that reaches 3:1 in both themes.
- [ ] **UX-414** `P2` `S` Shared confirm dialog, seen on "Deactivate" for an Admin (Super Admin): the dialog is named by its title but its message is not tied to it (no `aria-describedby`), and focus starts on "Cancel". *Why:* a screen reader may read only "Deactivate this Admin?" and miss what breaks, including the last-active-Admin warning. *Rule:* ui-ux-standard §5 (say what breaks), §6 (labels and names). *Seen:* attributes read in the running app, 2026-12-11; not tried with a screen reader. *Fix:* point `aria-describedby` at the message paragraph.
- [x] **UX-372** `P1` `S` **Done (AL-20261210-43).** A PC whose agent is running is not shown offline between heartbeats. *Why:* an installed agent sends one every 300 s and the online window is 90 s (owner, 2026-12-10). *Acceptance:* any accepted agent request counts as seen; a refused one does not; closing the dashboard tab changes nothing; a silent PC is offline after 90 s.
- [x] **UX-371** `P1` `S` **Done (AL-20261210-41).** Person page Screenshots tab: every screenshot in the chosen dates, 25 on a page. *Why:* only the latest 12 were shown (owner, 2026-12-10). *Acceptance:* every screenshot appears once across the pages, newest first; Previous and Next stay on the tab; a viewer without permission sees none.
- [x] **UX-370** `P1` `S` **Done (AL-20261210-40).** Person page timeline: pages of 200 application changes, so every change in the chosen dates can be seen. *Why:* only the newest 200 were shown (owner, 2026-12-10). *Acceptance:* every change appears once across the pages, newest first; Previous and Next keep the dates and stay on the Timeline tab; the tab count is the total; another organization gets "not found".

## 10. Epic P2: polish

- [ ] **X11** `M` ⌘K command palette and global search for people, teams and pages.
- [ ] **X12** `M` Mobile (375 px) and accessibility pass: keyboard-only use, focus order in HTMX live regions. *Why:* Managers check dashboards on their phones, and this was never checked on screen.
- [x] **SA9** `S` **Done (AL-20261210-49).** Confirm on organization Activate, explaining the consequences.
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
- [ ] **UX-381** `P2` `S` Sign-in page after a system sign-out (`registration/login.html:6-10`): the reason is a `role="status"` paragraph already filled when the page loads, above an email field that takes focus on load. *Why:* screen readers often do not announce a status region that arrives filled, so the person can land in the field without hearing why they were signed out, and the reason is shown only once. *Rule:* ui-ux-standard §6 (live updates announce through `aria-live`), §3. *Found:* read of the template and Django's `AuthenticationForm` username `autofocus`, 1 hit, 2026-12-11; came with X5; not tried with a screen reader. *Related:* UX-369 (the same pattern on usage pages). *Fix:* tie the notice to the email field with `aria-describedby`, so it is read with the focused field.
- [ ] **UX-382** `P2` `S` 403, 404 and rejected-form pages (`includes/_error_card.html:6-7`, `base.html:354,403`): the only action is an `a.button`, but the phone touch-height rule and the full-width rule on signed-out pages name only `button`. *Why:* on a phone the link is about 43 px high, and a visitor sees a narrow "Go to sign in" where the sign-in card has a full-width button. *Rule:* ui-ux-standard §6 (targets 44 by 44 px on touch layouts), §2. *Found:* read of the two CSS rules (height worked out from padding and line height, not measured), 2 link buttons, 2026-12-11; seen with X4, the CSS gap is older and reaches other `a.button` links. *Related:* UX-153, UX-235. *Fix:* add `.button` to both rules.
- [x] **UX-399** `P1` `S` Sign-in page after a system sign-out from the Admin dashboard (`accounts/middleware.py`, `accounts/permissions.py`): the reason is missing when two or more background refreshes reach the server together after the organization is deactivated. *Why:* the Admin is dropped on the sign-in page with no explanation, which X5 was meant to stop. *Rule:* ui-ux-standard §3 (error: what went wrong and what to do); X5 Acceptance line 1. *Seen:* Admin, 1440 px, 2026-12-11: no message in 2 of 2 sign-outs where the chart, live and section refreshes fired together; message shown when one refresh or a page load came first. A request that still carries the old session cookie deletes the new one (checked with two requests on a demo database). *Fix:* keep the reason where a late request with the old cookie cannot remove it, and test two requests with one old cookie. **Done 2026-12-11:** the reason is now in its own signed cookie.
- [ ] **UX-400** `P2` `S` 403 page, Super Admin (`templates/403.html`): it says "If you need it, contact your administrator", also to the Super Admin, who has none. *Why:* the next step it gives cannot be followed. *Rule:* ui-ux-standard §3 (what the user can do), §8. *Seen:* Super Admin on the Admin dashboard address, 768 px, 2026-12-11. *Fix:* leave that sentence out when the viewer is the Super Admin.
- [ ] **UX-401** `P2` `S` 403 page on a dashboard address (`base.html` sidebar): the "Dashboard" menu item is marked as the current page (`aria-current="page"`) although the page shown is "You cannot open this page". *Why:* the menu and screen readers say the person is on their dashboard, next to a "Go to your dashboard" button. *Rule:* ui-ux-standard §2 (`aria-current` marks the current place). *Seen:* Employee on the organization and platform dashboard addresses, 2026-12-11. *Fix:* mark no menu item on the 403 page.
- [ ] **UX-398** `P2` `S` 404 page for a missing record, signed in (`templates/404.html`, `base.html` sidebar): the menu item is picked from the address's route, so "People" or "Dashboard" can be marked as the current page (`aria-current="page"`) while the page shows "Page not found". *Why:* the menu and screen readers say the person is on that page when nothing there was opened. *Rule:* ui-ux-standard §2 (`aria-current` marks the current place). *Seen:* read of `base.html:606,642,653` and `templates/404.html`, 2026-12-11; came with X4; not tried in a browser. *Related:* UX-401 (the same on the 403 page). *Fix:* mark no menu item on the 404 page, together with UX-401.
- [x] **2026-12-10** UX-361: the setup window is 2 minutes (was 30), and a refused WinAgent download (no consent, no installer, no https) no longer opens it (AL-20261210-12, AL-20261210-13).
