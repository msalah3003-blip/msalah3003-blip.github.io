# msalah3003-blip.github.io

---

## Where the control app lives (and where it does not)

The One World control app shell is a single file, `assets/index.html` (~1.06 MB), and it
ships **inside the Android APK** (`com.empire.control`). **It is not served on GitHub Pages.**

Checked 12 Dec 2026 14:34 Cairo: `empire-app/index.html`, `empire-app/app/index.html` and
`empire-app/shell.html` all return 404, and no page under `empire-app/` carries the shell's
markers. Two agents lost time looking for it on the web the same day, so it is written here.

**Nothing under `empire-app/` is on Pages either.** The publish workflow
(`.github/workflows/pages.yml`) rsyncs the site into `_site` with `--exclude='empire-app'`
and fails the build if `_site/empire-app` ever exists, so the whole tree — data feeds,
status files, `villa/refs.json`, and the small web apps under `construction/` — stays in the
repository and is never served.

Checked 14 Dec 2026 08:20 Cairo: every one of these returns 404 on the live site —
`empire-app/data/site-registry.json`, `empire-app/latest.json`, `empire-app/status/`,
`empire-app/villa/refs.json`, `empire-app/construction/canvas/`,
`empire-app/construction/foundations/`, `empire-app/construction/systems/`.
An earlier revision of this file listed the feeds and those three apps as published; that was
wrong and it cost a reader a wasted check.

How to run the app: install the APK. The shell is built as a WebView page and uses native
features (file picker, geolocation, update notification) that a browser cannot provide, so
there is no web build by design, not by omission. `empire-app/latest.json` in the repository
is the file the app and its workflows read; read it from the checkout, not from the web.
