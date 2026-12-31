# Member profiles and safety verification

Verified on 2026-12-31 with 19 backend tests passing. Android dev debug build and lint
passed. A fresh PostgreSQL database migrated through 20261231_0015 successfully.

New regression coverage checks connection-only summary visibility, private fields
excluded from profile responses and search results, owner-only privacy changes,
dismiss/undo persistence, invalid audience/field rejection and block enforcement.
Connection and chat lists mask private names. Pod member listings use the same policy.

On the emulator, the synthetic demo account opened member details and the owner field
visibility dialog. Name, headline, skills and intents rendered without exposing the
owner-only profile response. The privacy dialog displayed Private, Connections and
Members choices. No Android runtime exception was observed during those checks.

The emulator is left in the synthetic demo account. Live GitHub sign-in remains
pending at the user's request. Existing tests now explicitly disable provider
credentials and push delivery unless the individual test supplies a mocked transport.

Public Passport sharing, score visibility controls, cohort membership policies and
moderation workflows remain separate work. Dismissal undo currently covers the most
recent Android dismissal. Overall profile privacy remains the outer access gate.
