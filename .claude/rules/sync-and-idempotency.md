# Rule: Event sync, retries and no duplicates

- Send events to the DRF ingestion endpoint in bounded batches over HTTPS (architecture §5.1). Set a maximum batch size and maximum payload size in configuration.
- Every event has a unique event ID, created on the agent when the event is made. The server uses it to ignore duplicates.
- Retry failed sends with exponential backoff and a cap. Retrying the same batch must never create duplicate records.
- Remove an event from the queue only after the server acknowledges it. Do not send an event live and also keep it queued without a rule that prevents double-counting.
- The offline queue is built as an encrypted, bounded SQLite queue (architecture §4.3 ADR-3: at most 10,000 events and 72 hours, DPAPI per event). These values are defaults in use, not approved: encryption and local retention are open decision DEC-06. Keep it bounded in size and age. Do not raise the bounds, store events unencrypted or keep them longer without approval.
- Sync and screenshot upload are separate flows (architecture §5.2). A failed screenshot upload must not block event sync.
- Record the last successful sync time in the health data.

**Why:** Network drops are common. Without unique IDs and bounded retries, employees' activity is either lost or counted twice.

**How to apply:** Check that every new event type includes an event ID. Test retries against a fake server that drops connections. Related: [[screenshot-policy]], [[privacy-no-keystrokes]].
