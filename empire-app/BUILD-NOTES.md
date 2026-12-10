# Empire Control (com.empire.control) - build notes

Read this before touching the app. Most lines here are a bug that shipped.

## Assistant bubble: it was never free (2.5.4)

Two defects, both measured in headless Chrome against a stubbed bridge, not guessed.

- **Horizontal drag was dead in every build from at least 2.3.4.** The stylesheet sets `.fab{right:12px}` and the
  drag code sets an inline `left`. The document is `dir="rtl"`, so the box is over-constrained and CSS discards
  `left`: the bubble could only move vertically. Measured: a -120px horizontal drag left x unchanged at 430 in
  2.3.4. Fix: set `right:auto` wherever `left` is set (bubApply, bubMove, pointermove).
- **A quick swipe opened the chat instead of moving.** A 2.5.x change added `if(moved&&dt>280)bubSnap(f);else openAs();`
  so any drag shorter than 280ms opened the assistant sheet and never saved the position. The edge snap is gone
  entirely; any real move now wins over a tap, and the position is written to `localStorage.bubPos` on release.

Resting size is 46px (was 58), icon 20, badge 17, dot 9. `bubClamp` is size-aware: x in [4, W-50],
y in [74, H-130], so it cannot be parked over the title bar or the tab bar. Default spot is bottom-right.
Verified in 2.5.4: drag left+up lands at (4,367) and persists, drag right+down lands at (284,467) and persists,
a drag no longer opens the sheet, a tap still does.

Uploading to this repo prefixes the filename with a counter ("4-EmpireControl-2.5.4.apk"). latest.json must point
at the real name; check the file list after every upload instead of assuming "1-".

## Uploading through the GitHub web UI

- The upload page commits with a POST. A stale page (opened minutes earlier, or after a failed attempt) returns
  **HTTP ERROR 400** and lands on `chrome-error://chromewebdata/`. Nothing is committed. Navigate to the upload
  page fresh and do upload → fill commit summary → click commit in one short sequence.
- The commit summary field starts empty; fill it before clicking.
- GitHub Pages serves the new APK within seconds but `latest.json` can lag about a minute behind the raw file.
  Check both `raw.githubusercontent.com` and the Pages URL; the raw one is the truth about the commit.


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

## Assistant bubble: it was never free (2.5.4)

Two defects, both measured in headless Chrome against a stubbed bridge, not guessed.

- **Horizontal drag was dead in every build from at least 2.3.4.** The stylesheet sets `.fab{right:12px}` and the
  drag code sets an inline `left`. The document is `dir="rtl"`, so the box is over-constrained and CSS discards
  `left`: the bubble could only move vertically. Measured in 2.3.4: a -120px horizontal drag left x unchanged at 430.
  Fix: set `right:auto` wherever `left` is set (bubApply, bubMove, pointermove).
- **A quick swipe opened the chat instead of moving.** A 2.5.x change added `if(moved&&dt>280)bubSnap(f);else openAs();`
  so any drag shorter than 280ms opened the assistant sheet and never saved the position. The edge snap is gone
  entirely; any real move now wins over a tap, and the position is written to `localStorage.bubPos` on release.

Resting size is 46px (was 58), icon 20, badge 17, dot 9. `bubClamp` is size-aware: x in [4, W-50], y in [74, H-130],
so it cannot be parked over the title bar or the tab bar. Default spot is bottom-right. Verified in 2.5.4: drag
left+up lands at (4,367) and persists, drag right+down lands at (284,467) and persists, a drag no longer opens the
sheet, a tap still does.

## Uploading through the GitHub web UI

- The upload page prefixes the filename with a counter (2.5.4 landed as `4-EmpireControl-2.5.4.apk`). latest.json must
  point at the real name; check the file list after every upload instead of assuming `1-`.
- The upload page commits with a POST. A stale page (opened minutes earlier, or after a failed attempt) returns
  **HTTP ERROR 400** and lands on `chrome-error://chromewebdata/`. Nothing is committed. Navigate to the upload page
  fresh and do upload, fill commit summary, click commit in one short sequence.
- The commit summary field starts empty; fill it before clicking.
- `form-input --mode=value` on the code editor can show the new text in the accessibility tree while the editor's
  model keeps the old content, and the commit then writes the old file. Verify by fetching the raw file back and
  comparing bytes, never by reading the editor. The reliable way to set editor content is a synthetic paste event
  on `.cm-content` (ctrl+End, then ClipboardEvent with clipboardData).
- GitHub Pages serves a new APK within seconds but `latest.json` can lag about a minute behind the raw file.
  `raw.githubusercontent.com` is the truth about the commit.

## Money page reads the public feed (2.5.5)

- `VIEWS.pa` now has two halves and they stay separate: the feed half (earnings.json and payouts.json from
  `empire-app/data/`) and the server half (`/api/ctl/payouts`). Different shapes, different sources, labelled
  "من السيرفر" so it is obvious which half a number came from.
- The feed is fetched when the page opens, with a 9s AbortController timeout and `cache:'no-store'`, from
  `raw.githubusercontent.com` (which sends `access-control-allow-origin: *`). The last good copy is kept in
  `localStorage['feed_<name>']` with its save time. On failure the page shows the saved copy, when it was saved,
  and the error; with no saved copy it shows no numbers at all.
- `as_of` is per row and is NOT one value per file. On the 2026-12-06 pull it was 23:14:53 on 42 rows,
  23:14:58 on 45, 23:15:00 on 12. Always take the newest, and never print a single time as if the whole file was
  read at once. `as_of` may be a date or a datetime; tolerate both.
- Every revenue row in the feed was null on that pull ("no revenue source connected"). The page says
  "لا يوجد دخل مسجل بعد" with the read date. Never a dash, never a bare 0.
- A source with no rows in the feed (Adsterra, Monetag, AdMaven, Payoneer) gets "لا مصدر بيانات موصول" and its
  dashboard link, never a number.
- Only links verified by an actual fetch go on that page. ExoClick's panel and the Noon affiliate dashboard were
  left off because their pages refused the fetch. A dead link on a money page is the first thing he taps.
- The fetch has not been run on a device. The app page is served from `http://app.local`, the app has INTERNET and
  `MIXED_CONTENT_ALWAYS_ALLOW`, so it should work; the saved-copy path is what shows if it does not.

## In-app browser: the one constraint that must not be relaxed

If a webview inside this app ever gets a `JavascriptInterface` that can reach the vault, then every page he opens
can ask the app for his passwords, including a phishing page. The vault is a separate webview today precisely so
that cannot happen.

The browser webview therefore gets no bridge at all. Filling is pushed, never pulled: the app holds the secret in
Java for the length of one fill, writes it into the page's own fields, and lets go. The page can never ask the app
for anything. An entry's fill button fills only that entry's own site, so a page cannot harvest a password by
claiming to be another site.

Anyone tempted to add a bridge to the browser webview for convenience is trading a feature for a hole. Write the
fill path so it does not need one.

Google and Facebook will never sign in from inside an app webview: Google blocks its sign-in there by policy
(disallowed user agent), and Facebook treats it the same way in practice. The browser earns its place on the long
tail of smaller sites, and that is what to tell him.

## 2.6.135 - a password typed in the in-app browser is saved without a tap

His rule, in his words: every password entered goes into the vault immediately, and it is part of the law, not a
button he has to remember. So `BrowserActivity` no longer offers to save: the moment the sign-in page is left with
a typed password in memory, the value is written to the vault entry for that host.

- Same detection as before: `capture.js` is pulled on a timer, the page still gets no bridge, and the typed value
  lives in memory only until the save. `onPause` still drops it.
- A failed attempt is still never saved: the login log records FAIL and the save is skipped.
- Vault locked at that instant: the fingerprint prompt opens in place, and the save runs as soon as the key
  arrives (`VaultBridge.unlockBioNow`, added for this path because the browser has no web callback). With no
  fingerprint on the phone the strip says plainly that nothing was saved and what to do instead.
- The save is never silent: the strip says "اتحفظ في الخزنة على ..." every time.
- An unchanged password is not rewritten ("الباسورد المحفوظ هو نفسه"), and a changed one keeps the old value as
  `prevPass` inside the same entry.

## 2.6.136 - «القواعد» and the vault-entry count on the accounts screen

- New screen `qw` «القواعد», first entry in «المزيد»: his six standing rules, verbatim, one card each. Read only.
- The accounts screen now answers "does every account have a vault entry" itself: a card with «مدخل الخزنة: X من Y حساب»
  and, when something is missing, the names and hosts of the rows still without one. A row without a vault entry
  carries a «ناقص مدخل في الخزنة» chip instead of the neutral one. Rows with no host are left out of the ratio and
  said so. With the vault locked the card says it cannot read the count rather than guessing.

## 2.6.138 (versionCode 212)

«ترند المنتجات» now reads the product engine's published inventory,
`empire-app/data/products.json` (schema `empire.products/1`):

- The file's own hour suggestion is one card on top: the product, what it is, the make cost and its basis,
  the selling price and its basis, the gross margin with the note that says what it excludes, the audience,
  why now, the next step and the deadline.
- Then a stock card (how many products carry a cost, a computed margin, a demand signal, and the FX rate
  with the date it was read), then every product: category, audience, channels, the demand signal with its
  source and read age, the local market price in EGP, the export price in USD, the unit cost with its basis
  and MOQ, the margin, the competitors and the manufacturing sources.
- Every null shows «غير متاح» with the reason the file itself carries in `gaps[]`, never a zero.
- If `products.json` returns 404 the screen falls back to `product-trends.json`; if neither reads it says
  so with the server's status.

## 2.6.139 (versionCode 213)

New screen «جذب الجمهور» (`jd`), ready for `empire-app/data/audience.json` before that file is published:

- The file's hour suggestion is one card on top (who, what, audience, keyword, why now, next step, deadline, status).
- Then one card per account or platform: the target audience, the keyword its people search, and up to three
  steps with the expected effect under each.
- Every null shows «غير متاح» with the reason the file carries in `gaps[]`.
- Until the file is published the screen says so and shows the server's status, and the fields stay
  «غير متاح» because of it, never a zero. The screen reads the file at open time, so publishing it needs
  no new app build.
- Field names are read from a set of candidates, so the exact schema can settle when the file lands.

## 2.6.141 (versionCode 215)

«جذب الجمهور»: every account card now carries a small «تفاصيل الأرقام والمصادر وأوقات القراءة» block instead of
dropping the file's extra fields. It prints the handle and host, each metric with its read age, the file's own
views note, the metric sources, every keyword with its demand, unit, source and read time (or the file's reason
for the gap), and each step's source and read time. Nothing from `metrics`, `keywords`, `source` or `read_at`
is dropped any more.

## 2.6.142 (versionCode 216)

«جذب الجمهور»: the reasons shown for a missing number are now plain Egyptian Arabic instead of the engine's
internal wording. A busy browser reads «المتصفح مشغول — هنجيب الرقم في الدورة الجاية», and any reason carrying a
system name, a lease id or a file name reads «الرقم مش متاح دلوقتي — هنجيبه في الدورة الجاية». A reason that is
already plain Arabic is shown as it is. Step and keyword sources show a host for a URL and «فحص محلي» otherwise,
so no internal file names reach the screen.

## 2.6.143 (versionCode 217)

Five channels are registered in the app: Le Monde du Futur (fr), Die Welt der Zukunft (de), El Mundo del
Futuro (es), Gelecegin Dunyasi (tr) and Load Logic (en), each with its name, handle and channel id in
`empire-app/data/channels-registry.json`. The channel list merges the registry with the server's reading:
a channel the server has not read yet appears with its name, handle and id and its numbers as «غير متاح» with
the reason, never a zero. The unified numbers screen counts them in the list total and says how many of the
list are read, and it says that the totals come from the read channels only.

## 2.6.144 (versionCode 218)

The channel list on «كل الأرقام» counts the registry, not only what the server has read, and says so on the
screen: «القائمة فيها 15 قناة: 10 مقروءة و5 لسه من غير قراءة». When the registry file itself cannot be read
at that moment, the screen now says so in a warning card instead of quietly showing the server's count as if
it were the whole list. 2.6.143 could show 10 of 10 for exactly that reason: the registry was still 404 at
the CDN when the screen was opened.

## 2.6.145 (versionCode 219)

The three trend and audience screens were only reachable inside «الأقسام», which itself sits at the bottom
of «الأرباح»; that is why he could not find them. «جذب الجمهور», «ترند المحتوى» and «ترند المنتجات» are now
cards at the top of «الرئيسية» as well, and the copies inside «الأقسام» stay. «الأقسام» no longer shows a
bare «لا أقسام» when the reading fails: it keeps the last successful reading with its date and says the
numbers are from then, not from now.

New screen «الخزنة» (id vz): the account list, read only from the file imported on the phone
(`localStorage.login_map`, the same import the accounts screen uses) and never shipped in the APK or the
repo. It shows the name, the site, the login type chip, and the password state, with a counter of accounts,
with-password and without. «افتح الموقع» opens the site in the in-app browser. «شوف الباسورد» appears only
when an entry carries a live copy link, with its expiry date printed beside it; otherwise the row reads
«محفوظ». No password value is ever shown, stored or sent by this screen.

## 2.6.146 (versionCode 220)

«الخزنة» now classifies every account into one of three buckets and shows one chip, never a «ناقص» state or a
warning mark: «باسورد في الخزنة» (green) when the vault holds a password, «دخول بحساب جوجل» (blue) when the
account signs in with a Google session, and «دخول بكود إيميل أو SSO» (purple) for the rest. The counter row is
the four numbers: accounts, password in the vault, Google, email-code/SSO (189 / 146 / 36 / 7 on the 9 Dec
file). The chip is wide enough to read its full label, and a row with no password reads «دخول من الموقع» under
the open button instead of «لا باسورد».

## 2.6.147 (versionCode 221)

«الخزنة» carries an «استيراد ملف محدّث» button above the counters, so a newer account file can be imported
from that screen itself instead of going back to the accounts screen. The import replaces the phone-only
login map; nothing is uploaded.

## 2.6.148 (versionCode 222)
- شاشة «شبكة الحسابات»: المطابقة بقت بالدومين (بعد شيل www وblogspot وgithub.io) والمقبض (/@name و/user/..)
  والإيميل ومعرّف القناة، والمفاتيح بتتجمع من كل قيمة نصية في صف السجل مش من أسماء حقول محددة.
- قسم واحد «عناصر مش في السجل» بعددها، وتحت كل عنصر سبب واحد واضح (مفيش رابط / المنصة مالهاش صف / رابط موقع أو مدونة / فيه رابط ومفيش صف مطابق). مفيش قطع عند 20.
- شاشة الخزنة الأصلية: اتشال كارت «خزنة الموبايل: N من M مدخل بلا كلمة مرور» وكارت «بجلسة جوجل»؛ مفيش أي رقم بيتحسب من المدخلات المحفوظة على التليفون. الشيب بقى «من غير باسورد محفوظ» بدل «ينقص».

## 2.6.149 (versionCode 223)
- شاشة «كلمات المرور»: مفيش قيمة باسورد تظهر في التطبيق خلاص. الصفحة بتحول قائمة السيرفر لـ has فقط،
  والشيب بقى «الباسورد موجود» / «مفيش باسورد»، وزر «إظهار» والقيمة الاتنين اتشالوا من الصفحة نفسها.

## 2.6.150 (versionCode 224)
- مصدر السجل: القراءة الحية (السيرفر أو الملف المنشور) بقت قبل الملف المستورد على التليفون، ولو فيه أكتر من
  مصدر بناخد اللي فيه صفوف أكتر، فنسخة ناقصة (21 صف) ما تغلبش نسخة كاملة (164 صف) تاني.
- الكارت العلوي بيقول بالحرف: قرا منين (منشور / سيرفر / نسخة محلية / مستورد)، وكام صف من كام، وآخر تحديث للملف.
- لو القراءة أقل من نص السجل المنشور: كارت «السجل ناقص» وعدد «بلا صف في السجل» يبقى «—»، وقائمة
  «عناصر مش في السجل» ما تتعرضش على قراءة ناقصة. منطق المطابقة نفسه ما اتغيرش.

## 2.6.151 (versionCode 225)
- الكارت العلوي بقى يقول عدّ صفوف كل مصدر جرّبه: «القراءات: السيرفر N صف · الملف المنشور M صف · المستورد K صف».
  ده تشخيص بس، مفيش تغيير في المطابقة ولا في اختيار المصدر.

## 2.6.152 (versionCode 226)
- ترتيب مصادر السجل: المستورد ← السيرفر ← الملف المنشور. الكارت بيقول «السجل المستورد من تليفونك».
- استثناء واحد: مستورد أقل من نص السجل ما يمنعش قراءة أكمل منه، فنسخة قديمة بـ21 صف ما ترجعش تعرض
  «عناصر مش في السجل» بالغلط.
- مفيش أي قايمة حسابات مدمجة في الـAPK: الملف بيتنقل للتليفون كملف استيراد ويتخزن محليًا.

## 2.6.153 — شاشة الالتزام
- شاشة جديدة «الالتزام» (id `cp`) في «المزيد». بتقرا `empire-app/data/compliance.json` وقت الفتح، مفيش نسخة مدمجة في الـAPK.
- الحكم أولًا: «مش في الأمان دلوقتي» + عدد الحجب من `risks_block`، وسطر آخر تشغيل للبوابة (منشورات مفحوصة، عدّى/محجوب، وقته وعمره).
- لو الملف بيقول إن الاختبار الذاتي للبوابة فشل، كارت تحذير صريح: حكم البوابة نفسه مش موثوق في التشغيل ده.
- 6 أرقام: أصول 81، أصول بقواعد متحققة، أصول بلا قواعد متحققة، قواعد متحققة، منصات بقواعد، مخاطر مفتوحة.
- «اللي في الخطر دلوقتي»: كل مخالفة بعنوان المنشور، السبب، القاعدة، رابط الصفحة ووقت قراءتها، والمقتطف الحرفي في تفصيل، ومعرّف الأصل.
- «التغطية بالقواعد»: كارت «N حساب من 81 على منصات بلا قواعد متحققة» + منصة منصة (اسم عربي، حسابات، قواعد متحققة، سياسة المنصة مقروءة/لأ، القواعد موروثة من مين). المنصات بلا قواعد متحققة بإطار متقطّع ولون تحذير وشارة «بلا قواعد متحققة»، ومتحققة وسليمة بشارة خضراء.
- «القواعد» مجموعة بالمنصة (اسم عربي)، كل قاعدة: الشدة، التصنيف بالعربي، آلية/يدوية، متحققة/لأ، النص العربي، الرابط ووقت القراءة، والمقتطف الحرفي في تفصيل.
- «صفحات السياسة» مطوية: مقروءة/غير متحققة، HTTP، وحروف مقروءة أو سبب عربي مقروء (مفيش سبب إنجليزي على الشاشة).
- الملف مش مقروء: كارت خطأ صريح بالحالة، ومفيش أرقام ولا «سليم».

## 2.6.154 — الالتزام يوصل من «المزيد»
- 2.6.153 نزلت بشاشة الالتزام بس مكانت بتظهر في «المزيد»: قايمة المجموعات في شاشة «المزيد» مكتوبة جوّه شاشة «المزيد» نفسها (td/vt/ow/st)، وزيادة الشاشة في قايمة العناوين لوحدها مش كفاية. اتصلحت: مجموعة «القوانين والالتزام» فيها `cp`.

## 2.6.155 — لينكات القواعد تتقري كاملة + محاولة قراءة تانية
- لينكات المصادر في كروت المخاطر والقواعد وصفحات السياسة كانت بتتكسر جوّه المقطع (spam-p / olicies). بقت بتتكسر عند الشرطة بس (بعد كل /)، وكل مقطع في سطر مايتقسمش. لو مقطع واحد أعرض من الكارت، السطر بيتزحلق أفقيًا بدل ما يتقطع.
- قراءة `compliance.json` بقت بتعمل محاولة تانية لوحدها بعد 1.5 ثانية لو الرد ماوصلش خالص (شبكة أو مهلة)، قبل ما الشاشة تقول «مش مقروء». الردود اللي بترجع بكود (404/403) مش بتعيد المحاولة.

## 2.6.156 — تصحيح عرض التاريخ والأرقام في شاشة الالتزام
- التاريخ والوقت بقوا بيتكتبوا بالكود مش بـ`toLocaleString`: اليوم والشهر بالعربي، والساعة بالخانتين (07:11 مش 7:11)، والساعة جوّه `<bdi dir="ltr">` عشان مايحصلش ترتيب عكسي على أندرويد. قبل كده الأرقام كانت بتتبدّل على الجهاز ويطلع «11 ديسمبر» و«11:7».
- شلت كلمة «عمْره» من الشاشة (كانت بتطلع مكسورة على الجهاز)، وبقى «(قبل 30 دقيقة)».
- بادج الحكم بقى نفس رقم جسم البوابة: «3 منشورات محجوبة» مع «3 محجوب»، والأرقام التانية اتسمّت باسمها: KPI «مخالفات مفتوحة» وسطر «7 مخالفات على 4 منشورات» فوق كروت الخطر.
- المقدمة اتكتبت من جديد بدون تكرار.
- نفس تصحيح التاريخ اتعمل في شاشة شبكة الحسابات (سطر «آخر تحديث للملف» و«بتاريخ»).
