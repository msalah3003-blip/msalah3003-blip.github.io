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
