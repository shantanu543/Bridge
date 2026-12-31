# Bridge Privacy Notice

Draft for Xpo Labs review. No effective date has been assigned. This draft describes
the current development implementation and identifies decisions still required for
public launch. It is not configured as an accepted policy in the app.

## Who operates Bridge

Xpo Labs operates Bridge. Website https://joinabridge.com. For privacy questions,
correction requests or account concerns, contact joinabridge@gmail.com.

## Information used by the current application

Account information includes an email address where supplied, provider account
identifiers, verification state and Bridge session records. Password authentication
uses password hashes. Bridge uses Google sign-in tokens to validate the sign-in and
issues its own sessions. Provider login does not verify professional history.

Profile information includes the fields you choose to enter, such as your name,
headline, skills, work history, education, projects and portfolio links. Bridge also
stores field-source records, profile visibility choices and score snapshots.

Service activity includes selected intents, connection requests, direct messages,
attachments, Cohort and Pod memberships and posts, referral requests and decisions,
reports and moderation actions. We store notification preferences, quiet hours and
FCM device registration tokens when a device is enabled for notifications.

Security information includes session expiry/revocation state, rate-limit records
and request identifiers. Production logging and monitoring providers have not yet
been selected. Message contents and credential values should not be included in
application logs.

## Why this information is used

Bridge uses account records to authenticate members and secure sessions, profile
information to provide profiles and discovery, and activity records to deliver
connections, messaging, communities and referrals. Profile evidence supports the
Bridge Score. Safety records support investigation and prevention of misuse.
Notification preferences determine which push alerts should be sent and when.

The current implementation does not make employment or hiring eligibility decisions.
A Bridge Score does not guarantee professional quality or a career outcome.

## Visibility and sharing

Profile visibility choices limit member access. Private messages and Pod content
require the corresponding relationship or membership. Recipients may save information
outside Bridge. Blocking does not remove copies already saved by another person.

Google processes sign-in requests through its services. Firebase Cloud Messaging
processes device registration and push delivery. Push alerts use generic text, and
the Android app checks the current Bridge session before displaying the alert.

Hosting, email, storage and monitoring vendors for public deployment are not yet
finalized. Their identities, roles, processing regions and any cross-border transfer
arrangements must be added before publication. GitHub, LinkedIn and resume imports
must be described when those integrations become available. Do not treat their
planned availability as a completed data flow.

## Controls

You can edit your profile, change visibility, choose notification categories and
quiet hours, block or report members, sign out, request a profile export and request
account deletion. Android also controls notification permission at device level.

The current profile export includes account email, profile fields and field sources.
It excludes credentials, raw provider data and other members' messages. Ready exports
expire after 24 hours, and issued download tokens are single use with a ten-minute
maximum validity. A broader access request can be sent to joinabridge@gmail.com.

## Retention and deletion

Account deletion requires confirmation, revokes Bridge sessions, removes login
identities and credentials, clears profile fields and removes private chat attachments
owned by that account. Some shared content remains linked to an inactive account in
the current implementation. Full imported-file cleanup, backup erasure schedules,
legal-hold handling and retention periods are not yet finalized.

Before public launch, Xpo Labs must define and implement retention periods or clear
retention criteria for profiles, messages, attachments, resumes, provider imports,
moderation evidence, security logs and backups. This draft makes no promise of
immediate erasure from all systems.

## Rights, legal grounds and children

Applicable rights, legal grounds for processing, complaint routes, response procedures
and contact details depend on Xpo Labs' establishment and the countries served. These
must be added after jurisdiction and launch markets are confirmed. Member age limits
and the response to data from ineligible children must also be finalized.

## Updates

Approved versions will have an effective date and be available from Bridge and the
website. Material changes should be explained before new processing begins.

## Review reference

The ICO transparency guidance was used as a completeness checklist, without assuming
UK law applies to Xpo Labs. It identifies purposes, recipients, retention and relevant
rights as information that a privacy notice should address.
https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/the-right-to-be-informed/what-privacy-information-should-we-provide/
