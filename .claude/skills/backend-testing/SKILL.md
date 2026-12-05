---
name: backend-testing
description: Testing, reproducing and debugging problems in the Django backend (monitoring-platform/), including tenant, role, audit and contract checks, without using real employee data. Use when writing backend tests or when a backend page, API or command fails or behaves unexpectedly. For the Windows agent, use testing-and-debugging.
---

# Backend testing

## Commands
- Whole suite: `cd monitoring-platform && .venv/bin/python manage.py test` (Windows: `.venv\Scripts\python`). The last known count is in `docs/architecture-and-features.md` §11.1.
- One app or test: `.venv/bin/python manage.py test screenshots` or `... test screenshots.tests.test_views.ClassName.test_name`.
- Settings check: `.venv/bin/python manage.py check`.
- Migrations: `.venv/bin/python manage.py makemigrations --check --dry-run` must report no changes before finishing.

## Writing tests
Decide *what* to test with the `adversarial-tests` skill. This section is *how* in Django.

1. **Tests live in each app's `tests/` package.** Reuse the helpers in `accounts/tests/factories.py` instead of building users and organizations by hand.
2. **Test the service function first,** then the view. Keep each test to one behavior.
3. **Every feature gets tenant and role tests.** Another organization's record returns "not found" or "forbidden" with no data, and each role sees only its scope. Use the `tenant-isolation-tests` skill.
4. **Audit.** For sensitive actions, assert that exactly one audit entry is written, and none for a denied attempt. See [[audit-sensitive-actions]].
5. **Contract.** For agent endpoints, assert the response shape matches `contracts/api-contract.yaml`. See [[api-contract-sync]].
6. **No real services.** Email, S3 and time are faked or overridden in tests. Never call Brevo or a real bucket from a test.
7. **Time zones.** Use fixed, time-zone-aware datetimes. Display is IST today (architecture §9.2), so test the boundary around midnight IST when a feature groups by day.

## Debugging
1. **Reproduce** with exact steps, the role and the URL. Write a failing test for it before fixing.
2. **Read the server log** and the traceback. Errors returned to users and the agent stay short with no stack trace.
3. **Check the data scope first.** Many bugs are a missing organization or role filter, or a lookup by ID alone.
4. **Use demo data, not real data.** `seed_demo` fills `demo.sqlite3` (select it with `SQLITE_PATH`). Never copy real employee data, screenshots or tokens into fixtures.
5. **Fix the cause,** run the failing test, then the whole suite.

## Report
- State the command and the result (passed, failed, skipped). If the UI was not checked in a browser, say so.
- Hand the change to the `backend-permission-reviewer` agent, then run the `docs-sync` skill.
