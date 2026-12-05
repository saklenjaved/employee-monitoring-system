---
name: adversarial-tests
description: Write tests for a new or changed feature whose only goal is to find loopholes, edge cases and rule violations in that change, not to make the suite pass. Use for every code change in agent/ or monitoring-platform/, before committing, and whenever asked to write or improve tests.
---

# Adversarial tests

Think like an attacker, a confused user and a flaky network. Your job is to break the change. A green run only counts if the tests tried hard to fail.

## 1. Know what the change must do (before reading the code)
- Write down the intended behavior from the ticket's **Acceptance** lines in `docs/todo.md`, the feature row in `docs/architecture-and-features.md` §7, `contracts/` and `.claude/rules/`.
- List the change's inputs, outputs, who can call it, and what it writes (records, audit entries, events, files, emails).
- Then read the diff (`git diff` and `git diff --cached`) to find every new branch, condition and error path.

## 2. Build an attack list
Go through each heading and write at least one concrete case where it applies. Skip a heading only if it truly cannot apply, and say why in the report.

**Who is asking (backend)**
- Another organization's user, record ID or device. Expect "not found" or "forbidden" and no data.
- Each role: Super Admin, Admin, Manager of another team, Employee asking for someone else, anonymous, deactivated user, revoked device.
- `organization_id` or `employee_id` sent in the body, query or URL, which must be ignored.

**What is sent**
- Missing, empty, `None`, wrong type, unknown extra fields, very long strings, Unicode and emoji, whitespace-only, HTML or script text in names.
- Numbers: 0, negative, the exact minimum and maximum, one past each edge, floats where ints are expected.
- IDs that do not exist, IDs that are deleted or soft-deleted, duplicate submissions.

**Time**
- Midnight and day boundaries in IST, monitoring-hours edges (exactly at start and end), DST in the client's zone, clocks skewed into the future or past, expired tokens and setup windows, a token used one second after expiry.

**Repetition and order**
- The same request twice (idempotency, duplicate `event_id`), retries after a timeout, out-of-order events, two requests racing for the same record, re-posting a form.

**Failure**
- Network drop, server 4xx and 5xx, slow response, S3 or email failure, database error mid-transaction. Check nothing half-written remains and no audit entry claims success.

**State**
- Feature switched off, policy changed mid-session, employee excluded or deactivated, device revoked, queue full or at its age limit, empty lists, first and last item.

**Privacy and security (always)**
- No typed text, keystrokes, clipboard or window content beyond what the rule allows reaches an event, a log or the audit log.
- No token, signed URL or secret in logs, errors or responses.
- Screenshots: no capture when any policy check fails; no image through Django; local file deleted.
- Denied access writes no success audit entry and returns no data.

## 3. Write the tests
- Agent: pytest in `agent/tests/`, with the fakes in `tests/fakes.py` and `tests/fake_http.py`. Backend: Django `TestCase` in the app's `tests/` package, reusing `accounts/tests/factories.py`.
- One behavior per test. Name it after the attack: `test_manager_of_other_team_gets_404_for_timeline`.
- Assert the **observable** result: status code, response body, records in the database, audit rows, events queued or sent, log text. Also assert what must **not** happen (no record created, no HTTP call, no audit entry).
- Expected values are worked out by hand from the requirement, never computed by calling the code under test or copying its formula.
- Mock only the boundary (Windows APIs, network, S3, email, clock). Never mock the function you are testing.
- No sleeps. Control time with the clock fakes or Django's time override.

## 4. Check the tests can fail
For each important test, prove it bites: temporarily break the line it protects (flip a condition, drop the organization filter, remove the audit call), run the test, see it fail, then restore the code. Do this at least for every tenant, role, privacy and idempotency test. Never commit the broken code.

## 5. Run and react
- Run the new tests, then the whole suite for each half you touched (commands in `CLAUDE.md`).
- A failing test means a bug was found. Fix the code and keep the test. Change a test only if it was wrong about the requirement, and say why.
- If a test shows a gap that needs a product decision (an open `DEC-` item), stop and ask. Do not encode a guess in a test.

## 6. Report
- The attack list, with which cases found bugs and how they were fixed.
- Which tests were checked with a deliberate break (step 4).
- Anything not tested and why (for example Windows-only code checked on a Mac).
- Then run the `commit-coverage-gate` skill.
