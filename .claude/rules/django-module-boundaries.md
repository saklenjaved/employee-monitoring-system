# Rule: Django module boundaries

The backend (`monitoring-platform/`) is one Django project with clear internal apps. It is not a set of microservices. The app list and the state of each app are in `docs/architecture-and-features.md` §3.1.

Apps and their jobs:
- Built: `accounts` (also holds the `role_required` decorator), `organizations`, `workforce`, `devices`, `monitoring`, `screenshots`, `productivity`, `analytics`, `audit`, `common` (shared helpers only).
- Planned, not built: `attendance`, `reports`, `notifications`, `integrations`. Create one only when a ticket in `docs/todo.md` needs it.

Rules:
- Each app owns its own models. Do not write into another app's tables directly.
- Apps talk to each other through small service functions (for example `audit.services.record_event`).
- Views and API handlers stay short. Business logic lives in `services.py`.
- Long jobs (summaries, cleanup, reports) run as Django management commands, not inside web requests.
- Keep imports one way where possible. `analytics` may read from `monitoring`, but `monitoring` should not import `analytics`.
- `common` holds small helpers with no models of their own. Do not move feature logic into it.

**Why:** Clear boundaries keep the code readable for a beginner and easier to change safely.

**How to apply:** Use the `django-app-module` skill to create a new app. Related: [[beginner-friendly-style]], [[api-contract-sync]].
