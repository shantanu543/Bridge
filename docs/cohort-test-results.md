# Cohort membership and moderation verification

Verified on 2027-01-02. Twenty-two backend tests passed, including private invitation
acceptance, approval-only access, member removal and rejoin prevention, ownership
transfer, audited post hide/restore and concurrent join requests. Backend lint,
formatting and type checks passed. Fresh PostgreSQL migrations through 20261231_0016
and the existing development database upgrade completed successfully.

Android dev debug build/lint passed. On the emulator, a synthetic demo member created
Synthetic_Private_Cohort with invitation-only access, posted a synthetic discussion,
and hid that post with a moderation reason. The discussion disappeared and the
moderation history showed the reason. No real member was invited or removed in this
manual check. The synthetic Cohort remains available for local review.

Private invitation, approval, removal and transfer authorization were exercised by
PostgreSQL API tests rather than a second physical Android device. Individual comment
moderation, content-specific reporting, shared-block filtering, and broader load and
accessibility review remain pending. Live GitHub sign-in remains deferred as requested.
