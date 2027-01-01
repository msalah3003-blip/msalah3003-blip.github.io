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

---

## How the site is deployed (and the branch that must not be used)

The live site is deployed by the Actions workflow `.github/workflows/pages.yml`, which stages the
site and deploys it with `actions/deploy-pages` from `main`. That is the only path that publishes.

`gh-pages` is a **frozen leftover**. Its last commit is 26 Dec 2026 12:09 Cairo (`2305fc24`), it
does not contain anything published after that, and it is not what is served. Do not select it in
Settings → Pages, and do not "deploy from a branch" to it: doing so would replace the live site with
a stale snapshot within minutes.

Checked 26 Dec 2026 23:51 Cairo: `GET /repos/msalah3003-blip/msalah3003-blip.github.io/pages`
reports `build_type: legacy, source: gh-pages`, which is a stale label, not the live source — the
Pages builds list stops at 10:09 the same day, while the deployments list shows successful
`actions/deploy-pages` runs on `ref: main` minutes earlier, and pages published that evening
(`ala-ras-kol-daqiqa/nk-400m-ai-hacking/`, 200, 32,932 bytes) exist in neither `gh-pages` nor any
legacy build. A reader who trusts the Settings label alone will draw the wrong conclusion; this
paragraph exists so nobody has to re-derive it.

## الدفع — الطريق الوحيد

- **الدفع بـ `push.sh` بس. `git push` مباشر ممنوع.**
- ثبّت الـhook مرة واحدة في كل clone جديد:

  ```
  cp .github/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
  ```

- الـhook بيمنع الدفع **قبل** ما الكوميت يطلع لو مالوش `Agent:` أو `Order:`، وبيقول السطر الناقص بالحرف.
- **مفيش وكيل يدفع بجلسة محمد.** الكوميت بيبان إن محمد كتبه، وده مش تمييز — ده انتحال. اللي مش قادر يدفع بمعرّفه يبلّغ، مش يستعير الحساب.
- السبب: البوابة بترفض الكوميتات اللي بلا هوية بعد الدفع، وده كان ١١٩ فشل في ٧ أيام، منهم ١٣ لوكيل شغال صح ومعرّفه مكانش في السجل.
