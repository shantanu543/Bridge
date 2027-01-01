# Moderation evidence and history verification — 2027-01-02

- PostgreSQL backend integration suite: **34 passed** against a disposable database.
- Added coverage: simultaneous reports produce one ID and one new report; profile
  report compatibility; a new report after resolution; strict cursor ordering with
  equal timestamps; malformed/cross-filter cursors and page-size bounds; reviewer
  authorization; escalated reports resolved into historical decisions.
- Attachment tests verify PDF/PNG snapshot bytes survive original-upload deletion,
  ordinary/conflicted/revoked reviewers cannot download, unknown reports return 404,
  queue/binary responses disable caching, and successful current/historical downloads
  record an access audit. These backend fixtures test bytes/access, not document parsing.
- Ruff lint/format, mypy and git whitespace checks passed.
- Android assembleDevDebug and lintDevDebug passed, including the final zoom controls.

## Migration verification

A separate disposable database was migrated from empty through 0017, populated with
four legacy reports (including an escalation and duplicate profile reports) plus a
synthetic attachment, then migrated to 0018. All four rows survived; two duplicate
rows became DUPLICATE history; the escalated report remained active; profile source
IDs were populated; both eligible legacy attachment snapshots were copied correctly.
The local development database was upgraded through 0018. Downgrade was not exercised.
No existing missing attachment bytes were reconstructed.

## Emulator verification

Installed the APK on Bridge_API_35. Using a temporary grant for the synthetic demo
account and 21 marked synthetic reports:

- Opened a synthetic PNG in the internal preview and inspected its rendering.
- Opened a valid, locally generated two-page PDF; navigated to page 2 and inspected
  its rendering. Zoom/reset controls were present; multi-touch zoom itself was not
  exercised through adb.
- Used Load more reports; the API returned the cursor page and the 21st fixture
  appeared without resetting the list.
- Recorded a synthetic dismissal; History displayed its outcome, timestamp and note.
- Removed the temporary reports, snapshots, decisions/access fixtures and reviewer
  grant. No real account received reviewer privileges.

The backend stores evidence access audits; there is no separate audit-administration
screen in this iteration. Evidence retains the existing report/account cascade lifecycle.
No production deployment, external OAuth or push delivery was exercised here.
