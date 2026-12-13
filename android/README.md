# The Android app source

This directory is the copy of the Empire Control app's source that lives in the repository, so the
screens have a home that survives a wiped sandbox. **It is not the directory gradle builds from.**
The phone's APK is built from a build tree: a copy of this directory with `local.properties`
(`sdk.dir`) and the signing keystore wired in through the environment.

Until 13 December 2026 this file said the opposite ("this is the build source ... a rebuild is
deterministic"), and the first person to act on that sentence found the truth the hard way: an
older build recipe refused the build with `acc snapshot: markers missing`, which reads like a code
defect and is not one. A README that claims a property the tree does not have is worse than no
README. The real split is written below, and `tools/build_apk.sh` measures it on every build.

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

## Building a release: one recipe

```
JAVA_HOME=/path/to/jdk-17 \
KS_FILE=/path/to/empire-release.jks KS_PASS="$(cat /path/to/.ks_pass)" \
GRADLE_BIN=/path/to/gradle-8.2/bin/gradle \
  android/tools/build_apk.sh --tree /path/to/build-tree --version 2.10.11 --code 408
```

What the script does, in order, and refuses to skip:

1. Refuses if `--tree` points at this repository, with the sentence **«ابنِ من الشجرة، الريبو ناقص»**
   and the reason, instead of letting gradle fail somewhere less informative.
2. Requires `app/build.gradle`, `local.properties`, `JAVA_HOME`, `KS_FILE`, `KS_PASS`.
3. Prints the measured gap between this repository's `index.html` and the tree's
   (`tools/tree_diff.py`): byte sizes, sha256, and the identifiers present in one and not the other.
4. Copies this repository's screens into the tree, then measures again, so the build ships what is
   in the repo and the difference is never silent.
5. Writes `versionName` / `versionCode` from the two numbers passed in, and stamps the same pair into
   `const BUILD_STAMP='…'` inside `index.html`. A version is never a literal someone forgot to bump.
6. Gates that catch the failures which ship a blank or leaking app: leak markers, superseded model
   values, and a `node --check` of every script block.
7. Runs `gradle :app:assembleRelease --offline` and copies the APK to
   `/downloads/One-World-<version>-<code>.apk`.

Toolchain as built: Android Gradle Plugin 8.1.4, Gradle 8.2, JDK 17, compileSdk 34, minSdk 24,
targetSdk 34. The signing config expects `empire` as the key alias.

An older recipe (`build_release.sh`, kept outside the repository) belongs to the 2.10.8 tree: it
injects account and money snapshots between `/*ACC_SNAP_START*/` and `/*MONEY_SNAP_START*/` markers
that the 2.10.10 lineage does not carry. Running it against 2.10.10-and-later source fails on those
markers. It is not the recipe for this directory.

## Changing a screen

Edit `app/src/main/assets/index.html`, then rebuild. To check a screen without a device,
render it in a headless browser with the native bridge stubbed: define
`window.Android = { pub(id, url) { fetch(url).then(r => r.text().then(t => window.__r(id, r.status, t))) } }`
before the page's first render, then set the route and screenshot. Without the stub the
screens honestly report that the file could not be read, because in a browser the bridge
does not exist.
