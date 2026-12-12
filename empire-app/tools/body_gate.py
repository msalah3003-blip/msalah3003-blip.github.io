# -*- coding: utf-8 -*-
"""Two gates a body must pass before it can publish.

Gate 1, media: every image URL in the body must load. A relative path must exist in
the repository; an absolute URL must return 200 with an image content type. A text
check cannot see a broken picture, and a dead image URL has already reached a live
page twice.

Gate 2, numbers: a body must not contain a digit, a space and a bare number beside a
multiplication sign or a unit. That is what a flattened superscript looks like after
transport, and 1.57x 10 7 on a live page reads as carelessness to anyone who knows
the figure.

The rule behind gate 1 is not about hosts: upload.wikimedia.org serves thumbnails
perfectly well, and a dead one there is a wrong path, not a wrong host. Never
construct a media URL; copy it from the API or the file page.

Usage: python3 tools/body_gate.py FILE [FILE ...]
Exit 0 when every file passes, 1 when anything is found.
"""
import re, sys, mimetypes, urllib.request, urllib.error
from pathlib import Path

UA = "oneworld-publisher/1.0 (publisher@users.noreply.github.com)"
EXPONENT = re.compile(r"×\s*\d+\s+\d+")
UNIT = r"(كلفن|كم|كيلومتر|متر|سم|مم|ثانية|دقيقة|ساعة|يوم|سنة|مليون|مليار|بوصة|درجة)"
BARE_BEFORE_UNIT = re.compile(r"\d\s+\d{1,3}\s+" + UNIT)


def images(text):
    for m in re.finditer(r"<img\b[^>]*?\bsrc=\"([^\"]+)\"", text, re.I):
        yield m.group(1)
    for m in re.finditer(r"<img\b[^>]*?\bsrc='([^']+)'", text, re.I):
        yield m.group(1)


def check_image(src, base):
    if src.startswith("data:"):
        return None
    if not re.match(r"^https?://", src):
        path = (base / src.split("?")[0]).resolve()
        if not path.is_file():
            return "missing file %s" % src
        kind, _ = mimetypes.guess_type(str(path))
        if not (kind or "").startswith("image/"):
            return "not an image: %s" % src
        return None
    req = urllib.request.Request(src, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            kind = r.headers.get("Content-Type", "")
            if r.status != 200:
                return "http %s: %s" % (r.status, src)
            if not kind.startswith("image/"):
                return "content type %s: %s" % (kind or "none", src)
    except urllib.error.HTTPError as e:
        return "http %s: %s" % (e.code, src)
    except Exception as e:
        return "%s: %s" % (type(e).__name__, src)
    return None


def main(argv):
    if not argv:
        print("usage: python3 tools/body_gate.py FILE [FILE ...]")
        return 2
    bad = 0
    for name in argv:
        p = Path(name)
        text = p.read_text(encoding="utf-8", errors="replace")
        problems = []
        for src in sorted(set(images(text))):
            why = check_image(src, p.parent)
            if why:
                problems.append("image " + why)
        for m in EXPONENT.finditer(text):
            problems.append("flattened exponent: %r" % m.group(0))
        for m in BARE_BEFORE_UNIT.finditer(text):
            problems.append("bare number beside a unit: %r" % m.group(0))
        print("%s: %s" % (p.name, "ok" if not problems else "%d problem(s)" % len(problems)))
        for x in problems:
            print("  - " + x)
        bad += len(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
