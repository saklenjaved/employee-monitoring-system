---
name: ui-information-architecture
description: Decide whether a screen or menu item should exist, what it shows, and where each record lives, before building it or when auditing the product's navigation. Produces a screen inventory, a redundancy matrix and a verdict (keep, merge, move, remove, decide) per screen. Use before any new page or menu item, before a dashboard change, and for a product-wide navigation review.
---

# UI information architecture

Looks and keyboard checks cannot tell you that a screen is unnecessary. This skill does. It follows `ui-ux-standard` section 0.

## 1. Inventory (read from the code, not from memory)
1. List the menu items per role from `templates/base.html`.
2. List every page the role can reach: `{% url %}` targets in `templates/` and the matching entries in each app's `urls.py`.
3. For each page write one row:

| Page | Role | Archetype | Job (one sentence) | Question or decision it supports | Objects listed or counted | Objects it can change | Other pages that show the same objects |
|---|---|---|---|---|---|---|---|

Rules for filling it in:
- **Archetype** is one of Dashboard, List, Detail, Form, Settings, Log. If it is two, it should be two pages.
- **Job** has no "and". "Shows organizations and Admins and activity" is three jobs.
- **Decision** is a real decision a person makes ("deactivate a silent organization"). "Be informed" is not one.

## 2. Redundancy matrix
Make a grid with the object kinds down the side (organization, Admin, person, team, device, screenshot, audit entry) and the pages across the top. Mark each cell **L** (lists), **C** (counts or links), **M** (manages: create, edit, deactivate).
- Each object kind has exactly one page with **L** and **M**. That is its home.
- Other pages may only have **C**, a link, or one "needs attention" exception row.
- Any other **L** is a duplicate. Any other **M** is a duplicate entry point.

## 3. Hierarchy check
- Draw the ownership tree (organization → Admins → people → teams → devices).
- Compare it with the menu. A child shown at the same level as its parent needs a stated cross-parent job, or it moves under the parent.

## 4. Role question check
For each role, write the top question from `ui-ux-standard` §0.2 (adjust with the owner). Then ask whether the landing page answers it in the first row. If not, record the gap and what data would answer it.

## 5. Lifecycle check
For each record type, write its class (Editable, Archive-only, Immutable). Search the UI for controls that break the class (delete on an archive-only or immutable record). A break is a **decision for the product owner**, not a quiet fix.

## 6. Verdict per screen
- **Keep:** job is clear, decision is real, no duplicate.
- **Merge:** the job is the same as another page. Name the page it merges into.
- **Move:** right content, wrong place (child under its parent).
- **Remove:** no decision, or a duplicate of its home.
- **Decide:** needs the owner (immutability, scope, a missing question).

## 7. Output
- The inventory table, the matrix and the verdict list, in the plan or the review report. Do not create a file in `docs/`.
- One ticket per **Merge**, **Move**, **Remove** and **Decide** verdict, written by the audit agents with the `UX-` prefix. **Decide** tickets are marked 🔒.
- Size the work: a screen change is `S` or `M`; a navigation change that moves pages is `M`.

## 8. Build rules that follow
- A new menu item needs a verdict of **Keep** and a matrix row with no duplicate.
- A dashboard is built last, after the pages it links to exist, and it shows only exceptions and linked counts.
- When a page is removed, redirect its URL to its home so bookmarks keep working, and update `docs/` and the agent contract if the URL was in it.

**Why:** A product that lists everything everywhere makes the user do the analysis. A navigation that mirrors the data model, with one home per record and a landing page that answers the role's question, is what makes software feel designed.

**How to apply:** Run before `ui-page-build` for any new screen, and from the `ui-ia-auditor` agent for a product-wide review. Related: [[ui-ux-standard]], [[ui-components]].
