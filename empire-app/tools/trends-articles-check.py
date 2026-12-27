#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Refuse a trend article that the editorial gate would refuse.

Fourteen records went in clean only because the five rules were checked by hand before every push.
A rule enforced by hand is a rule that lasts as long as the agent remembers it, so this is the same
check as a program: it reads the records, says exactly what is wrong with each, and exits non-zero.

What it checks, per record:
  body      at least 1000 characters, from the Arabic body paragraphs
  angle     at least 120 characters, and it must not be a copy of the dek
  sources   two or more, each with a url and a title
  quote     text, lead, meaning and url all present
  image     an object with src and license, and a src that is percent-encoded

Usage:
  python3 empire-app/tools/trends-articles-check.py            # check both paths
  python3 empire-app/tools/trends-articles-check.py --path DIR # check one directory
  python3 empire-app/tools/trends-articles-check.py --parity-only # records and queue name the same articles
Exit: 0 all good, 1 something is wrong, 2 nothing to check.
"""
import glob
import re
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EDITORIAL = os.path.join(ROOT, "ala-ras-build", "editorial")
QUEUE = os.path.join(ROOT, "data", "trends", "articles.json")

MIN_BODY = 1000
MIN_ANGLE = 120
MIN_SOURCES = 2


def ar_of(rec):
    return ((rec.get("langs") or {}).get("ar") or {})


def check_record(rec):
    """Every way this record would fail the gate, as a list of sentences."""
    bad = []
    ar = ar_of(rec)
    body = " ".join(ar.get("body") or [])
    if len(body) < MIN_BODY:
        bad.append("body %d < %d" % (len(body), MIN_BODY))
    # 27 Dec, 21:40 (Mohamed's rule 10): the article body is HTML, not markdown. Ten published
    # records carried ** and the reader saw the asterisks on the live page - the record was fine
    # and the reading was not. The gate says it now, before a page is built, instead of relying on
    # whoever writes the next record to remember.
    if "**" in body or re.search(r"(?m)^#{1,6}\s", body):
        bad.append("body carries markdown (** or ##) - the page shows it literally; use <b>")
    angle = (ar.get("angle") or "").strip()
    if len(angle) < MIN_ANGLE:
        bad.append("angle %d < %d" % (len(angle), MIN_ANGLE))
    if angle and angle == (ar.get("dek") or "").strip():
        bad.append("angle is the dek copied")
    srcs = ar.get("sources") or []
    if len(srcs) < MIN_SOURCES:
        bad.append("sources %d < %d" % (len(srcs), MIN_SOURCES))
    for i, s in enumerate(srcs):
        if not (s.get("url") or "").strip():
            bad.append("sources[%d] has no url" % i)
        if not (s.get("title") or "").strip():
            bad.append("sources[%d] has no title" % i)
    q = ar.get("quote") or {}
    for k in ("text", "lead", "meaning", "url"):
        if not (q.get(k) or "").strip():
            bad.append("quote.%s missing" % k)
    img = rec.get("image") or {}
    if not isinstance(img, dict):
        bad.append("image is not an object")
    else:
        if not (img.get("src") or "").strip():
            bad.append("image.src missing")
        if not (img.get("license") or "").strip():
            bad.append("image.license missing")
        src = img.get("src") or ""
        if src and any(ord(ch) > 127 for ch in src):
            bad.append("image.src carries raw non-ASCII; percent-encode it")
        if src.startswith("http") and urllib.parse.quote(src, safe=":/?#[]@!$&'()*+,;=%~") != src:
            bad.append("image.src is not fully percent-encoded")
    return bad


def load_editorial():
    out = []
    for f in sorted(glob.glob(os.path.join(EDITORIAL, "trend-*.json"))):
        try:
            out.append((os.path.basename(f), json.load(open(f, encoding="utf-8"))))
        except Exception as e:  # noqa: BLE001
            out.append((os.path.basename(f), {"_broken": str(e)}))
    return out


def load_queue():
    if not os.path.exists(QUEUE):
        return []
    try:
        d = json.load(open(QUEUE, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return [("articles.json", {"_broken": str(e)})]
    out = []
    for a in d.get("articles") or []:
        # the queue file keeps the flat shape, so rebuild the record the gate sees
        flat = {"body": a.get("paras") or a.get("body") or [], "angle": a.get("angle"),
                "dek": a.get("dek"), "sources": a.get("sources"), "quote": a.get("quote")}
        out.append((a.get("slug") or "?", {"slug": a.get("slug"), "image": a.get("image") or {},
                                           "langs": {"ar": flat}}))
    return out


def run(records, label):
    if not records:
        print("%s: nothing to check" % label)
        return None
    failed = 0
    for name, rec in records:
        if "_broken" in rec:
            print("FAIL %s: unreadable (%s)" % (name[:60], rec["_broken"]))
            failed += 1
            continue
        bad = check_record(rec)
        if bad:
            failed += 1
            print("FAIL %s: %s" % (name[:60], "; ".join(bad)))
    print("%s: %d records, %d failed" % (label, len(records), failed))
    return failed


def parity(ed, qq):
    """The editorial records and the queue have to name the same articles."""
    ed_slugs = {n[:-5] for n, _ in ed}
    q_slugs = {rec.get("slug") for _, rec in qq if rec.get("slug")}
    failed = 0
    for s_ in sorted(ed_slugs - q_slugs):
        print("FAIL queue is missing %s (the record exists in ala-ras-build/editorial)" % s_)
        failed += 1
    for s_ in sorted(q_slugs - ed_slugs):
        print("FAIL queue has %s with no editorial record" % s_)
        failed += 1
    print("parity: %d editorial, %d in queue, %d disagreed" % (len(ed_slugs), len(q_slugs), failed))
    return failed


def main():
    if "--path" in sys.argv:
        d = sys.argv[sys.argv.index("--path") + 1]
        recs = []
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            recs.append((os.path.basename(f), json.load(open(f, encoding="utf-8"))))
        failed = run(recs, d)
        return 0 if failed == 0 else 1
    ed = load_editorial()
    qq = load_queue()
    # 27 Dec, 21:40 (main's rule: zero has to be an error unless zero is the expected answer):
    # this checker reported "0 records, 0 failed" and exited 0 whenever it found nothing to read -
    # a renamed directory, a moved queue file, a bad glob. A clean result over an empty set is not
    # a clean result, and the only way to tell the difference is to refuse to call it one.
    if not ed:
        print("editorial: no records found - a check over nothing is not a pass", file=sys.stderr)
        return 2
    if not qq:
        print("data/trends/articles.json: no records found - a check over nothing is not a pass",
              file=sys.stderr)
        return 2
    if "--parity-only" in sys.argv:
        return 0 if parity(ed, qq) == 0 else 1
    e = run(ed, "editorial")
    q = run(qq, "data/trends/articles.json")
    if e is None and q is None:
        return 2
    # 27 Dec, 22:52: twice tonight a record was published and then vanished from the queue - the
    # builder wrote it, a `git checkout -- data/trends` reverted it, and `git add` staged the
    # reverted file. Both checks above passed the whole time, because each one only reads its own
    # set: a record missing from the queue is invisible to a check that reads the queue. The pair
    # has to agree, so the pair is what gets checked.
    p = parity(ed, qq)
    return 0 if (e or 0) == 0 and (q or 0) == 0 and p == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
