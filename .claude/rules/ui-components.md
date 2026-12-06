# Rule: Shared UI components and tokens

The web UI has one design system. It lives in `monitoring-platform/templates/base.html` (design tokens and component CSS) and in the shared includes under `templates/includes/`. Every page uses these pieces. A page never invents its own version.

## Tokens
- Colours, radii, shadows, fonts and widths come from the `:root` variables in `base.html` (`--c-*`, `--radius*`, `--shadow*`, `--font`, `--content-max`). Both themes define every token.
- No hard-coded colour in a template or a `style=""` attribute. No inline `style` for layout or spacing; add a class.
- Status colours always come with a text label or icon. Category colours (`--cat-*`) are used only for the classification categories.
- To change the look of the whole product, change a token, not each page.

## Shared pieces (use these, in this order of preference)
| Need | Use |
|---|---|
| Page title, subtitle, primary action | `.page-header` block at the top of `content` |
| Breadcrumb trail | `{% block crumbs %}` and `{% block crumb %}` (already in `base.html`) |
| Section card | `.card` with a `.section-title` heading |
| Stat tiles | `.tiles` / `.tile` |
| List page | `includes/_list_bar.html` (search and filters), the `.data-table` class, `includes/_list_footer.html` (count and pager), `includes/_list_head.html` |
| Form | `includes/_form_fields.html` for every Django form. No raw `form.as_p`. (ticket X7) |
| Status pill | `.status` with `.ok`, `.wait` or `.bad` plus the words |
| Category badge | `.badge` with `.cat-*` |
| Row or card action | `.btn-sm` with `.btn-view`, `.btn-activate`, `.btn-deactivate` |
| Primary and secondary buttons | `button` (primary, one per section), `button.secondary`, `button.danger` for destructive actions |
| Confirmation | one shared confirm dialog (`.modal-backdrop` / `.modal`). Used for every destructive or setup-breaking action (ticket X8). Do not use the browser `confirm()` box. |
| Toast message | Django messages, rendered by `base.html` |
| Empty state | `.empty` block: one sentence, one action (to be added to `base.html` when first used; see the ui-page-build skill) |
| Dashboard figures | the shared chart helpers in `static/js/app.js` |

If a need is not covered, add the piece to the shared place first (include or `base.html`), then use it. Do not copy a block into a second template.

## Layout rules
- One `{% block content %}` per page. Pages extend `base.html`.
- Auth pages (sign-in, password) use the `public_page` layout with no sidebar. Do not add navigation to them.
- Max content width is `--content-max`. Do not change it on one page.
- Two-column layouts use `.grid-2` and collapse to one column below 800 px.

## Confirmation dialog contract
- Title: the action in words ("Revoke this device?").
- Body: what happens, what stops, and whether it can be undone. Mention the count when many items are affected.
- Buttons: the danger action (`button.danger`) on the right with the action verb, "Cancel" on the left (`button.secondary`). Focus starts on Cancel for irreversible actions.
- Escape and the close button cancel. Focus returns to the trigger.

## Forms
- Field order follows the task. Group related fields under a heading with `<fieldset>` and `<legend>`.
- Help text is a `.help` paragraph under the field.
- Errors use `.field-error` next to the field and a summary at the top of the form for screen readers.

## Scripts
- Interactive behaviour lives in `static/js/app.js` or `static/js/shell.js`. Plain functions, no framework, no new library without approval (beginner-friendly-style rule).
- Progressive enhancement: a page must work with JavaScript off for its main action (a form POST). HTMX is an enhancement, not the only path.
- Do not add a third-party script or font without approval. Note: the page currently loads HTMX and Chart.js from a CDN. Moving them to local static files is a tracked follow-up, not something to add more of.

## Checks before a component change
- Both themes and 375 px checked.
- The component is used on at least two pages, or it is documented as the one place for that need.
- `ui-ux-review` checklist run on every page that uses it.

**Why:** One design system is what makes the product look finished. Copies drift, and drifted copies are where contrast, focus and wording bugs come from.

**How to apply:** Check this rule before editing any template. Related: [[ui-ux-standard]], [[beginner-friendly-style]], [[django-module-boundaries]].
