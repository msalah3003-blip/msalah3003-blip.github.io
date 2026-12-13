# The Android app source

This is the build source of the Empire Control app, the one the owner's phone runs.
It is here so a rebuild is deterministic: before this directory existed, the only copy
of the app's source was a build tree in temporary storage, which meant the app could be
recovered from memory but not rebuilt.

## What is here and what is not

- `app/src/main/assets/index.html` is the app's UI. `MainActivity` loads
  `http://app.local/index.html`, which the APK serves from these assets, so every screen
  is bundled and **a screen change reaches the phone only through a rebuild**.
- `app/src/main/java/com/empire/control/` is the native side: the activity, the native
  bridge the screens read through (`Android.pub`, `Android.ping`, `Android.devState`),
  and the vault/enrolment flows.
- Not here: `local.properties` (machine-specific SDK path, see
  `local.properties.example`), `build/` outputs, and any keystore. The release build
  reads the keystore path from `KS_FILE` and the password from `KS_PASS`; the keystore
  and its password live in the owner's vault and are never in this repository.

## Building a release

Toolchain as built: Android Gradle Plugin 8.1.4, Gradle 8.2, JDK 17, compileSdk 34,
minSdk 24, targetSdk 34. The version is set in `app/build.gradle` (`versionCode`,
`versionName`) and the signing config expects `empire` as the key alias.

```
KS_FILE=/path/to/empire-release.jks KS_PASS="$(vault read …)" \
  gradle --offline :app:assembleRelease
```

## Changing a screen

Edit `app/src/main/assets/index.html`, then rebuild. To check a screen without a device,
render it in a headless browser with the native bridge stubbed: define
`window.Android = { pub(id, url) { fetch(url).then(r => r.text().then(t => window.__r(id, r.status, t))) } }`
before the page's first render, then set the route and screenshot. Without the stub the
screens honestly report that the file could not be read, because in a browser the bridge
does not exist.
