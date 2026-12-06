---
name: commit-coverage-gate
description: Run both test suites and check that the lines changed in a commit reach 90% line-and-branch coverage before committing; the git pre-commit hook enforces the same check and blocks the commit if it fails. Use before every commit, when a commit is blocked by the hook, and when setting up a new clone.
---

# Commit coverage gate

`scripts/check_change_coverage.py` is the gate. `.githooks/pre-commit` runs it on every `git commit`, for Claude and for people. This skill is how to pass it honestly.

## What the gate does
1. Finds the Python files staged for commit and the exact lines added or changed.
2. For each half the commit touches (`agent/` or `monitoring-platform/`), runs that half's **whole** test suite under `coverage` with branch coverage. Any failing test blocks the commit.
3. Counts only the changed lines that can run (statements) and the branches that start on them. Test files, migrations and scripts are not measured.
4. Blocks the commit if:
   - any test fails;
   - changed-line coverage is under **90%**;
   - a changed file with 3 or more changed statements has **0%** coverage (an untested new module);
   - an added `# pragma: no cover` has no reason after it;
   - a staged Python file also has unstaged edits (the gate cannot tell which version it measured).
5. Prints each file's result and the uncovered line numbers and branches.

## Before committing
1. Run the gate yourself first: `python3 scripts/check_change_coverage.py` (Windows: `python scripts\check_change_coverage.py`). It checks what is staged, so `git add` first.
2. If it fails on coverage, read the uncovered lines and ask why no test reaches them. Each one is usually a missing edge case: an error path, a denied role, an empty input. Write those tests with the `adversarial-tests` skill. Do not write a test whose only purpose is to run a line.
3. If an uncovered line can never run, delete it rather than test it.
4. If it can only run on Windows, move the logic into a testable function and mark only the Windows API call with `# pragma: no cover - Windows API`.
5. Run the gate again, then commit.

## Never
- `git commit --no-verify` or `-n`, editing or deleting `.githooks/pre-commit`, lowering the 90% threshold, or adding files to the omit lists to pass. Only the user may change the gate, and the change is logged with the `docs-sync` skill.
- Weakening or deleting an existing test to make the gate pass.

## Set up a clone (once)
- `git config core.hooksPath .githooks`
- Both virtual environments must exist with the dev packages (they include `coverage`):
  - `cd monitoring-platform && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`
  - `cd agent && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
  - Windows: use `.venv\Scripts\pip`.
- If a venv is missing, the gate stops with a message saying which one.

## Windows and macOS
- The gate and the hook work on both. The hook uses the first of `python3`, `python` or `py -3` that really runs, so the Windows Store `python3` stub is skipped.
- The gate's own tests: `python -m unittest discover -s scripts/tests -v` from the repository root. Run them after any change to the gate or the hook.

## Limits (say so in reports)
- Only Python is measured. Templates, JavaScript and CSS changes are covered only by the tests that render them.
- Agent Windows-only code cannot run on macOS or Linux. It is checked by the `windows_manual` tests on a real PC (architecture §11.3).
- Coverage proves lines ran, not that the assertions are strong. The `adversarial-tests` skill covers that.
