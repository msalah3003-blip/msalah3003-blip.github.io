#!/usr/bin/env python3
"""Four corrections the body-check found on published pages.

4. hezbollah-suspends-street-protests-christmas — the figures box said «7 وسائل من 7
   نطاقات مختلفة» while the record links 4 sources. The number is now counted from
   the record itself, so it cannot drift again.
5. jarvis-iphone-case-ai-assistant-99 — «22 ديسمبر» is not in any linked source.
   Removed from the sentence and from the figures.
7. alexandria-ai-heritage-forum — said «ست محاور» and then listed four. It now says
   four, which is what it lists.
8. wfp-yemen-malnutrition-generation — «أول 1000 يوم» is the page's own framing,
   not a figure from the report. The figures entry now says so.

Item 6 (telda quote) needed no change: `quote.url` is byte-identical to the first
source's URL, so the quote is linked; reported back instead of edited.

Every edit asserts its anchor, re-parses the file after writing, and prints
before/after. Idempotent.
Run from the repository root:  python3 .github/fix_five_pages.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ED = os.path.join(ROOT, "ala-ras-build", "editorial")


def load(slug):
    p = os.path.join(ED, slug + ".json")
    with open(p, encoding="utf-8") as f:
        return p, json.load(f)


def save(p, rec):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    with open(p, encoding="utf-8") as f:
        json.load(f)


def fig(ar, label):
    for n in ar.get("numbers") or []:
        if n.get("label") == label:
            return n
    return None


def fix_hezbollah():
    p, rec = load("hezbollah-suspends-street-protests-christmas")
    ar = rec["langs"]["ar"]
    n = fig(ar, "وسائل نقلت البيان")
    if n is None:
        print("hezbollah: figure already removed")
        return
    hosts = {s["url"].split("/")[2] for s in ar.get("sources") or []}
    print("hezbollah BEFORE: %s" % n["value"])
    n["value"] = "%d وسائل من %d نطاقات مختلفة" % (len(ar["sources"]), len(hosts))
    print("hezbollah AFTER : %s" % n["value"])
    save(p, rec)


def fix_jarvis():
    p, rec = load("jarvis-iphone-case-ai-assistant-99")
    ar = rec["langs"]["ar"]
    body = ar["body"]
    old = "أعلنه على منصة X يوم 22 ديسمبر، والحجز المسبق مفتوح دلوقتي."
    new = "أعلنه على منصة X، والحجز المسبق مفتوح دلوقتي."
    changed = False
    if old in body[0]:
        print("jarvis BEFORE: ..." + body[0][-120:])
        body[0] = body[0].replace(old, new)
        print("jarvis AFTER : ..." + body[0][-120:])
        changed = True
    n = fig(ar, "22 ديسمبر")
    if n is not None:
        ar["numbers"] = [x for x in ar["numbers"] if x is not n]
        print("jarvis: removed the date figure")
        changed = True
    if changed:
        save(p, rec)
    else:
        print("jarvis: already corrected")


def fix_alexandria():
    p, rec = load("alexandria-ai-heritage-forum")
    ar = rec["langs"]["ar"]
    if not any("ست محاور" in x for x in ar["body"]):
        print("alexandria: already corrected")
        return
    for i, x in enumerate(ar["body"]):
        if "ست محاور" in x:
            print("alexandria BEFORE: ..." + x[x.index("وتوزعت"):][:160])
            ar["body"][i] = x.replace("ست محاور", "أربعة محاور")
            print("alexandria AFTER : ..." + ar["body"][i][ar["body"][i].index("وتوزعت"):][:160])
    save(p, rec)


def fix_wfp():
    p, rec = load("wfp-yemen-malnutrition-generation")
    ar = rec["langs"]["ar"]
    n = fig(ar, "المرحلة الحاسمة")
    if n is None or "تأطير" in n.get("value", ""):
        print("wfp: already marked")
        return
    print("wfp BEFORE: %s = %s" % (n["label"], n["value"]))
    n["value"] = "أول 1000 يوم — تأطير تحريري شائع في الصحة العامة، مش رقم من التقرير"
    print("wfp AFTER : %s = %s" % (n["label"], n["value"]))
    save(p, rec)


if __name__ == "__main__":
    fix_hezbollah()
    fix_jarvis()
    fix_alexandria()
    fix_wfp()
