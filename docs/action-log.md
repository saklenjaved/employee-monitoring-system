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

### AL-20261212-101 · Admin tickets A4, A8, A9, A10, A11, A19, A26
- **Date:** 2026-12-12
- **Who:** saklen (asked). Claude (did the work).
- **Type:** Feature
- **Ticket:** A4, A8, A9, A10, A11, A19, A26 (A25 not started: waits for DEC-17f)
- **Why:** the Admin could not move the monitoring duration, add people to teams, change roles, rename or delete teams and departments, or manage rules fully, and Activate disconnected PCs without saying so.
- **What:** monitoring duration moved to Monitoring settings (saved in one transaction); Team field on new person, "Add to team" and role change (removes team links, disconnects PCs when leaving Employee, refused while a team is excluded from screenshots) on the person page; rename and delete departments and teams with "move to" and counts; device counts in confirmations and messages; Activate disconnects nothing when nothing changes; one shared setup row (`devices/deployment_rows.py`) for the Deployment page and the person card; rule Delete button, team scope and bulk classify on Unclassified.
- **Decision:** deleting a team with a screenshot exclusion is refused, so members are not captured by accident.
- **Verification:** 1,310 backend tests pass, including adversarial tests for roles, teams, setup row and classify. Pages were not checked in the browser; the commit coverage gate was not run (nothing staged); the second adversarial run was cut off by a usage limit.
- **Follow-ups:** A25; tick the seven tickets in `docs/todo.md` (needs your yes).

### AL-20261211-100 · Built Admin onboarding tickets marked Done
- **Date:** 2026-12-11
- **Who:** saklen (asked). Claude (did the work).
- **Type:** Docs
- **Ticket:** A1, A6, A7, A15, A16, E4, A17, A18, A20, A22, A23, X6
- **Why:** `todo.md` still showed built tickets as Todo, so the pending Admin list was wrong.
- **What:** set them to Done in `docs/todo.md`, with the unverified parts noted on each ticket.
- **Decision:** saklen approved marking them Done.
- **Verification:** docs only; no tests run. The notes repeat what AL-20261211-95 to -99 record.
- **Follow-ups:** none.

### AL-20261211-99 · UI review fixes on the onboarding screens
- **Date:** 2026-12-11
- **Who:** saklen (asked). Claude (did the work) after the UI auditor agents and the permission reviewer.
- **Type:** Fix
- **Ticket:** A1, A7, A16, X6
- **What:** opening a notification marks it read; the invite preview shows the check result second and wraps long addresses; a hidden Getting started list says so and can be shown again (audited); a wrong password on "Approve this PC" shows at the field; the weekly summary says "have not connected a PC yet" so it is not read as the dashboard's "no connected PC"; the dashboard says "See details", not "All clear", when its list is not empty.
- **Verification:** 1,225 backend tests pass. Browser, demo database: mark read on open, hide and show, invite preview at 768 px. The password error and "See details" are covered by tests, not checked in the browser.
- **Follow-ups:** older findings not fixed: repeated dashboard widgets; invisible screenshot status and low-contrast chips on the employee page; permission review minor points. No `UX-` tickets written to `todo.md`.

### AL-20261211-98 · P0 Admin fixes (A6, A15, A17, A18, A22, A23), review fixes, committed with the onboarding work
- **Date:** 2026-12-11
- **Who:** saklen (asked, and asked for the reviews and the commit). Claude and the test, acceptance and review agents.
- **Type:** Fix
- **Ticket:** A6, A15, A17, A18, A22, A23
- **Why:** each was a place where the Admin saw something wrong or untrue.
- **What:** correct activation-code wording and no 500 on a double submit; "Resend link" works; the installer token is shown once after a redirect; revoking a PC no longer expires other people's pairing requests; the monitoring pill shows the person's own state ("Monitoring ended", "Pending activation" included); pending invitations are counted. After the reviews: an organization-token PC is never called "your PC", PC names are filtered in notices, hiding the checklist is audited, checklist styling, status contrast, one current setup step, and a correctable bulk-invite preview.
- **Decision:** none. X2/A2 (time zones) deferred by saklen.
- **Verification:** 1,220 backend tests pass. Acceptance check of the P0 lines before the review fixes: no failure; A18, A15 email and A22 Active/Paused not verified in the app. The review fixes were not checked in a browser. Agent tests not run (no agent change).
- **Follow-ups:** open: the two pairing risks in architecture §5.3 (data can land in another person's account); minor UI findings (page and button names, mark-notification-read, phone target sizes). Ticket status in `todo.md` waits for the owner's yes.

### AL-20261211-97 · Admins are told when a PC is approved
- **Date:** 2026-12-11
- **Who:** saklen (asked). Claude (did the work).
- **Type:** Feature
- **Ticket:** X6, A20
- **Why:** after an employee approves a PC, the Admin had no way to know that monitoring can be started.
- **What:** approving a PC notifies the organization's Admins in the app and by email, with a link to the person (`devices/pairing.py`). This answers the open question of AL-20261211-96: "PC ready" goes to the employee, and the Admins get this second notice.
- **Verification:** backend tests pass, with two new ones. Not checked in the browser; email off.
- **Follow-ups:** none.

### AL-20261211-96 · Acceptance check for A1, A7, A16 + E4, X6 + A20; "PC ready" for IT-installed PCs
- **Date:** 2026-12-11
- **Who:** saklen (asked). Claude and the acceptance-verifier agent.
- **Type:** Fix
- **Ticket:** A1, A7, A16, E4, X6, A20
- **Why:** check each Acceptance line in the running app.
- **What:** A7 and A16 + E4 passed. One failure, fixed: an organization-token PC sent no "PC ready" notice; it now goes to the one employee who can approve it.
- **Verification:** all backend tests pass after the fix; the fix is covered by three new tests, not rechecked in the browser. Not verified: A1 steps 2 to 5 ticking in the app (step 1 was seen), invitation accepted and every email (email off), the agent over HTTPS.
- **Follow-ups:** confirm "PC ready" is meant for the employee, not the Admin.

### AL-20261211-95 · A1, A7, A16 + E4, X6 + A20 built again from the tickets
- **Date:** 2026-12-11
- **Who:** saklen (asked, and approved the plan). Claude (did the work).
- **Type:** Feature
- **Ticket:** A1, A7, A16, E4, X6, A20
- **Why:** each handoff in onboarding made someone wait or guess. An earlier build of these tickets is saved in a Git stash; the user asked for a new build, so it was not used. IDs below 95 are left free for that stash.
- **What:** per-employee setup windows and pairing bound to the install token; "Invite many" (`workforce/bulk.py`); `notifications` app, top bar bell and `send_notifications` (added to `schedule_summaries.ps1`); Getting started checklist. Migrations: `devices.0010`, `monitoring.0006`, `screenshots.0004`, `organizations.0003`, `notifications.0001`. No agent or payload change. Also fixed in the uncommitted dashboard work: invited Managers are counted in "invitations pending".
- **Decision:** approved plan: password approval stays; an organization-token PC shows only with exactly one Admin-opened window; 100 rows at most; no "set up monitoring after activation" box (needs DEC-17b); A1 built without X2.
- **Verification:** 1,207 backend tests pass; changed-line coverage 97.3% (run on a temporary Git index, nothing staged). Adversarial tester found 2 bugs, both fixed. Permission review: no Blocker, 3 Major; the warning text was restored, the other two are open. Browser, demo database: checklist, a saved setting ticking its step, invite preview and result, phone width, notifications page in dark theme. Not checked in a browser: pairing, the employee's pages, real email. `ui-ux-review` and the UI auditor agents not run. Agent tests not run (no agent change).
- **Follow-ups:** open decisions: the two pairing risks in architecture §5.3; sending bulk-invite emails outside the web request. Ticket status in `todo.md` waits for the owner's yes.

### AL-20261206-25 · UX-super-admin-ui merged into `feature/explore`; one log ID renumbered
- **Date:** 2026-12-06
- **Who:** Irfan (asked for the merge). Claude (merged). saklen did the work on `feature/UX-super-admin-ui`.
- **Type:** Cleanup, Docs
- **Ticket:** ENV-4.1, ENV-4 (conflicts); the branch's own tickets are in its entries AL-20261206-13 to -23
- **Why:** saklen's Super Admin UI rework had to join `feature/explore`. The branch and `feature/explore` both wrote an entry `AL-20261206-13` for different work, and both changed the same warning in `organizations/views.py`.
- **What:** Merged `feature/UX-super-admin-ui` (up to `5fa700b`). Renumbered the `feature/explore` entry "ENV-4.1 closed" from `-13` to `-24` and its two references on ENV-4.1 in `todo.md`, because the branch has 11 entries that refer to each other. The commit `eb0f039` message still says `-13`. In `organizations/views.py` (resend code to an Admin) kept ENV-4's "The server log shows the reason." and the branch's new `_back_to_organization` redirect. `feature/monitoring-dashboard` was not merged: its one commit (`cc19b17`, 2026-11-21) is already in the history as `44984fd`.
- **Decision:** None. Note: the branch replaces the approved Super Admin audit-delete exception with "no deletes from the UI" (AL-20261206-19, DEC-19 open).
- **Verification:** On the merged tree: backend 1066 tests OK, `scripts/tests` 11 OK, agent 220 passed, 5 skipped, 6 deselected.
- **Follow-ups:** `scripts/check_change_coverage.py` now turns `\` into `/` twice (ENV-4.1's `files_by_git_path` and a line from this branch in `main`). Harmless; one of them can go.

### AL-20261206-24 · ENV-4.1 closed: commit gate confirmed on macOS
- **Date:** 2026-12-06
- **Who:** Irfan (asked to close it). Claude (ran the checks and updated the docs).
- **Type:** Docs, Environment
- **Ticket:** ENV-4.1
- **Why:** ENV-4.1 was `In review` because the gate fix was confirmed on Windows only. AL-20261206-11 left the macOS check to the Mac developer.
- **What:** After merging the ENV-4.1, ENV-4, ENV-5 and ENV-3 branches into `feature/explore`, ran the gate on this Mac in a throwaway git worktree (removed afterwards; nothing committed from it), through `.githooks/pre-commit` so the Python selection ran too. Set ENV-4.1 to `Done` and filled in the macOS note on its Acceptance line in `docs/todo.md`. No code changed.
- **Decision:** Irfan: close ENV-4.1.
- **Verification:** `python3 -m unittest discover -s scripts/tests`: 11 passed. A covered change in `monitoring-platform/organizations/views.py` passed the gate (100%, 4/4). A new untested function in the same file was blocked (45.5%, below 90%). Full suites on the merged branch: backend 1039 tests OK, agent 220 passed, 5 skipped, 6 deselected.
- **Follow-ups:** none.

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

### AL-20261206-11 · ENV-4.1: commit gate works on Windows and macOS
- **Date:** 2026-12-06
- **Who:** Irfan (asked, with the rule that it must work on a Mac and on Windows). Claude (did the work).
- **Type:** Fix
- **Ticket:** ENV-4.1
- **Why:** On Windows the gate blocked every backend or agent commit (coverage file keys use backslashes, git paths use `/`), and the hook picked the Microsoft Store `python3` stub. Found when committing ENV-4. The user approved changing the gate for this.
- **What:** `scripts/check_change_coverage.py`: new `files_by_git_path` turns `\` keys into `/`. `.githooks/pre-commit`: picks the first of `python3`, `python`, `py -3` that runs. New tests in `scripts/tests/test_check_change_coverage.py` (11). Updated the commit-coverage-gate skill and the commit gate row in architecture §11.
- **Decision:** Irfan: the gate fix goes first, on its own branch. The 90% limit is unchanged.
- **Verification:** the 11 new tests pass. The 2 hook tests fail with the old hook. Not yet run on a Mac. A real Windows commit through the gate (the parked ENV-4 commit) is the final check.
- **Follow-ups:** the Mac developer runs `python -m unittest discover -s scripts/tests -v` and one commit to confirm.
### AL-20261206-10 · ENV-4: invitation email failures point to the server log
- **Date:** 2026-12-06
- **Who:** Irfan (asked). Claude (did the work).
- **Type:** Fix
- **Ticket:** ENV-4
- **Why:** "…the email could not be sent. Send a new code." gave the Admin no clue where the reason is. Resending does not help when the cause is not fixed.
- **What:** Added "The server log shows the reason." to the four failure messages in `organizations/views.py` (create Admin, resend to Admin) and `workforce/views.py` (create person, resend to person). `devices/views.py` already had it. New tests in `accounts/tests/test_email_failure_message.py`.
- **Decision:** None. The rewrite in plain words for non-developers stays with X9.
- **Verification:** Backend suite 1029 tests, all pass. The four new failure-path tests fail without the change. A test also checks that the error text of the mail server never reaches the page. Not run in the browser (message text only). Reviewer agents not run: no data, role or tenant logic changed.
- **Follow-ups:** X9. ENV-4.1 (P1): the commit gate does not work on Windows, found while committing this change.

### AL-20261206-09 · ENV-3 closed as won't do
- **Date:** 2026-12-06
- **Who:** Irfan (decided). Claude (updated the docs).
- **Type:** Decision, Docs
- **Ticket:** ENV-3
- **Why:** The team will always send email through Brevo (HTTPS API). That path does not use SMTP or EHLO, so a hostname with an apostrophe cannot break it. The safe-EHLO SMTP backend would fix a problem that does not occur.
- **What:** Marked ENV-3 `Won't do` in `docs/todo.md` and added `Won't do` to the status list. No code changed.
- **Decision:** Irfan: do not build the safe EHLO backend. Reopen it if the SMTP fallback is used again.
- **Verification:** Docs only. No tests needed.
- **Follow-ups:** ENV-2 (Mac hostname) now only matters if someone uses the SMTP fallback on that Mac. Irfan to decide whether to keep it.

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
