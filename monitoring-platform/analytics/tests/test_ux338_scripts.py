"""UX-338: the local start script and the scheduled task keep the totals updating. Windows only.

Each script runs from a throwaway copy. Every command that would register a task, start a process,
stop a process or look at real ports is replaced by a PowerShell function first, so nothing on this PC changes.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

SCRIPTS = Path(settings.BASE_DIR) / "scripts"
POWERSHELL = shutil.which("powershell")
ON_WINDOWS = sys.platform == "win32" and bool(POWERSHELL)

SCHEDULE_HARNESS = r"""
$ErrorActionPreference = "Stop"
Import-Module ScheduledTasks   # first, so the functions below win over the real commands
function Register-ScheduledTask { param($TaskName, $Action, $Trigger, $Settings, [switch]$Force)
    @{ argument = $Action.Arguments; directory = $Action.WorkingDirectory
       interval = $Trigger.Repetition.Interval; duration = [string]$Trigger.Repetition.Duration
       noStartOnBattery = $Settings.DisallowStartIfOnBatteries; stopOnBattery = $Settings.StopIfGoingOnBatteries
    } | ConvertTo-Json | Set-Content -Encoding ascii $env:CAPTURE }
function Unregister-ScheduledTask { param($TaskName, $Confirm) throw "not expected" }
if ((Get-Command Register-ScheduledTask).ModuleName) { throw "the real command is still in place" }
& $env:SCRIPT
"""

START_HARNESS = r"""
$ErrorActionPreference = "Stop"
$global:calls = @()
function netstat { "  TCP    127.0.0.1:8443    0.0.0.0:0    LISTENING    1" }
function Start-Process { param($FilePath, $ArgumentList, $WorkingDirectory, $WindowStyle, [switch]$PassThru)
    $global:calls += @{ started = @($ArgumentList); directory = $WorkingDirectory }
    New-Object psobject -Property @{ Id = 4000000; HasExited = $false } }
function Stop-Process { param($Id, [switch]$Force, $ErrorAction) $global:calls += @{ stopped = $Id } }
foreach ($name in "Start-Process", "Stop-Process") {
    if ((Get-Command $name).CommandType -ne "Function") { throw "the real command is still in place" }
}
& $env:SCRIPT
ConvertTo-Json -Depth 4 @($global:calls) | Set-Content -Encoding ascii $env:CAPTURE
"""


def run_copy(script_name, harness):
    """Run one script from a temporary copy under the harness. Returns (captured JSON, server folder)."""
    with tempfile.TemporaryDirectory() as temp:
        server = Path(temp).resolve() / "copy of the server"
        (server / "scripts").mkdir(parents=True)
        (server / ".venv" / "Scripts").mkdir(parents=True)
        # A harmless stand-in for python.exe: it only says that it found no file with these names.
        shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "where.exe", server / ".venv" / "Scripts" / "python.exe")
        shutil.copy(SCRIPTS / script_name, server / "scripts" / script_name)
        wrapper = Path(temp) / "harness.ps1"
        wrapper.write_text(harness, encoding="ascii")
        capture = Path(temp) / "capture.json"
        environment = dict(os.environ, SCRIPT=str(server / "scripts" / script_name), CAPTURE=str(capture))
        # The Python process may have been started from PowerShell 7, whose module path breaks Windows PowerShell.
        environment.pop("PSModulePath", None)
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(wrapper)],
            env=environment, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120,
        )
        if not capture.exists():
            raise AssertionError(f"{script_name} did not finish: {result.stdout}\n{result.stderr}")
        return json.loads(capture.read_text(encoding="ascii")), os.path.basename(server)


@unittest.skipUnless(ON_WINDOWS, "needs Windows PowerShell")
class ScheduledTaskTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.task, cls.folder = run_copy("schedule_summaries.ps1", SCHEDULE_HARNESS)

    def test_the_task_builds_every_minute_without_ending(self):
        self.assertEqual(self.task["interval"], "PT1M")
        self.assertEqual(self.task["duration"], "")

    def test_the_task_runs_one_build_in_the_server_folder(self):
        self.assertTrue(self.task["argument"].endswith("manage.py build_summaries"), self.task["argument"])
        self.assertTrue(self.task["directory"].endswith(self.folder), self.task["directory"])

    def test_the_task_keeps_building_on_a_laptop_on_battery(self):
        self.assertEqual((self.task["noStartOnBattery"], self.task["stopOnBattery"]), (False, False))


@unittest.skipUnless(ON_WINDOWS, "needs Windows PowerShell")
class StartScriptTests(TestCase):
    def test_it_starts_a_repeating_build_within_two_minutes_and_stops_it_with_the_server(self):
        calls, folder = run_copy("start_local.ps1", START_HARNESS)
        builds = [call for call in calls if "build_summaries" in call.get("started", [])]
        self.assertEqual(len(builds), 1, calls)
        arguments = builds[0]["started"]
        self.assertTrue(builds[0]["directory"].endswith(folder))
        every = int(arguments[arguments.index("--every") + 1])
        self.assertTrue(0 < every <= 120, every)
        self.assertEqual([call["stopped"] for call in calls if "stopped" in call], [4000000])
        # The same arguments must be accepted by the real command, and a pass must come back round.
        with mock.patch("time.sleep", side_effect=KeyboardInterrupt) as sleep:
            output = StringIO()
            call_command(*arguments[1:], stdout=output)
        sleep.assert_called_once_with(every)
        self.assertIn("Rebuilt", output.getvalue())
