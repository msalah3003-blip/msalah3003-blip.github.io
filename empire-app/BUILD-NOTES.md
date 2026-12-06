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

## Build recipe (this is what produced vc67 / 2.4.1)

Prerequisites: JDK 17, Android SDK with platform 34 and build-tools 33.0.1, Gradle 8.2. The keystore is a
JKS with key alias `empire`. Its path and password come from environment variables; neither is written down here.

`app/build.gradle` reads two variables:

- `KS_FILE` - path to the keystore file
- `KS_PASS` - keystore password, also used as the key password for alias `empire`

Build:

    cd app
    JAVA_HOME=<jdk17> ANDROID_HOME=<android-sdk> KS_FILE=<keystore.jks> KS_PASS=<password> \
      gradle --no-daemon -q assembleRelease
    # output: app/build/outputs/apk/release/app-release.apk

Check the build before publishing:

    aapt2 dump badging app-release.apk | head -1        # versionCode and versionName
    aapt2 dump permissions app-release.apk              # USE_BIOMETRIC must be listed
    apksigner verify --print-certs app-release.apk      # signer SHA-256 c1d8b346...
    sha256sum app-release.apk
    unzip -p app-release.apk assets/index.html | grep "return '"   # JS fallback version must match

Version bump, in the same commit as the change:

1. `app/build.gradle`: `versionCode` plus one, `versionName` to the new number.
2. `assets/index.html`: the JS fallback string `catch(e){return '<version>';}`.

Publish to GitHub Pages, through the repository web UI:

1. Upload the APK into `empire-app/`. GitHub stores it as `1-EmpireControl-<version>.apk`.
2. Edit `empire-app/latest.json` to exactly this shape:

       {"version":"<x.y.z>","versionCode":<n>,"url":"https://msalah3003-blip.github.io/empire-app/1-EmpireControl-<x.y.z>.apk","sha256":"<sha256>","size":<bytes>}

3. Pages takes about 40 seconds. Poll `latest.json` with a cache-buster until it serves the new version,
   then download the APK from the Pages URL and hash it. Report the hash you got back from the URL, never
   the one you built.

The app's HTML is not published anywhere as a web page. The APK is the only distribution.

## The vault (2.5.0) and the fail-closed rule

- The vault is on-device only. `VaultBridge.java` is attached as `Vault` to its own WebView (`vault.html`) and nowhere else. The main UI and the lock screen never get it.
- Crypto is in `VaultCore.java`: AES-256-GCM, key from PBKDF2-HMAC-SHA256 (600,000 iterations, random 16-byte salt). Only version, iterations, salt, IV and ciphertext are stored, in `vault.bin` in app-private storage. Nothing decrypted is written to disk. The key and entries live in memory while unlocked and are wiped on lock, on leaving the app, and on closing the screen.
- The vault has its own secret, 8 characters minimum, enforced in the UI and in the bridge. Digits or a passphrase. It is separate from the 4-digit app-lock PIN, because a 4-digit key has only 10,000 possibilities.
- FAIL CLOSED, the opposite of the app lock. No bridge, no secret or an unreadable state means the vault shows nothing and says so. There is no skip and no recovery. A forgotten secret means the data is gone: keep the encrypted backup.
- Backup export needs the secret again plus a separate passphrase (10 characters minimum). Import merges and never deletes. There is no unencrypted export.
- Never log, toast, report or put a secret in a version string or a JS fallback. The screen is FLAG_SECURE while open. The clipboard is flagged sensitive and cleared after 30 seconds.
- No real credentials are ever in this repo, the APK or latest.json. The vault ships empty.

## First check when someone reports a missing feature

1. Which version is running? Bottom bar المزيد, then the tile الإعدادات (group الحسابات والنظام). The card التحديث shows "الإصدار الحالي X (code)". The header of the المزيد page also shows the version under the title.
2. A feature can exist in the code and still be unreachable. The المزيد page draws only the ids listed in its five fixed groups (`const G=` in `VIEWS.mo`). Adding `MORE.push` is not enough: the id must also be in a group. 2.5.0 shipped the vault without that and nobody could find it. 2.5.1 fixed it and also placed the older orphans (aa, mt, sug, refs, cmt, lks, subs, hlth).
3. Before every release, list the `VIEWS.*` ids and confirm each is in a group, in TABS, or opened from a visible button. Then render the المزيد page and look at it.

## Account list import (2.5.3)

- The list of his accounts is never in this repo or in the APK. The APK is a public download, so anything bundled in it is public. The list is a private file, `empire-accounts-list.json`, sent to him in his own chat and picked from his phone with the vault button "استيراد قائمة حسابات من ملف".
- Format: `{"format":"empire-accounts-list","version":1,"accounts":[{"name","url"}]}`. Names and sites only. The app makes one entry per name with username and password empty. It skips any name already in the vault (case-insensitive, deleted ones included), never overwrites, so a second import adds nothing.
- Missing fields show in the list itself: red "ينقص: الاسم وكلمة المرور" or "ينقص: كلمة المرور", and a counter on top ("X من Y بدون كلمة مرور"). The state is computed from the entry, so it also applies to entries he adds by hand.
- Left out of the list on purpose: API keys, bot tokens, backup codes, the master password. They are not accounts he logs into. The file names them under `excluded_not_accounts`.
