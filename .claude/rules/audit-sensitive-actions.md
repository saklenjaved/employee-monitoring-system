# Rule: Audit sensitive actions

Important actions must leave a record in the audit log (PRD FR-21, architecture §3.4, the `audit` app).

Always audit:
- Screenshot viewing and downloading.
- Monitoring policy and screenshot policy changes.
- Permission and role changes.
- Classification rule changes.
- Organization create, update and deactivate actions.
- Employee activation and deactivation.
- A user changing their own full name (`user.name_changed`). The approved exception below applies.
- A download of the audit log as CSV (`audit_log.exported`, UX-41). The entry holds the row count only.

Each audit entry records: who acted, what action, which organization and which employee or record, and when.

Rules:
- Audit entries are never edited. Employees and Admins cannot delete them. Admins only read their own organization's entries.
- **Decision 2026-12-06 (owner asked Claude to choose, AL-20261206-19): audit entries are immutable from the product UI.** No role, including the Super Admin, deletes or edits entries from a page. Removal happens only through a system-run purge after a retention period, after the entries were exported. The retention period is open (DEC-19): do not pick a value. Every purge writes a permanent `AuditDeletion` record (when, how many, which period) in the same transaction.
- **Done (AL-20261206-20):** the Audit logs page and the Django admin no longer delete entries. `audit.services.delete_entries` stays, unused, for the future purge job (UX-30, DEC-19). Do not add any other way to delete entries.
- Never write tokens, signed URLs, screenshot contents or personal details beyond the record ID into the audit log.
- Approved exception: the `user.name_changed` entry holds the old and new full name (each cut to 120 characters). It never holds an email address. Nothing else may copy this exception.
- Audit writes happen in the same database transaction as the action they record.

**Why:** Admins and auditors must be able to see who looked at sensitive data and who changed monitoring rules.

**How to apply:** Use the audit service in the `audit` app, not ad hoc logging. Related: [[tenant-isolation]], [[rbac-permissions]].
