# Rule: UI/UX standard for every screen

Every page, form, dialog, table, chart and message in `monitoring-platform/` must meet this standard. It applies to new work and to any change that touches an existing screen. The reviewable checklist is in the `ui-ux-review` skill. The build steps are in the `ui-page-build` skill.

## 0. Purpose and information architecture (decide this before any layout)
A screen can pass every contrast and keyboard check and still be wrong. These checks come first.
- **One job per screen.** Write the job in one sentence ("Show which organizations need my attention"). If you cannot, the screen should not exist.
- **Decision test.** Name the decision a role makes from each card, number or table on a dashboard. A figure that supports no decision is removed or moved. A dashboard answers "what needs my attention now", not "what exists".
- **One home per object.** Every kind of record (organization, Admin, person, device) has one place where it is listed and managed. A dashboard may show a count or an exception that links to that place. It must not repeat the list, and it must not repeat a button that duplicates a sidebar item.
- **One name per place.** The sidebar label, the page title and the breadcrumb for a page say the same thing once each. The title is not repeated by a second title in the top bar, and the breadcrumb does not repeat the title as its last item when the title is visible directly below.
- **Hierarchy matches the data.** A child (an Admin belongs to an organization) is not shown as an equal of its parent in the same row of buttons or at the same level of the menu, unless it also has a real cross-organization job (for example "find an Admin by email"). Say that job in the plan.
- **Immutable means immutable.** Audit trails, consent records and anything the product calls a "record" cannot be edited or deleted from the normal UI. Any delete or purge needs an explicit, recorded product decision and a safer design first (retention rules, export, system-run purge). Do not add a delete button to a log because it is easy.
- **No inventory without action.** Do not list "Manage X" links to pages that already have a menu item.

### 0.1 Screen archetypes (every screen is exactly one of these, and has what its type needs)
| Type | Job | Must have | Must not have |
|---|---|---|---|
| **Dashboard** | Tell this role what needs attention now | At most 6 widgets. A first row of exceptions or "needs attention", worst first. Every number links to the filtered list it counts. A change against the previous period where a trend matters. An "All clear" state when nothing needs attention | Full lists of records that have their own page. "Manage X" buttons that repeat the menu. Counts with no link and no meaning |
| **List** | Find one record or a group fast | Search, filter, sort, paging, a row action menu, bulk actions only where safe, an empty state with one action, the total count | A second list of the same records elsewhere |
| **Detail** | Understand one record and act on it | A status line, a summary, related items in tabs or sections, the actions for this record, a breadcrumb to the parent | Actions that belong to the parent or to another record |
| **Form** | Create or change one thing | See section 4. A preview of the effect of a risky change | Fields the user cannot understand without help text that is not there |
| **Settings** | Change how the product behaves | Grouped sections, the current value, what it affects, a Save that shows the saved state | A setting with no stated effect |
| **Log** | Prove what happened | Read-only, filter, search, export, time zone shown | Edit or delete controls (see "Immutable means immutable") |

### 0.2 Navigation and role landing
- The sidebar is grouped by job, not by database table. Each item opens a page with its own job. Two items never open lists of the same records.
- At most two levels: sidebar item, then the page's own tabs or sections. A child of an item is reached from its parent (an organization's Admins from the organization), unless the child has its own cross-parent job that is stated.
- Each role has a landing page that answers that role's top question. Before building or auditing, write the question for the role. Starting points (confirm with the owner): **Super Admin**: which organization needs my attention (onboarding stuck, no active Admin, silent devices)? **Admin**: is my team's time going where it should, and is monitoring healthy? **Manager**: how is my team doing today, who needs a look? **Employee**: what is collected about me, and is it working?
- Cross-links go to the one home page of the object. Do not copy a table to save a click.

### 0.3 Numbers and records
- A figure has one definition and one source. The same number on two pages must match, and its label must be the same.
- Every record type has a lifecycle class, written in the architecture file or the ticket: **Editable** (can change), **Archive-only** (deactivate, never delete), **Immutable** (audit entries, consent records, screenshots' view history). The UI offers only what the class allows.
- A label says what the number counts ("Active Admins"), not what the table is.

### 0.4 Density and disclosure
- Show the answer first and the detail on demand. Details go behind a click, a tab or a row expansion, not all on the first screen.
- Default to the common case. A setting most customers never change is hidden under "Advanced".
- Whitespace separates groups. If two pieces of content look like one thing, they are one thing.

### 0.5 Evidence required in the plan
Any plan for a new or changed screen includes the archetype, the role's question, the decision it supports, and the **redundancy matrix** row from the `ui-information-architecture` skill (what else lists or links the same objects). A plan without it is not approved.

## 1. Clarity
- Each page answers one question in its header: what is this, and what can I do here. The page title says what the object is ("People", "Screenshot settings"), not how it is built.
- One primary action per page or section. It is the only filled button. Other actions are secondary or text buttons.
- Show the most important number or status first. Detail comes below it, not beside it.
- Plain language. No developer terms in user-facing text (no `AGENT_BASE_URL`, `build.ps1`, `ISCC`, raw codes such as `membership.invited`, or "server terminal"). Use the terms in the glossary below.
- Dates in one format everywhere, with the time zone shown when it matters. Numbers use thousands separators. Durations read as "3 h 20 min", not seconds.

## 2. Consistency
- Use the shared pieces only: the tokens and components in the `ui-components` rule. Do not write new colours, radii, shadows or font sizes inline. Add a token to `base.html` first if one is missing.
- The same kind of thing looks the same everywhere: list pages use the same table and filter bar, forms use the same field layout, destructive actions use the same confirmation dialog.
- The same word means the same thing everywhere (see the glossary). Do not call one thing "Employee" on one page and "Person" on another.
- Navigation: the sidebar group and the breadcrumb show where the user is. The current item is marked with `aria-current="page"`.

## 3. Feedback and states
Every screen that loads data must have all of these designed, not left blank:
- **Loading:** the page shows a skeleton or a loading indicator within 300 ms of a request starting. HTMX requests show the loading bar.
- **Empty:** a short sentence on what this list is, and the one action that fills it ("No teams yet. Create a team."). Never an empty table with only headers.
- **Error:** what went wrong in plain words, what the user can do, and a way back. Never a stack trace, a status code alone, or the word "error" alone.
- **Success:** a toast that says what changed ("Team saved."). It is announced to screen readers.
- **Forbidden or not found:** the branded 403 or 404 page with the reason and a button to the user's dashboard (ticket X4).
- Every button that changes data shows a busy state while it works and cannot be pressed twice.

## 4. Forms
- One label per field, above the field. Help text under the label, not in a tooltip only.
- Required fields are marked in the label text ("Name (required)") or with a legend. Do not rely on a red asterisk alone.
- Validation runs on submit and names each bad field next to it. The first bad field gets focus. Values the user typed stay in the form.
- Show the consequence before a risky save ("Turning this off stops screenshots for 42 devices").
- Keep the primary button at the bottom left of the form, secondary "Cancel" beside it. The same on every form.

## 5. Destructive and privacy-sensitive actions
- Every action that revokes a device, deletes data, resets setup, deactivates a person or views a screenshot follows the confirmation pattern in `ui-components`: say what it does, what breaks, and whether it can be undone.
- Make it visible when monitoring is on for a person or device. An employee must always be able to see that the agent is installed and what it collects (product scope, project-scope rule).
- Do not show employee data on a screen the viewer's role cannot see. Hidden links are not access control (rbac-permissions rule). Do not place personal data in URLs, page titles or tooltips that other people could read.

## 6. Accessibility (WCAG 2.2 AA is the bar)
The W3C WCAG 2.2 Level AA criteria are the required standard, and the GOV.UK service manual requires the same level for public services. We use it as the minimum for this product.
- **Contrast:** text 4.5:1, large text and UI controls 3:1, in light and dark themes. Status is never shown by colour alone: pair the colour with a word or an icon.
- **Keyboard:** every control reachable and usable with Tab, Enter, Space and arrow keys. A visible focus ring on every focusable element (the `:focus-visible` rule in `base.html` must not be removed). No keyboard trap in dialogs; Escape closes them and focus returns to the button that opened them.
- **Focus not hidden:** a focused element is never covered by sticky headers or banners (WCAG 2.2 2.4.11).
- **Targets:** interactive targets at least 24 by 24 CSS px, and 44 by 44 px on touch layouts.
- **Labels and names:** every input, icon-only button and table has an accessible name. Icon buttons have `aria-label`. Decorative icons have `aria-hidden="true"`.
- **Structure:** one `h1` per page, headings in order, landmarks (`header`, `nav`, `main`) present, tables use `th` with `scope`.
- **Live updates:** HTMX swaps and toasts announce through `aria-live`. Focus is not moved unexpectedly except into a dialog.
- **Motion:** respect `prefers-reduced-motion` (already in `base.html`). Nothing flashes more than three times a second.
- **Dragging:** any drag action has a single-click or keyboard alternative (WCAG 2.2 2.5.7).
- **Authentication:** no cognitive test in sign-in. Password fields allow paste and show/hide (already built).

## 7. Responsive and themes
- Design for 375 px first. Every page works at 375 px, 768 px and 1440 px without horizontal scrolling of the page. Wide tables scroll inside their own box or switch to stacked rows (existing `.data-table` pattern).
- Light and dark themes are both checked. Charts use the `--cat-*` and `--color-*` tokens.
- Respect the sidebar collapse state and the reduced-motion setting.

## 8. Writing (microcopy)
- Button labels are verbs that say the result: "Save team", "Revoke device", "Send invitation". Never "OK" or "Submit" for a real action.
- Sentences are short and active: "We could not save the rule. Check the category name." Not "Invalid input."
- Say what the product does with the data in one plain sentence on the screen where it is collected.
- Do not use exclamation marks or humour in error or privacy text.

### Glossary (use these words in the UI)
| Say this | Not this |
|---|---|
| People | Employees list, persons, users (in menus) |
| Team, Department | Group, unit (unless the model says so) |
| Device (the PC with the agent) | Agent, endpoint, machine (in UI copy) |
| WinAgent (first mention, then "the agent") | build artefact names |
| Monitoring settings | Policy, configuration |
| Rules (classification) | Classification rules, categories |
| Audit log | Audit trail, event log |
| Sign out | Log out |

## 9. Quality bar
A page is not finished until the `ui-ux-review` checklist passes at Blocker and Major level, starting with section 0 above (a screen with no clear job or with repeated data is a Major finding even if it looks tidy). Record the review result in the action-log entry for the change.

**Why:** The product is a trust product. A screen that looks unfinished, or that leaks information, makes admins and employees doubt the numbers and the privacy promises. Consistent, accessible screens are cheaper to change safely.

**How to apply:** Read this rule before any template or style change. Run the `ui-information-architecture` skill before building a new screen or a new menu item, and when a screen is audited. Use the `ui-page-build` skill to build, the `ui-ux-review` skill to check. Related: [[ui-components]], [[rbac-permissions]], [[beginner-friendly-style]], [[project-scope-and-architecture]].
