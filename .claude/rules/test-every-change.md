# Rule: Every change is tested to find what breaks it

Tests exist to find loopholes and edge cases in our changes, not to turn the suite green.

- Every change to Python code in `agent/winagent/` or `monitoring-platform/` comes with tests written by the `adversarial-tests` skill, in the same commit.
- Write the tests from the **intended behavior** (the ticket's Acceptance lines, the rules, the contract), not from the code you just wrote. A test that only repeats what the code does proves nothing.
- Each test must be able to fail. If you cannot name the bug a test would catch, delete it or rewrite it.
- Do not overfit:
  - Assert on behavior the user, the agent or another app can observe (responses, records, audit entries, events sent), not private helpers or call counts, unless the call itself is the requirement (for example "no HTTP call when policy is off").
  - Do not copy the implementation's arithmetic into the test. Use known inputs and hand-worked expected values.
  - Do not loosen an assertion, add a sleep, or mock out the code under test to make a test pass.
- When a test finds a bug, fix the code, not the test. If the test was wrong, say why in the commit or action log.
- Changed lines must reach **90% line-and-branch coverage**. The pre-commit gate (`scripts/check_change_coverage.py`, run by `.githooks/pre-commit`) blocks the commit otherwise. See the `commit-coverage-gate` skill.
- Coverage is the floor, not the goal. 100% coverage with weak assertions still fails this rule.
- Never bypass the gate: no `git commit --no-verify` or `-n`, no `SKIP` variables, no deleting or editing the hook to get a commit through.
- `# pragma: no cover` is allowed only for code that cannot run on the test machine (Windows API calls in `agent/winagent/platform_win.py`, `tray.py`) and must carry a reason: `# pragma: no cover - Windows API`. The gate rejects a bare pragma. Keep the logic around such calls in testable functions.

**Why:** Tests written to pass hide bugs. In a monitoring product a missed edge case can leak one organization's data, double-count activity or capture a screenshot outside policy.

**How to apply:** Use the `adversarial-tests` skill while building, and the `commit-coverage-gate` skill before every commit. Related: [[tenant-isolation]], [[privacy-no-keystrokes]], [[sync-and-idempotency]].
