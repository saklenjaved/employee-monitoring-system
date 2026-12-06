---
name: ui-ux-review
description: Review a web screen or flow in monitoring-platform against the UI/UX standard by looking at it in the running app, in both themes and at three widths, with keyboard-only use and role checks. Use after any change to templates, CSS or front-end scripts, before reporting the task done, and when asked to audit or improve the look or usability of the product.
---

# UI/UX review

A review means looking at the real screen. Reading the template is not enough. Work through the checklist below for each changed page, record each result as Pass, Fail or Not checked, and report the list.

Severity:
- **Blocker:** a user cannot finish a task, a control is unreachable by keyboard, personal data is shown to the wrong role, or text is unreadable.
- **Major:** a state is missing (empty, error, loading), a destructive action has no confirmation, contrast fails, the page breaks at 375 px, or the wording breaks the glossary rules.
- **Minor:** spacing, alignment, inconsistent wording with another page, visual polish.

## 0. Set up
- Run the demo database and dev server (see `monitoring-platform/README.md`). Use the demo accounts only, never real employee data.
- Open the pages with the `acceptance-verifier` pattern: the built-in browser (`mcp__Claude_Browser__*`) for each role that can see the page. Use `read_page` for structure and `get_page_text` for copy; take screenshots for layout.
- Record the page URL, role, theme and width for every finding.

## 0b. Purpose and redundancy (check this first, per page and across pages)
For a product-wide or dashboard review, run the `ui-information-architecture` skill first and use its verdicts. Also check the screen against its archetype in `ui-ux-standard` §0.1 (a dashboard has at most 6 widgets, a first row of exceptions, and every number links to a filtered list).
- [ ] State the page's job in one sentence. If you cannot, report **Major**: "no clear job".
- [ ] For a dashboard: name the decision each card or table supports for that role. Cards with no decision are **Major** ("figures that support no decision").
- [ ] Open the sidebar entries side by side with the page. Does any table, list or "Manage X" button repeat a sidebar page? Each repeat is **Major** ("duplicated list" or "duplicated entry point").
- [ ] Compare the top-bar title, the breadcrumb and the `h1`. Two or three labels for one place is **Minor**; contradicting words is **Major**.
- [ ] Is a child object shown level with its parent (buttons side by side, menu items at the same level)? Ask if the child has its own cross-organization job. If not, **Major**.
- [ ] Is there any delete, edit or purge on something described as a record, log or trail? Report **Blocker** to the product owner as a decision, not as a fix. Never fix or remove it in the same change without approval.
- [ ] Compare with the product's other roles: could this role make the same decision faster on another page? List the page.
- [ ] Say what the page does NOT help the role decide, in one line, so gaps are visible (for a Super Admin: which organization needs attention now).

## 1. Clarity (per page)
- [ ] The `h1` names the object. A user can say what this page is in five seconds.
- [ ] One primary action is visible without scrolling. No second filled button in the same section.
- [ ] The most important figure or status is at the top.
- [ ] No developer terms or raw codes (run through the glossary in `ui-ux-standard` section 8).
- [ ] Dates, numbers and durations are formatted consistently with the rest of the product.

## 2. Consistency (compare with two other pages of the same type)
- [ ] Same header, filter bar, table, pager and button placement.
- [ ] Same word for the same thing.
- [ ] Sidebar group and breadcrumb show the current place; `aria-current` is on the right item.
- [ ] No inline colours or one-off spacing visible when comparing the HTML (grep for `style="` and hex codes in the changed templates).

## 3. States (force each one)
- [ ] Loading: a visible indicator in under 300 ms; no flash of empty content.
- [ ] Empty: a sentence and one action. Not a bare table header.
- [ ] Error: plain words, a next step, no stack trace, no bare status code.
- [ ] Success: a toast that names the change, announced to screen readers.
- [ ] Forbidden and not found: the branded page (X4) with a way back.
- [ ] Busy: the button shows progress and cannot be pressed twice.

## 4. Forms and dialogs
- [ ] Each field has a visible label above it; help text is visible without hovering.
- [ ] Required fields are marked in text.
- [ ] Submitting with errors shows each message next to its field, focuses the first bad field, keeps the typed values.
- [ ] The save shows the consequence first for risky changes.
- [ ] Primary button bottom left, Cancel beside it.
- [ ] Destructive actions open the shared confirm dialog and say what breaks and whether it is reversible. Escape cancels; focus returns to the trigger.

## 5. Keyboard and screen reader
- [ ] Tab reaches every control in visual order. Nothing is skipped or trapped.
- [ ] The focus ring is visible on every control in both themes.
- [ ] Focus is not hidden under the sticky top bar or a toast.
- [ ] Icon-only buttons have a name (check the accessibility tree with `read_page`).
- [ ] Headings go h1 then h2, no skipped levels. Tables have header cells.
- [ ] HTMX results are announced; focus stays where the user was.

## 6. Contrast and colour
- [ ] Body text 4.5:1, large text and controls 3:1, in both themes. Measure with the browser devtools accessibility panel or the `javascript_tool` (read computed colours) when unsure.
- [ ] No status shown by colour alone.
- [ ] Charts have labels or a table alternative and use the tokens.

## 7. Responsive
- [ ] At 1440 px, 768 px and 375 px: no page-level horizontal scroll.
- [ ] Wide tables scroll inside their box or stack.
- [ ] Touch targets are at least 44 px on the 375 px layout.
- [ ] The sidebar opens as a drawer below 900 px and closes with Escape or the scrim.

## 8. Roles and privacy
- [ ] Log in as each role that can reach the page and as a role that cannot. The forbidden role gets no data, not just no links.
- [ ] No personal data in the page title, URL query, tooltip or `alt` text.
- [ ] Screenshot views show that the view is audited (the audit rule), where applicable.
- [ ] The page states what is collected when it shows monitoring data.

## 9. Writing
- [ ] Button labels are verbs that name the result.
- [ ] Error and privacy text has no exclamation marks or jokes.
- [ ] Sentences are short. No text longer than about two lines in a table cell without a "more" path.

## 10. Report
For each changed page, one block:

```
Page: <name> · Role: <role> · Themes: light, dark · Widths: 1440, 768, 375
Blocker: <none or list>
Major: <none or list>
Minor: <none or list>
Not checked: <list and why>
```

Fix every Blocker and Major item and run the review again on the same page. Report Minor items as a list; fix them when they are in the same screen.

## Scoring (for an overall audit, not a single change)
Score each section 1 to 5 (5 = all items pass with no Major). A product-wide audit lists the score per section and per page, and the top five fixes by user impact. Put the audit in `docs/` only through the normal docs-sync process; do not create new doc files.

**Why:** A checklist applied to the real screen finds what a template read cannot: contrast, focus order, empty states and what a role actually sees.

**How to apply:** Run after every UI change. Pair with `ui-page-build`. Related: [[ui-ux-standard]], [[ui-components]], [[rbac-permissions]], [[tenant-isolation]].
