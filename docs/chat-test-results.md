# Direct chat verification

Verified on 2026-12-31 on branch codex/chat-reliability.

- Fresh PostgreSQL database migrated from the initial revision through 20261231_0013.
- Eleven backend tests passed, including live updates and reconnect snapshots, unread counts,
  read receipts, missing-session rejection, private attachment permissions, unsupported
  and oversized upload rejection, block enforcement, and message rate limits.
- Backend Ruff lint, formatting and mypy checks passed.
- Android dev debug build, lint and unit test tasks passed. The Android unit test task
  does not provide end-to-end chat coverage.
- Emulator demo chat showed an unread badge, cleared it on opening, sent a synthetic
  message and cleared its draft after success.
- Stopping the API produced Reconnecting. Restarting it restored Live automatically
  and retained the message in history.

The emulator test found a demo-account response validation failure in auth/me.
Synthetic bridge.invalid addresses are now omitted from that response, allowing
live connection initialization. A PostgreSQL regression test covers the failure.

The emulator is left signed into the synthetic demo account. The previously active
Bridge session was signed out for this test. The Google account on the emulator and
the member's profile were not modified.

Attachment transfer and read receipts were verified through backend tests. File-picker
and external-viewer interactions have not been manually verified. Production malware
scanning, object storage, retention cleanup and device/network diversity testing remain.
