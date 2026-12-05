# Employee Monitoring & Workforce Productivity System

A monorepo with two parts that talk over HTTPS:

| Folder | What it is | Start here |
|---|---|---|
| `monitoring-platform/` | Django web app and agent API. PostgreSQL in production, private S3 for screenshots. | `monitoring-platform/README.md` |
| `agent/` | WinAgent, the Python agent that runs on employees' Windows PCs. | `agent/README.md` |
| `docs/` | Three files: `architecture-and-features.md` (start here), `action-log.md` (what we did and why), `todo.md` (the backlog). | `docs/architecture-and-features.md` |
| `contracts/` | Machine-readable agent API contract (`api-contract.yaml`) and event schema (`event-schema.json`). The agent tests load them. | `contracts/api-contract.yaml` |

**Status:** proof of concept. The open decisions are in `docs/architecture-and-features.md, section 9`.

## Privacy limits

The agent records the focused app, window titles (with exclusions), active and idle time, and screenshots only when the organization's policy turns them on. It never records keystrokes, typed text, the clipboard, the webcam or the microphone. The server, not the agent, decides which organization and employee data belongs to.

## Quick start

Platform (any OS, SQLite):

```bash
cd monitoring-platform
cp .env.example .env   # local development settings; edit before use
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

Agent tests (any OS, Windows calls are faked):

```bash
cd agent
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

Running the agent itself needs Windows. See `agent/README.md`.

## Contract between the two halves

The agent depends on `contracts/api-contract.yaml` and `contracts/event-schema.json`. Any change to an agent endpoint updates the contract in the same change. The agent tests (`agent/tests/test_contracts.py`) check it; the platform tests do not read it yet.

## Project rules

`CLAUDE.md` and `.claude/rules/` hold the standing rules: tenant isolation, role checks, audit logging, privacy and screenshot policy. Read them before changing code.
