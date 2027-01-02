# Physical-device smoke test — 2027-01-02

Device: Samsung SM-S908E, Android 16 / API 36, 1080×2316 display.
Build: Bridge Dev 0.1.0-dev, com.bridge.app.dev, debug-signed USB APK.
Connection: authorized ADB over USB with device tcp:8001 forwarded to the Mac API.

Verified on the physical phone:

- Installed the exported APK and launched Bridge successfully.
- Entered the clearly marked synthetic local demo; loaded Discover recommendations
  and the Cohort/Pod directories from the Mac backend.
- Opened the seeded Aditi demo conversation and read existing message history.
- Reproduced a startup status bug: the home data load replaced liveConnected with its
  default false value after the WebSocket connected, leaving “Reconnecting…” visible.
- Preserved the current liveConnected value when applying initial data. Android build
  and lint passed; the refreshed APK was signature-verified and installed on the phone.
- After a fresh launch, the conversation displayed Live.
- Sent Synthetic_phone_smoke_test_20270102 to the synthetic demo conversation. The
  UI displayed it, cleared the draft, and a database check confirmed exactly one row.
- Backgrounded/resumed Bridge; the Live state and saved message remained available.
- Checked AndroidRuntime errors for the Bridge process; none were returned.

The exported dist/android/Bridge-0.1.0-dev-usb.apk and its SHA-256 file were refreshed.
The app and USB forwarding are left available for user review. No real account was
used, no reviewer grant was created, and no external person was contacted.

This was a physical-device smoke test, not full hardware regression coverage. Google/
GitHub OAuth, actual push delivery, attachment upload/preview and reviewer workflows
were not exercised on this phone in this run. Their previous backend/emulator results
remain separate. Keep the Mac API and USB connection available for this local build.
