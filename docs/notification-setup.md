# Notification setup and verification

Android uses Firebase Messaging and a WorkManager receiver. Push token registration
is session bound and repeated on rotation. Android asks for notification permission
when the member chooses Enable notifications on this device. Delivery text is generic.
The worker fetches the notification with the active session before displaying it and
checks current preferences. Missing local Firebase configuration leaves push unavailable.

The API stores category preferences and quiet hours in an IANA timezone. Quiet hours
can cross midnight. They affect push alerts, while the in-app inbox is retained.

## Local push dispatch

Configure Google Application Default Credentials with a principal allowed to send
FCM messages in the development Firebase project. Enable the Firebase Cloud Messaging
HTTP v1 API. Set PUSH_ENABLED=true and FCM_PROJECT_ID=bridge-dev-0444 in the worker's
environment. Run PYTHONPATH=backend python -m app.services.push_worker.

Credentials remain outside the repository. A disabled worker never calls Firebase.
The outbox records delivery outcomes per notification/device. It skips revoked sessions,
read notifications, inactive/deleted accounts and disabled categories. Quiet-hour sends
are deferred. Transient failures retry up to five attempts, with backoff. Unregistered
FCM tokens are disabled. Dispatch examines notifications from the last 24 hours.

FCM transport and client display are at-least-once. A crash after Firebase accepts a
send can cause a retry. Android replaces an existing notification with the same ID.
No notification bodies or device tokens are written to application logs.

## Verification

PostgreSQL tests cover preference privacy/validation, worker delivery bookkeeping,
opt-out suppression and device unregistration. Unit checks cover overnight quiet hours.
Tests mock the FCM transport and do not establish live Firebase delivery. Live delivery
requires local Google authorization and an Android token from the configured project.

Live verification on 2026-12-31 succeeded using local ADC for bridge-dev-0444.
The emulator granted notification permission, registered its token, and received a
synthetic demo event. PushDelivery recorded SENT and Android displayed the generic
Bridge alert. Credentials remain under the user's Google Cloud CLI configuration.
