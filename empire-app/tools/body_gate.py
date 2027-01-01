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

Three answers, not two, the way a mount distinguishes pass, fail and error:
  ok          the image loads
  DEAD        a 404, 400 or 410: the URL will never resolve. This is a defect.
  UNVERIFIED  a 429 or 503, or any other refusal: the host told us to slow down or
              would not answer. That is not a broken image, and calling it one
              teaches everyone to ignore the gate. Slow down and ask again.

Fetches are spaced out so a bulk run does not trip the limit in the first place,
and a 429 or 503 gets one retry after a pause before it is called UNVERIFIED.

The rule behind gate 1 is not about hosts: upload.wikimedia.org serves thumbnails
perfectly well, and a dead one there is a wrong path, not a wrong host. Never
construct a media URL; copy it from the API or the file page.

Usage: python3 tools/body_gate.py [--delay SECONDS] FILE [FILE ...]
Exit 0 all clear, 1 a real defect (dead image or number fragment), 2 nothing dead
but something unverified, so the body cannot be confirmed either.
"""
import re, sys, time, mimetypes, urllib.request, urllib.error
from pathlib import Path

UA = "oneworld-publisher/1.0 (publisher@users.noreply.github.com)"
DELAY = 1.5          # seconds between fetches
RETRY_WAIT = 15      # one retry after this pause when the host says slow down
DEAD = {400, 404, 410}
SOFT = {429, 503}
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
        return (None, None)
    if not re.match(r"^https?://", src):
        path = (base / src.split("?")[0]).resolve()
        if not path.is_file():
            return ("DEAD", "missing file %s" % src)
        kind, _ = mimetypes.guess_type(str(path))
        if not (kind or "").startswith("image/"):
            return ("DEAD", "not an image: %s" % src)
        return (None, None)
    for attempt in (1, 2):
        req = urllib.request.Request(src, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                kind = r.headers.get("Content-Type", "")
                if r.status != 200:
                    return ("UNVERIFIED", "http %s: %s" % (r.status, src))
                if not kind.startswith("image/"):
                    return ("UNVERIFIED", "content type %s: %s" % (kind or "none", src))
                return (None, None)
        except urllib.error.HTTPError as e:
            if e.code in DEAD:
                return ("DEAD", "http %s: %s" % (e.code, src))
            if e.code in SOFT and attempt == 1:
                time.sleep(RETRY_WAIT)
                continue
            return ("UNVERIFIED", "http %s: %s" % (e.code, src))
        except Exception as e:
            return ("UNVERIFIED", "%s: %s" % (type(e).__name__, src))
    return ("UNVERIFIED", "still refusing: %s" % src)


def main(argv):
    delay = DELAY
    if argv and argv[0] == "--delay":
        delay = float(argv[1]); argv = argv[2:]
    if not argv:
        print("usage: python3 tools/body_gate.py [--delay SECONDS] FILE [FILE ...]")
        return 2
    bad = unverified = 0
    for name in argv:
        p = Path(name)
        text = p.read_text(encoding="utf-8", errors="replace")
        problems = []; soft = []
        for n, src in enumerate(sorted(set(images(text)))):
            if n:
                time.sleep(delay)
            verdict, why = check_image(src, p.parent)
            if verdict == "DEAD":
                problems.append("image DEAD " + why)
            elif verdict == "UNVERIFIED":
                soft.append("image UNVERIFIED " + why)
        for m in EXPONENT.finditer(text):
            problems.append("flattened exponent: %r" % m.group(0))
        for m in BARE_BEFORE_UNIT.finditer(text):
            problems.append("bare number beside a unit: %r" % m.group(0))
        state = "ok" if not problems and not soft else "%d defect(s)" % len(problems) if problems else "unverified"
        print("%s: %s" % (p.name, state))
        for x in problems:
            print("  - " + x)
        for x in soft:
            print("  ? " + x)
        bad += len(problems); unverified += len(soft)
    return 1 if bad else (2 if unverified else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
