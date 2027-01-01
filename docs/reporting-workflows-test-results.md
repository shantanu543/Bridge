# Reporting workflow verification — 2027-01-02

- Backend PostgreSQL integration suite: 30 tests passed against a disposable database.
- Added tests cover private direct-message/referral report authorization, derived
  evidence, self-report rejection, blocked reporters, reviewer capabilities, conflict
  rejection, whitespace-only decision notes, one audited decision per report, escalation,
  suspension effect and local demo refresh flags when bypass is enabled/disabled.
- Ruff lint/format, mypy and git diff whitespace checks passed.
- Android assembleDevDebug and lintDevDebug passed.
- APK installed and launched on Bridge_API_35. Submitted a marked synthetic Cohort
  report through the shared dialog: API returned POST /api/v1/reports 201 and Android
  displayed “Report sent for review.”
- Temporarily granted the synthetic demo account reviewer access. The native queue
  displayed the report evidence and disabled decisions on that account's own report.
  Removed the temporary grant and restarted the app. No real reviewer role was changed.
- No schema migration was required. No OAuth or push delivery was exercised here.

Pod/direct/referral controls compiled and their backend paths passed integration tests;
individual manual submissions for all three were not performed. Reviewer decisions
were exercised in backend tests; the emulator check covered queue rendering and
conflict handling. Attachment binary review, report deduplication and queue pagination/
history remain outside this iteration.
