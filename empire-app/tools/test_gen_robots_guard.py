#!/usr/bin/env python3
"""The robots gate has three outcomes, not two — and "already done" is not "failed".

Measured 2 Jan 14:55:49Z: the ala-ras build stopped on nineveh-fire-ashurbanipal-library-tablets.
The gate compared the page text before and after the replacement, and read "nothing changed" as
failure. The page had already been switched to noindex,follow by the canonical rule that runs
earlier in the same render — the work was done before the gate looked. The gate measured the wrong
thing, and every publish cycle from 14:53Z on died on the same page.

The gate now reads the page's own state:
  already noindex,follow  -> pass   (the wanted state is there; nothing to move)
  index,follow, moved     -> pass   (this build did it)
  index,follow, not moved -> stop   (the real failure: it should have moved and did not)
  not a gate-failing slug -> pass   (no work here)

This test holds all four. It reads the real function out of ala-ras-build/gen.py rather than
re-implementing it, so a change to the gate that this test does not know about fails here instead
of in a build.

Run: python3 empire-app/tools/test_gen_robots_guard.py
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "ala-ras-build", "gen.py")

IDX = '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">'
NOIDX = '<meta name="robots" content="noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">'
PAGE = "<html><head>%s</head><body>hi</body></html>"

SLUG = "nineveh-fire-ashurbanipal-library-tablets"
FAILING = {SLUG}


def load_gate():
    """Compile the real _robots_gate out of gen.py without importing the module (it has side effects)."""
    with open(GEN, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=GEN)
    node = next((n for n in tree.body
                 if isinstance(n, ast.FunctionDef) and n.name == "_robots_gate"), None)
    if node is None:
        raise SystemExit("FAIL: _robots_gate is not in gen.py any more — the gate moved or was removed")
    ns = {"re": __import__("re")}
    mod = ast.Module(body=[node], type_ignores=[])
    exec(compile(mod, GEN, "exec"), ns)  # noqa: S102 — the real function, not a copy
    return ns["_robots_gate"]


def main():
    gate = load_gate()
    fails = []

    # 1) already noindex — the case that stopped the build. Must pass, untouched.
    text, state = gate(PAGE % NOIDX, SLUG, FAILING)
    if state != "already":
        fails.append("page already noindex: expected state 'already', got %r" % (state,))
    if text != PAGE % NOIDX:
        fails.append("page already noindex: text was rewritten, it should be untouched")

    # 2) index,follow and this build moves it. Must pass, and the bytes must change exactly once.
    text, state = gate(PAGE % IDX, SLUG, FAILING)
    if state != "moved":
        fails.append("index,follow page: expected state 'moved', got %r" % (state,))
    if text != PAGE % NOIDX:
        fails.append("index,follow page: not rewritten to noindex,follow:\n  %s" % text)
    if text.count("noindex") != 1:
        fails.append("index,follow page: %d noindex markers, expected 1" % text.count("noindex"))

    # 3) a page that says index,follow in a form the replacement cannot catch. Must stop the build.
    #    Single quotes: the gate looks for content="index,follow, so this page stays indexed and the
    #    gate has to say so instead of publishing it.
    odd = "<meta name='robots' content='index,follow'>"
    try:
        gate(PAGE % odd, SLUG, FAILING)
    except SystemExit as exc:
        msg = str(exc)
        if SLUG not in msg:
            fails.append("odd index,follow: the stop message does not name the slug: %r" % msg)
        if "أصلًا" in msg:
            fails.append("odd index,follow: the stop message is the 'already done' wording — "
                         "the two outcomes must read differently")
    else:
        fails.append("odd index,follow: the gate passed a page it cannot convert — "
                     "it would publish an indexed page it was told to unindex")

    # 4) a page that is not a gate failure at all. Must pass untouched.
    text, state = gate(PAGE % IDX, "some-other-slug", FAILING)
    if state != "skip":
        fails.append("non-failing slug: expected 'skip', got %r" % (state,))
    if text != PAGE % IDX:
        fails.append("non-failing slug: text was rewritten")

    if fails:
        print("FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("ok — 4/4: already=pass · moved=pass · unmovable index,follow=stop · not-a-failure=skip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
