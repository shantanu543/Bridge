# Android APK export and physical-device testing

Bridge supports Android 8.0 (API 26) and newer. The exported APK is a debug-signed
**Bridge Dev** build (`com.bridge.app.dev`), intended for local testing.

## USB testing with the Mac backend

The emulator default `http://10.0.2.2:8001/` is an emulator-specific host address.
Physical phones use `http://127.0.0.1:8001/` with ADB forwarding to the Mac.

1. On the phone, open Settings → About phone and tap Build number seven times.
   Some manufacturers put Build number under Software information.
2. Open Developer options, enable USB debugging, connect a data-capable USB cable
   and accept “Allow USB debugging” for this Mac. Unlock the phone when prompted.
3. Start the local database and API from the Bridge repository:

   ```sh
   docker compose up -d db mailpit
   .venv/bin/alembic upgrade head
   DEV_AUTH_BYPASS_ENABLED=true .venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
   ```

4. In a second terminal, install and launch the exported phone APK:

   ```sh
   ./scripts/install-device-apk.sh
   ```

   The script selects a single authorized physical device, forwards device port 8001
   to Mac port 8001, installs the APK without clearing app data, and launches Bridge.
   With multiple phones, pass the intended serial from `adb devices -l` explicitly:
   `./scripts/install-device-apk.sh DEVICE_SERIAL`.

5. Keep the API and USB connection running. On a fresh install, use “Explore local
   demo” for a synthetic smoke test. Do not enter invented professional data into a
   real account. Test navigation, Cohort discussions, Pods/resources, chat reconnect,
   reporting, notifications and attachments as appropriate to the account's access.
   Reviewer controls appear only for explicitly granted reviewers.

Forwarding may need to be re-established after reconnecting the phone; rerun the
script or `adb -s DEVICE_SERIAL reverse tcp:8001 tcp:8001`. To remove forwarding:
`adb -s DEVICE_SERIAL reverse --remove tcp:8001`.

## Re-export the USB APK

```sh
./android/gradlew -p android :app:assembleDevDebug :app:lintDevDebug \
  -Pbridge.dev.apiBaseUrl=http://127.0.0.1:8001/ --offline
mkdir -p dist/android
cp android/app/build/outputs/apk/dev/debug/app-dev-debug.apk dist/android/Bridge-0.1.0-dev-usb.apk
shasum -a 256 dist/android/Bridge-0.1.0-dev-usb.apk > dist/android/Bridge-0.1.0-dev-usb.apk.sha256
```

The ignored `dist/android` directory contains the export; APK binaries and local
credentials are not committed. The dev URL can also be set with environment variable
`BRIDGE_DEV_API_BASE_URL`. HTTP(S) root URLs are accepted; credentials, queries and
fragments are rejected. Staging/production endpoints and cleartext restrictions are
unchanged. Omitting the override rebuilds the emulator-default APK.

## Limits of this export

- This is a local development build, not a Play Store release or a production service.
- USB forwarding handles API calls only. The existing GitHub OAuth application is
  configured with an emulator callback; physical-phone browser OAuth has not been
  validated. Its end-to-end testing remains deferred.
- Google/email authentication, real push delivery and OEM background behavior need
  separate checks on the actual phone. This APK uses the existing local Firebase
  configuration and debug signing identity; no new production credentials are created.
- Installing the APK by itself on a disconnected phone does not provide a reachable
  backend. Independent device testing or distribution requires a hosted HTTPS backend,
  appropriate provider callbacks/configuration and release signing.
