# Empire Control (com.empire.control) - build notes

Read this before touching the app. Most lines here are a bug that shipped.

## The lock screen

- The lock is its own WebView (`lockView`). It must get
  `addJavascriptInterface(new Bridge(), "Android")` **before** `loadUrl`, exactly like the main `ui` WebView.
  It was missing for four releases. The lock page then had no `Android` object at all, so it could not read
  lock state, could not save a PIN, could not unlock, could not skip, and could not open the fingerprint prompt.
  Every "the lock is broken" report had that one cause.
- Any WebView that loads a page out of `assets/` needs the bridge plus `setJavaScriptEnabled(true)`.
- The biometric prompt needs `android.permission.USE_BIOMETRIC` in the manifest. Without it
  `BiometricPrompt.authenticate()` throws and the catch reports "no biometrics available".
- BiometricPrompt error codes 11, 12, 14 and 15 mean unavailable, not failed. Report them as unavailable.

## Fail-open is the standard

The app must never be able to lock the owner out of his own tool.

- The lock never shows unless a stored PIN hash exists. `lock_on` alone is not enough.
- If lock state cannot be read, unlock.
- If a PIN saves but `checkPin` does not confirm it, turn the lock off and say so in words. Never claim success.
- The PIN setup screen must never be the only way in. "Skip" is always present, one tap, and always works.

## Layout

- The app is RTL. Any grid of digits, numbers or other LTR sequences needs `dir="ltr"` or `direction:ltr`,
  or the rows render mirrored. The PIN keypad shipped reversed for several releases.

## Real data only

- Unknown is "غير متاح", never 0. Zero only when the platform actually reported zero.
- No silent fallback. If the server registry has no row for a channel, blog, page or account, show it as
  unregistered with the link disabled. Do not substitute a hard-coded constant and present it as fact.
  A 23-character YouTube channel id (always 24, `UC…`) sat in the app for months because of that fallback.
- Every request fails after 15 seconds with a named message. No screen may hang on one slow call, and each
  section of a screen fills or fails on its own.

## Build and release

- `versionCode` increments every build. `versionName` is the same number the JS reports in `assets/index.html`.
- Release APK is signed with the local keystore (certificate SHA-256 `c1d8b346…`). The keystore stays on the
  build machine; its password is never in this repo, in chat, or in any file the app ships.
- Update channel: `empire-app/latest.json` plus `empire-app/1-EmpireControl-<version>.apk` on GitHub Pages.
  Always download the published APK back and hash it before reporting a version.
- There is no web entry point for the app. The interface needs the Android bridge and the tailnet server;
  only the APK can run it.
