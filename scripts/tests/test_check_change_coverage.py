"""Tests for the commit gate on both Windows and macOS (ENV-4.1).

Run them from the repository root with:  python -m unittest discover -s scripts/tests -v
"""
import importlib.util
import io
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".githooks" / "pre-commit"

spec = importlib.util.spec_from_file_location("check_change_coverage", ROOT / "scripts" / "check_change_coverage.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

WIN = "\\"  # coverage writes this between folders on Windows


def run_report(report, added):
    with redirect_stdout(io.StringIO()):
        return gate.report_half("monitoring-platform", report, added)


def one_file_report(key, executed=(10,), missing=()):
    return {"files": {key: {"executed_lines": list(executed), "missing_lines": list(missing),
                            "executed_branches": [], "missing_branches": []}}}


class CoverageKeyTests(unittest.TestCase):
    def test_backslash_keys_become_slash_keys(self):
        report = {"files": {f"organizations{WIN}views.py": {}, f"a{WIN}b{WIN}c.py": {}}}
        self.assertEqual(set(gate.files_by_git_path(report)), {"organizations/views.py", "a/b/c.py"})

    def test_slash_keys_stay_the_same(self):
        report = {"files": {"organizations/views.py": {"x": 1}}}
        self.assertEqual(gate.files_by_git_path(report), {"organizations/views.py": {"x": 1}})

    def test_the_file_data_is_kept_with_its_key(self):
        report = {"files": {f"a{WIN}b.py": {"executed_lines": [3]}}}
        self.assertEqual(gate.files_by_git_path(report)["a/b.py"], {"executed_lines": [3]})


class ReportHalfTests(unittest.TestCase):
    added = {"monitoring-platform/organizations/views.py": {10: "x = 1"}}

    def test_a_windows_style_key_is_found_and_its_coverage_counted(self):
        covered, total, problems = run_report(one_file_report(f"organizations{WIN}views.py"), self.added)
        self.assertEqual((covered, total, problems), (1, 1, []))

    def test_a_macos_style_key_is_found_and_its_coverage_counted(self):
        covered, total, problems = run_report(one_file_report("organizations/views.py"), self.added)
        self.assertEqual((covered, total, problems), (1, 1, []))

    def test_an_uncovered_changed_line_is_still_counted_as_missed_on_both_key_styles(self):
        for key in (f"organizations{WIN}views.py", "organizations/views.py"):
            covered, total, _ = run_report(one_file_report(key, executed=(), missing=(10,)), self.added)
            self.assertEqual((covered, total), (0, 1), key)

    def test_a_file_that_is_really_missing_from_the_report_is_still_reported(self):
        _, _, problems = run_report(one_file_report(f"other{WIN}file.py"), self.added)
        self.assertEqual(len(problems), 1)
        self.assertIn("not found in the coverage data", problems[0])

    def test_three_uncovered_statements_in_a_windows_key_file_still_block(self):
        added = {"monitoring-platform/organizations/views.py": {1: "a", 2: "b", 3: "c"}}
        report = one_file_report(f"organizations{WIN}views.py", executed=(), missing=(1, 2, 3))
        _, _, problems = run_report(report, added)
        self.assertEqual(len(problems), 1)
        self.assertIn("no test reaches", problems[0])


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "needs sh and git")
class HookTests(unittest.TestCase):
    """The hook must skip a Python that does not run (the Windows Store stub) and use one that does."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bin = Path(folder.name)

    def fake(self, name, works):
        path = self.bin / name
        body = 'echo "RAN-' + name + ' $@"\n' if works else "echo 'Python was not found' >&2\nexit 9\n"
        if works:
            body = 'case "$1" in --version) echo "Python 3.0"; exit 0;; esac\n' + body
        path.write_text("#!/bin/sh\n" + body, encoding="utf-8", newline="\n")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def run_hook(self):
        git_folder = str(Path(shutil.which("git")).parent)
        sh_folder = str(Path(shutil.which("sh")).parent)
        env = dict(os.environ, PATH=os.pathsep.join([str(self.bin), git_folder, sh_folder]))
        return subprocess.run([shutil.which("sh"), str(HOOK)], cwd=ROOT, env=env, capture_output=True, text=True)

    def test_a_python3_that_does_not_run_is_skipped_and_python_is_used(self):
        self.fake("python3", works=False)
        self.fake("python", works=True)
        result = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RAN-python scripts/check_change_coverage.py", result.stdout)

    def test_a_python3_that_runs_is_used_first(self):
        self.fake("python3", works=True)
        self.fake("python", works=True)
        result = self.run_hook()
        self.assertIn("RAN-python3 scripts/check_change_coverage.py", result.stdout)
        self.assertNotIn("RAN-python ", result.stdout)

    def test_with_no_working_python_the_commit_is_blocked_with_a_clear_message(self):
        self.fake("python3", works=False)
        self.fake("python", works=False)
        result = self.run_hook()
        self.assertEqual(result.returncode, 1)
        self.assertIn("no working Python", result.stderr)
        self.assertNotIn("RAN-", result.stdout)


if __name__ == "__main__":
    unittest.main()
