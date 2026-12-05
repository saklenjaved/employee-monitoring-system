# WinAgent: Windows desktop monitoring agent

The Python agent that runs on an employee's Windows PC. It follows the agent TAD in `../docs/architecture-and-features.md` and talks to the Django platform in `../monitoring-platform/` over HTTPS.

**Status:** proof of concept. Several TAD 13 items are still open (see `../docs/architecture-and-features.md, section 9`). Code signing is a placeholder.

## What it does

- Connects the PC to an employee by pairing: the installer carries the organization's enrollment token, and the employee approves the PC on their dashboard. The old registration-code path still works for the mock backend.
- Stores the device credential encrypted with Windows DPAPI, and renews it before it expires.
- Reads the monitoring policy from the server (hours, sampling, screenshots, exclusions). The server policy is the only screenshot switch.
- Records the foreground app and window title (pywin32), and active or idle time from `GetLastInputInfo`. It never reads what you type.
- Sends events in batches of at most 500 over HTTPS, with retries and unique event IDs. Keeps events in an encrypted, bounded SQLite queue while the network is down.
- Sends a heartbeat and shows its state in a tray icon.
- Monitors only console sessions. RDP, Citrix and VDI sessions are logged by type and not monitored.

## Layout

| Path | What it is |
|---|---|
| `winagent/` | The agent package (one file per responsibility). |
| `tests/` | pytest tests. Windows calls are faked, so they run on any OS. |
| `installer/winagent.iss` | Per-user Inno Setup installer. |
| `build.ps1` | Builds the exe, the installer and a copy for the server's Deployment page. |
| `scripts/entry.py` | PyInstaller entry point. |
| `scripts/measure_usage.py` | Dev tool: CPU and memory sampler. |
| `mock_backend/` | Dev tool: a small HTTPS mock of the agent API, used by `tests/test_e2e.py`. It supports only the registration-code flow. It is not installed or shipped. |

## Set up (PowerShell, from the repo root)

```powershell
cd agent
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e ".[dev]"
```

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

Windows-only checks: `.venv\Scripts\python -m pytest -m windows_manual -v`. The manual checklist is in `../docs/architecture-and-features.md, section 11.3`.

## Run against the real platform

Start the platform and its HTTPS agent API as described in `../monitoring-platform/README.md`. Then build and install the agent from the Admin's Deployment page. See `../docs/architecture-and-features.md, section 10` for silent installs.

## Run against the mock backend (development only)

1. Create the local certificate once: `powershell -ExecutionPolicy Bypass -File ..\monitoring-platform\scripts\make_demo_cert.ps1`
2. `copy config.example.toml config.toml`
3. Terminal 1: `.venv\Scripts\python -m mock_backend.server --cert ..\monitoring-platform\certs\cert.pem --key ..\monitoring-platform\certs\key.pem`
4. Terminal 2:
   ```powershell
   .venv\Scripts\python -m winagent register --config config.toml --code DEMO-LOCAL-0001
   .venv\Scripts\python -m winagent run --config config.toml
   ```
5. Check status: `.venv\Scripts\python -m winagent status --config config.toml`
6. See what arrived: `.venv\Scripts\python -m mock_backend.show`

To test screenshots, set `"screenshots": {"enabled": true, ...}` in `mock_backend\demo_policy.json` and restart the mock and the agent. Turn it back off afterwards.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

This runs the tests, then produces `dist\winagent\`, `dist\WinAgentSetup-<version>.exe` and an UNSIGNED zip. It also copies the installer to `..\monitoring-platform\agent_dist\`. It needs Inno Setup 6 and an `https://` server address (`WINAGENT_API_URL`, or `AGENT_BASE_URL` in `..\monitoring-platform\.env`). Run `build.ps1 -CheckOnly` to check the tools without building.

## Known limits

- Website (URL) tracking is a stub (`winagent/monitors/website_monitor.py`).
- The mock backend is for demonstration only and lacks the pairing and credential renewal endpoints.
