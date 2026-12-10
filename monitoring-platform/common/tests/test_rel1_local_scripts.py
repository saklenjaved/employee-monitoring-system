"""REL-1: the local Windows scripts in monitoring-platform/scripts, run from a throwaway copy. Windows only.

The copy has spaces in its path and stub pip, manage.py and hypercorn, so the real databases, .env, certificates,
scheduled tasks and ports 8000 and 8443 are never touched.
"""
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

SCRIPTS = Path(settings.BASE_DIR) / "scripts"
POWERSHELL = shutil.which("powershell")
OPENSSL = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
ON_WINDOWS = sys.platform == "win32" and bool(POWERSHELL)

STUB_PIP = """import json, os, sys
with open(os.path.join(os.getcwd(), "calls.jsonl"), "a") as log:
    log.write(json.dumps({"argv": ["pip"] + sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
"""

# Records what it was asked to do and which database Django would have opened (BASE_DIR / SQLITE_PATH).
STUB_MANAGE = """import json, os, sys, time
from pathlib import Path
base = Path(__file__).resolve().parent
command = sys.argv[1]
database = str(base / os.environ.get("SQLITE_PATH", "db.sqlite3"))
with open(base / "calls.jsonl", "a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(), "database": database}) + "\\n")
if command == os.environ.get("STUB_FAIL"):
    sys.exit(1)
if command == "build_summaries" and "--every" in sys.argv:
    (base / "summaries.pid").write_text(str(os.getpid()))
    time.sleep(90)
if command == "runserver":
    for _ in range(600):
        if (base / "summaries.pid").exists():
            break
        time.sleep(0.05)
"""

STUB_HYPERCORN = """import json, os, sys
with open(os.path.join(os.getcwd(), "hypercorn.json"), "w") as log:
    json.dump({"argv": sys.argv[1:], "cwd": os.getcwd(), "settings": os.environ.get("DJANGO_SETTINGS_MODULE")}, log)
"""

LISTENER = """import os, socket, sys
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen()
print(s.getsockname()[1], os.getpid(), flush=True)
sys.stdin.read()
"""


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def is_running(pid):
    result = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, timeout=60)
    return str(pid) in result.stdout.split()


@unittest.skipUnless(ON_WINDOWS, "needs Windows PowerShell")
class ScriptCase(SimpleTestCase):
    folder_name = "copy of the repo"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template_folder = tempfile.TemporaryDirectory()
        cls.venv_template = Path(cls.template_folder.name) / ".venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(cls.venv_template)], check=True, timeout=180)
        site = cls.venv_template / "Lib" / "site-packages"
        for name, body in (("pip", STUB_PIP), ("hypercorn", STUB_HYPERCORN)):
            (site / name).mkdir()
            (site / name / "__init__.py").write_text("")
            (site / name / "__main__.py").write_text(body)

    @classmethod
    def tearDownClass(cls):
        cls.template_folder.cleanup()
        super().tearDownClass()

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / self.folder_name
        self.platform = self.root / "monitoring-platform"
        self.scripts = self.platform / "scripts"
        self.elsewhere = Path(folder.name) / "elsewhere"
        self.scripts.mkdir(parents=True)
        self.elsewhere.mkdir()
        for script in SCRIPTS.glob("*.ps1"):
            shutil.copy(script, self.scripts)
        shutil.copytree(self.venv_template, self.platform / ".venv")
        (self.platform / "manage.py").write_text(STUB_MANAGE)
        (self.platform / "requirements.txt").write_text("")

    def powershell(self, script, *args, **env):
        environment = {k: v for k, v in os.environ.items()
                       if k not in ("SQLITE_PATH", "DJANGO_SETTINGS_MODULE", "STUB_FAIL")}
        environment.update(env)
        output = self.root / "output.txt"
        # A file, not a pipe: a background process that outlives the script would keep a pipe open.
        with open(output, "w") as stream:
            result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script), *args],
                stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                cwd=self.elsewhere, env=environment, timeout=180,
            )
        result.output = output.read_text(errors="replace")
        return result

    def calls(self):
        log = self.platform / "calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def replace_in_script(self, name, old, new):
        path = self.scripts / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def listener(self):
        process = subprocess.Popen([sys.executable, "-c", LISTENER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.communicate, timeout=60)
        port, pid = process.stdout.readline().split()
        process.listening_pid = int(pid)  # the venv launcher starts the real python as a child
        return process, int(port)


class SetupLocalTests(ScriptCase):
    def setUp(self):
        super().setUp()
        self.real_database = self.platform / "db.sqlite3"
        self.real_database.write_bytes(b"REAL ACCOUNTS")

    def setup_local(self, *args, **env):
        return self.powershell(self.scripts / "setup_local.ps1", *args, **env)

    def assert_real_database_refused(self, *args):
        result = self.setup_local(*args)
        self.assertTrue(self.real_database.exists(), "db.sqlite3 was deleted:\n" + result.output)
        self.assertEqual(self.real_database.read_bytes(), b"REAL ACCOUNTS")
        opened = [c["database"] for c in self.calls() if "database" in c]
        reached = [d for d in opened if Path(d).exists() and Path(d).samefile(self.real_database)]
        self.assertEqual(reached, [], "Django was pointed at db.sqlite3:\n" + result.output)
        self.assertNotEqual(result.returncode, 0, result.output)

    def test_setup_from_another_folder_installs_migrates_and_seeds_the_demo_database(self):
        result = self.setup_local()
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual([c["argv"][:2] for c in self.calls()],
                         [["pip", "install"], ["migrate", "--noinput"], ["seed_demo"]])
        self.assertEqual({Path(c["cwd"]) for c in self.calls()}, {self.platform})
        self.assertEqual({c["database"] for c in self.calls()[1:]}, {str(self.platform / "demo.sqlite3")})
        self.assertEqual(list(self.elsewhere.iterdir()), [])

    def test_a_session_pointing_at_the_real_database_is_overridden(self):
        result = self.setup_local(SQLITE_PATH="db.sqlite3")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual({c["database"] for c in self.calls()[1:]}, {str(self.platform / "demo.sqlite3")})

    def test_closing_message_names_the_folder_that_exists(self):
        result = self.setup_local()
        folders = [line.strip()[3:] for line in result.output.splitlines() if line.strip().startswith("cd ")]
        self.assertEqual(folders, ["monitoring-platform"])
        self.assertTrue((self.root / folders[0]).is_dir())

    def test_fresh_deletes_only_the_demo_database(self):
        (self.platform / "demo.sqlite3").write_bytes(b"old demo")
        result = self.setup_local("-Fresh")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertFalse((self.platform / "demo.sqlite3").exists())
        self.assertEqual(self.real_database.read_bytes(), b"REAL ACCOUNTS")

    def test_a_failed_migration_stops_the_setup_and_does_not_say_ready(self):
        result = self.setup_local(STUB_FAIL="migrate")
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertNotIn("Ready.", result.output)
        self.assertNotIn(["seed_demo"], [c["argv"] for c in self.calls()])

    def test_an_empty_database_name_is_refused(self):
        # An empty SQLITE_PATH would make Django fall back to db.sqlite3.
        self.assert_real_database_refused("-Database", "")

    def test_a_wildcard_that_matches_the_real_database_is_refused(self):
        self.assert_real_database_refused("-Fresh", "-Database", "db.sqlite[3]")

    def test_a_drive_relative_name_of_the_real_database_is_refused(self):
        self.assert_real_database_refused("-Database", self.platform.drive + "db.sqlite3")

    def test_the_real_database_by_name_is_refused(self):
        self.assert_real_database_refused("-Fresh", "-Database", "db.sqlite3")

    def test_the_real_database_in_capitals_is_refused(self):
        self.assert_real_database_refused("-Fresh", "-Database", "DB.SQLITE3")

    def test_the_real_database_with_a_dot_backslash_prefix_is_refused(self):
        self.assert_real_database_refused("-Fresh", "-Database", ".\\db.sqlite3")

    def test_the_real_database_with_a_dot_slash_prefix_is_refused(self):
        self.assert_real_database_refused("-Database", "./db.sqlite3")

    def test_the_real_database_by_full_path_is_refused(self):
        self.assert_real_database_refused("-Database", str(self.real_database))

    def test_fresh_with_a_trailing_dot_does_not_delete_the_real_database(self):
        self.assert_real_database_refused("-Fresh", "-Database", "db.sqlite3.")

    def test_the_real_database_with_a_trailing_dot_is_refused(self):
        self.assert_real_database_refused("-Database", "db.sqlite3.")


class StartLocalTests(ScriptCase):
    def prepare(self, server_port):
        _, api_port = self.listener()  # stands for the agent API, so no new window is opened
        self.replace_in_script("start_local.ps1", "8443", str(api_port))
        self.replace_in_script("start_local.ps1", "8000", str(server_port))

    def test_a_busy_port_is_refused_before_anything_starts(self):
        occupant, port = self.listener()
        self.prepare(port)
        result = self.powershell(self.scripts / "start_local.ps1")
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIn(str(occupant.listening_pid), result.output.replace("\n", ""))
        self.assertIsNone(occupant.poll())
        self.assertEqual(self.calls(), [])

    def test_server_and_summaries_start_in_the_platform_folder_and_summaries_stop_with_it(self):
        port = free_port()
        self.prepare(port)
        result = self.powershell(self.scripts / "start_local.ps1")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(sorted(c["argv"][0] for c in self.calls()), ["build_summaries", "runserver"])
        self.assertEqual({Path(c["cwd"]) for c in self.calls()}, {self.platform})
        self.assertIn(["runserver", f"127.0.0.1:{port}"], [c["argv"] for c in self.calls()])
        pid = int((self.platform / "summaries.pid").read_text())
        self.assertFalse(is_running(pid), "the summary builder kept running after the server stopped")


@unittest.skipUnless(ON_WINDOWS and Path(OPENSSL).exists(), "needs Windows PowerShell and openssl")
class CertificateAndHttpsTests(ScriptCase):
    def setUp(self):
        super().setUp()
        self.certs = self.platform / "certs"
        self.port = free_port()
        self.replace_in_script("run_https.ps1", "8443", str(self.port))

    def openssl(self, *args):
        return subprocess.run([OPENSSL, *args], capture_output=True, text=True, timeout=120)

    def verifies(self):
        return self.openssl("verify", "-CAfile", str(self.certs / "rootCA.pem"), str(self.certs / "cert.pem")).returncode == 0

    def make_certificates(self):
        result = self.powershell(self.scripts / "make_demo_cert.ps1")
        self.assertEqual(result.returncode, 0, result.output)

    def self_signed(self, days):
        done = self.openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", str(days), "-subj", "/CN=localhost",
                            "-keyout", str(self.certs / "key.pem"), "-out", str(self.certs / "cert.pem"))
        self.assertEqual(done.returncode, 0, done.stderr)

    def handshake(self, name):
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(self.certs / "cert.pem", self.certs / "key.pem")
        client = ssl.create_default_context(cafile=str(self.certs / "rootCA.pem"))
        client.verify_flags |= ssl.VERIFY_X509_STRICT
        to_server, to_client = ssl.MemoryBIO(), ssl.MemoryBIO()
        ends = [client.wrap_bio(to_client, to_server, server_hostname=name),
                server.wrap_bio(to_server, to_client, server_side=True)]
        for _ in range(10):
            for end in ends:
                try:
                    end.do_handshake()
                except ssl.SSLWantReadError:
                    pass
        self.assertIsNotNone(ends[0].version())

    def test_the_certificate_is_trusted_for_every_local_name(self):
        self.make_certificates()
        for name in ("localhost", "127.0.0.1", "::1"):
            self.handshake(name)

    def test_running_again_keeps_the_local_ca_that_windows_already_trusts(self):
        self.make_certificates()
        first = (self.certs / "rootCA.pem").read_bytes()
        self.make_certificates()
        self.assertEqual((self.certs / "rootCA.pem").read_bytes(), first)
        self.assertTrue(self.verifies())

    def test_the_https_server_starts_from_another_folder_with_the_new_certificate(self):
        result = self.powershell(self.scripts / "run_https.ps1")
        self.assertEqual(result.returncode, 0, result.output)
        call = json.loads((self.platform / "hypercorn.json").read_text())
        self.assertEqual(Path(call["cwd"]), self.platform)
        self.assertEqual(call["settings"], "config.settings_local")
        self.assertEqual(call["argv"], ["config.asgi:application", "--certfile", str(self.certs / "cert.pem"),
                                        "--keyfile", str(self.certs / "key.pem"), "--bind", f"127.0.0.1:{self.port}"])

    def test_a_busy_https_port_is_refused_and_its_owner_is_left_running(self):
        occupant, port = self.listener()
        self.replace_in_script("run_https.ps1", str(self.port), str(port))
        result = self.powershell(self.scripts / "run_https.ps1")
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIsNone(occupant.poll())
        self.assertFalse((self.platform / "hypercorn.json").exists())

    def test_an_old_self_signed_certificate_is_replaced(self):
        self.make_certificates()
        self.self_signed(days=100)
        result = self.powershell(self.scripts / "run_https.ps1")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertTrue(self.verifies(), "the certificate is still not signed by the local CA")

    def test_a_certificate_that_expires_within_a_week_is_replaced(self):
        self.make_certificates()
        request, extensions = self.certs / "short.csr", self.certs / "short.cnf"
        extensions.write_text("authorityKeyIdentifier=keyid,issuer\nsubjectKeyIdentifier=hash\n")
        self.openssl("req", "-new", "-key", str(self.certs / "key.pem"), "-subj", "/CN=localhost", "-out", str(request))
        done = self.openssl("x509", "-req", "-in", str(request), "-CA", str(self.certs / "rootCA.pem"), "-CAkey",
                            str(self.certs / "rootCA-key.pem"), "-CAcreateserial", "-days", "2",
                            "-extfile", str(extensions), "-out", str(self.certs / "cert.pem"))
        self.assertEqual(done.returncode, 0, done.stderr)
        result = self.powershell(self.scripts / "run_https.ps1")
        self.assertEqual(result.returncode, 0, result.output)
        still_short = self.openssl("x509", "-in", str(self.certs / "cert.pem"), "-noout", "-checkend", "604800")
        self.assertEqual(still_short.returncode, 0, "the certificate still expires within 7 days")


# Stand-ins for the two cmdlets that change Task Scheduler. They only write down what they were given.
TASK_HARNESS = """param([string]$Script, [string]$Log, [switch]$Remove)
function Test-RegisterTask {
    param($TaskName, $Action, $Trigger, $Settings, [switch]$Force)
    @{ call = "register"; name = $TaskName; execute = $Action.Execute; arguments = $Action.Arguments;
       folder = $Action.WorkingDirectory; every = $Trigger.Repetition.Interval } | ConvertTo-Json | Set-Content $Log
}
function Test-UnregisterTask {
    [CmdletBinding(SupportsShouldProcess)]
    param($TaskName)
    @{ call = "unregister"; name = $TaskName } | ConvertTo-Json | Set-Content $Log
}
if ($Remove) { & $Script -Remove } else { & $Script }
"""


class ScheduleSummariesTests(ScriptCase):
    def setUp(self):
        super().setUp()
        # SAFETY: the real cmdlet names are removed from the copy, so a test can never touch Task Scheduler.
        # A function with the same name as the cmdlet was not enough: the real one still ran.
        self.replace_in_script("schedule_summaries.ps1", "Unregister-ScheduledTask", "Test-UnregisterTask")
        self.replace_in_script("schedule_summaries.ps1", "Register-ScheduledTask", "Test-RegisterTask")
        copy = (self.scripts / "schedule_summaries.ps1").read_text().lower()
        for forbidden in ("register-scheduledtask", "schtasks", "set-scheduledtask", "start-scheduledtask"):
            self.assertNotIn(forbidden, copy)

    def run_script(self, *args):
        harness = self.root / "harness.ps1"
        harness.write_text(TASK_HARNESS)
        log = self.root / "task.json"
        result = self.powershell(harness, "-Script", str(self.scripts / "schedule_summaries.ps1"), "-Log", str(log), *args)
        task = json.loads(log.read_text(encoding="utf-8-sig")) if log.exists() else None
        return result, task

    def run_registered_command(self):
        result, task = self.run_script()
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(task["call"], "register")
        done = subprocess.run(f'{task["execute"]} {task["arguments"]}', cwd=task["folder"], capture_output=True,
                              text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual([c["argv"] for c in self.calls()], [["build_summaries"]])
        return task

    def test_the_task_command_runs_build_summaries_from_a_path_with_spaces(self):
        task = self.run_registered_command()
        self.assertEqual(Path(task["folder"]), self.platform)
        self.assertEqual((task["name"], task["every"]), ("WinAgent-BuildSummaries", "PT5M"))

    def test_remove_unregisters_that_task_and_registers_nothing(self):
        shutil.rmtree(self.platform / ".venv")
        result, task = self.run_script("-Remove")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(task, {"call": "unregister", "name": "WinAgent-BuildSummaries"})

    def test_without_a_virtual_environment_no_task_is_registered(self):
        shutil.rmtree(self.platform / ".venv")
        result, task = self.run_script()
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIsNone(task)


class ScheduleSummariesBracketFolderTests(ScheduleSummariesTests):
    folder_name = "projects (copy)"


class ScriptFileTests(SimpleTestCase):
    def test_scripts_are_ascii_so_windows_powershell_5_reads_them_correctly(self):
        scripts = list(SCRIPTS.glob("*.ps1")) + [Path(settings.BASE_DIR).parent / "agent" / "build.ps1"]
        self.assertEqual(len(scripts), 6)
        for script in scripts:
            with self.subTest(script.name):
                script.read_bytes().decode("ascii")

    def test_the_server_serves_the_file_the_build_copies(self):
        self.assertEqual(Path(settings.AGENT_INSTALLER_PATH),
                         Path(settings.BASE_DIR) / "agent_dist" / "WinAgentSetup.exe")
