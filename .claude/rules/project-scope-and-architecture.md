# Rule: Project scope and architecture

This rule keeps the product inside the approved scope. The full scope is in `docs/architecture-and-features.md` §1.2.

**In scope:**
- Organizations, employees, departments, teams and devices, with the four roles.
- Device pairing and connection status.
- Active application and focused-window information.
- Supported website activity, using the browser method approved for v1.
- Active and idle time from input-idle signals.
- Policy-controlled screenshots.
- Sync of events and screenshot metadata to the backend.
- Classification, timelines and dashboards, and the PRD features listed in §1.2.
- Showing the employee that the agent is installed and its status.

**Out of scope (never build):**
- Continuous screen recording, webcam and microphone.
- Keystroke logging and typed-text capture.
- Payroll or salary calculation.
- Domain blocking and advanced USB/device monitoring.
- AI predictions or recommendations.

**Architecture boundaries:**
- This repository holds both halves, and both are built here:
  - `agent/`: the Python Windows agent on the employee's device.
  - `monitoring-platform/`: the Django backend (DRF, Django Templates, PostgreSQL, private S3), a modular monolith. See [[django-module-boundaries]].
- The two halves meet only through `contracts/`. See [[api-contract-sync]].
- Business rules such as org policy, role access and audit logging are enforced by the backend. The agent applies the policy it receives and never decides access.

**Change control:**
- Any feature outside the scope above needs explicit approval before implementation.
- Any change that depends on an open decision (architecture §9.3, `DEC-` IDs, tickets marked 🔒 in `docs/todo.md`) needs explicit approval first.
- Do not add a feature because it seems useful.

**Why:** Monitoring tools can grow into surveillance quickly. A fixed scope protects employees and keeps the POC reviewable.

**How to apply:** Before starting a task, confirm it is in scope and not blocked by an open decision. Related: [[privacy-no-keystrokes]], [[security-device-auth]].
