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
### AL-20261210-03 · UX-337 raised: the waiting card gives no help when WinAgent cannot reach the server
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Investigation
- **Ticket:** UX-337
- **Why:** after installing, the employee dashboard kept showing the download card.
- **What:** the agent was running but could not reach the local agent API, which was not started; the ngrok tunnel only serves the web pages. Added ticket UX-337. No code changed.
- **Verification:** agent log showed repeated connection errors and nothing listened on port 8443. One earlier try was answered with error 400, cause not confirmed.
- **Follow-ups:** UX-337.

### AL-20261209-36 · UX-286, UX-317, UX-319: the "Needs attention" tile and bar share one name and one figure, and the tile says All clear at 0
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-286, UX-317 and UX-319 together.
- **Type:** Fix
- **Ticket:** UX-286, UX-317, UX-319
- **Why:** The Admin dashboard drew one count twice ("6" in the tile, "6 open" in the bar) under two names. The tile line said what the number is not ("kinds of issue, not people or PCs"). At 0 the tile still showed a "Show the list" link to an empty panel while the bar said "All clear".
- **What:** `templates/analytics/_live.html`: the tile is named "Needs attention"; the line reads "problem(s) to fix"; at 0 it reads "All clear" and has no link. `templates/analytics/_attention_count.html`: the bar shows only "All clear" at 0 and no count while rows are open (the count lives in the tile only). Choice made: UX-286 allowed dropping the pill from the bar or the tile, and UX-317 asked for "5 to fix" in the bar pill. Both cannot hold, so the pill was dropped from the bar. The unused `.attn-count.has` style stays in `organization.html` because the contrast tests still read it.
- **Verification:** `manage.py test` (full backend suite): 2554 pass after updating about 60 old assertions that checked "Attention required", "N open" and "kinds of issue", plus 7 new tests in `analytics/tests/test_ux286_317_319_attention_tile.py`. Not run: agent suite, acceptance verifier, UI reviews and a look at the running page (375 px, both themes), the commit coverage gate (no Python code changed, only templates and tests).
- **Follow-ups:** Remove the dead `.attn-count.has` rule together with its contrast tests when the owner agrees. The documentation does not name the tile, so the architecture file is unchanged.

### AL-20261210-13 · UX-361: setup window set to 2 minutes
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Default change
- **Ticket:** UX-361
- **Why:** the owner wants an unfinished setup to block others for 2 minutes, not 10.
- **What:** `SETUP_WINDOW_MINUTES` 10 → 2. Download, install and password approval must fit in 2 minutes.
- **Verification:** backend suite: 2616 tests OK. A real install within 2 minutes: not verified.

### AL-20261210-12 · UX-361: setup window cut to 10 minutes; a refused download no longer opens it
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Bug fix and default change
- **Ticket:** UX-361
- **Why:** one employee's unfinished setup blocked others for 30 minutes, and pressing Download without consent opened that window while giving no file.
- **What:** `SETUP_WINDOW_MINUTES` 30 → 10 (owner's choice; also applies to the Admin's setup link). `install_package` now runs the consent, installer and https checks before it opens a window.
- **Verification:** 3 new tests; one old test now reads the setting instead of 30. Backend suite: 2616 tests OK. Not done: reviewer agent, check in the running app.

### AL-20261210-08 · UX-338: review round, two fixes, committed on feature/admin
- **Date:** 2026-12-10
- **Who:** Claude (four review agents, then fixes), on the owner's request.
- **Type:** Verification, Fix
- **Ticket:** UX-338, UX-350
- **Why:** the backend review found one Major bug: after the builder was stopped for over 72 hours, older events were never counted although the dashboard said the totals were updated.
- **What:** a pass now reaches back to the last successful one; a failed 30 s refresh no longer keeps old scroll and focus (UX-350). Reviewers raised UX-339 to UX-341, UX-349 to UX-351, UX-359 and UX-360 (all P2). IDs AL-20261210-04 and -05 are also used by REL-1 entries written the same day.
- **Verification:** full backend suite 2613 pass; scroll and focus rechecked in the running app. No tenant, role or privacy finding. Dark theme checked on the dashboard.
- **Follow-ups:** the open tickets above.

### AL-20261210-05 · UX-338: adversarial testing found four bugs, all fixed; corrects AL-20261210-04
- **Date:** 2026-12-10
- **Who:** Claude (adversarial-tester agent, then fixes), on the owner's request.
- **Type:** Fix, Verification
- **Ticket:** UX-338
- **Why:** AL-20261210-04 said durations show seconds on every page. The chart table and tooltips and the employee activity timeline did not.
- **What:** `static/js/app.js` and `_employee_admin.html` use the same time format as the server; the stored summary time is now the START of the pass (`SummaryRun.started_at`), so a slow pass cannot look up to date; the scheduled task also runs on battery; the 30 s refresh keeps scroll position and keyboard focus.
- **Verification:** full backend suite 2610 pass. In the running app: seconds in the chart table, scroll and focus kept across a refresh. The focus and scroll script has no automated test. Dark theme not checked.
- **Follow-ups:** re-run `schedule_summaries.ps1` if the task was already registered. Untested: two builders at once on PostgreSQL.

### AL-20261210-04 · UX-338: the Admin dashboard shows how fresh its activity totals are
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's approval of the proposed ticket.
- **Type:** Feature
- **Ticket:** UX-338
- **Why:** totals stopped updating when `build_summaries` was not running, with no sign on the page, and times over an hour hid seconds.
- **What:** durations show seconds on every page. New one-row `analytics.SummaryRun` table (migration 0003) records each successful pass; the Admin dashboard shows that time and warns after 2 minutes. People, Top applications and Team performance refresh together. `start_local.ps1` builds every 15 s, the scheduled task and the Render start command every 1 minute (was 5). Totals stay in a background command.
- **Verification:** full backend suite 2592 pass, including 10 new tests. Checked in the running app on demo data: times with seconds, the "Totals updated" line, panels replaced on refresh, no sideways scroll at 375 px. Dark theme not checked. Warning state covered by tests. No review agents were run.
- **Follow-ups:** restart any `build_summaries --every` that started before this change. Deployed servers need `migrate`.

### AL-20261209-35 · UX-219, UX-242, UX-246, UX-260, UX-327: Needs attention rows no longer overlap, red rows come first, every link has its own name
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-219, UX-242, UX-246, UX-260 and UX-327.
- **Type:** Fix
- **Ticket:** UX-219, UX-242, UX-246, UX-260, UX-327
- **Why:** An offline PC of an active person was counted in "devices offline" and again in "no connected PC". Red rows sat between plain ones. Five links read "Show PCs" and three "Show people". A start that ran out on an offline PC left no word about it.
- **What:** `devices/services.py`: `users_with_pc_ids`. `analytics/services.py`: `employees_without_pc_count`; the "no PC set up" row counts active people with no active PC only (the old `employees_to_connect` stays for its other user). `workforce/views.py`: People filter `?connection=no_pc` ("No PC set up"); the person page card gets the ran-out sentence. `devices/start.py`: `ran_out_while_offline_ids`, `START_RAN_OUT_TEXT`; `devices/views.py` shows it on the offline Deployment row. `_attention_list.html`: bad rows first (monitoring off, timed out, no PC, offline, errors), then plain, then info; links "Show PCs waiting for approval", "Show PCs ready to start", "Show people invited", "Show people not signed in", "Show people with no PC". `_setup_card.html`: the sentence. 21 older tests updated to the new wording and counts.
- **Verification:** `manage.py test analytics devices workforce`: 1698 pass, including 65 new adversarial tests (the tester found no bug in the code; seven deliberate breaks each failed tests). Not run: full backend and agent suites, acceptance verifier, UI reviews, check in the running app at 375 px and in both themes, the commit coverage gate.
- **Follow-ups:** The dashboard "timed out" count is unchanged by design. Another session was editing `_live.html` and `_attention_count.html` in the same checkout at the same time; those files are not part of this change.

### AL-20261209-34 · UX-240, UX-250, UX-261: one state, one name in the Admin dashboard row, its link and its list
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-240, UX-250 and UX-261.
- **Type:** Fix
- **Ticket:** UX-240, UX-250, UX-261
- **Why:** Three states had two or three names each. A lost start read "not confirmed in time" on the dashboard, "Start timed out" in the Deployment filter and "Error" on the pill. A running monitor read "Show monitored people", "Being monitored now" and "Monitoring active". Offline and failed PCs read "disconnected" and "reported an error" in the row, "Show PCs" in the link, and "Device offline" and "Connection failed" in the filter.
- **What:** `devices/start.py`: new status `start_timed_out` for a start that ran out. The status `error` now means only an agent error (`last_error_code`), so the two cases no longer share one word; `timed_out_start_ids` uses the new status. `devices/views.py`: labels and tones for it. Templates: `_monitoring_badge.html`, `_monitoring_card.html` and `_setup_card.html` give it its own text. `_attention_list.html`: the three PC rows read "n PCs/devices with status <state>" and link "Show <state>". `_live.html`: link "Show Monitoring active". `workforce/views.py`: People filter option "Monitoring active". The word "device" is used in the offline and failed rows, as the glossary says; the pending and ready rows keep "PCs" and "Show PCs" (see follow-ups). `analytics/services.py`: the dashboard group name for the same state is now "Monitoring active" too (the CSV export and the "Showing:" line), found by the adversarial tester. New `devices/tests/test_ux240_250_261_one_name.py` (10 tests) and `test_ux240_250_261_attacks.py` (31 tests); 17 older test files updated to the new words.
- **Verification:** `manage.py test`: 2422 pass. The 10 first tests fail when `_status` returns the old `error` for a lost start; the tester could not repeat that break for its 31 tests (edits to application code were denied). Not checked in the running app, in both themes or at 375 px; acceptance verifier and UI auditors not run. The agent-error pill still reads "Error" alone (not in these tickets).
- **Follow-ups:** The pending and ready rows still say "PCs" and "Show PCs" (UX-251). The CSV "Agent status" column writes the raw code `start_timed_out`, as it wrote `error` before. The agent-error pill "Error" breaks the "never the word error alone" rule. Built in the worktree `D:\ems-ux240` on branch `ux-240-250-261`, because another session was editing the same files in the main checkout; this ticket's code is not in that checkout until the branch is merged.

### AL-20261209-31 · UX-281: Attention tile says its number counts kinds of issue
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-281.
- **Type:** Fix
- **Ticket:** UX-281
- **Why:** The tile showed `6` above rows like "10 employees" with no unit, so it read as people or PCs.
- **What:** `templates/analytics/_live.html`: the line under the number now reads "kind(s) of issue, not people or PCs" (singular for 1). The "n open" badge is unchanged; UX-286 decides the duplicate count. New `analytics/tests/test_ux281_attention_unit.py`; `test_admin_dashboard_monitoring_off.py` updated to the new wording.
- **Verification:** `manage.py test analytics`: 885 pass. Not checked in the running app, both themes or 375 px.
- **Follow-ups:** UX-286 (count drawn twice). Audits added UX-317 (tile line says what the number is not; wraps to three lines), UX-318 (no thousand separators) and UX-319 (tile reads "0 kinds of issue" next to "All clear"). Adversarial tester, acceptance verifier and permission review found no bug; singular wording and 768/375 px not verified in the running app.

### AL-20261209-30 · UX-107: screenshot settings table says why a PC has no screenshots, and no raw upload codes
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-107.
- **Type:** Fix
- **Ticket:** UX-107
- **Why:** "Which PCs have these settings" read "Monitoring disabled" for a PC with screenshots off, excluded or not set up, so an Admin thought all monitoring had stopped. A failed upload showed its raw error code.
- **What:** `screenshots/views.py`: the off state now reads "Setup not finished" (no policy, or one not fully configured), "Screenshots off" (configured but off) or "Excluded". New `upload_error_words()` maps `upload_failed`, `upload_rejected`, `upload_expired` and `upload_url_not_https` to plain words; an unknown code reads "Upload failed". `templates/screenshots/settings.html` shows the words, never the code. `test_pages.py` updated, plus new `test_ux107_adversarial.py` (29 tests).
- **Decision:** The ticket did not define "not set up". Claude chose: policy missing or not fully configured (interval, retention, blur). Found by the adversarial tester: the page creates a policy row before building the table, so the first version never showed it. Fixed.
- **Verification:** `manage.py test screenshots`: 178 pass. Acceptance verifier on the demo database (current code): Setup not finished, Screenshots off and Excluded Pass, "Monitoring disabled" gone. The failed-upload wording was Not verified in the running app (no screenshot rows in the demo data); it is covered by tests only. Both themes and 375 px were not checked.
- **Follow-ups:** UX-117 (Person page raw codes) is related and still open.

### AL-20261209-26 · UX-297: Unproductive badge reaches 4.5:1 contrast in the light theme
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to start UX-297.
- **Type:** Fix
- **Ticket:** UX-297
- **Why:** The ticket (from the UX audit) said the Type pills and category badges on Rules and Unclassified were under 4.5:1.
- **What:** Re-measured in the browser with a correct colour conversion (the audit's figures came from a colour-parsing error: the tinted backgrounds were read as black). Only the Unproductive badge failed (4.01:1). `templates/productivity/rule_list.html`: `.rl-cat.unproductive` text now uses `--c-danger-text` (6.9:1). The Type pills measure 5.43 and 4.65, Productive 4.62: unchanged. New test `analytics/tests/test_ux297_pill_contrast.py` works the ratio out from the CSS and tokens for every label rule on both pages.
- **Decision:** None.
- **Verification:** The new test fails with the old colour and passes with the fix. `manage.py test`: see result below. Dark theme not re-measured (the audit reported it passing and no dark rule changed).
- **Follow-ups:** None. The Website pill (4.65) and Productive badge (4.62) pass with little margin.

### AL-20261209-24 · UX-68: 44 px touch targets for sort links and text actions on a phone
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-68.
- **Type:** Fix
- **Ticket:** UX-68
- **Why:** Sort links were 17 px high and text actions 20 to 22 px at 375 px, below the 44 px touch minimum (ui-ux-standard §6).
- **What:** `templates/base.html`, inside the existing 640 px block: `.data-table th a`, `.muted a`, `.empty a` and `.card-actions a` get `min-height: 44px` with centred text; `.chart-table summary` ("Show as table") gets 44 px and keeps its disclosure marker. Browser check found two gaps, fixed the same day: `.rl-table th a` (Rules) added to the rule, and the phone header row of `.data-table` lists now keeps its sort links visible (before, Teams had no sort control on a phone). Desktop rules are unchanged. New test `analytics/tests/test_ux68_phone_text_targets.py` reads the phone block of `base.html`.
- **Later the same day:** acceptance check found row "Edit" links (21 px) and the list bar "Clear" link (23 to 25 px) still small. Added `.data-table td > a` and `.list-bar a` to the phone rule; new test `analytics/tests/test_ux68_row_links.py`. This last change was tested by reading CSS only, not measured in a browser.
- **Decision:** None. Inline links in sentences are included because the ticket names them.
- **Verification:** `manage.py test analytics devices`: 1348 tests, OK (one unrelated failure on the first run did not repeat). Checked in headless Chrome at 375 px and 1440 px as the Northwind Admin: sort links on People, Teams and Rules, the text actions, "Show as table" and the card actions are all 44 px at 375 px; desktop is unchanged (16 to 22 px). Not covered: Admins and Devices lists (no URL found for this role).
- **Follow-ups:** UX-153 (card action links) is covered by the `.card-actions a` rule, measured 44 px. Not fixed, out of this ticket: the Unclassified list hides its sort links at 375 px (`.uc-table`), and the Rules page scrolls sideways at 375 px (`.rl-table` min-width 760 px, ui-ux-standard §7). Both need tickets. The long-running dev servers on ports 8765 and 8766 serve the old CSS and need a restart.

### AL-20261209-23 · UX-65: Rules and Unclassified pages use the sidebar names
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-65.
- **Type:** Fix
- **Ticket:** UX-65
- **Why:** Three names for one place, one of them ("Classification rules") banned by the glossary.
- **What:** `templates/productivity/rule_list.html`: title, breadcrumb and heading are "Rules". `templates/analytics/unclassified.html`: title and heading are "Unclassified"; the breadcrumb parent is "Rules". The one-line purpose under each heading was already there. New test `analytics/tests/test_ux65_page_names.py`; `test_ux59_attention_links_adversarial.py` now expects the heading "Unclassified".
- **Decision:** None.
- **Verification:** `manage.py test`: 2139 tests, OK. Not checked in a browser or at 375 px; no layout change.
- **Follow-ups:** None.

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

### AL-20261211-05 · SA: fixes from the permission, navigation, consistency and browser reviews
- **Date:** 2026-12-11
- **Who:** Claude, on the owner's request to run the reviewers before committing SA.
- **Type:** Review and fix
- **Ticket:** SA1–SA9, UX-386, UX-395, UX-397, UX-402, UX-403, UX-411
- **Why:** final review before the commit.
- **What:** "All clear" no longer claims more than is checked; the tile drops the unlinked deactivated count; one New Admin template for both entry points; the Deactivate dialog warns about the last active Admin; Add Admin moved to the Admins card; the capital-letters email edit no longer says the code stopped working.
- **Review result:** permission review: no Blocker or Major. UI audits: tickets UX-386 to UX-398 and UX-402 to UX-414 added. Open and Major: UX-396 (cancel a pending invitation, owner decides) and UX-413 (field border contrast, a shared token that predates this work). UX-397 is partly done.
- **Follow-ups:** UX-396, UX-413; refuse activation of an old code in a deactivated organization.

### AL-20261211-04 · SA follow-ups: failed resend, similar names, deactivated organizations
- **Date:** 2026-12-11
- **Who:** Claude, on the owner's request after the second screen check.
- **Type:** Bug fix
- **Ticket:** SA2, SA6, SA8
- **Why:** a failed resend replaced the code and showed an expiry for a code nobody received; names differing only in capitals were accepted; a deactivated organization still took Admin invitations.
- **What:** a failed resend keeps the earlier code and a failed first send leaves none; organization names are unique ignoring capitals in the forms (the database constraint is unchanged); no Add Admin or Resend while an organization is deactivated. Supersedes the open item in AL-20261210-49.
- **Verification:** the acceptance-verifier passed SA1–SA9 before these fixes (SA7 delivery, the old-totals warning and 375 px not verified), including the 1024 px table. After the fixes the backend suite passed (2832 tests); these three were not rechecked in a browser.
- **Follow-ups:** none for these three.

### AL-20261211-05 · X4, X5: reviews run, a lost sign-out message fixed, committed
- **Date:** 2026-12-11
- **Who:** saklen asked to run the reviewers and commit.
- **Type:** Fix
- **Ticket:** X4, X5, UX-399
- **Why:** the UX audit lost the sign-out message when dashboard refreshes arrived together: the late request deleted the new session cookie.
- **What:** `accounts/signout.py` keeps the reason in its own signed cookie. This closes the limit noted in the two earlier entries.
- **Verification:** accounts tests 309 pass, including a late request that carries the old session. Permission reviewer: no Blocker or Major. The fix was not tried again in a browser. The pre-commit gate ran with the commit.
- **Follow-ups:** UX-381, UX-382, UX-398, UX-400, UX-401 (all P2, open).

### AL-20261211-01 · X4, X5: acceptance check in the running app, all lines passed
- **Date:** 2026-12-11
- **Who:** saklen asked for the acceptance-verifier.
- **Type:** Verification
- **Ticket:** X4, X5
- **Why:** to check each Acceptance line in the running app.
- **What:** no code changed. Run on a freshly seeded demo database in a scratch folder, with DEBUG off.
- **Verification:** all six lines passed, including all three sign-out messages and a session that expired with time. Not covered by this run: 375 px and dark theme.
- **Follow-ups:** none. The overlapping-requests limit in the earlier test entry still applies.

### AL-20261210-49 · SA1–SA9: Super Admin onboarding and Admin management
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request to work on all SA tickets (branch `feature/SA-super-admin-onboarding`).
- **Type:** Feature, bug fix, security fix
- **Tickets:** SA1–SA9. SA11 not started.
- **Why:** onboarding a customer took 5 actions on 4 screens, and the Super Admin pages had wrong or missing information.
- **Decisions (owner, 2026-12-10):** SA2 ships without a time zone (X2 not built). SA7 is plain email without the notifications app (X6). SA11 is designed and approved separately. SA4 adds no Delete (UX-38 stands).
- **What:** one "New organization" form that also invites the first Admin; rename an organization; confirm before Activate; "New Admin" on the Admins list; search and filters on the organizations list; linked dashboard tiles and a "Totals out of date" warning; invitation age and code expiry; emails to Admins about organization and account changes.
- **Security:** correcting a mistyped email on a pending Admin invitation left the code sent to the wrong address working. Unused codes are now deleted on an email change, and activation links are tied to the email. A failed invitation email no longer writes the address to the log.
- **Review:** adversarial tests found 5 bugs and the permission review 5 findings; all fixed except Add Admin on a deactivated organization (left, owner to decide). The screen check passed SA1–SA9 on the demo database.
- **Verification:** backend suite 2827 tests passed; organization tests rerun after the last template change. Not verified: 375 px, delivered email text, the 1024 px table fix in a browser, PostgreSQL. Commit coverage gate not run (nothing staged). `ui-ux-review` and the UI auditor agents not run, because another session was editing `docs/todo.md`.
- **Follow-ups:** SA11; Add Admin on a deactivated organization.

### AL-20261210-48 · X4, X5: adversarial tests, no bugs found
- **Date:** 2026-12-10
- **Who:** saklen asked for the adversarial-tester.
- **Type:** Test
- **Ticket:** X4, X5
- **Why:** to try to break the error pages and the sign-out messages.
- **What:** 18 tests in `accounts/tests/test_x4_x5_adversarial.py`. No product code changed.
- **Verification:** the tester reports the full backend suite passing (2827 tests). Not run: agent suite, commit coverage gate, real-browser check by the tester.
- **Follow-ups:** none. Known limit, not fixed: if two requests are in flight when a session ends, the second can drop the new cookie, and `/login/` then shows no message.

### AL-20261210-47 · X4, X5: product error pages and a reason after a forced sign-out
- **Date:** 2026-12-10
- **Who:** saklen asked; Claude did the work.
- **Type:** Feature
- **Ticket:** X4, X5
- **Why:** 403 and 404 were Django's plain pages, and people were signed out with no explanation.
- **What:** `templates/403.html`, `404.html`, `403_csrf.html` with `includes/_error_card.html`. `accounts/signout.py` keeps the reason in the browser's new session; the middleware and `role_required` set it; `/login/` shows it once. Fixed a crash found by the tests: `base.html` failed on an unknown address for a signed-in user. Two UX-90 tests updated because the 403 page now uses the shared layout.
- **Verification:** new tests in `accounts/tests/test_x4_x5_errors_and_signout.py`; accounts tests 288 pass; the four changed Python files in `accounts` had 100% line and branch coverage before the review fixes. The permission reviewer found one Major (a background request could use up the sign-out message) and two Minors; all three fixed. The full suite was not rerun after those fixes. Full backend suite: 5 failures left, all in the uncommitted `organizations/tests/test_sa_onboarding_attacks.py` from other work in the same tree. Checked in the running app: 403, 404, sign-out message after turning an account off, 375 px, both themes. Not run: agent suite, UI auditor agents, keyboard-only pass.
- **Follow-ups:** None. Not committed.

### AL-20261210-46 · Reviews of UX-370 to UX-372 and UX-380, UX-373 fixed, committed
- **Date:** 2026-12-10
- **Who:** the `backend-permission-reviewer`, `agent-reviewer` and `ui-consistency-auditor` agents, Claude, on the owner's request.
- **Type:** Review, Fix
- **Ticket:** UX-373
- **Review result:** no Blocker and no tenant, role or privacy leak. UI: UX-373 to UX-379 added.
- **What:** the timeline filter says when nothing on the page matches.
- **Verification:** backend suite 2708 pass, agent suite 257 pass. The new message was not tried in a browser.
- **Open for the owner:** (1) if only heartbeats fail, "Monitoring active" and the last window title stay on screen with no time limit (Major, backend review); (2) every PC without a start asks every 10 s, which was not load-tested and matters at hundreds of PCs (Major, agent review).
- **Open, older than this change:** agent timers use the wall clock, so setting the PC clock back stops heartbeats and stretches a start; upload retries do not back off.

### AL-20261210-45 · UX-380: a shut-down PC shows as offline within 1 to 2 minutes
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Change
- **Ticket:** UX-380
- **Why:** a shut-down PC took 10 to 15 minutes to show as offline.
- **What:** the agent sends a heartbeat every 30 s (was 300), and a longer local value is shortened to 30. The server's online window is 90 s (was 900). The setup step names the window in seconds, demo PCs are seeded in seconds, and tests that assumed 15 minutes were updated. UX-372 (AL-20261210-43) covers installed agents that still have the old heartbeat.
- **Verification:** backend suite 2707 pass, agent suite 257 pass. Not checked in a browser or with a real PC being shut down; `acceptance-verifier` not run.
- **Reviews:** `agent-reviewer` and `backend-permission-reviewer`, no Blocker or Major. Accepted for now: if heartbeats fail while other requests succeed, the last window title and monitoring state keep showing; a PC with the old installed agent has no margin for one lost rules read until it is reinstalled.
- **Found by the reviews, older than this change, not fixed:** `bootstrap.py` builds `SyncManager` without `sleep`, so upload retries do not back off; a failed foreground read leaves the previous window title as the current focus.
- **Build:** unsigned installer rebuilt with the 30 s heartbeat and copied to `agent_dist/` (SHA256 215957F5…B205). Not installed on any PC.
- **Follow-ups:** reinstall WinAgent on each PC. Demo PCs send no heartbeat, so they show offline about 90 s after seeding.

### AL-20261210-44 · Scale check: how the backend holds up with many employees' PCs
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Investigation
- **Why:** the owner wants the product to work for any organization with many employees, not 2 PCs.
- **What:** simulated agent traffic (2 heartbeats, 1 config read, 1 batch of 5 events per PC per minute, 60 s per run) against hypercorn and a throwaway PostgreSQL 17 on one 8-core Windows laptop, with fictional data (960 events per PC per day, 3 days). The load generator and database were on the same machine. No code, config or real data changed.
- **Verification:**
  - Production settings (`CONN_MAX_AGE=60`), 1 worker: 150 PCs all answered. 300 PCs all answered in one run (p95 0.29 s). 500 PCs: 656 server errors and 260 failed requests of 2,000, PostgreSQL "too many clients" (limit 100).
  - `CONN_MAX_AGE=0`: no database errors; 300 PCs clean with 2-3 connections; 500 PCs still too slow (p95 8.55 s, 529 requests failed to connect or timed out). 4 workers did not help and ran out of connections again.
  - `build_summaries`: 21 s at 100 PCs, 105 s at 500 PCs (runs every 60 s; totals show as stale after 2 min).
  - Admin dashboard at 500: 3.7 s, 422 KB, everyone on one page. People list and one employee's page under 0.3 s.
  - Rollout: one setup window per organization (2 min). From one office address, new-PC requests stop at 60 per hour and approval polls at 600 per hour (one waiting PC makes 240).
- **Not tested:** screenshot upload and storage, real agents, internet latency, a Linux server. No tickets added.

### AL-20261210-43 · UX-372: a PC that is on is no longer shown offline between heartbeats
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Fix
- **Ticket:** UX-372
- **Why:** an employee's PC was on, but showed Device offline after they closed the dashboard tab. The tab was not the cause: the installed agent sends a heartbeat every 300 s and the server's online window had just been cut to 90 s.
- **What:** every accepted agent request now updates the PC's last seen time (`devices.services.mark_seen`, called by `DeviceAuthentication`). Installed agents read the rules about every 60 s, so they need no reinstall. Refused requests mark nothing.
- **Verification:** 11 new tests in `devices/tests/test_ux372_online_from_any_request.py`. Device tests: 637 pass. Not checked in a browser; review agents and the commit gate not run. Nothing committed.
- **Follow-ups:** the 30 s heartbeat still needs a rebuilt installer.

### AL-20261210-42 · UX-371: the Screenshots tab shows 25 on a page
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Change
- **Ticket:** UX-371
- **Why:** the owner asked for 25 a page. This replaces the 200 in AL-20261210-41.
- **What:** `SCREENSHOT_PAGE_SIZE` is 25. The timeline stays at 200.
- **Verification:** paging tests updated; full backend suite run. Not checked in a browser.
- **Follow-ups:** none.

### AL-20261210-41 · UX-371: the person page shows every screenshot, 200 on a page
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Fix
- **Ticket:** UX-371
- **Why:** the Screenshots tab showed only the latest 12; older ones in the chosen dates could not be reached from there.
- **What:** the tab is paged like the timeline (UX-370), 200 a page, with the shared pager. Who may see screenshots is unchanged.
- **Verification:** 3 new tests. Full backend suite 2675 run, all pass with `DEVICE_ONLINE_SECONDS` held at 900; with the uncommitted value of 90 some online-status tests fail. The page for one local employee rendered all 58. Not checked in a browser; no review agents run.
- **Follow-ups:** none.

### AL-20261210-40 · UX-370: the person page timeline is paged, 200 rows a page
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Fix
- **Ticket:** UX-370
- **Why:** only the newest 200 application changes could be seen. Older ones in the chosen dates were not reachable, and activity samples could push the list below 200.
- **What:** `activity_timeline` returns a page of application changes with the matching activity states. The tab count is the total. The shared pager takes a page parameter and a tab anchor. The application filter now says it filters this page.
- **Verification:** 8 new tests in `analytics/tests/test_timeline_paging.py` pass. Full backend suite: 2672 run, 1 failure (`test_settings_files`, `DEVICE_ONLINE_SECONDS` 90 against 900) from a separate uncommitted settings change. The page for one local employee rendered 200 rows then 102, of 302. Not checked in a browser (themes, widths, keyboard); no review agents run.
- **Follow-ups:** none.

### AL-20261210-32 · WinAgent asks for a waiting start every 10 seconds
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Change, Build
- **Why:** "Starting" stayed for up to a minute.
- **What:** `AWAITING_START_HEARTBEAT_SECONDS` is 10 (was 60). The server limit for agent calls (30 a minute) is not reached. New unsigned installer built and copied to `agent_dist/`.
- **Verification:** 243 agent tests pass. Not tried on a PC.
- **Note:** other uncommitted changes (30 s heartbeat, 90 s online window) appeared while building. `winagent.exe` was built before `config.py` changed, so this installer has the old 300 s heartbeat. Build again once that work is finished.

### AL-20261210-31 · UX-366, UX-367: reviews of "No data" and the refresh
- **Date:** 2026-12-10
- **Who:** the `backend-permission-reviewer` and `ui-consistency-auditor` agents (reviews), Claude (fixes), on the owner's request.
- **Type:** Fix, Review
- **Ticket:** UX-366, UX-367
- **Review result:** no Blocker; no tenant, role or privacy problem. Two Majors, both fixed.
- **What:** the person page's Screenshots, Timeline, Attendance, Applications and Websites tabs and tab counts now refresh with the rest, and the timeline filter stays applied. The "No data" card says when there was nothing to check, when there are no gaps, and from which date it counts.
- **Verification:** full backend suite 2664 pass. In the running app on a throwaway copy, a refresh happened with no errors and the filter held.
- **Left open:** UX-368 and UX-369 (also applies to focus on screenshot links); the absence between deactivation and rejoining counts as "No data", as does time before monitoring was started; the Admin view of a person still gives a 500 for the date 9999-12-31 (older than UX-365); one 30-day "No data" calculation took about 0.8 s and reruns on each refresh. Dark mode and keyboard were not checked; `ui-ux-auditor` was not run.

### AL-20261210-30 · UX-365: five bugs found by the adversarial tester, fixed
- **Date:** 2026-12-10
- **Who:** the `adversarial-tester` agent (tests), Claude (fixes), on the owner's request.
- **Type:** Fix, Verification
- **Ticket:** UX-365
- **What was wrong:** overnight hours used the start day's weekday; a gap over midnight (IST) was cut in two before the 5-minute rule; a range ending in the future showed 0; the first or last calendar date gave a 500 on My dashboard; a daylight saving night was measured by the clock.
- **What:** all fixed in `analytics/no_data.py`. A period that ends on a later day now says which day.
- **Verification:** full backend suite 2661 pass, 24 of them new in `analytics/tests/test_no_data_adversarial.py` and 1 in `test_no_data.py`; commit gate passes.
- **Left as is:** changed hours apply to past days; turning monitoring off hides past gaps; the days between revoking one PC and connecting another count as "No data". Page speed over 31 days was not measured.

### AL-20261210-29 · UX-365: "No data" time for the Admin and the employee
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request (option 1).
- **Type:** Feature, Verification
- **Ticket:** UX-365
- **What:** `analytics/no_data.py` works out gaps between activity and application samples inside the monitoring hours. Shown on `analytics/employee.html` (both views). No agent, contract or data model change.
- **Choices made:** gaps under 5 minutes are ignored; counting starts when the first PC was connected; the newest 3 minutes (at default intervals) are not judged; at most 31 days are counted and 20 periods listed. Today's monitoring hours are applied to past days too.
- **Verification:** full backend suite passes. In the running app on a throwaway copy of the demo database, one PC showed two periods of 47 and 43 minutes; 375 px has no sideways scrolling.
- **Review:** checked inline (tenant scope, roles, 375 px). No reviewer or auditor agents were run; dark mode and keyboard were not checked.

### AL-20261210-28 · UX-363: `runserver` sends the scripts with DEBUG off
- **Date:** 2026-12-10
- **Who:** Claude, after the owner saw no graph or table.
- **Type:** Fix
- **Ticket:** UX-363
- **Why:** with `DJANGO_DEBUG=0`, plain `runserver` answered 404 for `app.js`, so charts and chart tables stayed empty. `start_local.ps1` had hidden this by passing `--insecure`.
- **What:** the developer `runserver` turns on `insecure_serving` itself. Production settings do not use this command.
- **Verification:** the owner's running server now answers 200 for `app.js`; a test requests the file with DEBUG off.

### AL-20261210-27 · UX-364: readable daily charts that update by themselves
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Fix, Verification
- **Ticket:** UX-364
- **What:** Idle is a bar beside the stacked categories on one scale, not a line on a second axis. Days under 2 hours are drawn in minutes. The chart table is more compact. `app.js` reloads the charts and the parts marked `data-live` (Admin view of a person, the employee's own usage, team pages) every 30 s, and says so if that fails. This replaces the totals build stamp (`data-built`).
- **Verification:** full backend suite 2615 pass. In the running app on a throwaway copy of the demo database: the table fits at 1440 px; at 375 px it scrolls in its own box; a person's page showed new activity with no reload.
- **Review:** ui-ux checks above only; dark mode and keyboard were not checked.
- **Note:** `seed_demo` writes daily totals with no events, so when a seeded person gets a real event, that day is rebuilt from events only.

### AL-20261210-26 · UX-363: `runserver` builds the dashboard totals by itself
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Feature, Verification
- **Ticket:** UX-363
- **Why:** the owner does not want to run `start_local.ps1` or a builder by hand.
- **What:** `analytics/management/commands/runserver.py` runs `build_summaries` every 15 s in a background thread. `settings_local.py` lists `analytics` first and sets `AUTO_SUMMARY_SECONDS`. `start_local.ps1` no longer starts its own builder. Production settings are unchanged.
- **Verification:** full backend suite 2612 pass. In the running app on a throwaway database, new events reached the People table and the chart with no reload. On the local demo database, today's totals equal the raw events for both PCs.
- **Follow-ups:** one PC (user saklen) sent nothing from 11:58 to 12:44 UTC; the cause is not known (see PC-6).

### AL-20261210-25 · UX-362: active time on the Admin dashboard
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Feature, Diagnosis
- **Ticket:** UX-362
- **Why:** the owner could not see working time on the Admin dashboard.
- **What:** two causes. The People table had no active time column, so one was added. The totals had not been built since 11:18 UTC because the server ran with `manage.py runserver` alone; `build_summaries` was run once on the local demo database (2 employee-days).
- **Verification:** full backend suite 2606 pass, including `test_dashboard_active_time.py`. Running app on a throwaway database: no sideways scroll at 1440, 1280 and 375 px. Review agents not run.
- **Follow-ups:** run the server with `start_local.ps1`, which builds the totals every 15 seconds.

### AL-20261210-24 · UX-341: old totals are a "Needs attention" row
- **Date:** 2026-12-10
- **Who:** Owner decision, built by Claude.
- **Type:** Fix
- **Ticket:** UX-341
- **Why:** the Admin dashboard could say "All clear" while its usage totals were old.
- **What:** totals older than 2 minutes, or never built, add one attention row that names who can fix it. The row has no link: no other page shows the totals job, and UX-59 forbids links that jump inside the dashboard. Existing attention tests now state that totals are fresh.
- **Verification:** full backend suite 2603 pass and coverage gate passed, including new `test_ux341_stale_totals_attention.py`. This change was not looked at in the browser. Review agents not run.
- **Follow-ups:** UX-351 is open.

### AL-20261210-23 · UX-339, 340, 349, 359, 360: Admin dashboard refresh follow-ups
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's approval.
- **Type:** Fix
- **Ticket:** UX-339, UX-340, UX-349, UX-359, UX-360
- **Why:** open follow-ups from the UX-338 review.
- **What:** the "Totals updated" line is above the chart and names what it covers; the chart reloads when newer totals arrive; the refresh-failed note shows at that line; refreshed cards do not fade in again; a focused scroll list keeps focus.
- **Verification:** analytics tests 1050 pass, including new `test_ux339_totals_line.py`. Running app on a throwaway demo database: chart reload, kept focus, note placement, no animation, 375 px with no sideways scroll, dark theme. The script behaviour has no automated test. Review agents not run.
- **UI review:** no Blocker or Major finding on the changed parts.
- **Follow-ups:** UX-341 needs the owner's decision; UX-351 (other pages) is open.

### AL-20261210-22 · PC-17: the installation works on the second PC
- **Date:** 2026-12-10
- **Who:** Owner, recorded by Claude.
- **Type:** Verification
- **Ticket:** PC-17
- **Why:** the last check for PC-17 needed the second PC.
- **What:** the owner reported that it works. PC-17 Done. No code changed.
- **Verification:** the owner's report. Not stated: whether setup asked for administrator permission, so that path stays untested.
- **Follow-ups:** PC-3, PC-5 and PC-6.

### AL-20261210-21 · PC-17: setup could not stop WinAgent on the second PC
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Bug fix
- **Ticket:** PC-17
- **Why:** the installer from AL-20261210-20 stopped on the second PC with `winagent.exe` still in use.
- **What:**
  - If Windows refuses to stop WinAgent, an interactive setup asks for administrator permission once. A silent setup never asks.
  - The message now says if Windows refused the stop or if another program holds the file, with the `taskkill` result.
  - Rebuilt the unsigned installer.
- **Verification:** a scratch copy of the real built agent, renamed: upgrades over a running agent passed; with a process that refuses to stop, setup gave result 1; with a file held by another program, result 128. Not run: the administrator prompt, and the new installer on the second PC.
- **Follow-ups:** the cause on the second PC is not known. Its message or `tasklist /v` output will show it.

### AL-20261210-20 · PC-1 and PC-17: Admin's intervals in WinAgent, and the upgrade error
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Bug fix
- **Ticket:** PC-1, PC-17, PC-7
- **Why:** WinAgent used its local sample interval and idle threshold, so application time was wrong. Setup on a second PC failed with "DeleteFile failed; code 32".
- **What:**
  - The launcher gives the policy's sample interval and idle threshold to both monitors after each refresh.
  - The sample timer counts from the time a sample was due, so late ticks leave no gaps.
  - The installer stops WinAgent and waits until the old files are free before it replaces them.
  - Built a new unsigned installer into `monitoring-platform/agent_dist/` with the tunnel address.
- **Verification:** agent tests 242 passed, 6 deselected; new `agent/tests/test_policy_intervals.py`. A copy of the installer, redirected to a scratch folder: the old script failed on a file locked for 6 s, the new one passed; with a file locked all the time the new one stopped with the message and changed nothing. Not run: the real installer on a PC, a live run of the built agent, the agent-reviewer and adversarial-tester agents.
- **Follow-ups:** PC-10 installs the new installer on the second PC. PC-3 and PC-5 are open.

### AL-20261210-19 · PC-2: the employee is not asked when monitoring starts
- **Date:** 2026-12-10
- **Who:** Owner decision, recorded by Claude.
- **Type:** Decision
- **Ticket:** PC-2, PC-4, PC-11
- **Why:** the demo requirement "the employee can approve or reject monitoring" did not agree with the decision of 2026-12-08.
- **What:** the owner chose to keep the current behaviour. PC-2 Done, PC-4 dropped, PC-11 changed. No code changed.
- **Verification:** none needed.
- **Follow-ups:** PC-1 is the next ticket.

### AL-20261210-18 · Two-PC test with the real WinAgent; PC-1 to PC-16
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request. The owner decided: do not host or deploy for now.
- **Type:** Verification, Planning
- **Ticket:** PC-1 to PC-16
- **Why:** the demo must work on two PCs without hosting.
- **What:** added Epic PC to `todo.md` and put the FIELD tickets on hold. No code changed. Found: the monitors ignore the Admin's sample interval and idle threshold; no per-person stop; no reject for the employee; one unexplained stop of the agent.
- **Verification:** local HTTPS server on a throwaway database. One PC ran the built `winagent.exe`; the second ran the agent code with simulated Windows functions. Passed: pairing of both, start, data from both, separate employee data (403 for the other), 1920x1080 screenshots, restart with no new approval, organization switch-off (about 80 s), revoke of one PC without effect on the other. A second employee's download is refused until the first PC is approved. Not tested: the installer, a second physical PC, the tunnel, real email.
- **Follow-ups:** PC-2 decisions by the owner.

### AL-20261210-17 · FIELD-1 to FIELD-19: plan to make the product work on other PCs
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Planning
- **Ticket:** FIELD-1 to FIELD-19
- **Why:** the owner must demonstrate the product on PCs other than the development PC.
- **What:** added Epic FIELD to `todo.md`. No code changed. Found by reading the code: production settings have no host or database; `agent_dist` is not in Git, so a hosted server has no installer; the built installer points to the tunnel; only the primary screen is captured; the agent does not use the Windows certificate store.
- **Verification:** read from code only. Nothing was tested on another PC or on a hosted server.
- **Follow-ups:** FIELD-2 decisions by the owner.

### AL-20261210-16 · DEMO-1, DEMO-2, DEMO-4 done; the demo can use a 10 minute setup window
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request. Branch `feature/DEMO-readiness`.
- **Type:** Fix, Environment change
- **Ticket:** DEMO-1, DEMO-2, DEMO-4, DEMO-8
- **Why:** four problems would break or expose the client demo.
- **What:** `settings_local.py` reads `DJANGO_DEBUG` and `SETUP_WINDOW_MINUTES`; `start_local.ps1` serves static files with debug off. In the local `.env`: own secret key, demo password, debug off, 10 minute window, new database `client_demo.sqlite3` with demo data. The old WinAgent was uninstalled and its folder deleted. `demo.sqlite3` was not changed. The product default stays 2 minutes.
- **Verification:** backend suite 2596 tests OK. Demo Admin sign-in and dashboard answer 200; an unknown address shows a plain "Not Found"; the sign-in page loads with its script on a check server with debug off. Not done: restart of the server on port 8000, reviewer agent, a real installation (DEMO-8).
- **Follow-ups:** DEMO-3, then DEMO-5 to DEMO-16.

### AL-20261210-15 · Docs sync: stale facts and two ticket statuses corrected
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Docs
- **Ticket:** X1, A22
- **Why:** the architecture file and two tickets described problems that are already fixed.
- **What:** architecture §3.4, §7.1, §9.1, §11.1 and §12.3 corrected (audit page, UI deletion, Manager Profile button, test counts). X1 and A22 set to Done in `todo.md`.
- **Verification:** checked against the code and the 2026-12-10 test runs of AL-20261210-14. No code changed. Not a full review of the architecture file; other ticket statuses may still be old.
- **Follow-ups:** none.

### AL-20261210-14 · DEMO-1 to DEMO-16: demo readiness check and validation tickets
- **Date:** 2026-12-10
- **Who:** Claude, on the owner's request.
- **Type:** Investigation, Planning
- **Ticket:** DEMO-1 to DEMO-16
- **Why:** the owner must show WinAgent to a client.
- **What:** added Epic DEMO to `todo.md`. No code changed. Found: the installed agent gets `http_400` on pairing (token not valid); `demo.sqlite3` has no activity events and no screenshots; the tunnelled development server has debug on and no own secret key.
- **Verification:** backend 2588 tests OK; agent 225 passed (6 deselected). Full workflow rehearsed on a throwaway database with a local HTTPS server and the real agent code with fake Windows adapters: invitations, activation, installer download, pairing approval, start, events, one screenshot upload, summaries, dashboards and role checks all worked. Not verified: the real installer and `winagent.exe`, real screen capture, real email, and the path through the tunnel.
- **Follow-ups:** run DEMO-1 onwards. SA1 and A6 text defects show during the demo.

### AL-20261209-35 · UX-248, UX-251: "PCs online" counts one set of PCs everywhere
- **Date:** 2026-12-09
- **Who:** Claude
- **Type:** Change
- **Ticket:** UX-248, UX-251
- **Why:** The Admin tile counted PCs of active employees only, while the "disconnected" row, the attention count and the Super Admin figures counted every active PC of the organization. The numbers could not add up.
- **What:** One set: every active PC of the organization. `analytics/services.py` `live_status`: the tile reads `agents["online"]` and "of N registered" is online plus offline. `devices/services.py`: new `online_devices`, the partner of `offline_devices`. `devices/views.py`: the Deployment "PC online" filter lists those PCs (a Manager's or deactivated person's PC now shows). `devices/models.py` `Device.is_online` now treats a PC seen exactly 900 s ago as online, as every query already did. The Super Admin dashboard and Organizations list already used this set, so UX-251 needed no template change.
- **Decision:** Chose the wide set (not the "Employee PCs online" label) because the offline and error lists already use it so no broken PC is hidden.
- **Verification:** Tests updated for the old narrow rule and added (tile and row split the same PCs). Full backend suite run; see below.
- **Follow-ups:** UX-249 (merge "PC online" and "Device connected") and UX-261 are still open.

### AL-20261209-34 · UX-72: status words follow People; deactivated people read "Deactivated"
- **Date:** 2026-12-09
- **Who:** Claude, after the adversarial-tester pass on UX-72 and the owner's choice "Use People's words".
- **Type:** Change
- **Ticket:** UX-72 (corrects the wording noted in AL-20261209-33)
- **Why:** The tester found the dashboard named three states differently from People and Deployment, and a deactivated person with no PC read "Not installed".
- **What:** `templates/devices/_monitoring_badge.html`: "Installed – Not started" is now "Not started", and "Connection lost" is now "Device offline" (the Deployment words; People uses this badge too, so all three pages now agree). `templates/analytics/organization.html`: an invited person reads "Pending activation" (People's word, not "Not activated"), and a deactivated person reads "Deactivated". Tests that quoted the old words were updated. New tests: `analytics/tests/test_ux72_status_column_attacks.py` (15, written by the adversarial-tester).
- **Decision:** Owner chose People's words over the ticket's example words.
- **Verification:** Full backend suite: 2380 tests, OK. The acceptance-verifier (demo database, light and dark) then found that an invited person, who is stored as inactive, read "Deactivated". The template now checks the invitation first, as People does; a test covers it. Reviewers: backend-permission-reviewer no Blocker or Major (one extra query per render, accepted); ui-consistency-auditor added UX-320 to UX-323 (all P2). Not verified: the "no PC" and "Deactivated" rows (no such person in the demo data), 1440 px and 375 px (the browser pane is narrower).
- **Follow-ups:** None.

### AL-20261209-33 · UX-72: one Status column in the Admin dashboard Employees table
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-55 and UX-72.
- **Type:** Change
- **Ticket:** UX-72 (UX-55 was already done in AL-20261207-19; nothing to change)
- **Why:** The Employees table had a Monitoring and an Agent column that described one PC in different words ("Installed – Not started" beside "Online"). A person who had not activated their account read "Not connected" twice, while People calls that "Pending activation".
- **What:** `templates/analytics/organization.html`: the two columns are one "Status" column. It uses the same pills as People and Deployment (`devices/_monitoring_badge.html`), and splits the old "Not connected" into "Not activated" (invitation pending) and "Not installed" (no PC yet). The column count, the empty-row colspan and the Last seen wrap rule moved with it. `analytics/services.py` (`monitoring_360_rows`) and `analytics/dashboards.py`: each row says whether the person is not activated, from one query for the whole table. Existing table tests updated to the new headings; new tests in `test_admin_dashboard_ux150_attacks.py` (`SingleStatusColumnTests`).
- **Decision:** Claude kept the existing status words instead of the ticket's example list ("Monitoring", "Waiting for approval"), so all three pages stay identical. The online/uploading dot is gone with the Agent column; Last seen and the "Connection lost" pill cover it. The CSV export keeps its columns.
- **Verification:** Full backend suite: 2365 tests, OK. Not checked: the page in a browser (both themes, 375 px), the acceptance-verifier and the review agents.
- **Follow-ups:** Run the browser check on the Admin dashboard before closing the review.

### AL-20261209-32 · UX-293: the dashboard link to Unclassified uses the page's name
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-293.
- **Type:** Fix
- **Ticket:** UX-293
- **Why:** The Needs attention row on the Admin dashboard linked to the Unclassified page with the text "Show unclassified items", a fourth name for a page that the sidebar, title and breadcrumb call "Unclassified".
- **What:** `templates/analytics/_attention_list.html`: the link text is now "Show Unclassified". `analytics/tests/test_ux59_attention_links_adversarial.py`: the expected label is updated, and a new test checks that the label is "Show " plus the h1 of the page it opens and that "unclassified items" appears nowhere on the dashboard.
- **Decision:** The ticket allowed "Show Unclassified (or similar)". Claude chose "Show Unclassified", the same pattern as "Show people" and "Show PCs".
- **Verification:** Both tests that check the label fail with the old text and pass with the new one. Full backend suite: 2353 tests, OK. In the browser (demo database, Admin): the row reads "4 unclassified apps or websites need a category. Show Unclassified", and the link opens /analytics/unclassified/. Not checked: dark theme and phone width (only the link text changed).
- **Follow-ups:** None. UX-309, UX-310, UX-311 and A4 are still open.

### AL-20261209-29 · UX-124: audit log Description shows names, not "User #26"
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-124.
- **Type:** Fix
- **Ticket:** UX-124
- **Why:** The Description column printed the record type and number ("User #26"), which a reader cannot use.
- **What:** `audit/views.py`: new `target_names()` looks up, once per page, the full name of a person target and the name of an organization target. An Admin only gets a name for a person currently in their own organization or for their own organization; an Admin without an organization gets none. Only ASCII digits of up to 18 characters are looked up (the adversarial tester found a 500 on huge or Unicode-digit IDs; fixed). `templates/audit/log_list.html` shows the name or nothing. The CSV export keeps the Record reference. New tests: `audit/tests/test_ux124_adversarial.py` (30) and `test_ux124_no_org_admin.py`.
- **Decision:** None.
- **Verification:** `manage.py test audit`: 156 pass. Acceptance verifier on the demo database: Admin page, Super Admin page and CSV all Pass. Backend permission reviewer: no Blocker or Major. Consistency and UX auditors added UX-313 to UX-316. Full backend suite not run; both themes and 375 px not re-checked by me.
- **Follow-ups:** UX-312 (bare "exclusion 1"), UX-315 (policy-change detail text), UX-316 (detail wording). The name shown is the person's current name, and the search box does not search the shown name.

### AL-20261209-31 · UX-90: Admin sidebar grouped by job
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to work on UX-90.
- **Type:** Fix
- **Ticket:** UX-90 (also closes UX-308, found by the audit of this change)
- **Why:** The Admin sidebar followed the tables. Unclassified sat beside Rules, Monitoring settings and Screenshot settings were in "Setup" while Screenshots and Rules were in "Monitoring", and "Compliance" held one item.
- **What:** `templates/base.html` (Admin menu only): "Unclassified" is no longer a sidebar item, and "Rules" stays marked current on both pages. "Setup" is now "Settings" and holds Monitoring settings, Screenshot settings and Deployment. "Audit logs" moved into "Monitoring" next to Screenshots, and the one-item "Compliance" group is gone. New `templates/includes/_rules_tabs.html` and a `.sub-nav` style in `base.html` (44 px targets on a phone): two tabs, Rules and Unclassified, placed under the page heading on both pages. Manager, Employee and Super Admin sidebars are unchanged. A local `.claude/launch.json` (dev server for browser checks) was used but is not committed: it holds a machine-specific path.
- **Decision:** The ticket allowed "Audit logs" in Settings or next to Screenshots. Claude chose next to Screenshots. Deployment stays in Settings (it was in Setup). Not a `DEC-` item.
- **Verification:** New `accounts/tests/test_ux90_sidebar_groups.py` (groups, no single-item group, no duplicates, other roles unchanged, tabs, 403 for other roles, phone rule order, tabs after the h1). Updated `test_shell_nav.py`, `test_ux65_page_names_attacks.py` and `test_ux65_page_names_second_pass.py` (two tests now add one unclassified item, because the dashboard attention row is the only dashboard link). Full backend suite after all fixes: 2321 tests, OK. (An earlier run, before the other uncommitted work changed, had 1 failure in `screenshots.tests.test_pages`, UX-107, not related to this change.) Browser check on the demo database: groups, current-page marks and both tabs correct; tab text 5.5 to 5.8:1 (light) and 6.2 to 7.4:1 (dark); keyboard Tab shows a focus ring and Enter opens the page. It found one bug: the 44 px phone rule for the tabs sat above the base rule, so the tabs were 36 px high at 375 px. Fixed and re-measured at 44 px. The three UI auditors ran: IA found nothing new; consistency found UX-308 (tabs above the h1, fixed) and UX-309; the browser audit found UX-310 and UX-311. The Rules page still scrolls sideways at 375 px: that is UX-303. Adversarial-tester: 25 new tests in `accounts/tests/test_ux90_adversarial.py`, no bugs found; it broke the sidebar and tab conditions and the tests failed. Acceptance-verifier: 7 of 8 lines Pass; the 44 px tab height on a phone it could not measure, and Claude measured it earlier at 44 px. A first auditor run found the changes gone because the working tree had been stashed; Claude copied only the UX-90 files back from `stash@{0}` and left the stash in place.
- **Follow-ups:** UX-293 should be done next. Open from the audit: UX-309, UX-310, UX-311. A4 is still open.

### AL-20261209-27 · UX-70: the Admin's audit log shows a Super Admin's name, not their email
- **Date:** 2026-12-09
- **Who:** Claude, on the owner's request to start UX-70 (owner chose option A on 2026-12-07).
- **Type:** Fix
- **Ticket:** UX-70
- **Why:** An Admin could read the Super Admin's email in the User column, which the audit rule treats as personal detail beyond the record ID.
- **What:** `audit/views.py`: new `who_label` shows the actor's full name (or "Platform administrator" if empty) when the actor is a Super Admin and the viewer is not; used on the page and in the CSV. For Admins the search blanks Super Admin emails (so an email cannot be found by searching) and also matches the actor's name. `templates/audit/log_list.html` uses the new label for the text and tooltip. The entry still stores the actor ID and email; the Super Admin still sees emails.
- **Decision:** None new (owner decision 2026-12-07).
- **Also:** the adversarial-tester found that sorting by User followed the hidden email; the Admin's sort now uses what is shown. Owner decision 2026-12-09: an entry whose account was deleted shows "Former user" to an Admin (page, CSV, search, sort), because its role is unknown. The Super Admin still sees the stored email. This also hides the email of deleted non-Super-Admin users from Admins.
- **Review:** the backend-permission-reviewer found the Admin dashboard Recent activity feed (`analytics/services.py` `_who`) still showed a nameless Super Admin's email. Fixed: a Super Admin shows by name or "Platform administrator"; test `analytics/tests/test_ux70_feed_super_admin_email.py`. Choice to note: "Former user" also covers deleted accounts from the Admin's own organization. Searching "Former user" finds nothing (low impact, left).
- **Verification:** acceptance-verifier on the demo database: all lines passed except "Former user" (no such demo entry; unit tests only). `audit/tests/test_ux70_super_admin_email_hidden.py` and the tester's `test_ux70_adversarial.py`. `manage.py test audit`: 125 OK. Browser check, reviewer and coverage gate not run.
- **Follow-ups:** None.

### AL-20261209-22 · UX-289: "Total employees" counts active people only
- **Date:** 2026-12-09
- **Who:** Claude. The owner chose "remove the line".
- **Type:** Fix
- **Ticket:** UX-289
- **Why:** The tile line "n inactive" had no link and supported no decision.
- **What:** `templates/analytics/_live.html`: removed the "n inactive" line. The tile now shows `live.active_count` (active people), and its link opens People with `?role=employee&status=active`, so the number and the list footer match. `analytics/services.py`: removed the unused `inactive_count`. Updated the tests that expected 3 and "1 inactive" (`test_ux57_adversarial.py`, `test_ux57_tile_links.py`, `devices/tests/test_dashboard_deployment_figure_attacks.py`, whose KPI pattern now allows a tile with no context line). New `analytics/tests/test_ux289_no_inactive_line.py` (6 tests: no "inactive" wording on page or live refresh, deactivated people not counted, link opens exactly the counted people with the same footer total, other organization and Managers never count, reactivation raises the number).
- **Decision:** Owner: remove the line. Claude: the number now counts active people only, as the ticket's fix says, so it matches the filtered list. Deactivated people stay on the People page under the Status filter.
- **Verification:** `manage.py test analytics devices`: 1340 tests, OK. Not checked in a browser.
- **Follow-ups:** None.

### AL-20261209-21 · UX-288: one door to PCs waiting to start
- **Date:** 2026-12-09
- **Who:** Claude, asked by the owner.
- **Type:** Fix
- **Ticket:** UX-288
- **Why:** The "Monitoring active" tile had a second link, "n PCs waiting to start", that opened the same list as the Needs attention row on the same screen.
- **What:** `templates/analytics/_live.html`: removed the `kpi-ready-link`. The Needs attention row (`attn-go-ready`) stays as the one door. Updated the tests that expected the tile link (`devices/tests/test_ready_to_start_attacks.py`, `devices/tests/test_ux140_adversarial.py`, `analytics/tests/test_ux57_adversarial.py`: tile link count 5 to 4). New `analytics/tests/test_ux288_one_door_to_ready_pcs.py` (3 tests: tile has one link on the page and on the live refresh; the row still counts and links once; no ready link when none wait).
- **Decision:** None.
- **Verification:** `manage.py test analytics devices`: 1334 tests, OK. Not checked in a browser.
- **Follow-ups:** UX-289 waits for the owner's choice (link or remove). UX-290 is easier now: the tile is shorter.

### AL-20261209-20 · UX-292: jump-target sections clear the top bar
- **Date:** 2026-12-09
- **Who:** the user asked, Claude did the work.
- **Type:** Fix
- **Ticket:** UX-292
- **Why:** A link to a section or card (`#employee-monitoring`, `#monitoring`, `#employees`) could land with its heading under the 60 px top bar, because the UX-152 rule only covered controls.
- **What:** `templates/base.html`: `.content [id]:is(section, div, article, h2, h3) { scroll-margin-top: 80px; }`. `templates/devices/deployment.html`: the per-id `#employees` rule is removed (the shared rule covers it). Tests that matched the old per-id rule now check the element's tag against the shared rule: `common/tests/test_ux152_252_attacks.py`, `common/tests/test_ux152_252_round2.py`, `devices/tests/test_ux252_employees_jump.py`. One round-2 entry pointed `#monitoring` at the wrong template (`employee.html`); it lives in `devices/_monitoring_card.html`.
- **Decision:** None. UX-291 (tokens for the 60 and 80 px, delete the two per-page rules) stays open.
- **Verification:** Full backend suite 2094 tests OK (with the UX-137 session's files present). `ui-ux-auditor` live as the Northwind Admin and the demo Employee: "Show all employees" landed with the section at 80.1 px and its heading at 114.8 px (1280 by 800); "Show online PCs" at 79.9 and 102.5 px (1280) and 80.3 and 98.9 px (375); `#monitoring` for the Employee at 79.7 and 104.4 px (1280) and 79.9 and 98.6 px (375). Not verified: clicking the Employee "Review and approve" link (needs monitoring in the awaiting-consent state), and the two 375 px Admin checks were loaded by URL, not clicked. The `backend-permission-reviewer` and the UI auditors did not re-run on this step. The same live run also checked the UX-137 heading (another session's change): heading list and accessible name "Needs attention", Enter and Space toggle, focus ring, unchanged look.
- **Follow-ups:** UX-291.

### AL-20261209-19 · UX-137: "Needs attention" is an h2
- **Date:** 2026-12-09
- **Who:** Claude, asked by the owner.
- **Type:** Fix
- **Ticket:** UX-137
- **Why:** The panel title was a `span` inside the `summary`, so heading navigation never reached the most important section of the Admin dashboard.
- **What:** `templates/analytics/organization.html`: `<span class="attn-title">` became `<h2 class="attn-title">`, with `margin: 0` and `line-height: inherit` so it looks the same. The count pill stays outside the heading. New tests: `analytics/tests/test_ux137_attention_heading.py` (4 tests: h2 exists, comes before "Monitoring overview", sits in the summary with the count outside it, one h1 and one such h2).
- **Decision:** None.
- **Verification:** UX-136, UX-254 and the warning-pill contrast tests still pass (28 tests with the new ones). Full `analytics` and `common` run: 852 tests, 1 failure in `common.tests.test_ux152_252_round2` (`#employee-monitoring` has no scroll-margin-top). That failure also occurs without this change; it belongs to the uncommitted UX-152 work. Not checked in a browser at 375 px or in the dark theme.
- **Follow-ups:** None.

### AL-20261209-18 · UX-152, UX-252: reviews and live check at 1280 by 800 and 375 px
- **Date:** 2026-12-09
- **Who:** the user asked, Claude ran the reviewers.
- **Type:** Fix (verification)
- **Ticket:** UX-152, UX-252
- **Why:** AL-20261209-17 left the 1280 by 800 near-edge case and the reviews open.
- **What:** moved the UX-152 rule in `templates/base.html` next to the `.content` rule (it sat in the auth-page block). No other code change.
- **Decision:** None.
- **Verification:** `backend-permission-reviewer`: no Blocker or Major (no tenant, role, audit, privacy or contract impact; no page-wide scroll padding). `ui-ux-auditor` live at 1280 by 800 and 375 px with real Tab and Shift+Tab: Teams-table, People row, two breadcrumb links and a number input landed 78 to 96 px from the top (bar is 60 px); Employees name link 79.9 px in dark; focus moving into the top bar or sidebar did not scroll the page (UX-150); "Show online PCs" and "7 PCs waiting to start" landed with "PCs" at about 78 px and "7 shown" at about 81 px; same at 375 px. `ui-consistency-auditor`: works as intended, found duplication (UX-291) and other jump targets (UX-292). Related tests and 93 tests in common, devices and the UX-150 file pass. Weak or not verified: Employees name in light and the Save button (page too short to stress), the `#employees` card's own border sits about 4 px under the bar, two of four dashboard links at 375 px, 768 px, row-action buttons on People, dark theme only partly. The focus-ring top of the `#emp-scroll` region is under the bar (UX-71).
- **Follow-ups:** UX-291 (tokens for the 60 and 80 px, drop two dead per-page rules), UX-292 (section jump targets `#employee-monitoring` and `#monitoring`).

### AL-20261209-17 · UX-152, UX-252: adversarial tests and live check
- **Date:** 2026-12-09
- **Who:** the user asked, Claude ran the `adversarial-tester` and `acceptance-verifier` agents.
- **Type:** Fix (verification)
- **Ticket:** UX-152, UX-252
- **Why:** AL-20261209-16 tested the CSS text only. The tickets also need a check of the real behaviour.
- **What:** `common/tests/test_ux152_252_attacks.py` (9 tests) added by the adversarial-tester. No code change.
- **Decision:** None.
- **Verification:** Adversarial-tester found no bug. Full backend suite 2079 tests OK. Two deliberate breaks (a page-wide scroll padding, `#employees` set to 40 px) were caught by tests and restored. Acceptance-verifier on the demo database as the Northwind Admin, pane about 800 by 600 (48 px top bar): UX-252 Pass ("Show online PCs" landed with "PCs" and "7 shown" below the bar); focus moving into the top bar or sidebar did not move the page (Pass). Not verified: the other `#employees` links; UX-152 near-edge Shift+Tab case at 1280 by 800 with the 60 px bar (the browser re-centred the far-off link); dark theme; 375 px. The commit gate was not run.
- **Follow-ups:** a live check of UX-152 at 1280 by 800, and of the other `#employees` links.

### AL-20261209-16 · UX-152, UX-252: focused controls and the #employees jump stay clear of the top bar
- **Date:** 2026-12-09
- **Who:** the user asked, Claude did the work.
- **Type:** Fix
- **Ticket:** UX-152, UX-252
- **Why:** A focused control, or the target of a `#employees` link, could sit under the 60 px sticky top bar. The Admin could not see which control had focus, or the "PCs" count the tile link points to.
- **What:** `templates/devices/deployment.html`: `#employees { scroll-margin-top: 80px; }` (UX-252). `templates/base.html`: `.content :is(a, button, input, select, textarea, summary, [tabindex]) { scroll-margin-top: 80px; }` (UX-152). Tests: `devices/tests/test_ux252_employees_jump.py`, `common/tests/test_ux152_focus_clear_of_top_bar.py`.
- **Decision:** The ticket's fix (page-wide `scroll-padding-top`) was not used. UX-150 found it made the page jump when focus entered the top bar or sidebar, and a test in `test_admin_dashboard_ux150_attacks.py` forbids it. A margin on the controls inside `.content` does the same job and leaves the top bar and sidebar alone. UX-136 uses the same method.
- **Verification:** Full backend suite 2070 tests OK. Not verified in a running browser: the real scroll position with Shift+Tab, and the `#employees` jump, were not checked live. The tests check the CSS only.
- **Follow-ups:** a live check of both tickets in the browser (Tab and Shift+Tab at 1280 px, the "Show online PCs" link).

### AL-20261209-15 · UX-254, UX-282, UX-136: one door to the Needs attention list, and it lands in view with focus
- **Date:** 2026-12-09
- **Who:** Claude (asked by the owner)
- **Type:** Fix
- **Ticket:** UX-254, UX-282, UX-136 (done); UX-86 (closed, not needed)
- **Why:** The header "Attention n" button and the tile's "Show the list" link showed one count and went to one place. The jump left the "Needs attention" title under the 60 px top bar and left keyboard focus on the page.
- **What:** Removed the header "Attention" button (`templates/analytics/_attention_badge.html` deleted, its slot removed from `organization.html` and `_live_refresh.html`, its CSS removed). Moved `id="attention-title"` from a `<span>` to the `<summary>`, which a browser focuses on a fragment jump, and gave the summary `scroll-margin-top: 80px`. UX-282 (38 px header link) and UX-86 (contrast of its count) no longer apply because the element is gone.
- **Decision:** None. The ticket gave the fix. Rows 1 to 9 and the tile are the only entry points.
- **Verification:** Full backend suite 2051 tests OK. New tests: `test_ux136_attention_jump.py` (4) and `test_ux254_single_attention_door.py` (15, written by the adversarial-tester, which found no bugs; two deliberate breaks made them fail). Updated the UX-58 and UX-105 tests to expect no header badge. Acceptance check in the running app (Admin, Northwind demo): all lines passed except 375 px, which the verifier could not emulate. UI/UX audit (375, 768, 1440 px, both themes, keyboard): no Blocker or Major finding. Reviews: backend-permission-reviewer found nothing; ui-ia-auditor and ui-consistency-auditor found no new Blocker.
- **Follow-ups:** UX-284 (Refresh wraps alone at 375 px), UX-286 (tile and bar show the same count under two names), UX-287 (unused CSS in `organization.html`) are new. UX-285 (the link lands on a closed panel) was closed as not a bug, by code read only: `app.js:314` opens the panel.

### AL-20261209-14 · UX-274 closed with UX-133: the stacked attention links are 44 px high
- **Date:** 2026-12-09
- **Who:** Claude (asked by the owner to add it after the adversarial test of UX-133)
- **Type:** Feature (style only)
- **Ticket:** UX-274 (closed), UX-133
- **Why:** After UX-133 the links sat below their sentences but were 23 px high. That is under the 24 px minimum and far under the 44 px touch target (ui-ux-standard §6).
- **What:** In `templates/analytics/organization.html`, the phone rule (under 600 px) now gives `.attn-list a.go` `display: inline-flex`, `align-items: center` and `min-height: 44px`. Desktop is unchanged. New `analytics/tests/test_ux274_attention_link_target.py` (3 tests: the height, that it stays inside the phone rule, the centring). The adversarial tester for UX-133 found no bug and added `test_ux133_adversarial.py` (23 tests). The whole analytics suite passes (751 tests). Measured in the running app at 375 px (throwaway demo copy, dark theme): all six links are 44 px high and the page does not scroll sideways. A helper in `test_ux133_attention_rows_on_phone.py` (`phone_rule_body`) captures text from an earlier one-line 600 px rule, so tests must read the last link rule. The commit gate has not run. The acceptance-verifier could not check phone widths (its tools cannot resize the window), so the owner asked for the checks to be repeated here: at 375 px in the light theme all six rows are stacked, every link is 44 px high and the page does not scroll sideways. At 768 px and 1440 px, with the phone rule off, every row stays in a row with the link beside the sentence and the link is 23 px high, as before.
- **Decision:** None.

---

### AL-20261209-13 · UX-133: on a phone, each Needs attention link sits below its sentence
- **Date:** 2026-12-09
- **Who:** Claude (asked by the owner to work on UX-133)
- **Type:** Feature (style only)
- **Ticket:** UX-133
- **Why:** At 375 px the link "Open Monitoring settings" did not wrap and took 174 px, so the "Monitoring is turned off" sentence was squeezed into 99 px over five lines.
- **What:** In `templates/analytics/organization.html`, a `max-width: 600px` rule stacks each `.attn-list li` in a column (sentence first, link below) and lets the link wrap. Wider screens are unchanged. New `analytics/tests/test_ux133_attention_rows_on_phone.py` checks the served page for the phone rule and the unchanged desktop rule. The tests ran green together with the UX-59 tests. The tests cannot draw the layout. Checked in the running app on a throwaway copy of the demo database (Northwind Analytics Admin, monitoring turned off): at 375 px, light and dark, all six rows show the sentence on top and the link below, the sentence is 287 px wide (was 99 px), and the page does not scroll sideways. At 768 px and 1440 px the link stays beside the sentence. Found, not part of this ticket: the stacked links are 23 px high, one pixel under the 24 px minimum target (ui-ux-standard §6).
- **Decision:** None.

---

### AL-20261209-12 · UX-94 closed: the Device status card no longer exists
- **Date:** 2026-12-09
- **Who:** Claude (asked by the owner to work on UX-94)
- **Type:** Investigation
- **Ticket:** UX-94 (closed, not needed)
- **Why:** UX-94 asked for links on the Device status legend counts. UX-56 already removed that card from the Admin dashboard, so the ticket was out of date.
- **What:** Checked the templates and tests. No "Device status" card remains. The Deployment page already has a `connection` filter, and `_live.html` and `_attention_list.html` link to it for online, offline, pending, ready, timed-out and error counts. Marked UX-94 closed in `docs/todo.md`. No code changed, so no new tests.
- **Decision:** None.

---

### AL-20261209-11 · UX-63: the Admin dashboard chart shows the selected dates
- **Date:** 2026-12-09
- **Who:** saklen asked / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-63
- **Why:** "Today" charted 14 days, so the Admin could read two weeks as one day.
- **What:** `analytics/dashboards.py` `organization_trend` now calls `_trend_response(..., widen=False)`, so the organization chart covers exactly the selected range. Team and own charts still widen to 14 days. `analytics/tests/test_live_and_trends.py`: the old two-week test is now for the team chart; new tests for one day (yesterday's hours not included) and for seven days.
- **Decision:** I kept the change small: the chart shows one bar for "Today". An hourly chart for "Today" is not built.
- **Verification:** `manage.py test analytics`, 674 tests OK. Acceptance verifier, reviewers and commit gate not run. Nothing committed.
- **Follow-ups:** UX-63 stays open for the hourly "Today" chart; the same 14-day widening on the team and own charts is not changed.

### AL-20261209-11 · A23 verified, reviewed and committed
- **Date:** 2026-12-09
- **Who:** Claude, for the owner. The owner asked for the reviewers, then the commit.
- **Type:** Fix
- **Ticket:** A23 (corrects the Verification line of AL-20261209-10)
- **Why:** AL-20261209-10 said the tester, the verifier and the reviewer had not run. They have now.
- **What:** `adversarial-tester` added `analytics/tests/test_a23_adversarial.py` (32 tests, no bugs found). `acceptance-verifier` passed every Acceptance line on the demo database (1 invited, 9 activated never signed in, links and live refresh agree). `backend-permission-reviewer` found no Blocker or Major and two Minor: the People filter fell through to "never signed in" for an unknown value, and the two rules were written twice. Both fixed: `workforce/services.py` holds `INVITED_EMPLOYEES` and `NEVER_SIGNED_IN_EMPLOYEES`, used by the dashboard and the People filter, and `_filter_sign_in` returns the rows unchanged for an unknown value.
- **Decision:** none.
- **Verification:** full backend suite, 2020 tests OK. Commit gate runs on the commit. Browser rendering checked only through the verifier's accessibility-tree read.
- **Follow-ups:** none.

### AL-20261209-10 · A23: "Invitation pending" and "Activated, never signed in" are two rows
- **Date:** 2026-12-09
- **Who:** Claude, for the owner (side session of the dashboard work).
- **Type:** Fix
- **Ticket:** A23
- **Why:** the dashboard row said "have not signed in yet (invitation pending)" but counted active people who never signed in, and its link listed them as Active. The Admin chased the wrong people.
- **What:** `workforce/services.py` has two shared queries, `invited_employees` (pending invitation, inactive account) and `never_signed_in_employees` (active, never signed in, no pending invitation). `analytics/services.py` `live_status` uses them (`invited_count`, `not_signed_in_count`) and `row_figures` has an entry for each. `_attention_list.html` has two rows: "n employees invited but not activated yet (invitation pending)" (`attn-go-invited`, `?sign_in=pending`) and "n employees activated their accounts but have never signed in" (`attn-go-not-signed-in`, `?sign_in=never`). The People "Sign-in" filter in `workforce/views.py` has both choices and uses the same rules. New `analytics/tests/test_a23_invitation_pending.py`; older tests updated to the new wording.
- **Decision:** none. "Memberships with is_active=False" was read as invited accounts (pending membership, inactive user), employees only, as the dashboard counts employees.
- **Verification:** full backend suite, 1970 tests OK. Commit gate not run on staged files (nothing committed). Acceptance verifier and reviewers not run.
- **Follow-ups:** none.

### AL-20261209-09 · UX-58, UX-59, UX-105 reviewed by four reviewers and committed
- **Date:** 2026-12-09
- **Who:** saklen asked to run the reviewers and commit / Claude ran them.
- **Type:** Release
- **Ticket:** UX-58, UX-59, UX-105, UX-109
- **Why:** review before commit. The three tickets share files, so they go in one commit.
- **What:** `backend-permission-reviewer`, `ui-ia-auditor`, `ui-consistency-auditor` and `ui-ux-auditor`. No Blocker, no Major introduced by this work, no tenant, role or audit gap. Fixed the two permission-review notes: a code comment named the wrong template, and the architecture file now says which PCs the offline and failed filters list. UX-109 is closed: both of its sentences are fixed by this work.
- **Decision:** Claude left the older Major findings to their own tickets (A23, UX-254, UX-86, X9).
- **Verification:** commit gate run by the pre-commit hook. The UX auditor saw the figures and rows agree in the running app, also after data changed under the refresh.
- **Follow-ups:** new, all minor: UX-260 to UX-262, UX-270, UX-271, UX-274, UX-275, UX-280 to UX-282.

### AL-20261209-08 · UX-59: the unclassified row's link and grammar
- **Date:** 2026-12-09
- **Who:** saklen asked to fix both / Claude did it.
- **Type:** Fix
- **Ticket:** UX-59
- **Why:** the one failing line in AL-20261209-07: "Classify" did not name the page it opens. The sentence was also ungrammatical.
- **What:** the link is now "Show unclassified items", and the row reads "1 unclassified app or website needs…" / "4 unclassified apps or websites need…" (`templates/analytics/_attention_list.html`). Four tests that matched the old words were updated and one checks the new label against the page heading.
- **Decision:** saklen approved the label.
- **Verification:** backend suite 1961 tests OK. Seen at 375 px, light theme, on a throwaway demo copy: the row and link fit, no sideways scroll. Singular wording checked by test only. Not run: commit gate, UI auditors.
- **Follow-ups:** none new. Not committed.

### AL-20261209-07 · UX-59 checked in the running app by the acceptance-verifier
- **Date:** 2026-12-09
- **Who:** saklen asked / the acceptance-verifier ran it.
- **Type:** Investigation
- **Ticket:** UX-59
- **Why:** to check every "Needs attention" link against the ticket's Fix line in the running app.
- **What:** two demo organizations on a throwaway copy of the demo database. No code changed.
- **Decision:** None.
- **Verification:** 6 rows pass. Not verified in the app: "waiting for an employee to approve" and "reported an error" (no agent to create them). One judgement call: the "Classify" link opens the page "Unclassified items". No other organization's records seen; Manager and Employee got 403. The dashboard template was changed by other work during the run (AL-20261209-06).
- **Follow-ups:** none created. Seen, not ticketed here: "4 unclassified app or websites" grammar, developer text on Deployment, accounts outside `.demo` in the local `demo.sqlite3`.

### AL-20261209-06 · UX-105: the attention badge and list refresh with the tiles
- **Date:** 2026-12-09
- **Who:** saklen asked to solve the failed check / Claude did it.
- **Type:** Fix
- **Ticket:** UX-105 (closes the failed line of AL-20261209-05)
- **Why:** only the tiles refreshed, so after a change the tile and the badge, "n open" and list showed different figures until a reload.
- **What:** the 10 second response (`analytics/_live_refresh.html`) also replaces the insides of the badge, the "n open" label and the list, from partials shared with the page (`_attention_badge.html`, `_attention_count.html`, `_attention_list.html`). The panel itself is not replaced, so it stays open or closed. Each replaced link has an id, so keyboard focus returns to it. Four test patterns allow that id. 6 tests in `analytics/tests/test_ux105_live_attention.py`.
- **Decision:** None.
- **Verification:** the new tests failed with the tiles-only response and pass with the fix. Commit gate on a temporary index: 1961 tests OK, changed lines 100% (21/21). Running app, no reload: 4, 5, 4, 5 rows with badge, "n open" and tile matching each time; focus stayed on a row link; a closed panel stayed closed; no sideways scroll at 375 px. Dark theme, reviewer and auditor agents not run.
- **Follow-ups:** UX-76 (announcing the refresh to screen readers) stays open and now covers the list too. Not committed.

### AL-20261209-05 · UX-58 checked in the running app: the panel does not follow the live refresh (UX-105)
- **Date:** 2026-12-09
- **Who:** saklen asked for the acceptance-verifier / it checked.
- **Type:** Investigation
- **Ticket:** UX-58, UX-105
- **Why:** to check the row count in the running app before a commit.
- **What:** no code changed. When data changes while the dashboard is open, the "Attention required" tile refreshes but the header badge, "n open" and the list stay as first drawn until a reload. This is open ticket UX-105 and is older than UX-58. It also corrects AL-20261209-01: "tile still 5 after the live refresh" was seen with unchanged data only.
- **Decision:** None yet.
- **Verification:** passed: the figures equal the rows on page load, each row keeps its own count, all clear, Manager and Employee refused, 375 px and dark theme. Failed: agreement after a refresh with changed data. Not seen in the app: the waiting-approval, PC-error and timed-out-start rows.
- **Follow-ups:** UX-105 open. UX-86 (badge contrast) already ticketed. Noted, not ticketed: the row reads "unclassified app or websites".

### AL-20261209-04 · UX-59: the "not signed in" row opens only those people
- **Date:** 2026-12-09
- **Who:** saklen asked to fix both gaps / Claude did it.
- **Type:** Fix
- **Ticket:** UX-59
- **Why:** the second adversarial run showed the row still failed the ticket: "Open Employees" opened the page called "People", unfiltered.
- **What:** the link is now "Show people" and opens People filtered by a new "Sign-in: Not signed in yet" filter (`?sign_in=never`; `workforce/views.py`, `templates/analytics/organization.html`), with the same rule as the row's count. New tests: `workforce/tests/test_not_signed_in_filter.py`. Older tests that expected "Open Employees", or treated "Show people" as one row only, were updated. Adds to AL-20261208-25.
- **Decision:** saklen approved the label and the filter. The filter follows today's count; what the row should count stays open (A23).
- **Verification:** backend suite 1955 tests OK. In the running app as the Contoso demo Admin, on a throwaway copy of the demo database: the row said 2 and the list showed the same 2; no sideways scroll at 375 px; dark theme looked at. `backend-permission-reviewer`: no Blocker or Major. Not run: commit gate, UI auditors.
- **Follow-ups:** the reviewer notes the row says "(invitation pending)" but pending invitations are inactive and so not counted; that wording belongs to A23. Not committed.

### AL-20261209-03 · UX-58 adversarial testing: one narrow bug, fixed
- **Date:** 2026-12-09
- **Who:** saklen asked for the adversarial-tester / it wrote the tests, Claude fixed the bug.
- **Type:** Fix
- **Ticket:** UX-58
- **Why:** to try to break the row count. The "disconnected" and "reported an error" rows ran their own queries after the count's, so a PC changing state while the page was built could show "All clear" above a row, or "1 open" above none.
- **What:** those two rows and the "All clear" test now read the same values as the count (`live.agents.offline`, new `live.error_count`; `analytics/services.py`, `templates/analytics/organization.html`). 11 tests in `analytics/tests/test_ux58_adversarial.py`, which imports from `test_ux58_attention_rows.py`, so commit them together.
- **Decision:** None.
- **Verification:** the 3 tests for the bug failed before the fix and pass after it. Backend suite: 1955 tests, 2 failures, both in `devices/tests/test_ux103_link_counts_tenant.py`: they look for the first "Show people", which UX-59 work in progress now also puts on the "not signed in" row. Commit gate not run. Not rechecked in a browser after this fix.
- **Follow-ups:** none new. UX-105 and UX-219 stay open. Not committed.

### AL-20261209-02 · UX-57 reviewed by four reviewers and committed
- **Date:** 2026-12-09
- **Who:** saklen asked to run the reviewers and commit / Claude ran them.
- **Type:** Release
- **Ticket:** UX-57
- **Why:** review before commit.
- **What:** `backend-permission-reviewer`, `ui-ia-auditor`, `ui-consistency-auditor` and `ui-ux-auditor`: no tenant, role or privacy gap. No code changed. UX-248 moved to the audit findings section.
- **Decision:** none. UX-254 (P1, the header "Attention" button and the tile link go to the same list) is left for the owner: the ticket asked for the tile link, and the header button is older.
- **Verification:** UI auditor in the running app: tile counts match their lists (online 9, monitored 4, employees 10), "Show the list" clears the top bar and opens a closed panel, focus survives the live refresh. The commit was built on a clean checkout of HEAD, because another session had uncommitted UX-58 and UX-59 work in the same files; the commit gate ran there.
- **Follow-ups:** open: UX-248 to UX-255. Not pushed.

### AL-20261209-01 · UX-58: the attention figures count the rows of "Needs attention"
- **Date:** 2026-12-09
- **Who:** saklen asked / Claude did it.
- **Type:** Fix
- **Ticket:** UX-58
- **Why:** the header badge, "n open" and the "Attention required" tile added up the people, PCs and apps inside the rows, so the figure did not match the list below it.
- **What:** `analytics/services.py` `live_status`: `attention_count` is the number of rows with something in them. Each row still shows its own item count. The header badge's spoken name now says what it counts (`templates/analytics/organization.html`). Tests in `analytics/tests/test_ux58_attention_rows.py` (found set aside as `.pending`, restored). Old expectations of item totals updated in five test files.
- **Decision:** None by the owner. Claude took the ticket's first option (count the rows).
- **Verification:** the 17 UX-58 tests failed before the change and pass after it. Backend suite: 1936 tests, 2 failures, both in `test_ux59_attention_links_adversarial.py` (`NotSignedInRowTests`, another session's file, about the "Open Employees" link, failing the same way before and after the count change). Running app, throwaway demo database, Northwind Admin: 5 rows, badge 5, "5 open", tile 5, tile still 5 after the live refresh, no sideways scroll at 375 px. Commit gate, reviewer and auditor agents not run.
- **Follow-ups:** UX-219 (one offline PC opens two rows) and A23 stay open. Not committed.

### AL-20261208-26 · UX-57 checked in the running app: one failure, fixed
- **Date:** 2026-12-08
- **Who:** saklen asked for the acceptance-verifier / it checked, Claude fixed the failure.
- **Type:** Fix
- **Ticket:** UX-57
- **Why:** "Show the list" scrolled the "Needs attention" heading under the top bar, and did not open a collapsed panel.
- **What:** scroll margin on the heading (`templates/analytics/organization.html`); `static/js/app.js` now opens a closed panel when an in-page link points into it.
- **Decision:** None.
- **Verification:** verifier: employees, PCs online and denied access passed; monitored count above zero not verified by it (seen by Claude earlier, 3 and 3, AL-20261208-24). After the fix, in the browser at desktop and 375 px: heading 80 px from the top, below the 60 px bar, and a collapsed panel opens. No automated test for the scroll and the script. Backend suite rerun after the fix; commit gate not run.
- **Follow-ups:** none new. Two entries carry the ID AL-20261208-25 (UX-57 and UX-59, written by two sessions). Not committed.

### AL-20261208-25 · UX-59: the "disconnected" row opens the offline PCs
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did it.
- **Type:** Fix
- **Ticket:** UX-59
- **Why:** the "n devices disconnected" row had an "Investigate" link that only scrolled to the dashboard's Employees table, so the Admin had to find the PCs by hand.
- **What:** the link is now "Show PCs" and opens Deployment filtered to "Device offline". That filter now lists every offline active PC of the organization, whoever owns it (the same rule as "Connection failed"), through one shared `devices.services.offline_devices`, which the count also uses. The ticket's other example ("Show employees") was already fixed by UX-103. New tests: `devices/tests/test_offline_pc_list.py`; older tests that expected "Investigate" updated.
- **Decision:** None by the owner. Claude chose to widen the list rather than narrow the count, as in UX-102.
- **Verification:** backend suite 1882 tests OK. New tests fail when the filter or the organization scope is deliberately broken. Seen in the running app as the Contoso demo Admin: count 2, list 2, no sideways scroll at 375 px. Dark theme and the UI auditors not run.
- **Follow-ups:** UX-219 (an offline PC is also counted under "no connected PC") is still open.

### AL-20261208-25 · UX-57 adversarial testing: no bug, one weak test fixed
- **Date:** 2026-12-08
- **Who:** saklen asked for the adversarial-tester / it wrote the tests, Claude fixed the weak test.
- **Type:** Investigation
- **Ticket:** UX-57
- **Why:** to try to break the tile links before they are committed.
- **What:** 26 tests added in `analytics/tests/test_ux57_adversarial.py`. No application code changed. One test in `test_ux57_tile_links.py` used a paused state the agent never reports; it now uses `paused_hours`.
- **Decision:** None.
- **Verification:** 39 UX-57 tests OK. The tester broke a scratch copy and its breaks were caught, except removing only one of two tenant filters, which the other covers. The fixed paused test fails when paused is counted as monitored. Full suite: 1882 tests, 1 failure (`test_admin_dashboard_ux56_attacks`, the disconnected row link, which another session was changing). Commit gate not run. Not checked in a browser by the tester.
- **Follow-ups:** none new. UX-248 stays open. Not committed.

### AL-20261208-24 · UX-57: the Admin dashboard tiles link to their lists
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did it.
- **Type:** Fix
- **Ticket:** UX-57
- **Why:** the Admin could not open the numbers on the four tiles, so could not act on them.
- **What:** each tile has a link (`templates/analytics/_live.html`). New filters: "PC online" on Deployment (`devices/views.py`) and "Being monitored now" on People (`workforce/views.py`). "Active devices" is renamed "PCs online" and now counts PCs of active employees only, the same PCs its list shows (`analytics/services.py`). 13 tests in `analytics/tests/test_ux57_tile_links.py`.
- **Decision:** None.
- **Verification:** commit gate on a temporary index: 1848 tests OK, changed lines 100% (38/38). Four deliberate breaks were each caught. Checked on a throwaway demo database: online PCs 9 and 9 rows, monitored 3 and 3 people, employees 10 and 10, 375 px with no page overflow, dark theme, focus stays on a link across the live refresh. The attention link was checked by test and page read, not clicked. No reviewer or auditor agents were run. Agent tests not run: no agent change.
- **Follow-ups:** UX-248 (new). UX-126 stays open: the tile links to People, not to the unused `?group=` filter. Not committed.

### AL-20261208-23 · UX-224 reviewed: four reviewers, one fix, committed
- **Date:** 2026-12-08
- **Who:** saklen asked to run the reviewers and commit / Claude ran them.
- **Type:** Fix
- **Ticket:** UX-224, UX-244
- **Why:** review before commit.
- **What:** `backend-permission-reviewer`, `ui-ia-auditor`, `ui-consistency-auditor` and `ui-ux-auditor`: no Blocker or Major, no tenant or role gap. Fixed UX-244: the Deployment "What to do next" hint counted one PC per person and could miss a timeout; it now uses `timed_out_start_ids` over every PC (`devices/views.py`). One test added, one made to assert the hint text.
- **Decision:** none.
- **Verification:** `manage.py test devices`: 512 tests OK; the whole suite ran in the commit gate. The UI auditor checked 375 px, 1440 px, dark theme, contrast and keyboard. The UX-244 two-PC case was checked by test only. The commit was built on a clean checkout of HEAD, because another session had uncommitted work in the same files; the counts in AL-20261208-20 to -22 are from before that. Agent tests not run: no agent change.
- **Follow-ups:** open, all P2 or P3: UX-238 to UX-243 and UX-245 to UX-247. UX-246 needs a decision: should a start that ran out on a now offline PC be counted as timed out? UX-105 also affects the new row. Not pushed.

### AL-20261208-22 · UX-224 checked in the running app: passes
- **Date:** 2026-12-08
- **Who:** saklen asked for the acceptance-verifier / it checked, Claude recorded the result.
- **Type:** Investigation
- **Ticket:** UX-224
- **Why:** to confirm the row, its link and the filtered list in the app, with the real 10-minute timeout, not only in tests.
- **What:** no code changed. Checked on a throwaway copy of the demo database, deleted afterwards: two starts through the UI left unconfirmed for 10 minutes.
- **Decision:** None.
- **Verification:** passed: the row appears only after the timeout, singular and plural wording, the totals match, the link lists exactly the two PCs, the row clears after Start monitoring again, the new "What to do next" line, the other organization sees nothing, Manager and Employee get 403, dark theme. Not verified: 375 px (checked at about 531 px), a PC with an agent error, a start waiting on an offline PC, a person with a second monitored PC (all covered by tests only).
- **Follow-ups:** UX-239 (new). Seen and not ticketed: the Employees table row says only "Error"; the "Devices pending setup" tile read 10 with 7 PCs connected (not investigated). The bare 403 page is X4. Not committed.

### AL-20261208-21 · UX-224 adversarial testing: one minor bug, fixed
- **Date:** 2026-12-08
- **Who:** saklen asked for the adversarial-tester / it wrote the tests, Claude fixed the bug.
- **Type:** Fix
- **Ticket:** UX-224
- **Why:** to try to break the new row and filter before they are committed.
- **What:** 23 tests added in `devices/tests/test_ux224_timed_out_start_attacks.py`. Bug: the Deployment page the row links to said "wait for the PCs to connect" about a connected PC. Its "What to do next" line now says to start monitoring again (`devices/views.py`, `templates/devices/deployment.html`).
- **Decision:** None.
- **Verification:** commit gate on a temporary index: 1834 backend tests OK, changed lines 100% (21/21). The tester broke the code 16 ways in a scratch copy and each was caught. The new hint line was not rechecked in a browser. Agent tests not run: no agent change.
- **Follow-ups:** UX-238 now also covers the "Ready to start" case with an offline PC. Not committed.

### AL-20261208-20 · UX-224: a timed-out monitoring start is on the dashboard
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did it.
- **Type:** Fix
- **Ticket:** UX-224
- **Why:** a start the agent never confirmed left the PC on "Error" while Needs attention could read "All clear", so the Admin was not told to start again.
- **What:** new rule `timed_out_start_ids` (`devices/start.py`) used by the dashboard row and badge (`analytics/services.py`, `templates/analytics/organization.html`) and by a new Deployment filter "Start timed out" (`devices/views.py`). The table text for such a PC now says to start monitoring again. PCs with an agent error stay in the error row; nothing is asked while the person's other PC is monitored or has a start waiting.
- **Decision:** None.
- **Verification:** commit gate on a temporary index: 1811 backend tests OK, changed lines 100% (21/21). 12 new tests; removing either exclusion made them fail. Checked in the running app on a copy of the demo database: row, link, filtered list, 375 px, dark theme, and the row clearing after Start monitoring. `backend-permission-reviewer`: no Blocker or Major. Not run: the UI auditors, a real agent. Agent tests not run: no agent change.
- **Follow-ups:** UX-238 (new). Not committed.

### AL-20261208-19 · Git ignores Git Bash crash reports
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did it.
- **Type:** Change
- **Ticket:** none
- **Why:** a stray `monitoring-platform/bash.exe.stackdump` was nearly committed.
- **What:** deleted that file and added `*.stackdump` to `.gitignore`.
- **Decision:** None.
- **Verification:** `git check-ignore -v` matches the new rule.
- **Follow-ups:** None.

### AL-20261208-18 · Uncommitted work committed, one commit per ticket
- **Date:** 2026-12-08
- **Who:** saklen asked for all of it, under separate ticket IDs / Claude did it.
- **Type:** Change
- **Ticket:** UX-135, A22, UX-60, A15, DEC-17a, UX-201, UX-230, UX-231, UX-140, UX-142
- **Why:** work from several sessions sat mixed in one tree.
- **What:** `cec811e` UX-135 (a transfer removes the person's screenshot exclusion; 4 new tests in `screenshots/tests/test_ux135_transfer_exclusions.py`, it had none). `0cf56ba` A22. `1cd0e56` UX-60. `fa56518` A15. `fb29578` DEC-17a. `6e94d35` UX-201. `99844c6` UX-230. `ea7ed84` UX-231. `46fb1a8` UX-140. `c630739` UX-142. The commits were first made with some IDs combined; saklen asked for one per ID, so the unpushed commits after `0cf56ba` were rebuilt. The code is identical to before.
- **Decision:** None.
- **Verification:** commit gate passed for each commit, with the whole backend suite; changed lines 100% where there were any; the last ran 1799 tests, OK. Agent tests not run: no agent change. UX-135 had no reviewer run.
- **Follow-ups:** owner decisions in AL-20261208-13 are still open (consent text, telling already-approved employees). Not pushed. `monitoring-platform/bash.exe.stackdump` is a stray crash file, left uncommitted.

### AL-20261208-17 · UX-140 checked in the running app: passes
- **Date:** 2026-12-08
- **Who:** the owner asked for the acceptance-verifier; it checked, Claude fixed one finding.
- **Type:** Investigation
- **Ticket:** UX-140, UX-142
- **Why:** to confirm the row, the tile link and the filtered list in the app, not only in tests.
- **What:** checked on a copy of the demo database. The new filter label was cut off at 481 and 1024 px, so it is now "Ready to start" (`devices/views.py`; AL-20261208-10 names the old label).
- **Decision:** None.
- **Verification:** every UX-140 check passed, including starting monitoring and the denied roles; UX-142 passed at 320 to 479 px. The shorter label was not rechecked in a browser. Not verified: a real agent confirming a start.
- **Follow-ups:** UX-105 (open page out of step until reload) now also covers the new row. UX-223, UX-224 stay open. Seen and not ticketed: at 1024 px the PC table cuts the Monitoring text.

### AL-20261208-16 · UX-148 reviewed and committed
- **Date:** 2026-12-08
- **Who:** saklen asked for the reviewers and a commit / Claude did it.
- **Type:** Review
- **Ticket:** UX-148
- **Why:** to commit UX-148 without the other tickets' unfinished work in the same tree.
- **What:** built the commit on a clean checkout of HEAD. `backend-permission-reviewer` found no tenant, role, audit or privacy problem and two Major test breaks, both fixed: a test still patched `LIVE_ROW_LIMIT`, and a new test expected the "Not started" label of another uncommitted change. Removed the unused `F` import. UX-148's earlier entries are numbered -13 to -15, because -09 and -10 were already used.
- **Decision:** None.
- **Verification:** commit gate on the clean checkout: 1658 backend tests, OK; changed-line coverage 100% (3/3). The counts in AL-20261208-13 and -14 are from the shared working tree, not this commit. Agent tests not run: no agent change.
- **Follow-ups:** the change that renames the badge to "Not started" must update that line in `test_admin_dashboard_ux148_attacks.py`. Not pushed.

### AL-20261208-13 · UX-60 reviewed: four reviewers, review fixes
- **Date:** 2026-12-08
- **Who:** saklen asked to run the reviewers and commit / Claude ran them.
- **Type:** Fix
- **Ticket:** UX-60 (UX-201, UX-230, UX-231)
- **Why:** review before commit. A conversation rewind had also undone three earlier edits.
- **What:** `backend-permission-reviewer`, `ui-consistency-auditor`, `ui-ia-auditor` and `ui-ux-auditor`: no Blocker, no tenant or role gap. Fixed: Deployment counts only people with a PC (UX-230); no second Start button while a start waits for an offline PC (UX-231); People "Setup" and "Monitoring" read the same PC (UX-201); the PC approval message no longer says monitoring starts by itself; the activity feed has its `monitoring.start_requested` line (no page shows that feed today). Restored after the rewind: the employee card reads the monitored PC, the tile says "Employees with a PC", one test's confirm text.
- **Decision:** none.
- **Verification:** `manage.py test`: 1795 tests OK. Coverage gate on a temporary index: passed.
- **Follow-ups:** owner decisions: the install consent text does not name screenshots or idle time (UX-200, DEC-17d); already-approved employees are not told that they are no longer asked at start. Open from the reviews: UX-200 to UX-237 not listed above. **Not committed:** UX-140 and UX-148 sessions are editing the same files.

### AL-20261208-13 · UX-140 adversarial testing: no bug against the ticket
- **Date:** 2026-12-08
- **Who:** the owner asked for the adversarial-tester / it wrote the tests, Claude recorded the result.
- **Type:** Investigation
- **Ticket:** UX-140
- **Why:** to try to break the new count and filter before they are committed.
- **What:** 11 tests added in `devices/tests/test_ux140_adversarial.py`. No application code changed.
- **Decision:** None.
- **Verification:** the 21 UX-140 tests pass. The tester broke the code 13 ways in a scratch copy and the tests caught each one. Its first full backend run had 2 failures in other work (`test_ux60_attacks`, `test_people_monitoring_columns` query count) while files were changing; the second, 1795 tests, was OK.
- **Follow-ups:** UX-224 (new: a timed-out start can leave the dashboard "All clear"); UX-223 reproduced and raised to P2.

### AL-20261208-15 · UX-148 checked in the running app: passes
- **Date:** 2026-12-08
- **Who:** saklen asked for the acceptance-verifier / Claude ran it.
- **Type:** Investigation
- **Ticket:** UX-148
- **Why:** AL-20261208-13 had checked the fix only through rendered-page tests.
- **What:** no code changed. The check used a throwaway copy of the demo database with 230 added fictional employees (236 in Contoso), deleted afterwards.
- **Decision:** None.
- **Verification:** both Acceptance lines pass. All 236 rows matched their PCs; the active, paused and inactive views held 3, 1 and 232 people; the other organization, Manager, Employee and signed-out requests got no data. Not checked: CSV export, PostgreSQL, thousands of employees, 375 px, dark theme.
- **Follow-ups:** no template links to the `?group=` views, so they open only by URL (no ticket). `demo.sqlite3` holds a "test" organization whose Admin email looks real; demo data should be fictional.

### AL-20261208-14 · UX-148 adversarial testing: no bugs found
- **Date:** 2026-12-08
- **Who:** saklen asked for the adversarial-tester / Claude ran it.
- **Type:** Investigation
- **Ticket:** UX-148
- **Why:** to try to break the fix before it is committed.
- **What:** 17 tests added in `analytics/tests/test_admin_dashboard_ux148_attacks.py` (450 and 1200 employees, every monitoring state past the 200th name, group views, CSV export, tenant and role attacks, query count). No application code changed.
- **Decision:** None.
- **Verification:** the 27 UX-148 tests pass, rerun after the tester finished. The tester's full backend run: 1780 tests, OK, so the 2 failures and 1 error in AL-20261208-13 did not recur. It showed the new tests fail when the 200 limit is put back. Not checked: a running app, PostgreSQL, render time for thousands of employees, the commit gate.
- **Follow-ups:** Not committed.

### AL-20261208-10 · UX-140: PCs waiting for a monitoring start are on the Admin dashboard
- **Date:** 2026-12-08
- **Who:** the owner asked for UX-140 / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-140, UX-142
- **Why:** PCs with WinAgent installed but never started were not on the "Needs attention" list, so the Admin was not told to start them.
- **What:** `devices/start.py` `ready_to_start_ids` is the one rule for the count and the list. New "Needs attention" row, counted in the badge; "n PCs waiting to start" link on the "Monitoring active" tile; new "Ready to start monitoring" option in the Deployment connection filter, which takes its own row on phones (UX-142). Tests: `devices/tests/test_ready_to_start_attacks.py`. Two older tests that expected "All clear" with an unstarted PC now give that PC a confirmed start.
- **Decision:** Claude worded the tile link as the waiting PCs instead of linking the whole tile, because the tile's number counts monitored people.
- **Verification:** analytics and devices tests: 1019, OK. Checked on a copy of the demo database at desktop and 375 px, light, and the dashboard in dark; the link keeps keyboard focus across the tile refresh. backend-permission-reviewer: no Blocker or Major. Not run: acceptance-verifier, adversarial-tester, the UI auditors. Not committed.
- **Follow-ups:** UX-223 (new). While testing, Claude stopped a process (PID 24508) on port 8765 without checking who owned it.

### AL-20261208-13 · UX-148: every employee on the Admin dashboard shows their real PC state
- **Date:** 2026-12-08
- **Who:** saklen asked for UX-148 / Claude verified and finished it.
- **Type:** Fix
- **Ticket:** UX-148
- **Why:** PC state was read for the first 200 names only, so an Admin was told that monitored PCs from the 201st name on were not connected, and the active and inactive views listed the wrong people.
- **What:** `analytics/services.py`: `LIVE_ROW_LIMIT` removed; `live_employee_rows` reads every visible employee through `latest_pc_statuses`. The fix and 7 tests were already in the working tree without a log entry. Added 3 tests to `analytics/tests/test_admin_dashboard_over_200_employees.py` (second PC, query count, organization and team scope).
- **Decision:** No paging was added, as the ticket says.
- **Verification:** the 10 UX-148 tests pass (202 employees, rendered table). Full backend suite before the last test was added: 1752 tests, 2 failures and 1 error, in `test_dashboard_deployment_figure_attacks`, `test_people_setup_state` and `test_ux60_attacks`, which cover other uncommitted work. `backend-permission-reviewer`: no Blocker or Major. Not checked in a running app: it needs more than 200 employees in the demo database.
- **Follow-ups:** Not committed. UX-193 (the 10-second refresh builds rows it does not show).

### AL-20261208-10 · UX-132 reviewed
- **Date:** 2026-12-08
- **Who:** saklen asked to run the reviewers, then commit / Claude did.
- **Type:** Investigation
- **Ticket:** UX-132
- **Why:** to have the contrast fix reviewed before it entered the history.
- **What:** `backend-permission-reviewer`, `ui-consistency-auditor` and `ui-ux-auditor`. One test gap closed (`background-color` overrides) in `common/tests/test_warning_pill_contrast.py`. The commit takes only the UX-132 lines.
- **Decision:** None.
- **Verification:** no Blocker or Major finding. The UI audit passed both themes at 375, 768 and 1440 px on the Admin and Super Admin pages with these pills. The staged UX-132 snapshot alone: 1631 tests, OK. The first commit try was blocked by the gate on a `devices` test that another session's unfinished work breaks. Not checked: forced-colours mode and a screen reader.
- **Follow-ups:** none new; the Employee page's own pills stay with UX-5 and UX-114.

### AL-20261208-09 · UX-132 checked in the running app
- **Date:** 2026-12-08
- **Who:** saklen asked for the acceptance-verifier / Claude ran it.
- **Type:** Investigation
- **Ticket:** UX-132
- **Why:** to confirm the contrast fix on the served pages before it is committed.
- **What:** the demo Admin dashboard and two pages with the shared `.status.wait` pill, on `demo.sqlite3`. No code changed.
- **Decision:** None.
- **Verification:** passes: 4.51:1 light and 8.30:1 dark, calculated from the served CSS and checked against screenshots. Not checked: 375 px, and `.status.wait` on the Super Admin organization pages, the person page and the screenshots list.
- **Follow-ups:** seen outside this ticket: the Deployment page shows developer wording (build script and setting name) when the installer file is missing.

### AL-20261208-08 · UX-132 adversarial testing: no bugs found
- **Date:** 2026-12-08
- **Who:** saklen asked for the adversarial-tester / Claude ran it.
- **Type:** Investigation
- **Ticket:** UX-132
- **Why:** to try to break the contrast fix before it is committed.
- **What:** 7 tests added in `common/tests/test_warning_pill_contrast_attacks.py` (overriding or fading rules, token definitions, inline colour, the two rendered pill states). No application code changed.
- **Decision:** None.
- **Verification:** the tester measured both pills at 4.51:1 light and 8.30:1 dark in headless Edge, and its full backend run was 1745 tests, OK. The 10 pill tests passed again afterwards. Not checked: forced-colours mode and a screen reader.
- **Follow-ups:** the hard-coded warning colours left on the Employee page pills belong with UX-114. Two sessions numbered entries at the same time: AL-20261208-06 and AL-20261208-07 each name two entries; tell them apart by ticket.

### AL-20261208-07 · UX-60 checked in the running app
- **Date:** 2026-12-08
- **Who:** the owner asked for the acceptance-verifier; it checked, Claude closed the gaps.
- **Type:** Investigation
- **Ticket:** UX-60
- **Why:** to confirm each approved behaviour in the app, not only in tests.
- **What:** six lines checked as Admin, Manager and Employee on a throwaway copy of the demo database, email kept in memory. No line failed. Claude added a waiting PC and a second PC to the copy to check the two parts the verifier could not. Start messages (Admin toast, employee card) now state the 10-minute limit.
- **Decision:** None.
- **Verification:** all six lines pass. `manage.py test` and the coverage gate passed after the wording change. Not seen: the "Error" setup label, a real agent picking up a start, the email text.
- **Follow-ups:** A19 (the "Next:" line on the person page is wrong for connected, inactive and just-invited people). The demo database holds an organization "test" with what looks like a real email address.

### AL-20261208-07 · UX-132: the "open" count pill is readable in the light theme
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-132
- **Why:** the count that says whether anything needs the Admin was below 4.5:1 contrast in the light theme.
- **What:** new token `--c-warn-bg` in `templates/base.html` (both themes). The "Needs attention" count pill (`templates/analytics/organization.html`) and the shared `.status.wait` pill use it with `--c-warn`; `.status.wait` looks the same as before. Tests: `common/tests/test_warning_pill_contrast.py`.
- **Decision:** None.
- **Verification:** computed colours on the demo Admin dashboard: 4.51:1 light, 8.30:1 dark. The new tests failed with the old tint and with a darker one. `manage.py test`: 1738 tests, OK (an earlier run had 2 failures in `devices` tests while another session was editing those files). The subagent verifier and auditors were not run for this colour-only change.
- **Follow-ups:** none. `analytics/_employee_admin.html` still hard-codes the same two warning colours (it has other uncommitted work).

### AL-20261208-06 · UX-60 adversarial testing: three bugs fixed
- **Date:** 2026-12-08
- **Who:** the owner asked for the adversarial-tester; it wrote the tests, Claude fixed the bugs.
- **Type:** Fix
- **Ticket:** UX-60
- **Why:** an employee with two PCs could read "Monitoring has not started" while one PC was monitored; a new PC made the old offline PC show "Connecting"; a PC row could tell the Admin to click a button that was hidden.
- **What:** a collecting PC now speaks for the person on every page (`latest_pc_statuses`, also used by `monitoring_status` and the live rows), and the employee card does not replace "Monitoring on" with "Connecting". Each PC row judges "Connecting" by its own PC and does not point to a missing button. Also: no setup button on a Manager's card, clearer email-failure message, two stale comments. New tests in `devices/tests/test_ux60_attacks.py`.
- **Decision:** Claude changed two tests that required "the PC seen last decides", because it hid active monitoring from the employee.
- **Verification:** `manage.py test`: 1738 tests, OK. Coverage gate on a temporary index: 98.6% of changed lines, passed. Not verified in a browser.
- **Follow-ups:** none new. Not tested: two start clicks at the same instant (older code).

### AL-20261208-06 · UX-150: the Admin dashboard Employees table fits or stacks
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-150, UX-163
- **Why:** at 1280 and 768 px columns of the Employees table were out of view and the sideways scrollbar sat below the screen.
- **What:** `templates/analytics/organization.html`: no 960 px minimum width; one labelled block per person when the box is 910 px or narrower; "Last seen" may wrap; a long program name wraps instead of being cut (UX-163); a focused name stays clear of the top bar; an empty filtered view says nobody is in the group. Tests in `analytics/tests/test_admin_dashboard_ux150_attacks.py`; one UX-71 test updated for the wrapping name.
- **Decision:** None.
- **Verification:** `acceptance-verifier` found three failures (cut program name, first link under the top bar, wrong empty message), now fixed. `backend-permission-reviewer`: no tenant, role, audit or privacy finding. `ui-ux-auditor`: widths, wrapping and filtered views passed; it found that a page-wide scroll setting made the page jump, so a margin on the name links replaced it, checked by Tab and Shift+Tab at 1024 px. `ui-consistency-auditor`: the doubled "Show all employees" link was removed. Analytics and common tests passed; the commit hook ran the backend suite. Screen readers not tested.
- **Follow-ups:** open and not ticketed: share the stacked-row styles with the other tables; "Last seen" takes two lines at 1280 px; "Show all employees" drops the date range. UX-152 (focus under the top bar on other elements) stays open.

### AL-20261208-05 · Start monitoring no longer asks the employee
- **Date:** 2026-12-08
- **Who:** the owner asked ("dont ask employee when start monitoring"); Claude did the work.
- **Type:** Decision
- **Ticket:** DEC-17a (partly)
- **Why:** the owner does not want an employee approval step when monitoring is started.
- **What:** "Start monitoring" now sends the start straight to the PC (`request_start`) and replaces any request still waiting. The Admin confirms in a dialog that says the employee is not asked. The employee's download card, PC approval card, dashboard status and setup email now say the Administrator can start monitoring without asking again. The activity feed has a line for `monitoring.start_requested`.
- **Decision:** by the owner, as quoted. Not changed: installing WinAgent and approving the PC still need the employee; the 8 h authorization and the 10 min delivery window stay.
- **Verification:** `manage.py test`: 1715 tests, OK. Not verified: the new wording on screen; no backend-permission-reviewer run on this change.
- **Follow-ups:** before real use, the monitoring notice (DEC-17d, DEC-11) should match this. The unused employee approval code can be removed once no requests are waiting.

### AL-20261208-04 · UX-60 follow-up: setup buttons restored, A15 fixed, review findings
- **Date:** 2026-12-08
- **Who:** the owner asked to work on UX-60; Claude did the work.
- **Type:** Fix
- **Ticket:** UX-60, A15
- **Why:** corrects AL-20261208-03. That entry said the person page kept the setup actions. It had only "Start monitoring", so after UX-60 no page could send a setup link.
- **What:**
  - The person page setup card now has "Send setup link" / "Resend link" for an active Employee with no PC, and "Start monitoring" asks for confirmation. The card does not refresh while that dialog is open.
  - A15: `open_setup_window` keeps the Employee's own open window and restarts its time, so Resend sends the email.
  - Setup lookups on the card (`open_window_for`, `setup_steps`, PC check) are filtered by organization.
  - People list: no setup label or "Set up" link for inactive people. Deployment: waiting rows no longer name a PC as the employee; the unused Installation filter and `next=deployment` redirect are removed.
- **Decision:** None.
- **Verification:** `manage.py test`: 1712 tests, OK. Coverage gate run on a temporary git index before the review fixes: 95.8% of changed lines, passed. backend-permission-reviewer: no Blocker, three Major, all fixed. Claude checked People, Deployment and the person page on the demo database (1440 px light, 375 px light, the card in dark) and the confirm dialog with the card refresh. Not verified: "Send setup link" on screen (every demo Employee has a PC; tests cover it), acceptance-verifier, the three UI auditors.
- **Follow-ups:** open Minor items from the review: "Setup link sent" also shows when the email failed or the Employee opened the window; the People "Error" label looks only at the newest PC.

### AL-20261208-04 · UX-151: nothing shows beside the pinned name column
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-151
- **Why:** scrolled sideways, bits of text and badges showed in a thin strip left of the pinned name column of the Admin dashboard Employees table.
- **What:** `templates/analytics/organization.html`: separate borders with zero spacing, and a 2 px cover shadow on the left of the pinned cells in each cell's own background colour. Tests in `analytics/tests/test_admin_dashboard_ux151_pinned_edge.py`.
- **Decision:** None.
- **Verification:** `backend-permission-reviewer` and `ui-consistency-auditor`: no finding that blocks. `ui-ux-auditor`: old styles showed fragments (clearest at 1.75 scale), new ones none at scales 1 to 2, 375 and 768 px, light and dark (headless Chromium; no physical screen). Analytics tests passed; the commit hook ran the backend suite.
- **Follow-ups:** UX-162 (hover tint stops at the name cell) is older and stays open.

### AL-20261208-03 · UX-60: setup state moves to the People list, Deployment lists PCs
- **Date:** 2026-12-08
- **Who:** the owner chose option 1 (split by job) and approved the two follow-up choices; Claude did the work.
- **Type:** Feature
- **Ticket:** UX-60 (related A19)
- **Why:** a person's setup state was in three places (People, Deployment, Person page), and the Admin did not know which to trust. One home per object (ui-ux-standard §0).
- **What:**
  - [devices/services.py](monitoring-platform/devices/services.py): `people_setup_states` gives each employee one label: Not set up, Setup link sent, Connected, Offline, Error.
  - [workforce/views.py](monitoring-platform/workforce/views.py) and [person_list.html](monitoring-platform/templates/workforce/person_list.html): a Setup column with a link to the person page, and a "Not connected now" filter on the People list. The filter uses the same test as the dashboard count (`connected_now_user_ids`).
  - [devices/views.py](monitoring-platform/devices/views.py) and [deployment.html](monitoring-platform/templates/devices/deployment.html): the Deployment table lists one row per PC, plus PCs waiting for approval (`pairing_pending`). The per-person Send link, Resend link and Start monitoring buttons are gone from Deployment; the person page keeps them. The "Not connected now" option left Deployment.
  - [analytics/organization.html](monitoring-platform/templates/analytics/organization.html): "Show employees" now opens the People list filter.
  - Tests: new [test_people_setup_state.py](monitoring-platform/devices/tests/test_people_setup_state.py); existing tests that read the old Deployment person list now read the People list or the PC table.
- **Decision:** the owner chose option 1, and the two recommended follow-ups (People list filter for the not-connected count; waiting PCs as Deployment rows).
- **Verification:** backend suite `manage.py test`: 1697 tests, OK. Not verified: the acceptance-verifier run, the UI/UX review in both themes and at 375 px, the ui-consistency and ui-ia auditors, the backend-permission-reviewer, and the 90% changed-line coverage gate. These still need to run before commit.
- **Follow-ups:** UX-60 done in the todo file; A19 wording updated. The Person page setup card is the only place with setup actions.

### AL-20261208-02 · UX-150 and UX-151: Employees table fits its box or stacks
- **Date:** 2026-12-08
- **Who:** saklen asked / Claude did the work.
- **Type:** Fix
- **Ticket:** UX-150, UX-151
- **Why:** at 1280 and 768 px columns of the Admin dashboard Employees table were out of view, and scrolled text showed beside the pinned name column.
- **What:** `templates/analytics/organization.html`: no 960 px minimum width, 6 px cell padding, "Last seen" may wrap, separate borders with zero spacing, and a container query that shows one block per person with labelled values when the box is 910 px or narrower. New tests in `analytics/tests/test_admin_dashboard_ux150_ux151_attacks.py`.
- **Decision:** None.
- **Verification:** analytics tests passed (535) after the main change. Browser on a copy of the demo database: fits at 1280 and 1440 px, stacks at 375, 768 and 1024 px. `adversarial-tester` found a 2 to 3 px overflow at 1280 px with long "Last seen" and program names; fixed and re-measured (864 px needed, 915 px box). Full backend suite: 1685 run, 19 failures and 4 errors, all in Deployment and "not connected" tests tied to another session's unfinished People and Deployment change. `ui-ux-review` not run. Not committed.
- **Follow-ups:** rerun the suite when that change is finished. At 125% screen scale a one-pixel sliver can still show beside the pinned column if the table ever scrolls sideways; the tester could only force that. The stacked-row styles resemble the `.people-scroll` block in `base.html` and could be shared.

### AL-20261208-01 · Restore four tickets dropped from todo.md
- **Date:** 2026-12-08
- **Who:** Irfan asked Claude to restore them. Claude did it.
- **Type:** Docs
- **Ticket:** UX-180, UX-190, UX-191, UX-192
- **Why:** The working copy of `docs/todo.md` no longer held these four open tickets, which are in the last commit.
- **What:** Copied the four lines back from `HEAD` unchanged, after UX-172.
- **Decision:** None.
- **Verification:** Each ID is in the file once. Not committed.
- **Follow-ups:** None.

### AL-20261207-47 · UX-131 reviewed and committed
- **Date:** 2026-12-07
- **Who:** Irfan asked Claude to finish the checks on UX-131, then commit and push. The agents reviewed; Claude committed.
- **Type:** Fix
- **Ticket:** UX-131
- **Why:** The two UI audits had not been run.
- **What:** `ui-ux-auditor` and `ui-consistency-auditor`: no Blocker or Major caused by the change. UX-191 (P2) comes from it and was seen in the browser: the lower edge of the thumbnail button's ring shows under the image. Older problems ticketed: UX-180 (P1), UX-190, UX-192.
- **Decision:** None.
- **Verification:** HEAD plus only the UX-131 files: 1601 tests, OK.
- **Follow-ups:** UX-172, UX-180, UX-190 to UX-192.

### AL-20261207-46 · Employee page: three older bugs found by the adversarial-tester are fixed
- **Date:** 2026-12-07
- **Who:** Irfan asked for the adversarial-tester. Claude fixed what it found.
- **Type:** Fix
- **Ticket:** A22
- **Why:** The employee page could read a PC filed under another organization (including its window title), created the organization's monitoring settings row just by being viewed, and could pick a different PC than the People list when two had never checked in.
- **What:** `devices/services.py` (`connection_state`, `sync_status`): filtered by the person's organization, same ordering as the People list. `analytics/dashboards.py` (`_monitoring_window`): read only. `analytics/services.py` (`live_employee_rows`): tie-break by registration time. New `analytics/tests/test_employee_page_state_attacks.py` (54 tests).
- **Decision:** None.
- **Verification:** Full backend `manage.py test`: 1670 tests, OK. PostgreSQL ordering not tested.
- **Follow-ups:** The header's monitoring state does not refresh until reload, while the live card does. A22's Acceptance words differ from the words used. Not committed.

### AL-20261207-45 · UX-131 checked in the running app
- **Date:** 2026-12-07
- **Who:** Irfan asked Claude to run the acceptance-verifier on UX-131.
- **Type:** Investigation
- **Ticket:** UX-131
- **Why:** The focus ring had not been checked with real Tab-key focus in the app.
- **What:** Browser check at 1024 px as the Northwind Admin on the demo database. No code changed.
- **Decision:** None.
- **Verification:** Solid ring seen on the links, buttons, presets, skip link, breadcrumbs and menu controls tried, in light and (for a smaller set) dark. Contrast calculated from the theme colours, not measured. Not checked: screenshot thumbnails (no demo screenshots), "Open Monitoring settings" (shown only when monitoring is off), 375 px, Manager and Employee.
- **Follow-ups:** A focused breadcrumb link can be hidden under the sticky top bar. Same page-wide cause as UX-152 (`scroll-padding-top` is not set).

### AL-20261207-44 · UX-111: failed or signed-out panel refreshes are handled
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-111, its reviews and the commit. Claude and its subagents did the work.
- **Type:** Fix
- **Ticket:** UX-111
- **Why:** A failed background refresh showed nothing, so old figures looked current. After the session ended, the sign-in page was swapped into the panel or the panel vanished.
- **What:** `accounts/permissions.py` and `accounts/middleware.py`: an HTMX request with no session gets `HX-Redirect` to sign-in. `static/js/app.js` and `templates/base.html`: a failed refresh puts a note inside the panel and hides its "Live" line until a refresh works. Tests in `accounts/tests/test_htmx_sign_in_attacks.py` and `analytics/tests/test_panel_refresh_sign_in.py`. This entry replaces earlier UX-111 entries that were lost while several sessions edited this file.
- **Decision:** Irfan: `next` keeps the page path only, with no query string, so filters are lost after signing in again. Irfan: neutral note text and no "Live" line while updates fail.
- **Verification:** Full backend suite and commit gate on a clean worktree holding only UX-111. Browser checks on demo data: the note in all six panels, sign-in redirect, return to the right page, both themes and 375, 768 and 1440 px (not every combination). Reviews: backend permission (no Blocker or Major), UI consistency and UI/UX (findings fixed except as listed). The reworded note was seen on the demo Admin dashboard. Not checked: a real screen reader.
- **Follow-ups:** UX-166 stays open: screen-reader check, silent recovery, two identical notes on the Admin dashboard.

### AL-20261207-43 · base.html: lost People styles restored
- **Date:** 2026-12-07
- **Who:** Irfan approved it. Claude did the work.
- **Type:** Fix
- **Ticket:** none (found while committing UX-71)
- **Why:** The uncommitted `templates/base.html` had lost the UX-88 People styles, brought back an older People rule, and missed a refresh-note rule that a test expects. The commit gate blocked on that test.
- **What:** Put back the `.people-scroll` and `.monitoring-link` styles from HEAD, removed the old `table.people` rule, added the `.refresh-note ~` hide rule. The focus-ring and refresh-note work stays. UX-71 committed and pushed as `ae685b5`.
- **Decision:** None.
- **Verification:** Full backend suite: 1616 tests, OK. People page not checked in a browser.
- **Follow-ups:** `base.html` is not committed; it belongs with the other unfinished work.

### AL-20261207-42 · UX-131 corrected: three overrides still hid or faded the focus ring
- **Date:** 2026-12-07
- **Who:** Irfan asked Claude to run the adversarial-tester on UX-131. The tester found the bugs and Claude fixed them.
- **Type:** Fix
- **Ticket:** UX-131 (corrects AL-20261207-30)
- **Why:** The first change fixed only the shared rule. More specific rules still removed or faded the ring on breadcrumb links, the skip link and screenshot thumbnails.
- **What:** `templates/base.html`: breadcrumb links no longer set `outline: none`; the skip link ring is solid. `templates/screenshots/list.html`: the thumbnail ring is drawn on the card. The tester replaced `common/tests/test_focus_ring.py` with 13 tests.
- **Decision:** None.
- **Verification:** `manage.py test` ran 1616 tests, all OK. The thumbnail ring was seen in headless Edge, light and dark, on a standalone page built from the templates' CSS. No Tab-key pass in the running app.
- **Follow-ups:** UX-172 (checkbox focus ring). Not committed.

### AL-20261207-41 · A22 and pending accounts on the employee page; UX-88 notes restored
- **Date:** 2026-12-07
- **Who:** Irfan asked for both fixes. Claude made them.
- **Type:** Fix
- **Ticket:** A22 (and an untracked finding of the UX-88 UI review)
- **Why:** The employee page showed the organization's switch as "Monitoring on" for people with no PC, and "Deactivated" for people who had not activated their account.
- **What:** `analytics/dashboards.py`: the page and its live panel use the same monitoring state as People (`live_employee_rows`). `workforce/services.py`: `is_pending_activation`. `templates/analytics/_employee_admin.html` and `_employee_live.html`: shared monitoring badge, "Monitoring off for the organization" when the switch is off, "Pending activation", and the hours card says "Organization setting". New `analytics/tests/test_employee_page_state.py` (9 tests).
- **Decision:** State words follow the People list and dashboard, not the four words in A22's Acceptance line, so one state has one name.
- **Verification:** Full suite: 1614 tests, 1 failure, in another session's untracked `test_panel_refresh_sign_in.py`. Checked on demo data: the page matches People; no sideways scroll at 375 px. Dark theme not checked.
- **Follow-ups:** Not committed. `docs/todo.md` and this log were overwritten by a concurrent session after UX-88 was released as `13df075` (pushed, together with `86a3922`): the UX-88 status is restored here, and the review's remaining findings are re-filed as UX-167 to UX-171 (its UX-148 to UX-158 numbers were reused for other tickets).

### AL-20261207-35 · UX-116: one number per label on the Admin dashboard and Deployment
- **Date:** 2026-12-07
- **Who:** Irfan asked Claude to work on UX-116. Claude made the change.
- **Type:** Fix
- **Ticket:** UX-116
- **Why:** Both pages showed "Total employees" with different numbers, and each worked out "Monitoring active" in its own way.
- **What:** The Deployment tile now says "Active employees" (`templates/devices/deployment.html`). New `devices/start.py::latest_pc_statuses`, used by both `analytics/services.py::monitoring_overview` and `devices/views.py::_deployment_rows`. The dashboard's "Monitoring active" count now leaves out deactivated employees, matching its "of N active employees" line. New tests in `devices/tests/test_dashboard_deployment_figures.py`.
- **Decision:** Claude chose the ticket's relabel option for the total: the dashboard keeps "Total employees" (active and deactivated, with the inactive count under it).
- **Verification:** `manage.py test` ran 1460 tests, all OK. The adversarial-tester then added 23 tests in `devices/tests/test_dashboard_deployment_figure_attacks.py` and found no bug against the ticket; all 28 UX-116 tests pass. Only the organization and revoked-PC tests were proven able to fail. Its full run (1503 tests) had one failure in another session's untracked `accounts/tests/test_htmx_sign_in_attacks.py`. The acceptance-verifier passed the totals and labels in the running app on `demo.sqlite3`, where "Monitoring active" could only be 0. Claude then checked above 0 on a throwaway copy of that database (pages rendered by Django's test client, not a browser): both pages read 2, and still 2 after adding a deactivated employee with a collecting PC.
- **Follow-ups:** None ticketed. The backend permission review found no Blocker or Major; its unused import in `devices/views.py` was removed. The UI consistency audit found nothing. Left as they are: `live_employee_rows` picks the latest PC without the tie-break, and the team and CSV figures do not filter out deactivated employees. This entry was first numbered AL-20261207-31, which UX-111 also used.

### AL-20261207-40 · UX-71 reviewed and committed
- **Date:** 2026-12-07
- **Who:** Irfan asked for the reviewers, then a commit. The agents reviewed; Claude committed.
- **Type:** Fix
- **Ticket:** UX-71
- **Why:** Record the review results before the change lands.
- **What:** `backend-permission-reviewer`: no privacy, tenant or role problem; one test depended on uncommitted sign-in code and now checks only that no table data is returned. `ui-ux-auditor` and `ui-consistency-auditor`: no Blocker or P1; added UX-150 to 153 and UX-160 to 163 (all P2). Two tests added for the wrap and cut rules. The "Queued" part of UX-73 is resolved by this change.
- **Decision:** None.
- **Verification:** HEAD plus only the UX-71 files: 1549 tests, OK.
- **Follow-ups:** UX-150, 151, 160 and 162 come from this change and stay open.

### AL-20261207-39 · UX-71: two layout bugs found by the adversarial-tester, fixed
- **Date:** 2026-12-07
- **Who:** Irfan asked for the adversarial-tester. The agent tested; Claude fixed.
- **Type:** Fix
- **Ticket:** UX-71
- **Why:** A long name with no spaces filled the pinned column at 375 px and hid every other column. Long status words and process names still pushed the table past the page at 1440 px.
- **What:** `templates/analytics/organization.html`: the name wraps anywhere; the Monitoring column wraps; the Current window text is cut at 150 px instead of 200 px; the pinned column's divider is a shadow so it moves with the column. New tests `analytics/tests/test_admin_dashboard_ux71_attacks.py` (18).
- **Decision:** None.
- **Verification:** Full backend suite: 1588 tests, OK. Demo app with worst-case text put in the page: table 1075 px in a 1075 px box at 1440 px; name column 130 px at 375 px with 33 and 58 character names, and the last column can be scrolled into view.
- **Follow-ups:** Not committed. Not fixed: the section and the table box are both named "Employees"; scroll position resets on refresh (UX-110); live PC state is limited to 200 employees while the table lists everyone and has no paging (older, from a code read, no ticket yet).

### AL-20261207-38 · UX-71 fixed: the Employees table scroll box (corrects AL-20261207-29; first version of this entry was lost)
- **Date:** 2026-12-07
- **Who:** Irfan asked for the fix. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-71
- **Why:** Part of the Admin dashboard Employees table could not be reached with the keyboard, and rows lost their names when scrolled. AL-20261207-29 closed the ticket as moot, but the table is still on the dashboard.
- **What:** `templates/analytics/organization.html`: the scroll box takes focus, is named by the "Employees" heading, has an id (so focus survives the 30 s refresh), shows a focus outline and has no 340 px cap. The Employee column stays in view. The "Queued" column is removed (the count stays on the Person page). Tests `analytics/tests/test_admin_dashboard_ux71_scroll_box.py` (6). Layout follow-up fixes are in AL-20261207-39, which was done after this.
- **Decision:** Claude chose "Queued" as the column to cut (the developer term named in UX-73). Irfan can reverse it.
- **Verification:** The 6 tests failed before the change and pass after it.
- **Follow-ups:** Not committed.

### AL-20261207-30 · UX-131: solid keyboard focus ring on links and buttons
- **Date:** 2026-12-07
- **Who:** Irfan asked Claude to work on UX-131. Claude made the change.
- **Type:** Fix
- **Ticket:** UX-131
- **Why:** The focus ring on links and buttons was primary at 40% opacity, about 1.9:1 against the background, so a keyboard user could barely see focus. ui-ux-standard §6 needs 3:1.
- **What:** `monitoring-platform/templates/base.html`: the shared `:focus-visible` rule now uses `outline: 3px solid var(--c-primary)` (was `color-mix(... 40%, transparent)`). New `monitoring-platform/common/tests/test_focus_ring.py` checks the rule is solid and not overridden with transparency, and that `--c-primary` reaches 3:1 against `--c-bg` in light and dark themes.
- **Decision:** None.
- **Verification:** `manage.py test` ran 1446 tests, all OK. The new focus-ring tests pass. The coverage gate had no agent or platform files staged, so it had nothing to check. Not yet checked in the browser at 1024 px; the ticket's ratio was worked from the computed outline.
- **Follow-ups:** None. Not committed: the working tree also holds unrelated uncommitted changes (accounts/middleware.py, accounts/permissions.py, screenshots/services.py, workforce/lifecycle.py) that were not touched here.

### AL-20261207-29 · UX-71 closed as moot: the Employees table is removed
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-71 to be closed. Claude updated the ticket.
- **Type:** Docs
- **Ticket:** UX-71
- **Why:** The scroll box UX-71 fixes belongs to the Employees table, which commit `909ee5c` removes from the Admin dashboard. The fix has nothing to act on.
- **What:** `docs/todo.md`: UX-71 ticked as done with a note. No code change. The fix patch in scratch was not applied and is not needed.
- **Decision:** Irfan chose to close UX-71 as moot.
- **Verification:** `git show 909ee5c -- monitoring-platform/templates/analytics/organization.html` shows the Employees table removed. Tests not run, because no code changed.
- **Follow-ups:** None. The docs edits are not committed yet.

### AL-20261207-29 · UX-56 review follow-up: unused dashboard data removed, badge uses one count
- **Date:** 2026-12-07
- **Who:** Irfan asked for the review minors to be fixed. Claude did the work.
- **Type:** Cleanup
- **Ticket:** UX-56
- **Why:** The backend reviewer (agent a042e17c0560fddb0, commit 909ee5c) found data the dashboard computed but did not show, a second query for the same count that could drift, and a tile that described the old rows.
- **What:** `analytics/dashboards.py`: removed the device donut context and `_device_donut`. `analytics/services.py`: `command_center` no longer runs the audit activity feed (the feed is still `recent_activity_feed`). `templates/analytics/organization.html`: the list and the badge read `live.to_connect_count` and `live.unclassified_count`. `templates/analytics/_live.html`: the tile text now names monitoring, connections and categories. New test `analytics/tests/test_attention_badge_exact.py` pins the badge with hand-worked numbers (1, 2, 3, 4) and checks the badge matches the list rows. Existing tests updated: `test_live_and_trends.py` (feed checked through `recent_activity_feed`), `test_admin_dashboard_monitoring_off.py` (new tile wording), `test_admin_dashboard_one_device_figure.py` (unused helper removed).
- **Decision:** Not changed: the Top departments and websites values in `organization_report` are still computed, because that report function is shared. Not changed: the 10-second poll still runs the unclassified and to-connect scans on each request. Caching it needs a decision on how stale the badge may be. Not changed: a PC of a deactivated employee still counts as offline (reviewer item 6, an owner question).
- **Verification:** Full backend `manage.py test`: 1442 tests, OK.

### AL-20261207-28 · UX-56: Needs attention badge counts the rows the list shows
- **Date:** 2026-12-07
- **Who:** Claude, after the adversarial-tester (agent a5045b4431169e3b2) found the badge said "All clear" beside an open row.
- **Type:** Fix
- **Ticket:** UX-56
- **Why:** The badge counted pending PCs, not-signed-in people, offline PCs, PC errors and monitoring off. It did not count the "no connected PC" row or the "need a category" row, so the badge could read "All clear" while the list was open.
- **What:** `monitoring-platform/analytics/services.py` `live_status`: the badge now also adds `to_connect_count` (from `employees_to_connect`) and `unclassified_count`. Tests updated where they encoded the old count: `analytics/tests/test_dashboards.py`, `analytics/tests/test_admin_dashboard_status_bar_attacks.py` (now "2 open"), `analytics/tests/test_admin_dashboard_ux56_attacks.py` (busy organization now "51 open").
- **Decision:** The badge counts rows, as the list does. One person with an offline PC and no connected PC is counted twice (two rows). Whether the badge should count people instead is an owner decision, not made here.
- **Verification:** Full backend `manage.py test`: 1437 tests, OK.

### AL-20261207-27 · UX-56: Admin dashboard restructured to six widgets
- **Date:** 2026-12-07
- **Who:** Irfan confirmed the Admin role question and chose option 1. Claude built the change.
- **Type:** Feature
- **Ticket:** UX-56 (not committed)
- **Why:** The Admin landing page had 14 sections and showed "Needs attention" collapsed below four counts. The Admin could not see what needed them first.
- **What:** `monitoring-platform/templates/analytics/organization.html`: "Needs attention" is open by default under the key numbers, and its Investigate link opens the Employees table on the same page. Monitoring overview and Team performance share a row. Top applications has its own row. The Employees table stays. Device status, Screenshot activity and Departments are removed from the dashboard; their home pages are already in the sidebar (Devices, Screenshots, Departments), so no on-page links were added. Top websites is removed as well, because it has no home page yet. Dead donut CSS removed. New tests: `analytics/tests/test_admin_dashboard_ux56.py`. Existing tests that asserted the removed widgets were updated to assert their absence, with a UX-56 comment on each.
- **Decision:** Option 1 (Irfan): keep the Employees table on the dashboard and drop Top websites so the page has six widgets. The ticket's move of Employees and Top websites was not followed; Top websites needs a home ticket.
- **Verification:** `manage.py test` full suite: 1407 tests, OK.
- **Follow-ups:** (1) Top websites has no home page; open a ticket. (2) UX-71 was closed in AL-20261207-26 because the Employees table was said to be removed. That is no longer true, so UX-71 needs reopening or re-checking. (3) The `report.departments`, `report.websites` and `donut` context values are still computed by the view but unused in the template; remove them in a cleanup. (4) Not committed.

### AL-20261207-28 · UX-71: branch and worktree removed; fix not applied on feature/admin
- **Date:** 2026-12-07
- **Who:** Irfan asked for no new branches or worktrees. Claude did the cleanup.
- **Type:** Cleanup
- **Ticket:** UX-71
- **Why:** AL-20261207-27 used branch `ux-71-scroll-box` and a worktree. Irfan asked that all work stay on the existing branch.
- **What:** Saved the fix as a patch at `C:\Users\saklen\AppData\Local\Temp\claude\s\124364216697\scratchpad\ux71.patch`, plus the new test file beside it. Removed the worktree `D:\ux71-worktree` and deleted branch `ux-71-scroll-box`. The working copy stays on `feature/admin`.
- **Decision:** Irfan chose no new branches. The fix is not applied: `git apply --check` fails on the working copy, because the Employees table it changes is removed there (uncommitted).
- **Verification:** `git worktree list` shows only the main checkout. `git branch --show-current` prints `feature/admin`.
- **Follow-ups:** Choose one: (a) restore the Employees table in the working copy and apply the patch; (b) commit the pending removal first, then rebuild the fix on `feature/admin`; (c) drop UX-71 as moot. The patch is a scratch file and may be cleared on reboot.

### AL-20261207-27 · UX-71 reopened: scroll-box fix built on its own branch
- **Date:** 2026-12-07
- **Who:** Irfan asked to work on UX-71 again. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-71
- **Why:** AL-20261207-26 closed UX-71 because the uncommitted working copy removes the table. The committed table still has the defect, and the removal is not yet committed, so Irfan asked for the fix.
- **What:** Worktree `D:\ux71-worktree` on new branch `ux-71-scroll-box` from HEAD (2538ea5). `monitoring-platform/templates/analytics/organization.html`: the scroll box gets `tabindex="0"`, `role="region"` and an `aria-label`; `.emp-scroll` drops the 340 px cap (`max-height: none`); the Employee column is sticky while scrolling. New test `analytics/tests/test_admin_dashboard_ux71_scroll_box.py` (3 tests). Not done: cutting columns so the table fits at 1440 px (the ticket's last step). Which columns to drop is a product choice.
- **Decision:** None. The fix is not committed. The working copy in `D:\employee-monitoring-system` was not changed by this work.
- **Verification:** `manage.py test analytics`: 348 tests, OK, run in the worktree. Browser check not done.
- **Follow-ups:** Merge conflict risk with the pending dashboard removal in the main working copy: once that removal is committed, the fix is moot and the branch can be dropped. Decide which order.

### AL-20261207-26 · UX-71 closed: the Employees table it describes is removed
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-71 to be closed. Claude checked the code.
- **Type:** Docs
- **Ticket:** UX-71
- **Why:** UX-71 fixes the 340 px scroll box around the Admin dashboard Employees table. The table is no longer on the dashboard, so the fix has nothing to act on.
- **What:** `docs/todo.md`: UX-71 ticked as done with a note. No code change. `git grep` shows `.emp-scroll` in the committed `analytics/organization.html` (HEAD), but the uncommitted working copy removes the Employees table and card; only the unused CSS rule at line 139 remains. That removal is part of the pending UX-49/UX-56 change and is not committed here.
- **Decision:** Irfan chose to close UX-71 rather than fix the table on HEAD.
- **Verification:** Read of `analytics/organization.html` in the working copy: no `<table>` with `emp-scroll` remains. Tests not run, because no code changed.
- **Follow-ups:** Commit the pending dashboard change so HEAD matches. UX-77 says it closes with UX-56 if the sections are removed.

### AL-20261207-25 · UX-102, UX-103, UX-143, UX-144: split into four commits; acceptance check
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to commit the four tickets separately and to run the acceptance check)
- **Type:** Docs | Verification
- **Ticket:** UX-102, UX-103, UX-143, UX-144
- **Why:** The four tickets shared files, so one commit would have mixed them. The owner asked for one commit per ticket.
- **What:** Commits, in dependency order (UX-103 first, because the UX-102 tests import a helper from the UX-103 tests): `5a1c474` UX-103; `538e06d` UX-102; `6f01124` UX-144; `2538ea5` UX-143 (it also carries the UX-146 narrow-screen layout, which shares the template). Each commit was tested on its exact contents, and the commit gate passed for each (1338, 1371, 1376 and 1400 tests). An earlier combined commit was undone before anything was pushed. Nothing is pushed.
- **Decision:** The owner chose separate commits. The order and the UX-146 placement are this session's choice, because of shared files.
- **Verification:** Acceptance check on the demo database as the Contoso and Northwind Admins, and a Northwind Manager. UX-103: passed (6 and 10 people, each organization sees its own). UX-144: passed (same PC reads "PC reported an error" and "Connection failed"). UX-102: passed for the one-PC case; second-PC and Manager-PC cases not seen live (no such data). UX-143: passed at 1024 px, light theme; 375 px, 768 px and dark theme not checked. The demo error on ZARA-LAPTOP was set for the check and cleared afterwards; no reseed.
- **Follow-ups:** UX-147 (the monitoring state on Deployment and the Person page disagree). UX-102 UI review of the populated list. UX-103 UI check. UX-143 layout checks at 375 px and 768 px and dark theme. Second-PC demo data for UX-102, if a live check is wanted. `docs/todo.md`, `docs/action-log.md` and `docs/architecture-and-features.md` still have uncommitted changes, and `organizations/tests/test_admin_never_deleted.py` is untracked.

---

### AL-20261207-24 · UX-146: live check at 375 px, 768 px and 1440 px
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to check UX-146 live)
- **Type:** Verification
- **Ticket:** UX-146
- **Why:** The fix in AL-20261207-23 was only tested in code, so the live layout needed a check.
- **What:** Read-only check of the demo app as the Contoso Admin, on the failed-PC filter with ZARA-LAPTOP in error. The demo error was set for the check and cleared afterwards. The installer link was not clicked.
- **Verification:** At 375 px: no page scroll; each row stacked with its six column labels; the Action text, "Reinstall WinAgent on this PC, or check the PC with IT.", fully inside the screen; the header row hidden; the link reached by Tab with a visible focus ring. At 768 px and 1440 px: the six-column table unchanged, no page scroll. Not checked: dark theme (the browser would not switch theme for the check).
- **Decision:** None.
- **Follow-ups:** None for UX-146. The focus ring's weak contrast is already UX-131.

---

### AL-20261207-23 · UX-146: Deployment rows stack on narrow screens
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to fix UX-146)
- **Type:** Fix
- **Ticket:** UX-146
- **Why:** At 375 px the Action cell, with the reinstall link for a failed PC, sat off-screen inside the table's scroll box.
- **What:** `templates/devices/deployment.html`: a narrow-screen rule (max 640 px) stacks each Deployment row, hides the header row and prints each cell's column name (`data-label`), in the same pattern as the shared data tables. The table no longer forces an 860 px minimum width there. Tests: one new test in `devices/tests/test_error_state_on_both_pages.py` checks the labels and the rule; one existing test updated for the new Monitoring cell markup.
- **Decision:** None. The ticket's fix was used.
- **Verification:** Full backend suite: 1378 tests, OK. Not verified: the live check at 375 px in the browser. Dark theme and 768 px not checked.
- **Follow-ups:** UX-146 live check at 375 px.

---

### AL-20261207-22 · UX-143: "Reinstall WinAgent" on a failed row links to the installer
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to add the install link for UX-143)
- **Type:** Fix
- **Ticket:** UX-143
- **Why:** The failed-row action said "Reinstall WinAgent" with no way to act on it.
- **What:** `templates/devices/deployment.html`: "Reinstall WinAgent" links to `deployment_installer`, the Admin-only installer download that IT pushes. It holds no secret. The Admin cannot install on an employee's PC from this page; IT does. Tests updated for the new link: `devices/tests/test_error_pc_list.py`, `devices/tests/test_error_pc_list_attacks.py` (two tests), `devices/tests/test_error_state_on_both_pages.py`.
- **Decision:** The Admin installer download is the target, not the employee's own install page, because the Admin row is about another person's PC. The owner said "yes, add it" without naming a target; this is the choice made here.
- **Verification:** Full backend suite: 1377 tests, OK. Not verified: the live check of the link in the browser.
- **Follow-ups:** UX-143 live check. Whether the installer download should be audited is not decided and is not covered by the ticket.

---

### AL-20261207-21 · UX-143, UX-144: error PC row and Person page agree; UX-102 and UX-103 tests rerun
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to work on UX-102, UX-103, UX-143 and UX-144)
- **Type:** Fix
- **Ticket:** UX-143, UX-144 (fixed in code), UX-102 and UX-103 (tests pass; not committed)
- **Why:** A PC that reported an error showed "PC online" on the Person page but "Connection failed" on Deployment (UX-144). The failed row said "Fix on the PC" with no error text, under the Monitoring column (UX-143).
- **What:** `devices/services.py` `sync_status` adds `error`, true when the PC has an error code. `templates/analytics/_employee_admin.html` and `_employee_live.html` show "PC reported an error" instead of "PC online" when it is set. `templates/devices/deployment.html`: the Monitoring cell no longer shows the next step for failed rows, and the Action cell shows it. Tests: new `devices/tests/test_error_state_on_both_pages.py` (6 tests). Updated `devices/tests/test_error_pc_list.py`: it asserted the old "Fix on the PC" wording, now it asserts it is gone.
- **Decision:** None. The Person page's "Monitoring on" pill still comes from the policy window, not the PC's monitoring state. That is a separate question and is not changed here.
- **Verification:** devices and analytics tests: 696, OK. Full backend suite: 1377 tests, OK. Not verified: the live browser check of the Person and Deployment pages after the change; the UI review of UX-102 and UX-103. The install link the UX-143 Fix asks for is not added yet.
- **Follow-ups:** UX-143: install link and live check. UX-144: live check. UX-102: the second-PC and Manager-PC cases are covered by `test_error_pc_list.py`, so the test gap the review named is closed. UX-103: UI check. Nothing committed.

---

### AL-20261207-20 · UX-102: error PC count and its list show the same PCs (tests rerun)
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to work on UX-102)
- **Type:** Fix
- **Ticket:** UX-102
- **Why:** The Admin dashboard counted every active PC with an error, but the "Show PCs" list showed only each Employee's latest PC, so the Admin could not find a broken PC.
- **What:** Already in the working tree, not changed in this step: `devices/services.py` `devices_with_errors` is used by `analytics/services.py` (`live_status`, `command_center`) and by `devices/views.py` `_error_rows` for `connection=failed`. `deployment.html` shows a "Person" header and "Fix on the PC" for these rows. Tests: `devices/tests/test_error_pc_list.py` and `test_error_pc_list_attacks.py`.
- **Decision:** None. The ticket's first option was used: Deployment shows every PC in error.
- **Verification:** UX-102 test modules: 33 tests, OK. Full backend suite: 1371 tests, OK. Not verified: UI review of `deployment.html` (required by the UI rules), not run. Not committed.
- **Follow-ups:** UI review of the error list. The full-suite run also includes the untracked UX-103 tests, which are not committed yet.

---

### AL-20261207-19 · UX-55: Admin dashboard repeated buttons removed
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to work on UX-55 and run the review steps)
- **Type:** Fix
- **Ticket:** UX-55 (done); UX-94 (follow-up, wording now out of date); UX-139, UX-140 (new from the UI review)
- **Why:** The Admin dashboard repeated sidebar items as buttons, so the page offered the same doors twice.
- **What:** `monitoring-platform/templates/analytics/organization.html`: removed "Install WinAgent", "Open Employees" (Employees card header), "Manage devices", "Manage teams" and "Open Screenshots (n)". Kept "Add employee" (primary), "Export CSV", "View an employee's monitoring" and the Needs attention "Open Employees" link. Tests: updated `analytics/tests/test_admin_dashboard_no_screenshot_list.py`, `test_admin_dashboard_screenshot_link_attacks.py`, `test_live_and_trends.py`, `test_admin_dashboard_one_device_figure.py`; new `test_admin_dashboard_no_repeat_links.py` and `test_admin_dashboard_ux55_attacks.py`. Also `accounts/tests/test_email_settings.py`: the refused-send test now captures its log, so the test run no longer prints a Brevo warning.
- **Decision:** Owner kept the Needs attention "Open Employees" link (outside the Employees card the ticket names).
- **Verification:** Full backend suite: 1371 tests, OK (`manage.py test`). Adversarial tester: 23 attack tests pass, three deliberate breaks caught and reverted. Acceptance check on the demo database (Admin role): pass, with the browser session already signed in (identity matched by name, not a fresh login). Backend permission review: no blocker; a test gap that my rewrite had dropped was restored (`test_other_organization_screenshots_never_reach_the_figures`). Coverage gate: passed, but measured no lines (template and test changes only). UI/UX review: UX-55 passes; new tickets UX-139 (P2) and UX-140 (P1, not caused by this change). Not verified: the change is not committed yet.
- **Follow-ups:** UX-94 must add links from the Device status card, since "Manage devices" is gone. UX-139, UX-140 (new). The working tree also holds unrelated backend changes (devices/, analytics/services.py, deployment.html) that need their own ticket and commit.

---

### AL-20261207-18 · UX-103 follow-up review: collapsed bar CSS, permission review, UI/UX review
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to run the reviews and report UX-55)
- **Type:** Fix | Docs
- **Ticket:** UX-103, UX-55 (status only), UX-136 to UX-138 (new)
- **Why:** The closed "Needs attention" list was drawn below its bar and covered the "Show employees" link (UX-103 follow-up, found by the acceptance check).
- **What:** Added `.attn-details:not([open]) > :not(summary) { display: none; }` in `templates/analytics/organization.html`. Added `analytics/tests/test_attention_list_collapsed.py` (3 regression tests). Added the UX-103 adversarial tests (`devices/tests/test_ux103_link_counts_tenant.py`, `devices/tests/test_not_connected_attacks.py`, `analytics/tests/test_employees_to_connect_attacks.py`). Reviews: backend-permission-reviewer found no Blocker or Major issues; two Minor findings (connection=failed list scope and per-row person lookups in `devices/views.py`, not fixed). UI/UX review added UX-136 to UX-138 (sticky-bar jump and focus, Needs attention heading, toggle label).
- **Decision:** None. The owner decides whether the connection=failed list should match the other lists (see Minor finding 1).
- **Verification:** Full backend suite: 1345 tests OK (before the later adversarial tests were added; the later run reported 1369 OK). Acceptance re-check on the demo database: all three checks passed (closed bar does not overlap; link clickable when open; count matches list for Northwind and Contoso). UI/UX review checked widths 375, 768 and 1440 in both themes where noted in its report.
- **UX-55 status:** not done. The working tree removes the header links it lists ("Install WinAgent", "Open Employees", "Manage devices", "Manage teams", "Open Screenshots") and keeps "Add employee" and "View an employee's monitoring". Not committed. The running demo server on 8765 still serves the old render, so the change is not yet seen live. No test covers the removals; the ticket stays open until the change is committed and checked.
- **Follow-ups:** UX-136, UX-137, UX-138 (new). Owner decision needed on connection=failed scope.

### AL-20261207-19 · Review follow-up: one lookup for the Connection failed list
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to fix both Minor review findings)
- **Type:** Fix
- **Ticket:** none (follows the backend-permission-reviewer findings on the UX-103 work)
- **Why:** `_error_rows` in `devices/views.py` ran one `get_person` lookup per non-Employee or inactive row.
- **What:** Loads the set of people the Admin may open once (`people_for`) and checks membership, so the query count stays flat. Added `test_more_broken_manager_pcs_do_not_add_queries` in `devices/tests/test_error_pc_list_attacks.py`; it failed before the change (26 queries against 12) and passes after.
- **Decision:** The scope finding is not changed. The "Connection failed" list shows PCs of every owner, not only active Employees. Existing tests and the dashboard count (`devices_with_errors`) both count all owners on purpose, so narrowing the list alone would make the count and the list disagree. Narrowing both is a product decision for the owner.
- **Verification:** Full backend suite: 1371 tests OK.
- **Follow-ups:** Owner decision on whether the error count and the failed list should include only active Employees.
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-102. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-102
- **Why:** The dashboard counted every active PC with an error, but the Deployment "Connection failed" list showed only each active Employee's latest PC, so a broken PC could be counted and never shown.
- **What:** One definition, `devices.services.devices_with_errors`, used by both dashboard counts and the Deployment list. With "Connection failed" selected, Deployment shows one row per PC in error, whoever owns it. A name links to the monitoring page for an active Employee, to the People page for others, and is plain text when there is none; those rows offer no "Start monitoring". Other filters are unchanged. Tests: `devices/tests/test_error_pc_list.py`.
- **Decision:** Followed the ticket's preferred option (show every broken PC).
- **Wording fixes after testing:** a PC in error now says "Fix on the PC" instead of "No action needed"; the text no longer calls its owner an employee; the error list's column is "Person" and its empty state talks about PCs. Removed a line that had no effect. Attack tests: `devices/tests/test_error_pc_list_attacks.py`.
- **Verification:** Full backend suite: 1319 tests, OK, before the wording fixes. **Not yet run after them** (the shell was unavailable). Not checked in the browser.
- **Follow-ups:** The summary cards still count each active Employee's latest PC only.

### AL-20261207-16 · UX-103: "Show employees" opens the same people as the count
- **Date:** 2026-12-07
- **Who:** Claude (asked by the owner to work on UX-103)
- **Type:** Fix
- **Ticket:** UX-103
- **Why:** The Admin dashboard counted active employees with no PC seen recently, but its link opened Deployment with `install=waiting`, which lists only people with no PC registered at all. Offline PCs were counted and not shown.
- **What:** Added one definition, `devices.services.connected_now_user_ids` (active PC seen within `DEVICE_ONLINE_SECONDS`), used by both the dashboard count (`analytics.services.employees_to_connect`) and the Deployment list. Added the Deployment connection filter "Not connected now" (`connection=not_connected`) in `devices/views.py`, and pointed the dashboard link at it (`templates/analytics/organization.html`). Other stage filters are unchanged. New tests: `devices/tests/test_not_connected_filter.py` (link target, list equals count, other orgs/inactive/recent PCs excluded, old-plus-new PC counts as connected, search and stage filters still work, manager denied).
- **Decision:** None. The fix follows the ticket's first option (the link opens a filter that means the same as the count).
- **Verification:** Full backend suite: 1250 tests OK (`manage.py test`). Not checked in the browser against the demo database; the acceptance run for UX-54 should be repeated.
- **Follow-ups:** none new.

---

### AL-20261207-15 · UX-106 closed as not applicable
- **Date:** 2026-12-07
- **Who:** Owner decided; Claude updated the backlog.
- **Type:** Decision
- **Ticket:** UX-106.
- **Why:** The ticket describes a state the product does not let anyone save.
- **What:** Ticked UX-106 in `docs/todo.md` with a note. No code changed.
- **Decision:** Owner: close UX-106 as not applicable.

### AL-20261207-14 · UX ticket statuses checked against the code
- **Date:** 2026-12-07
- **Who:** User asked to verify which UX tickets are done; Claude checked.
- **Type:** Docs
- **Ticket:** UX-8, UX-29, UX-30, UX-69.
- **Why:** Ticks in `docs/todo.md` did not all match the code.
- **What:** Ticked UX-69 and UX-29. Reopened UX-8 (exclusions page not fixed). Added a status note to UX-30. Checked by reading templates, URLs and scripts; no screens were opened for this check and no tests were run.
- **Decision:** None. UX-9, UX-46 and UX-47 stay ticked because their leftovers are tracked by UX-98, UX-97 and UX-124.

### AL-20261207-13 · UX-95: ask before removing a screenshot exclusion
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-95. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-95
- **Why:** One mis-click on "Remove" turned screenshots back on for a person or team, silently.
- **What:** `templates/screenshots/exclusions.html`: the remove form uses the shared confirm dialog (`data-confirm`), names the team or person, and says what changes (screenshots can be taken from the next capture, if they are turned on and no other exclusion applies; images taken meanwhile are kept). New tests in `screenshots/tests/test_exclusion_remove_confirm.py`.
- **Fixes found by testing:** the dialog promised "You can add the exclusion back" for people the add form refuses (no longer an Employee here); they now get a sentence saying it cannot be added back. Older bug: two overlapping removals wrote two `screenshot_exclusion.removed` entries; `remove_exclusion` now records only when a row was deleted. Tests: `screenshots/tests/test_exclusion_remove_attacks.py`; full backend suite 1243 tests, OK.
- **Decision:** None.
- **Verification:** `manage.py test screenshots`: 121 tests, OK. Acceptance run on the demo database (2026-12-07): dialog, focus, Cancel, Escape, removal, toast, one audit entry, light and dark all passed; 375 px and the "no longer an Employee" wording were not checked in the browser.
- **Follow-ups:** UX-96 (row buttons need the row name), X7 (the add form still uses `form.as_p`).

### AL-20261207-12 · Reviews of UX-53 and UX-104, two test fixes
- **Date:** 2026-12-07
- **Who:** Irfan asked for it. Claude did the work.
- **Type:** Investigation
- **Ticket:** UX-53, UX-104
- **Why:** Both changes needed their reviews before being committed.
- **What:** backend-permission-reviewer: no Blocker or Major finding. ui-ux-auditor: both work in the running app; added UX-131 to UX-134. Fixed two time-of-day dependent assertions in `test_admin_dashboard_settings_line.py` and added tests for the row order and the tile in `test_admin_dashboard_monitoring_off.py`.
- **Decision:** None.
- **Verification:** `manage.py test analytics`: 312 tests, OK.
- **Follow-ups:** Open question for the owner: the server stores events from a PC that still has an old policy after monitoring is turned off (no `enabled` check in `monitoring/ingestion.py`), while the dashboard says nothing is being collected. Not ticketed.

### AL-20261207-11 · UX-104: "Needs attention" says when monitoring is off (replaces the screenshot-setup warning)
- **Date:** 2026-12-07
- **Who:** Irfan approved the swap. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-104
- **Why:** With monitoring off, the dashboard could say "All clear". The screenshot-setup warning logged earlier today ("warn when screenshots are on but not set up") was a mistake: the settings form and `update_policy` both refuse to save that state, so an Admin cannot reach it.
- **What:** `analytics/services.py` `live_status`: removed `screenshots_not_configured`; added `monitoring_off` (a saved policy with monitoring disabled; read only), counted in `attention_count`. `organization.html`: the screenshot row is replaced by a monitoring-off row, first in the list, linking to Monitoring settings. `_live.html` subtitle: "Approvals, devices, sign-ins and settings". `test_admin_dashboard_screenshot_setup.py` removed; `test_admin_dashboard_monitoring_off.py` added.
- **Decision:** Irfan approved swapping the two items.
- **Verification:** `manage.py test analytics`: 310 tests, OK. Not checked in the browser; no adversarial-tester or reviewer run for this item.
- **Follow-ups:** UX-106 mentions a "Finish setup" link that no longer exists.

### AL-20261207-10 · Needs attention: warn when screenshots are on but not set up
- **Date:** 2026-12-07
- **Who:** Irfan approved it. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-53 follow-up
- **Why:** The settings card removed by UX-53 was the only place the dashboard showed "Not configured" for screenshots. With screenshots on but incomplete nothing is captured, and the Admin had no warning.
- **What:** `analytics/services.py` `live_status`: new `screenshots_not_configured` flag (policy enabled and not configured; read only), counted in `attention_count`. `organization.html`: a "Needs attention" row linking to Screenshot settings. `_live.html`: tile subtitle now "Approvals, devices, sign-ins and setup". Tests in `analytics/tests/test_admin_dashboard_screenshot_setup.py`.
- **Decision:** Irfan approved adding the item.
- **Verification:** `manage.py test analytics`: 309 tests, OK. Not checked in the browser; no adversarial-tester or reviewer run for this item.
- **Follow-ups:** None.

### AL-20261207-09 · UX-54: remove the "System status" bar from the Admin dashboard
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-54. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-54
- **Why:** The bar supported no decision, its warning repeated the Needs attention list, and its counts linked nowhere (ui-ux-standard §0.1).
- **What:** Removed the section and its `.status-bar` styles from `templates/analytics/organization.html`. Removed the now-unused `starts_requested` and `starts_confirmed` counts from `command_center` in `analytics/services.py`. New test `analytics/tests/test_admin_dashboard_no_status_bar.py` checks the bar is gone and that a device error is still reported in Needs attention.
- **Fix found by testing:** with the bar gone, a device error alone left the closed Needs attention summary saying "All clear", because the attention count left errors out. `live_status` now adds active PCs with an error to `attention_count`, and the tile caption reads "Approvals, devices, sign-ins and settings". A PC that is both offline and in error counts twice. The rest of the count/list mismatch stays in UX-58. Tests: `analytics/tests/test_admin_dashboard_status_bar_attacks.py`; full backend suite 1209 tests, OK.
- **Decision:** None.
- **Verification:** `manage.py test analytics devices accounts organizations`: 813 tests, OK. Acceptance run on the demo database (2026-12-07): the bar is gone and offline devices keep the summary off "All clear"; a device error and 375 px were not checked in the browser.
- **Follow-ups:** None.

### AL-20261207-08 · UX-53: replace the settings card on the Admin dashboard with one line
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-53. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-53
- **Why:** Eight read-only tiles and two buttons repeated the Monitoring settings and Screenshot settings pages, which are already in the sidebar, and supported no decision.
- **What:** `templates/analytics/organization.html`: the "Monitoring settings in effect" card and its CSS are replaced by one link to Monitoring settings, "Monitoring: On, <days> <start>–<end> (<policy time zone>)" or "Monitoring: Off". The zone shown is the policy's own zone, which is what the hours are in (the old card labelled them with the display zone). Removed the unused `shot_policy` query from `analytics/dashboards.py`. New tests in `analytics/tests/test_admin_dashboard_settings_line.py`; the old intervals test in `test_live_and_trends.py` now checks the values are on the settings page, not the dashboard.
- **Decision:** None.
- **Verification:** `manage.py test analytics`: 273 tests; 272 passed. The one error is in `test_admin_dashboard_no_status_bar.py`, an unfinished UX-54 test from another session. Not checked in the browser; reviewers not run.
- **Follow-ups:** The dashboard no longer shows whether screenshots are on (it is on Screenshot settings).

### AL-20261207-07 · UX-51: remove the "Live activity" and "Recent events" cards from the Admin dashboard
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-51. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-51
- **Why:** Both cards were event feeds on the landing page. "Recent events" repeated the Audit logs page its link opened, and a list of past events supports no decision (ui-ux-standard §0).
- **What:** Removed both cards, their CSS (`.act-*`, `.ra-*`, `.row-three`) and the "Recent events" section from `templates/analytics/organization.html`. The row with Top applications and Team performance is now two columns. In `analytics/dashboards.py` removed the pager plumbing (`activity_query`, the `page` argument, the `urlencode` import). In `analytics/tests/test_live_and_trends.py` replaced the two page tests for the pager and the 15-second refresh with one test that the page has no feeds even when events exist. The services `live_activity` and `recent_activity_feed` stay (they have their own tests); the dashboard still builds the feed data on each request.
- **Decision:** None.
- **Verification:** `manage.py test analytics`: 255 tests, OK. Not checked in the browser (both themes, 375 px). The reviewers and the acceptance-verifier have not run for UX-51.
- **Follow-ups:** The unused feed queries on the Admin dashboard can be removed once the services have no other caller. Not ticketed yet.

### AL-20261207-06 · UX-52: remove the "Recent screenshots" card from the Admin dashboard
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-52. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-52
- **Why:** The card was a second, unfiltered screenshot list on the landing page, with employee names and capture times that the Screenshots page already lists with filters (ui-ux-standard §0, one home per object).
- **What:** Removed the card from `templates/analytics/organization.html`. Recent events now sits alone in its row (the `row-two` class is gone). The "Screenshot activity" link now reads "Open Screenshots (n)" and opens the Screenshots list for the selected date range. Removed the unused recent-screenshots query and `RECENT_SCREENSHOT_LIMIT` from `analytics/services.py`. New tests in `analytics/tests/test_admin_dashboard_no_screenshot_list.py`: no card, no link to a single screenshot, the range link, and the count ignores other organizations.
- **Decision:** None.
- **Verification:** `manage.py test analytics`: 243 tests, OK. Not checked in the browser (both themes, 375 px), and the reviewers and acceptance-verifier have not run.
- **Follow-ups:** None.

### AL-20261207-05 · UX-50: one device figure on the Admin dashboard
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-50. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-50
- **Why:** "Device status" and "Device connections" showed the same PCs twice, so the Admin could not tell if they matched (ui-ux-standard §0.1, §0.3).
- **What:** Kept "Device status" (it includes pending approval and links to Manage devices). Removed the "Device connections" card from `templates/analytics/organization.html`; the section is now "Screenshots" with one card. Removed the unused `drawDonut` code and its call from `static/js/app.js`. `analytics/tests/test_live_and_trends.py`: the dashboard test no longer expects "Device connections"; new test checks only "Device status" remains.
- **Decision:** I chose which figure to keep (the top one, which has the pending count and the Deployment link). Say if you prefer the other.
- **Verification:** `manage.py test analytics accounts organizations`: 520 tests, OK. Not checked in the browser.
- **Follow-ups:** None.

### AL-20261207-04 · UX-61: no delete of screenshots from the web (decision B)
- **Date:** 2026-12-07
- **Who:** Irfan decided and asked for it. Claude did the work.
- **Type:** Feature
- **Ticket:** UX-61 (UX-81 merged into it)
- **Why:** A screenshot is the most sensitive record and had a Delete button behind the browser `confirm()` box, with no written lifecycle class. The owner chose option B.
- **What:** Removed the `screenshot_delete` view, its URL, the `delete_screenshot` and `can_delete` service functions, and the Delete form on `templates/screenshots/detail.html`. The retention command (`cleanup_screenshots`, `delete_expired`) is unchanged and still removes expired screenshots and writes `screenshot.retention_deleted`. Old `screenshot.deleted` audit entries stay readable. Tests: `DeleteScreenshotTests` in `screenshots/tests/test_pages.py` replaced by `NoDeleteScreenshotTests` (no route, no role can delete by any method, no delete text on the detail page).
- **Decision:** Irfan: option B, 2026-12-07.
- **Verification:** `manage.py test screenshots` 96 tests OK. Not yet run: adversarial-tester, acceptance-verifier, browser check.
- **Follow-ups:** UX-82 (inline styles on the same pages).

### AL-20261207-03 · UX-41: CSV export for the audit log, Status column and filter removed
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-41. Claude did the work.
- **Type:** Feature
- **Ticket:** UX-41
- **Why:** The owner chose option B (CSV for Admin and Super Admin). The audit page had no export, so an auditor could not take the record out of the product, and the future purge (UX-30, DEC-19) needs one. The Status column and filter showed "Recorded" for most rows and filtered almost nothing.
- **What:** `audit/views.py`: new `audit_log_export` (Admin and Super Admin only) writes the rows the page would list, with the same search, filters and dates, all pages included. Dates shown in the display zone. Values starting with `= + - @` are prefixed with `'` so a spreadsheet shows them as text. Each download writes `audit_log.exported` with the row count only. Removed the Status filter and column (`STATUS_BY_ACTION` and helpers). `audit/urls.py`: route `audit/export.csv`. `templates/audit/log_list.html`: Export CSV button beside the total (hidden when the dates are invalid); Status removed; organization filter index updated. `.claude/rules/audit-sensitive-actions.md`: CSV download added to the always-audited list.
- **Decision:** Owner chose option B on 2026-12-06 (recorded in the ticket). The export format is CSV, as the ticket says. Retention (DEC-19) is not touched.
- **Verification:** `manage.py test` for audit, accounts, organizations, analytics: 552 tests, OK. Coverage of `audit/views.py` and `audit/urls.py`: branch coverage 99%; the one uncovered line (64, `AuditLog.objects.none()` for other roles) is unchanged code and is unreachable through the views. Not yet checked in the browser.
- **Follow-ups:** The export holds all matching rows in memory; fine for the POC, stream it when logs grow. The Super Admin export has an Organization column; its Organization filter applies to the export too.

### AL-20261207-02 · UX-49: remove the duplicate "Monitoring status" section from the Admin dashboard
- **Date:** 2026-12-07
- **Who:** Irfan asked for UX-49. Claude did the work.
- **Type:** Fix
- **Ticket:** UX-49
- **Why:** The Admin dashboard showed the same people and teams twice: the Employees table already has the monitoring state, and Team performance already has the monitored count. The Admin had to check that the two agreed (ui-ux-standard §0, one home per object).
- **What:** Removed the "Monitoring status" section (Employees and Teams tables) and its `.ms-*` CSS from `monitoring-platform/templates/analytics/organization.html`. Removed the now-unused `overview` key from the context in `monitoring-platform/analytics/dashboards.py` (the team counts still come from `monitoring_overview`). Updated `test_page_shows_labels_and_flags_without_other_organizations` in `monitoring-platform/analytics/tests/test_dashboards.py` to check the section is gone and that the Employees table and Team performance counts (`1 / 2`, `0 / 1`) still show. The "None monitored" flag from the removed Teams table is gone; Team performance shows `0 / n` instead.
- **Decision:** None.
- **Verification:** `manage.py test analytics`: 220 tests, OK. The adversarial-tester added `analytics/tests/test_admin_dashboard_single_status.py` (9 tests, no bugs found; the tests failed when a duplicate section was put back). The acceptance-verifier checked every Acceptance line in the running app on the demo database as Admin, Manager and Employee: all passed. The backend-permission-reviewer found no Blocker or Major issue.
- **Follow-ups:** The UI auditors added UX-71 to UX-77 for the rest of the Admin dashboard (the consistency auditor's three were renumbered from 71–73 to 75–77 because both auditors used the same IDs). The "Export CSV" link on the Employees card still exports the monitoring status.

### AL-20261207-01 · UX-38 verified: no Delete for Admin accounts (decision B already in place)
- **Date:** 2026-12-07
- **Who:** Irfan asked for it. Claude checked the code.
- **Type:** Decision
- **Ticket:** UX-38
- **Why:** The owner chose option B (remove Delete, keep Deactivate only). The ticket text still described the old Delete button, so it had to be checked against the code before anyone built anything.
- **What:** No code change. The Admins list (`templates/organizations/admin_list.html`) has no row actions and no Delete. The only Admin actions (Deactivate, Edit, Resend invitation) are on the organization page (`templates/organizations/detail.html`). The delete route was removed earlier (commit `5fa700b`). `organizations/tests/test_admin_actions.py::test_there_is_no_delete_route_for_an_admin` checks that the route is gone.
- **Decision:** Irfan chose option B on 2026-12-07.
- **Verification:** `manage.py test organizations` passes (87 tests). New file `organizations/tests/test_admin_never_deleted.py` (13 tests, written by `adversarial-tester`); two protected lines were broken by hand and the tests failed as expected, then restored. `acceptance-verifier` passed all four lines in the demo app (port 8765). `backend-permission-reviewer`: no Blocker or Major; its weak-assertion notes were fixed.
- **Follow-ups:** UX-38 is ticked as done. The Admins list has no row actions at all, which UX-31 covers.

### AL-20261206-24 · Settings split: clean production `settings.py`, everything local in `settings_local.py`
- **Date:** 2026-12-06
- **Who:** Irfan asked for it. Claude did the work.
- **Type:** Cleanup
- **Ticket:** none
- **Why:** `settings.py` mixed production and development with `if`, loops and helper functions (dev-mode sniffing, `.env` reading, Render variables). It should be a clean production base. `settings_local.py` was an untracked copy of it.
- **What:**
  - `config/settings.py`: plain values only, no `if`, loops or functions. `DEBUG=False`, `ALLOWED_HOSTS=[]`, `CSRF_TRUSTED_ORIGINS=[]`, `SITE_URL`, `AGENT_BASE_URL`, `AGENT_CA_BUNDLE` empty, HTTPS and secure cookies on, S3 storage, SMTP mail, PostgreSQL from `DB_*` variables. Secrets are read from the environment.
  - `config/settings_local.py`: starts from `settings.py` and sets debug on, `ALLOWED_HOSTS=["*"]`, ngrok origins trusted, SQLite (or PostgreSQL with `DB_ENGINE=postgres`), local screenshot disk storage, no HTTPS redirect, Brevo or SMTP mail, and the fast hasher and fake storage for `manage.py test`. It reads `.env`.
  - `manage.py` uses `config.settings_local`. `wsgi.py` and `asgi.py` stay on `config.settings`. `scripts/run_https.ps1` sets `DJANGO_SETTINGS_MODULE=config.settings_local`.
  - Removed: `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`, `RENDER_EXTERNAL_*`, and the "local runserver means dev mode" check. `.env.example`, README, scripts and `seed_demo` text updated. For ngrok, only `SITE_URL` in `.env` is needed now.
  - Tests: `common/tests/test_settings_files.py` (a guard that `settings.py` has no logic, and both files' values); the old settings tests in `accounts/tests` were replaced.
- **Decision:** Irfan: production values stay empty until needed.
- **Verification:** Full backend suite passes (1045). `manage.py check` on the local settings is clean. `check --deploy` on `settings.py` loads and warns only that `ALLOWED_HOSTS` is empty (expected) and about HSTS options.
- **Follow-ups:** The Render deployment will not work until `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SITE_URL`, `AGENT_BASE_URL`, the database and the mail method (Render Free blocks SMTP) are set in `settings.py`. The README says so. The mail method for production is an open decision.

### AL-20261206-23 · Decision: what needs the Super Admin (UX-27, UX-35)
- **Date:** 2026-12-06
- **Who:** Claude, because the owner said "Decide UX-27 and 35".
- **Type:** Decision
- **Ticket:** UX-27, UX-35.
- **Why:** The dashboard and the organization page showed counts that supported no decision.
- **What:** One rule, `organizations.services.attention_reasons`, now drives both pages. The dashboard "Needs attention" table (`analytics/services.py`) uses it. The organization page replaced its two figure tiles with a health line: the reasons, or "All clear", plus one plain summary line of people and PCs online. Deactivated organizations show a note, not alarms. Tests in `organizations/tests/test_ui_standard.py`. Suite: 1045 pass.
- **Decision:** The Super Admin decides on four exceptions: no active Admin, an invitation unanswered for 3 days or more, people but no PC connected, and PCs connected but none online. The 3-day limit is a default, not an approved value. The owner can change the list or the limit.

### AL-20261206-22 · Small UX tickets: sign-in errors, busy state, touch targets, one profile entry
- **Date:** 2026-12-06
- **Who:** Claude, on the owner's "Clear small tickets".
- **Type:** Fix
- **Ticket:** UX-19, 22, 37, 46. UX-4 and UX-5 stay open on purpose.
- **Why:** The last small breaks on shared screens: sign-in errors a screen reader missed, a busy state only on sign-in, targets under 44 px on phones, two doors to one profile page.
- **What:** Sign-in message is "The email or password is not right. Check both and try again." Failed forms mark bad fields (`aria-invalid`, `aria-describedby`) and focus the first one (`static/js/app.js`). One shared busy state (`data-busy-text`) and one copy-button handler in `app.js`; the page scripts on sign-in, activation and deployment are removed. At 375 px, buttons, inputs, selects, breadcrumb and help links, the brand link and the account menu are at least 44 px. The sidebar footer is plain identity text; the account menu is the one entry to the profile. Checked in the browser pane (sign-in failure). Four tests added; suite: 1040 pass.
- **Decision:** UX-4 (page-local CSS copies) and UX-5 (inline styles and hex colours) remain. Their pages are Admin and Manager screens (analytics, rules), so they move with those personas.

### AL-20261206-21 · Super Admin cosmetic leftovers cleared
- **Date:** 2026-12-06
- **Who:** Claude, on the owner's "Yes, clear them".
- **Type:** Fix
- **Ticket:** UX-16, 42, 43, 47, 48.
- **Why:** The live audit (AL-20261206-20) found the last small breaks on the Super Admin pages.
- **What:** Audit Description shows "User #26", not a model path. Empty audit and Admins lists show only the empty block, with no header row above it. Breadcrumbs stop before the current page (profile, change password, organizations, new organization, organization page, Admins, new and edit Admin). The dead top-bar crumb paragraph is removed. The organization page "updated" time uses the audit log format. Tests added in `organizations/tests/test_ui_standard.py`. Suite: 1036 pass.
- **Decision:** None. UX-4, 5, 19, 22, 27, 29, 30, 35, 37, 41 and 46 stay open (see AL-20261206-20).

### AL-20261206-20 · Super Admin screens rebuilt to the UI standard (structure first)
- **Date:** 2026-12-06
- **Who:** Claude, on the owner's approval of the structure-first order and of the recommendations for UX-27 and UX-38.
- **Type:** Feature
- **Ticket:** UX-6 to 10, 17, 18, 20, 21, 23, 25, 26, 28, 31 to 34, 36, 38, 39, 40, 44, 45 (ticked); UX-30 partly.
- **Why:** The Super Admin pages repeated data across pages, had a deletable audit log and mixed wording. The owner wants this persona finished before the next.
- **What:** Dashboard is now "Needs attention" with three linked tiles. Admins are managed under their organization, and no hard delete exists. The audit page has no delete route or control, no summary cards, no IP column, readable action names and an Organization filter. `audit/admin.py` refuses delete for everyone. New organization opens its page. Sign-in wording, theme icon on signed-out pages, `role="alert"` on form errors, show/hide on password change, dialog titles and a Tab trap, 44 px touch targets at 375 px, a solid primary button for contrast. Tests: `audit/tests/test_audit_delete.py` rewritten for "no delete", `organizations/tests/test_ui_wording_and_a11y.py` added. Full suite: 1033 tests pass.
- **Review:** `ui-ia-auditor`, `ui-consistency-auditor` and `ui-ux-auditor` (live, 1440/768/375 px). New tickets UX-39 to UX-48.
- **Decision:** Audit entries have no UI delete (AL-20261206-19). The retention period and the purge command wait for DEC-19. `delete_entries` stays unused until then.
- **Still open:** UX-4, 5, 16, 19, 22 (rest), 27 and 35 (tiles, owner decision), 29, 30 (purge), 37, 41 (export, 🔒), 42, 43, 46, 47, 48. Not checked live: 403/404 pages, non-clear "Needs attention", other roles.

### AL-20261206-19 · Audit-log decision (no UI delete) and information-architecture checks
- **Date:** 2026-12-06
- **Who:** Irfan (asked Claude to choose). Claude (decided and did the work).
- **Type:** Decision
- **Ticket:** UX-30, DEC-19 (new), SA10 (obsolete once UX-30 is built)
- **Why:** the owner questioned UI deletion of audit entries and asked for rules that catch product-level problems, not only visual ones.
- **What:** chose option B for audit logs: no UI deletion; a system-run purge after a retention period, export first, `AuditDeletion` written on every purge. Updated `.claude/rules/audit-sensitive-actions.md` (the old exception is now transitional), architecture §3.4 text, §9.1 and §9.3 (DEC-19), and tickets UX-30, SA10, DEC-19. Extended `ui-ux-standard.md` with screen archetypes (§0.1), navigation and role landing (§0.2), numbers and record lifecycle (§0.3), density (§0.4) and a required redundancy matrix in plans (§0.5). Added skill `ui-information-architecture` and agent `ui-ia-auditor`. Linked them from `ui-ux-review`, `ui-page-build`, `ui-ux-auditor`, `feature-workflow`, `CLAUDE.md` and `How We Work Here.html`.
- **Decision:** option B, because A (never delete) leaves no way to meet storage and privacy limits, and C keeps a delete button on a record. The retention period is not chosen: it is DEC-19, open.
- **Verification:** documents only. The current code still has the Super Admin delete until UX-30 is built. The new agent was not run before this entry.
- **Follow-ups:** DEC-19 for the owner; UX-30 build; run `ui-ia-auditor` for the Super Admin; then the P2 UX fixes.

### AL-20261206-18 · UI standard extended to catch product-level problems
- **Date:** 2026-12-06
- **Who:** Irfan (asked, after reviewing the Super Admin dashboard and audit log). Claude (did the work).
- **Type:** Docs
- **Ticket:** UX-26 to UX-30 (new)
- **Why:** both audits passed pages that repeat other pages, show figures that support no decision, and let a log be deleted. The rules checked how a screen looks and works, not whether it should exist in that form.
- **What:** added section 0 "Purpose and information architecture" to `.claude/rules/ui-ux-standard.md`, section 0b to the `ui-ux-review` skill, job and decision lines to `ui-page-build` step 1, and product-level checks to both audit agents. Wrote UX-26 to UX-30 in `docs/todo.md` from the owner's review. The planned P2 fixes were not started.
- **Decision:** none. UX-30 asks the product owner to reconsider the approved audit-delete exception. The rule `audit-sensitive-actions` was not changed.
- **Verification:** documents only. The new checks were not run by an agent yet.
- **Follow-ups:** decide UX-27 and UX-30; run both auditors again; then the P2 fixes.

### AL-20261206-17 · Re-audit of the P1 fixes
- **Date:** 2026-12-06
- **Who:** Irfan (asked). `ui-ux-auditor` (audited). Claude (fixed the rest).
- **Type:** Investigation
- **Ticket:** UX-1, 2, 3, 11, 12, 13, 15 verified; UX-14, UX-24 fixed after; new UX-24, UX-25
- **Why:** to check the fixes in AL-20261206-16 in the running app.
- **What:** the auditor passed UX-1, 2, 3, 11 (all text 4.5:1 or more in both themes), 12, 13, 15. UX-14 failed only on the Admins list: its table had no `<thead>`, so the header row stayed on phones. Claude moved the header of `includes/_list_head.html` into `<thead>` and gave empty headers a hidden "Actions" label. UX-25 (the primary gradient button is 4.47:1 at its light end) stays open.
- **Decision:** none.
- **Verification:** backend suite pass; new test for the shared list header. The Admins list at 375 px was not looked at again after the last change.
- **Follow-ups:** UX-25, UX-8 (rest), the P2 tickets.

### AL-20261206-16 · Fixed the P1 UI/UX findings on the Super Admin screens
- **Date:** 2026-12-06
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Fix
- **Ticket:** UX-1, UX-2, UX-3, UX-12, UX-13, UX-15 done. UX-11, UX-14 partly done.
- **Why:** the first audit (AL-20261206-15) found contrast, keyboard and mobile problems and one dangerous bug: a confirmed row Delete on the audit log lost which row it was for.
- **What:** `templates/base.html` (skip link, danger and success text tokens, role pill, solid chip and danger button colours, sort links, 375 px column labels, no inner scroll box on stacked tables); `static/js/shell.js` (drawer focus, Tab loop, Escape, "Close menu"); `static/js/app.js` (confirm dialog passes the pressed button); `scope="col"` on all column headers; page-level focus overrides removed; `organizations/views.py` and `organizations/list.html`, `detail.html` (deactivate dialog names the organization and counts); new tests `organizations/tests/test_ui_standard.py`.
- **Decision:** none. The audit-log Delete fix is client-side. No server rule changed.
- **Verification:** full backend suite 1029 pass. In the running demo app as Super Admin: dialog text, Active pill 4.84:1, drawer focus and Tab loop, 375 px labels, and the audit Delete submit carrying `single=<id>` (submit blocked, nothing deleted). Not verified: dark-theme "Resend invitation" and the Admins list header at 375 px (browser pane hidden, transitions did not finish); no automated JS test exists for the drawer and the confirm fix.
- **Follow-ups:** re-run `ui-ux-auditor` for UX-11 and UX-14; P2 tickets UX-4 to UX-10 and UX-16 to UX-23.

### AL-20261206-15 · First UI/UX audit of the Super Admin screens
- **Date:** 2026-12-06
- **Who:** Irfan (asked, gave the local test sign-in). Claude and the two audit agents (did the work).
- **Type:** Investigation
- **Ticket:** UX-1 to UX-23 (new)
- **Why:** to find what makes the Super Admin screens look unfinished, using the new UI standard.
- **What:** `ui-consistency-auditor` scanned all templates and wrote UX-1 to UX-10. `ui-ux-auditor` used the running app (demo database, port 8765, 1440/768/375 px, light and dark, keyboard) and wrote UX-11 to UX-23. It confirmed UX-1, 6, 9, 10 and part of UX-7. UX-2 was not confirmed and needs a manual check. UX-3, 4, 5, 8 were not checked live. P1 items: contrast, skip link, mobile drawer focus, 375 px table labels, deactivate-organization dialog.
- **Decision:** none. No code was changed.
- **Verification:** the audit agents' reports. Not checked: success toasts, busy states, server-side form errors, empty states, other roles, dark theme at 768 and 375 px.
- **Follow-ups:** fix the P1 UX tickets; check UX-2 by hand; run the auditors for Admin, Manager and Employee roles.

### AL-20261206-14 · UI audit agents added
- **Date:** 2026-12-06
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Docs
- **Ticket:** none (supports X12)
- **Why:** the UI standard (AL-20261206-13) needs a way to find problems on real screens and keep them in the backlog, not in chat.
- **What:** added agents `.claude/agents/ui-ux-auditor.md` (live app, demo data) and `.claude/agents/ui-consistency-auditor.md` (code scan). Both add `UX-n` tickets only to the new section "UI/UX audit findings" in `docs/todo.md` (section 9), and skip problems already tracked. Added the `UX` prefix to the ID list. Updated `feature-workflow` step 7, `CLAUDE.md` and `How We Work Here.html` (new section, two phrases, Review stop).
- **Decision:** the auditors may edit one section of `docs/todo.md`. This is a change from "only adversarial-tester edits files". Irfan asked for it.
- **Verification:** documents only. The agents were not run. Not verified.
- **Follow-ups:** run both agents once on the Super Admin screens.

### AL-20261206-13 · UI/UX rules and skills added
- **Date:** 2026-12-06
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Docs
- **Ticket:** none (supports X7, X8, X9, X4, X12)
- **Why:** the Super Admin screens work but look unfinished and inconsistent. Future work needs one standard so every screen meets an industry bar.
- **What:** added rules `.claude/rules/ui-ux-standard.md` (clarity, states, forms, privacy, WCAG 2.2 AA, responsive, copy, glossary) and `.claude/rules/ui-components.md` (tokens and shared components in `base.html` and `templates/includes/`). Added skills `ui-page-build` and `ui-ux-review`. Linked them from `feature-workflow` (build and verify steps) and `CLAUDE.md`. Surveyed `base.html`: tokens exist, but all CSS is one inline block, empty-state and shared confirm dialog are not built, and HTMX and Chart.js load from a CDN.
- **Decision:** none. The standard follows WCAG 2.2 AA and common usability heuristics. No existing screen was changed.
- **Verification:** documents only; no code changed, tests not run. The rules were not yet applied to any page.
- **Follow-ups:** apply the standard to the Super Admin screens (needs a ticket with Acceptance lines); X4, X7, X8, X9, X12 in `docs/todo.md`; consider moving CSS to a static file and CDN scripts to local files.

### AL-20261206-12 · ENV-5 checked and ticked on Windows
- **Date:** 2026-12-06
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Environment
- **Ticket:** ENV-5
- **Why:** ENV-5 was `Done` on the Mac (2026-12-05), but its Acceptance line was not ticked. We set up this Windows PC today, so we checked it again here.
- **What:** created `agent/.venv` with `py -3.14 -m venv .venv` and `pip install -e ".[dev]"`. Ticked both Acceptance lines in `docs/todo.md`. No code changed.
- **Decision:** None.
- **Verification:** `agent\.venv\Scripts\python -m pytest -q` from `agent/`: 225 passed, 6 deselected. The expected 220 in the ticket is old, because tests were added since. The dev server was not running when checked.
- **Follow-ups:** none.

### AL-20261206-08 · ENV-1 and ENV-6 merged into `feature/explore`; log IDs renumbered
- **Date:** 2026-12-06
- **Who:** Irfan (asked for the review and the merge). Claude (reviewed and merged). saklen did the ENV-1 and ENV-6 work on `feature/ENV-6-activation-link-ngrok`.
- **Type:** Cleanup, Docs
- **Ticket:** ENV-1, ENV-6
- **Why:** The ENV-6 branch was cut before `57e54f8` and `dc1df7f`, and both branches wrote entries `AL-20261206-01` and `-02` for different work. The log needs unique IDs.
- **What:** Merged `feature/ENV-6-activation-link-ngrok` (up to `1bff3bb`). Renumbered the branch's five entries from `-01`…`-05` to `-03`…`-07` (−01→−03, −02→−04, −03→−05, −04→−06, −05→−07) and updated the references to them in `todo.md` and inside those entries. The commit messages on that branch still name the old IDs. No entry's content changed otherwise.
- **Decision:** Irfan: merge after review (go, on condition of renumbering).
- **Verification:** see the merge commit: backend suite and coverage gate run on the merged result. The review found ENV-6 acceptance lines 1, 3 and 5 backed by tests or server log. Line 2 (phone) rests on a manual test that was not recorded, and line 4 (admin can log in) was shown only by the automatic sign-in after activation, not by a fresh sign-in. Neither was re-checked here.
- **Follow-ups:** none created. Open points from the review, not ticketed: in development, email links now always use `127.0.0.1:8000` unless `SITE_URL` is set; password-reset emails still use the request address; no test asserts `SITE_URL` in the setup and transfer emails; `DJANGO_CSRF_TRUSTED_ORIGINS` is missing from architecture §8.3 and the README; reset the ngrok authtoken.

### AL-20261206-07 · ENV-6 closed: activation from a phone verified
- **Date:** 2026-12-06
- **Who:** Irfan (tested on the phone and confirmed the result). Claude (checked the server log and updated the docs).
- **Type:** Docs, Environment
- **Ticket:** ENV-6 (done)
- **Why:** All acceptance criteria for ENV-6 were met, but the three phone and login checks were still unticked, and the status still said `Todo`.
- **What:**
  - `docs/todo.md`: ENV-6 status set to `Done`. The three open checks are ticked. The ngrok version line now shows 3.39.13. The test count is corrected to 1020.
  - Evidence for the ticks: the activation page loaded from the tunnel, the activation POSTs returned 302 with no CSRF error, and the admin dashboard loaded after activation (server log, 15:44 to 16:21).
- **Decision:** Irfan: close ENV-6 on this evidence.
- **Verification:** The server log shows the activation and login flow. The device itself was not logged, so the phone result rests on Irfan's test.
- **Follow-ups:** Reset the ngrok authtoken (it was shown in the terminal and chat). Decide E1 (one-click activation). Commit this docs change to `feature/ENV-6-activation-link-ngrok` when Irfan asks.

### AL-20261206-06 · ngrok tunnel running; activation link opens from a phone
- **Date:** 2026-12-06
- **Who:** Irfan (ran ngrok, edited `.env`, tested on the phone). Claude (diagnosed the errors and made the `.env` fix).
- **Type:** Environment, Fix, Docs
- **Ticket:** ENV-6
- **Why:** The invitation link pointed to `127.0.0.1`, which a phone cannot open. ngrok gives a public HTTPS address for the dev server so the link can be tested from a phone.
- **What:**
  - Installed ngrok with winget (`Ngrok.Ngrok`). The first version, 3.3.1, was refused by the account ("agent too old, minimum 3.30.0"). Updated it with `ngrok update` to 3.39.13.
  - Added the authtoken with `ngrok config add-authtoken`. The first attempt used the placeholder text, so the token was not saved. The config file that stored the token was removed and created again. The token was shown in the terminal and in chat, so it must be reset in the ngrok dashboard. The token value is not recorded here.
  - Installed cloudflared as an alternative (no account needed), then uninstalled it at Irfan's request. Nothing is left installed.
  - `.env`: `DJANGO_ALLOWED_HOSTS` had `https://` in front of the host and no `127.0.0.1`. Django refused the local address with `DisallowedHost`. The line now reads `localhost,127.0.0.1,<tunnel host>` (host name only). The ngrok address is set in `SITE_URL` and `DJANGO_CSRF_TRUSTED_ORIGINS`. The tunnel address is not recorded here because it changes on each restart.
- **Decision:** Irfan: use ngrok, update `.env` by hand on each restart (AL-20261206-03).
- **Verification:** `ngrok` showed `online` in the terminal. Irfan reported that the invitation link opens from the phone with the tunnel address. Not verified yet: the activation page accepts the code and password without a CSRF error, and the new account can log in.
- **Follow-ups:** ENV-6 (open checks above). Reset the ngrok authtoken. Decide E1 (one-click activation) before building it.

### AL-20261206-05 · Email links use SITE_URL, not the request address
- **Date:** 2026-12-06
- **Who:** Irfan (reported that the invitation email still showed `127.0.0.1` after restarting). Claude (did the work).
- **Type:** Fix
- **Ticket:** ENV-6
- **Why:** The activation link was built with `request.build_absolute_uri`. It used the host the Super Admin's browser used (`127.0.0.1:8000`), so `SITE_URL` in `.env` had no effect on the email. A phone cannot open that address.
- **What:**
  - New `common/site_url.py`: `public_url(request, path)`. It uses `SITE_URL` when set, otherwise the request address (as before).
  - Used in the three emails that had this problem: the activation code email (`accounts/services.py`), the employee sign-in email (`devices/services.py`), and the transfer code email (`accounts/transfers.py`).
  - Tests: `common/tests/test_site_url.py` (3 tests). `accounts/tests/test_invitations.py` checks that an invite made from a local address carries the ngrok address. Four test classes now set `SITE_URL="http://testserver"` so their expected links still match.
- **Decision:** none.
- **Verification:** Full backend suite: 1020 tests pass. Not verified live: a new invitation email with the ngrok address (needs `SITE_URL` set in `.env` and ngrok running).
- **Follow-ups:** ENV-6 live check.

### AL-20261206-04 · CSRF trusted origins from `.env` for the ngrok tunnel
- **Date:** 2026-12-06
- **Who:** Irfan (asked for it). Claude (did the work).
- **Type:** Feature, Environment
- **Ticket:** ENV-6
- **Why:** Form posts from the ngrok address would fail with a CSRF error. Django trusted only the Render address, so the **Activate** button could not work through the tunnel.
- **What:**
  - `config/settings.py`: `CSRF_TRUSTED_ORIGINS` now also reads `DJANGO_CSRF_TRUSTED_ORIGINS` (comma-separated, spaces removed). An entry without `https://` or `http://` stops the settings from loading. The Render value is still added.
  - `accounts/tests/test_email_settings.py`: four tests (empty default, list parsing, missing scheme refused, ngrok host in `ALLOWED_HOSTS`).
  - `.env.example`: commented ngrok lines for `SITE_URL`, `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
- **Decision:** Irfan: add the setting, as proposed.
- **Verification:** `accounts.tests.test_email_settings`: 27 tests pass. Full backend suite: 1016 tests pass. Not verified in a live browser: a real tunnel and the **Activate** form (ENV-6 acceptance still open).
- **Follow-ups:** ENV-6 (live check with ngrok and a phone).

### AL-20261206-03 · Brevo confirmed; ngrok installed for activation-link testing
- **Date:** 2026-12-06
- **Who:** Irfan (asked and decided; ran the Brevo checks and the Add Admin test). Claude (did the work).
- **Type:** Environment, Docs
- **Ticket:** ENV-1 (done), ENV-6 (new)
- **Why:** The invitation email arrived on 2026-12-06 (org "nisha", admin invite). ENV-1 is therefore proven. The link in that email uses `SITE_URL` = `http://127.0.0.1:8000`, which a phone cannot open, so the activation flow could not be tested from another device.
- **What:**
  - Marked ENV-1 done in `docs/todo.md`, with the three acceptance checkboxes ticked.
  - Installed ngrok 3.3.1 with `winget install Ngrok.Ngrok`.
  - Added ENV-6: activation link over ngrok HTTPS. Irfan sets `SITE_URL` by hand each time ngrok restarts. The ticket also covers `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`, which ngrok needs.
  - Moved ENV-1 from the "Now" board row to ENV-6.
- **Decision:** Irfan: use ngrok for now. Update `SITE_URL` manually on each restart.
- **Verification:** Email delivery verified by the arrival of the invitation on 2026-12-06. ngrok verified by `ngrok version` (3.3.1). Tunnel and activation not yet verified (ENV-6 acceptance is open).
- **Follow-ups:** ENV-6 (open). Decide whether `CSRF_TRUSTED_ORIGINS` gets an env variable.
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
