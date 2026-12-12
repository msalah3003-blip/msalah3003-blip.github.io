# Release load gate

An APK is publishable only when its script loads completely.

The page opening proves nothing: on 2.6.256 the app threw a ReferenceError while the
script was still being evaluated, so everything defined after that line never registered
and five tabs opened blank. Seven releases shipped that way before it was caught.

`load_gate.py <apk path or url>` extracts `assets/index.html` from the APK, runs it in
headless Chrome with an Android bridge stub, and fails when:

- the script throws a ReferenceError or TypeError while loading,
- any async ReferenceError/TypeError fires,
- any tab id in `TABS` has no `VIEWS` entry.

Exit 0 means publishable. Run it on the built APK before uploading, and again on the
served APK bytes before `latest.json` points at them.

## Stray-file gate (added 12 Dec 2026)

The build refuses when anything under `assets/` looks like an editor or backup file:
`.bak`, `.orig`, `.tmp`, `.swp`, `.swo`, `~`, `.#*`, `.rej`, or a `.bak-`/`.orig-` suffix.

On 2.6.288 a backup copy of `index.html` was left beside it and packed into the APK: the
payload went from 1,294,908 to 1,589,767 bytes, shipping a second full copy of the app to
every installer. Proven by refusal: an `index.html.orig-test` in `assets/` stops the build
with `BUILD REFUSED: stray editor/backup file in assets`.

## Stale-build gate (added 12 Dec 2026)

`release.sh` copies the built APK; it does not build. If the version is bumped without a
rebuild, the APK still carries the previous page while `latest.json` claims a new version.
That happened on 2.6.290: its bytes were identical to 2.6.289 (sha256 `947e16e8…`), so the
update channel announced a release that did not exist.

The gate compares `assets/index.html` inside the APK with the source file before anything
leaves the machine and refuses on any difference. Proven by refusal:

    packed index.html bd3a6b4e15302717 (1018638 B) | source 3d63252798e110f8 (1018825 B)
    RELEASE REFUSED: the APK is a stale build

## Same-reference-different-bytes gate (added 12 Dec 2026)

The villa outputs manifest carries `ref_id`, `ref_values_md5` and `docs_fp`. `docs_fp` is
a fingerprint of the documents themselves (id|name|sha256|bytes, sorted), because a
reference id stopped identifying a package: reference `89aa1610` was uploaded twice with
different bytes (BOQ 66,449 → 66,350, zip 2,016,295 → 2,015,665) while `ref_values_md5`
stayed the same.

`pub_outputs.py` refuses a manifest whose `ref_id` matches the live one with a different
`docs_fp`. A real re-issue must declare `supersedes` naming the live fingerprint and the
reason, so the change is visible in the published file instead of passing silently.
Proven by refusal (exit 4, nothing published).
