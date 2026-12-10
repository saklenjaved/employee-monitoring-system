"""REL-1: build.ps1 and winagent.iss after the move to agent/. Windows only.

Each test copies the scripts into a temporary repository with spaces in its path. PyInstaller, pytest and ISCC are
stubs, so the real agent/dist and monitoring-platform/agent_dist are never touched. Nothing is installed.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parent.parent
POWERSHELL = shutil.which("powershell")

pytestmark = pytest.mark.skipif(not (sys.platform == "win32" and POWERSHELL), reason="needs Windows PowerShell")

STUB_PYINSTALLER = """import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("6.0")
    sys.exit(0)
Path("pyinstaller_call.json").write_text(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}))
out = Path("dist") / "winagent"
out.mkdir(parents=True, exist_ok=True)
(out / "winagent.exe").write_bytes(b"A" * (2 * 1024 * 1024))
"""

STUB_PYTEST = """import os, sys
sys.exit(int(os.environ.get("STUB_PYTEST_EXIT", "0")))
"""

STUB_ISCC = """import json, os, sys
from pathlib import Path
script = Path(sys.argv[-1])
(script.parent.parent / "iscc_call.json").write_text(json.dumps(sys.argv[1:]))
mode = os.environ.get("STUB_ISCC", "ok")
if mode == "fail":
    sys.exit(2)
if mode == "ok":
    (script.parent.parent / "dist" / "WinAgentSetup-0.1.0.exe").write_bytes(b"NEW INSTALLER")
"""


@pytest.fixture(scope="module")
def venv_template(tmp_path_factory):
    folder = tmp_path_factory.mktemp("venv") / ".venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder)], check=True, timeout=180)
    site = folder / "Lib" / "site-packages"
    for name, body in (("PyInstaller", STUB_PYINSTALLER), ("pytest", STUB_PYTEST)):
        (site / name).mkdir()
        (site / name / "__init__.py").write_text("")
        (site / name / "__main__.py").write_text(body)
    return folder


class Repo:
    """A throwaway copy of the repository layout that build.ps1 expects."""

    def __init__(self, root, venv_template):
        self.root = root
        self.agent = root / "agent"
        self.platform = root / "monitoring-platform"
        (self.agent / "installer").mkdir(parents=True)
        (self.agent / "winagent").mkdir()
        (self.agent / "scripts").mkdir()
        self.platform.mkdir()
        shutil.copy(AGENT / "build.ps1", self.agent)
        shutil.copy(AGENT / "installer" / "winagent.iss", self.agent / "installer")
        shutil.copy(AGENT / "winagent" / "__init__.py", self.agent / "winagent")
        shutil.copy(AGENT / "scripts" / "entry.py", self.agent / "scripts")
        shutil.copytree(venv_template, self.agent / ".venv")
        (root / "stub_iscc.py").write_text(STUB_ISCC)
        self.iscc = root / "iscc.cmd"
        self.iscc.write_text(f'@"{sys.executable}" "{root / "stub_iscc.py"}" %*\r\n')
        self.server_copy = self.platform / "agent_dist" / "WinAgentSetup.exe"
        self.installer = self.agent / "dist" / "WinAgentSetup-0.1.0.exe"

    def build(self, *args, cwd=None, url="https://server.example/api/agent/v1", **env):
        environment = {k: v for k, v in os.environ.items()
                       if not k.startswith(("WINAGENT_", "PFX_", "STUB_")) and k not in ("SIGNTOOL_PATH", "TIMESTAMP_URL")}
        environment["ISCC_PATH"] = str(self.iscc)
        if url:
            environment["WINAGENT_API_URL"] = url
        environment.update(env)
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.agent / "build.ps1"), *args],
            capture_output=True, text=True, env=environment, cwd=cwd or self.root, timeout=180,
        )
        result.output = result.stdout + result.stderr
        return result

    def iscc_args(self):
        return json.loads((self.agent / "iscc_call.json").read_text())

    def old_server_copy(self):
        self.server_copy.parent.mkdir(exist_ok=True)
        self.server_copy.write_bytes(b"OLD INSTALLER")


@pytest.fixture
def repo(tmp_path, venv_template):
    return Repo(tmp_path / "copy of the repo", venv_template)


def test_build_from_another_folder_puts_the_installer_and_the_server_copy_where_promised(repo, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    result = repo.build(cwd=elsewhere)
    assert result.returncode == 0, result.output
    assert repo.installer.read_bytes() == b"NEW INSTALLER"
    assert repo.server_copy.read_bytes() == b"NEW INSTALLER"
    assert (repo.agent / "dist" / "winagent-0.1.0.zip").is_file()
    assert list(elsewhere.iterdir()) == []


def test_every_folder_pyinstaller_is_told_to_search_exists_in_agent(repo):
    result = repo.build()
    assert result.returncode == 0, result.output
    argv = json.loads((repo.agent / "pyinstaller_call.json").read_text())["argv"]
    searched = [argv[i + 1] for i, word in enumerate(argv) if word == "--paths"]
    missing = [folder for folder in searched if not (AGENT / folder).is_dir()]
    assert missing == [], f"build.ps1 searches folders that do not exist in agent/: {missing}"
    assert any((AGENT / folder / "winagent" / "__init__.py").is_file() for folder in searched), searched


def test_a_failing_test_run_leaves_the_served_installer_untouched(repo):
    repo.old_server_copy()
    result = repo.build(STUB_PYTEST_EXIT="1")
    assert result.returncode != 0
    assert "Tests failed" in result.output
    assert not repo.installer.exists()
    assert repo.server_copy.read_bytes() == b"OLD INSTALLER"


def test_a_failing_compiler_leaves_the_served_installer_untouched(repo):
    repo.old_server_copy()
    result = repo.build(STUB_ISCC="fail")
    assert result.returncode != 0
    assert repo.server_copy.read_bytes() == b"OLD INSTALLER"


def test_an_installer_left_from_an_earlier_build_is_not_served_as_new(repo):
    repo.installer.parent.mkdir()
    repo.installer.write_bytes(b"STALE")
    os.utime(repo.installer, (1_600_000_000, 1_600_000_000))
    repo.old_server_copy()
    result = repo.build(STUB_ISCC="writes-nothing")
    assert result.returncode != 0
    assert "older than this build" in result.output
    assert repo.server_copy.read_bytes() == b"OLD INSTALLER"


def test_a_version_that_differs_from_the_installer_script_stops_the_build(repo):
    (repo.agent / "winagent" / "__init__.py").write_text('__version__ = "0.2.0"\n')
    result = repo.build()
    assert result.returncode != 0
    assert "Version mismatch" in result.output
    assert not repo.server_copy.exists()


def test_a_plain_http_server_address_is_refused(repo):
    result = repo.build(url="http://server.example/api/agent/v1")
    assert result.returncode != 0
    assert not (repo.agent / "iscc_call.json").exists()
    assert not repo.server_copy.exists()


def test_a_build_with_no_server_address_is_refused(repo):
    result = repo.build(url=None)
    assert result.returncode != 0
    assert "AGENT_BASE_URL" in result.output
    assert not repo.server_copy.exists()


def test_address_and_relative_ca_are_read_from_the_platform_env_file_after_the_move(repo):
    (repo.platform / "certs").mkdir()
    (repo.platform / "certs" / "rootCA.pem").write_text("ca")
    (repo.platform / ".env").write_text(
        "AGENT_BASE_URL=https://pc.example:8443/api/agent/v1\n"
        "SITE_URL=http://127.0.0.1:8000/\n"
        "AGENT_CA_BUNDLE=monitoring-platform/certs/rootCA.pem\n"
    )
    result = repo.build(url=None)
    assert result.returncode == 0, result.output
    args = repo.iscc_args()
    assert "/DDefaultApiUrl=https://pc.example:8443/api/agent/v1" in args
    assert "/DDefaultDashboardUrl=http://127.0.0.1:8000/dashboard/me/" in args
    ca = [a.split("=", 1)[1] for a in args if a.startswith("/DDefaultCaFile=")]
    assert [Path(p).resolve() for p in ca] == [(repo.platform / "certs" / "rootCA.pem").resolve()]


def test_single_quoted_env_values_are_read_the_way_the_server_reads_them(repo):
    # config/settings_local.py strips both kinds of quote from .env values.
    (repo.platform / ".env").write_text(
        "AGENT_BASE_URL='https://pc.example/api/agent/v1'\nSITE_URL='https://pc.example'\n"
    )
    result = repo.build(url=None)
    assert result.returncode == 0, result.output
    assert "/DDefaultDashboardUrl=https://pc.example/dashboard/me/" in repo.iscc_args()


def test_a_single_quoted_ca_path_in_env_reaches_the_installer_without_quotes(repo):
    ca = repo.platform / "certs" / "rootCA.pem"
    ca.parent.mkdir(exist_ok=True)
    ca.write_text("dummy")
    (repo.platform / ".env").write_text(
        "AGENT_BASE_URL='https://pc.example/api/agent/v1'\n"
        "AGENT_CA_BUNDLE='monitoring-platform/certs/rootCA.pem'\n"
    )
    result = repo.build(url=None)
    assert result.returncode == 0, result.output
    args = repo.iscc_args()
    assert "/DDefaultApiUrl=https://pc.example/api/agent/v1" in args
    found = [a.split("=", 1)[1] for a in args if a.startswith("/DDefaultCaFile=")]
    assert [Path(p).resolve() for p in found] == [ca.resolve()]


def test_check_only_builds_and_writes_nothing(repo):
    repo.old_server_copy()
    result = repo.build("-CheckOnly")
    assert result.returncode == 0, result.output
    assert not (repo.agent / "dist").exists()
    assert not (repo.agent / "iscc_call.json").exists()
    assert repo.server_copy.read_bytes() == b"OLD INSTALLER"


def find_iscc():
    candidates = [os.environ.get("ISCC_PATH"), shutil.which("ISCC")]
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if base:
            candidates.append(str(Path(base) / ("Programs" if variable == "LOCALAPPDATA" else "") / "Inno Setup 6" / "ISCC.exe"))
    return next((c for c in candidates if c and Path(c).is_file()), None)


@pytest.mark.skipif(not find_iscc(), reason="needs Inno Setup 6")
def test_the_real_installer_script_compiles_from_the_new_folder_layout(tmp_path):
    # Compiles a dummy program only. The installer is never run.
    agent = tmp_path / "copy of the repo" / "agent"
    (agent / "installer").mkdir(parents=True)
    (agent / "dist" / "winagent").mkdir(parents=True)
    (agent / "dist" / "winagent" / "winagent.exe").write_bytes(b"dummy")
    shutil.copy(AGENT / "installer" / "winagent.iss", agent / "installer")
    result = subprocess.run(
        [find_iscc(), "/Q", "/DDefaultApiUrl=https://server.example/api/agent/v1", str(agent / "installer" / "winagent.iss")],
        capture_output=True, text=True, cwd=tmp_path, timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (agent / "dist" / "WinAgentSetup-0.1.0.exe").is_file()
