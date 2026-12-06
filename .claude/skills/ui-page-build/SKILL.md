---
name: ui-page-build
description: Build or change a web page, form, dialog, list or dashboard in monitoring-platform so it uses the shared design system and meets the UI/UX standard. Use for any template, CSS or front-end script change in monitoring-platform/templates or static, before the page is reviewed.
---

# UI page build

Use this skill for any change to what a user sees in `monitoring-platform/`. Read the rules first: `ui-ux-standard` and `ui-components`. The review afterwards uses the `ui-ux-review` skill.

## 1. Frame the screen (before writing HTML)
Write these down in the plan, in one line each:
- **Who** sees it (Super Admin, Admin, Manager, Employee) and what they must NOT see.
- **Question** the page answers, and the **one primary action**.
- **Pattern:** list, detail, form, dashboard, dialog or settings. Pick the matching shared block from the table in `ui-components`.
- **States:** the loading, empty, error and success text, and the action in the empty state.
- **Risky actions** on the page and their confirmation text.
- **Job and decision:** the one-sentence job of the page, and the decision the role makes from it (rule `ui-ux-standard` section 0). A dashboard figure with no decision is left out.
- **Home of each object:** where each record shown here is listed and managed. If it is managed elsewhere, show a count or an exception and link to it. Do not repeat the list or the "Manage" button.
- **Names:** the sidebar label, title and breadcrumb for this page, each said once.
- **Immutable data:** if the page touches a log, trail or record, list the actions allowed. Delete and edit need a recorded product decision first.

Run the `ui-information-architecture` skill for a new page, a new menu item or a dashboard change, and put its inventory row and redundancy-matrix row in the plan. The screen archetype (`ui-ux-standard` §0.1) decides what the page must and must not contain.

If the page needs a pattern that does not exist yet, say so in the plan and add it to the shared place first.

## 2. Reuse before writing
1. Look for an existing page with the same pattern (`templates/workforce/person_list.html` for lists, `templates/workforce/team_form.html` for forms, `templates/screenshots/settings.html` for settings). Copy its structure, not its inline styles.
2. Use the includes: `_list_bar.html`, `_list_head.html`, `_list_footer.html`, `_form_fields.html`.
3. Use the classes in `base.html`. If a class is missing, add it to `base.html` inside the "Design tokens" and component sections, with a short comment, and add it to both themes if it uses colour.

## 3. Write the template
- Extend `base.html`. Fill `{% block title %}`, `{% block crumb %}` and `{% block crumbs %}`.
- Start `content` with `.page-header`: `h1` (the noun), one sentence of purpose, the primary action on the right.
- Every list page has the search bar, the empty state, and the pager.
- Use `{% url %}` for every link. Never hard-code a path.
- No inline `style=""`, no hex colours, no `onclick` attributes. Put behaviour in `static/js/app.js`.
- Icon-only buttons get `aria-label`. Decorative SVG gets `aria-hidden="true"`.
- Tables use `<th scope="col">`. Actions sit in the last column with `.col-actions`.
- Dates and numbers use the existing template filters, not raw values.

## 4. Write the states
For every data view, write all four before finishing:
- **Empty:** one sentence and one action. Example: "No teams yet. Create a team to group people and see their time."
- **Error:** what happened and the next step. Example: "We could not load devices. Refresh the page. If it keeps failing, contact your administrator."
- **Success:** a Django message such as "Team saved."
- **Forbidden and not found:** handled by the branded 403 and 404 pages (X4), not by a blank page.

## 5. Copy
- Use the glossary in `ui-ux-standard` section 8. Button text is a verb that names the result.
- No developer terms, no internal IDs, no raw enum codes. Map codes to words in the view or a template filter, never in the template text.

## 6. Forms and dialogs
- Use `_form_fields.html` for every form. Put required markers in the label text.
- Destructive buttons use `button.danger` and open the shared confirm dialog with what breaks and whether it can be undone.
- Keep the primary button left, "Cancel" beside it.

## 7. Behaviour
- Works without JavaScript for the main action (plain POST).
- HTMX swaps keep focus on the element the user used, and announce results in a live region.
- New script: plain functions in `static/js/`. No new library without approval.

## 8. Test it
- Backend: add or update a view test that checks the page renders the empty, error and success text, and that a user from another organization gets 404 (`tenant-isolation-tests`). Tests for role-based hiding of actions live beside the view tests.
- Run `cd monitoring-platform && .venv/bin/python manage.py test` (Windows: `.venv\Scripts\python manage.py test`).
- Check the page in the browser with `ui-ux-review`. A test passing does not prove the page looks right.

## 9. Finish
- Run `ui-ux-review` on the changed pages and fix every Blocker and Major item.
- Note in the action-log entry which pages changed and which review items were checked.

**Why:** Pages built from one set of parts stay consistent without each author remembering the rules.

**How to apply:** Follow the steps in order; do not skip step 1, because the who, the question and the states are what decide the layout.
