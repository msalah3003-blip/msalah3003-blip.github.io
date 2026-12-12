# msalah3003-blip.github.io

---

## Where the control app lives (and where it does not)

The One World control app shell is a single file, `assets/index.html` (~1.06 MB), and it
ships **inside the Android APK** (`com.empire.control`). **It is not served on GitHub Pages.**

Checked 12 Dec 2026 14:34 Cairo: `empire-app/index.html`, `empire-app/app/index.html` and
`empire-app/shell.html` all return 404, and no page under `empire-app/` carries the shell's
markers. Two agents lost time looking for it on the web the same day, so it is written here.

What *is* on Pages: the public data feeds (`empire-app/data/*.json`, `empire-app/status/*.json`,
`empire-app/villa/refs.json`) and separate small web apps (`empire-app/construction/canvas/`,
`empire-app/construction/foundations/`, `empire-app/construction/systems/`).

How to run the app: install the APK. The current download URL is the `url` field of
`empire-app/latest.json`. The shell is built as a WebView page and uses native features
(file picker, geolocation, update notification) that a browser cannot provide, so there is
no web build by design, not by omission.

If you need the app's data from the web, read the JSON files above — they are the same
files the app reads.
