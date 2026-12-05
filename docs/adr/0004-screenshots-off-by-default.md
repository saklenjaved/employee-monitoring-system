# ADR 0004: Screenshots off by default; the server policy is the only switch

Status: accepted. Revised 2026-12-05 to match the code.

- Off by default. Capture happens only when the server policy says `screenshots.enabled = true`.
- There is no working local switch. An older `[screenshots] enabled` setting in `config.toml` (written by the installer's `/SCREENSHOTS=1` and `agent/build.ps1`'s `WINAGENT_SCREENSHOTS`) is still parsed but nothing reads it.
- The interval comes from the server policy (600 s by default). The local `[screenshots] interval_seconds` is only a fallback when the policy leaves it out.
- Order: policy, hours, session, lock, excluded app, then capture. Then redaction, temp file, authorize, direct S3 upload, complete, delete temp file in `finally`.
- Blur is a solid-fill placeholder (TAD 13 open).
