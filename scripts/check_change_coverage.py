"""Pre-commit gate: the lines changed in this commit must be tested.

For each half of the repository that the staged changes touch (agent/ or
monitoring-platform/), this script runs that half's whole test suite under
coverage, then measures line-and-branch coverage of the staged, changed lines
only. It exits with 1 (and git refuses the commit) when:

- a test fails;
- coverage of the changed lines is below THRESHOLD;
- a changed file with MIN_LINES_FOR_ZERO_CHECK or more changed statements has 0% coverage;
- an added "# pragma: no cover" has no reason after it;
- a staged Python file also has unstaged edits.

Run it by hand with:  python3 scripts/check_change_coverage.py
It uses only the standard library. The test runs use each half's .venv.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

THRESHOLD = 90.0
MIN_LINES_FOR_ZERO_CHECK = 3

ROOT = Path(__file__).resolve().parent.parent

# Each half: where it lives, which files are measured, and how to run its tests.
# Paths in "measured" and "not_measured" are relative to the half's folder.
HALVES = {
    "agent": {
        "folder": "agent",
        "measured": ["winagent/"],
        "not_measured": [],
        "source": "winagent",
        "omit": "",
        "test_command": ["-m", "pytest", "-q", "-p", "no:cacheprovider"],
    },
    "monitoring-platform": {
        "folder": "monitoring-platform",
        "measured": [""],
        "not_measured": ["tests/", "migrations/", "scripts/", ".venv/", "manage.py"],
        "source": ".",
        "omit": "*/migrations/*,*/tests/*,.venv/*,scripts/*,manage.py",
        "test_command": ["manage.py", "test"],
    },
}

PRAGMA = re.compile(r"#\s*pragma:\s*no\s*cover(.*)$")


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout


def staged_files():
    output = git("diff", "--cached", "--name-only", "--diff-filter=ACMRD")
    return [line for line in output.splitlines() if line]


def unstaged_files():
    output = git("diff", "--name-only")
    return set(line for line in output.splitlines() if line)


def added_lines_by_file():
    """Return {path: {line_number: text}} for lines added or changed in the staged diff."""
    diff = git("diff", "--cached", "-U0", "--diff-filter=ACMR", "--", "*.py")
    result = {}
    current_file = None
    line_number = 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current_file = None if line.endswith("/dev/null") else line[6:]
            if current_file:
                result.setdefault(current_file, {})
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            line_number = int(match.group(1))
        elif line.startswith("+") and current_file:
            result[current_file][line_number] = line[1:]
            line_number += 1
    return result


def half_for_path(path):
    for name, half in HALVES.items():
        if path.startswith(half["folder"] + "/"):
            return name
    return None


def is_measured(half_name, path):
    half = HALVES[half_name]
    relative = path[len(half["folder"]) + 1:]
    if not relative.endswith(".py"):
        return False
    if any(relative.startswith(prefix) or "/" + prefix in "/" + relative for prefix in half["not_measured"]):
        return False
    return any(relative.startswith(prefix) for prefix in half["measured"])


def venv_python(half_name):
    folder = ROOT / HALVES[half_name]["folder"]
    for candidate in (folder / ".venv" / "bin" / "python", folder / ".venv" / "Scripts" / "python.exe"):
        if candidate.exists():
            return candidate
    return None


def run_suite_with_coverage(half_name, json_path):
    """Run the half's tests under coverage. Return True when every test passed."""
    half = HALVES[half_name]
    folder = ROOT / half["folder"]
    python = str(venv_python(half_name))
    data_file = str(json_path) + ".data"
    environment = dict(os.environ, COVERAGE_FILE=data_file)
    run = [python, "-m", "coverage", "run", "--branch", "--source=" + half["source"]]
    if half["omit"]:
        run.append("--omit=" + half["omit"])
    print(f"\n== {half_name}: running the whole test suite under coverage ...", flush=True)
    tests = subprocess.run(run + half["test_command"], cwd=folder, env=environment)
    subprocess.run(
        [python, "-m", "coverage", "json", "-q", "-o", str(json_path)],
        cwd=folder, env=environment, check=True,
    )
    return tests.returncode == 0


def files_by_git_path(report):
    """Return the coverage report's files keyed with "/" paths, like git prints them.

    On Windows coverage writes file names with backslashes. On macOS and Linux it
    writes "/". Git always uses "/", so we change the keys to match.
    """
    return {name.replace("\\", "/"): file_report for name, file_report in report["files"].items()}


def measure_file(file_report, changed_lines):
    """Count covered and total units (statements and branches) on the changed lines."""
    executed = set(file_report.get("executed_lines", []))
    missing = set(file_report.get("missing_lines", []))
    covered_lines = sorted(changed_lines & executed)
    missed_lines = sorted(changed_lines & missing)
    covered_branches = [b for b in file_report.get("executed_branches", []) if b[0] in changed_lines]
    missed_branches = [b for b in file_report.get("missing_branches", []) if b[0] in changed_lines]
    return {
        "statements": len(covered_lines) + len(missed_lines),
        "covered": len(covered_lines) + len(covered_branches),
        "total": len(covered_lines) + len(missed_lines) + len(covered_branches) + len(missed_branches),
        "missed_lines": missed_lines,
        "missed_branches": missed_branches,
    }


def bare_pragmas(added):
    """Return 'path:line' for every added '# pragma: no cover' with no reason."""
    problems = []
    for path, lines in added.items():
        for number, text in lines.items():
            match = PRAGMA.search(text)
            if match and not match.group(1).strip(" -:"):
                problems.append(f"{path}:{number}")
    return problems


def report_half(half_name, report, added):
    """Print one half's result. Return (covered, total, problems)."""
    folder = HALVES[half_name]["folder"]
    covered_sum = 0
    total_sum = 0
    problems = []
    files = files_by_git_path(report)
    for path, lines in sorted(added.items()):
        if half_for_path(path) != half_name or not is_measured(half_name, path):
            continue
        relative = path[len(folder) + 1:]
        file_report = files.get(relative)
        if file_report is None:
            problems.append(f"{path}: not found in the coverage data (never imported by any test?)")
            continue
        result = measure_file(file_report, set(lines))
        if result["total"] == 0:
            continue
        percent = 100.0 * result["covered"] / result["total"]
        covered_sum += result["covered"]
        total_sum += result["total"]
        print(f"   {percent:5.1f}%  {path}  ({result['covered']}/{result['total']} changed lines and branches)")
        if result["missed_lines"]:
            print(f"           uncovered lines: {', '.join(str(n) for n in result['missed_lines'])}")
        if result["missed_branches"]:
            arcs = ", ".join(f"{a}->{b if b > 0 else 'exit'}" for a, b in result["missed_branches"])
            print(f"           branches never taken: {arcs}")
        if result["covered"] == 0 and result["statements"] >= MIN_LINES_FOR_ZERO_CHECK:
            problems.append(f"{path}: {result['statements']} changed statements and no test reaches any of them")
    return covered_sum, total_sum, problems


def main():
    staged = staged_files()
    halves_touched = sorted(set(filter(None, (half_for_path(path) for path in staged))))
    if not halves_touched:
        print("Coverage gate: no agent or platform files staged. Nothing to check.")
        return 0

    problems = []
    partly_staged = sorted(path for path in unstaged_files() & set(staged) if path.endswith(".py"))
    for path in partly_staged:
        problems.append(f"{path}: has unstaged edits too. Stage or stash them so the gate measures the committed version.")
    for half_name in halves_touched:
        if venv_python(half_name) is None:
            problems.append(f"{HALVES[half_name]['folder']}/.venv is missing. Set it up as in the commit-coverage-gate skill.")
    added = added_lines_by_file()
    problems += [f"{where}: '# pragma: no cover' needs a reason, e.g. '# pragma: no cover - Windows API'" for where in bare_pragmas(added)]
    if problems:
        return fail(problems)

    covered_sum = 0
    total_sum = 0
    with tempfile.TemporaryDirectory() as temp_folder:
        for half_name in halves_touched:
            json_path = Path(temp_folder) / f"{half_name}.json"
            if not run_suite_with_coverage(half_name, json_path):
                problems.append(f"{half_name}: tests failed (see the output above)")
            report = json.loads(json_path.read_text())
            # On Windows coverage writes "accounts\forms.py"; the gate looks files up with "/".
            report["files"] = {name.replace("\\", "/"): data for name, data in report["files"].items()}
            print(f"\n== {half_name}: coverage of the changed lines")
            covered, total, half_problems = report_half(half_name, report, added)
            covered_sum += covered
            total_sum += total
            problems += half_problems

    if total_sum == 0:
        print("\nNo changed statements to measure (only tests, docs, templates or non-code lines changed).")
    else:
        percent = 100.0 * covered_sum / total_sum
        print(f"\nChanged-line coverage: {percent:.1f}% ({covered_sum}/{total_sum}). Required: {THRESHOLD:.0f}%.")
        if percent < THRESHOLD:
            problems.append(f"changed-line coverage {percent:.1f}% is below {THRESHOLD:.0f}%")

    if problems:
        return fail(problems)
    print("Coverage gate passed.")
    return 0


def fail(problems):
    print("\nCOMMIT BLOCKED by the coverage gate:")
    for problem in problems:
        print(f" - {problem}")
    print("Write tests that try to break the change (skill: adversarial-tests), then commit again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
