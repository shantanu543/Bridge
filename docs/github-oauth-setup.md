# GitHub OAuth setup for Bridge Dev

The product owner selected shantanu543 as the application owner. Register the app
while signed into that GitHub account at https://github.com/settings/applications/new.

| Field | Development value |
|---|---|
| Application name | Bridge Dev by Xpo Labs |
| Homepage URL | https://joinabridge.com |
| Description | Bridge professional networking application by Xpo Labs |
| Authorization callback URL | http://10.0.2.2:8001/api/v1/auth/github/callback |
| Device flow | Not used |

This callback is for the Android emulator, where 10.0.2.2 reaches the development
machine. Run the local API on port 8001 and authorize GitHub from the emulator browser.
A physical device or shared development host needs its own reachable callback and
OAuth registration. Hosted staging and production require separate HTTPS callbacks.

After registration, copy the client ID into GITHUB_CLIENT_ID in the ignored root .env.
Generate the client secret in GitHub and put it in GITHUB_CLIENT_SECRET in that same
file. Set GITHUB_CALLBACK_URL to the development callback above. Keep the secret out
of chat, commits, Android code and screenshots. Restart the local API.

## Implemented flow

Android requests a short-lived authorization URL, opens GitHub in the browser, and
polls for completion using a separate secret. The API binds the browser callback to
a one-use state and PKCE challenge, exchanges the provider code on the server, and
validates the GitHub user ID. Android receives only a Bridge session. Provider tokens
are not persisted or sent to Android. Automatic email-based account merging is absent.
An existing Bridge member should continue using their original login until explicit
provider linking is implemented, to avoid creating a separate account.

This iteration adds GitHub sign-in. Public profile import, field review and explicit
account linking remain separate work. Requested scope is read:user. No private
repository access is requested or queried. Do not enable provider imports until the
app's required policy and import-consent configuration has been reviewed.

Reference https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps
Registration https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app
