#!/usr/bin/env python3
"""One explicit line on data.html: the body-check figure must not read stronger
than it is.

`gate_figs()` prints "متن مفحوص" as a bare number, and the quote figure counts
five translated quotes among the verified ones. A reader (or an advertiser) can
take 51 as "every quote was checked word for word". The note under the figures
now says, from the same audit file, how many body checks were compared fully,
how many only partly, how many not at all, and how many of the verified quotes
are translations.

Idempotent: it replaces the whole `gate_note()` function body, and does nothing
if the new sentence is already there.
Run from the repository root:  python3 .github/gate_note_line.py
"""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")

NEW = '''def gate_note():
    a = _audit_json(os.path.join("audit", "latest.json")) or {}
    n = a.get("pages")
    q = _audit_json("quote-audit.json") or []
    bs = [r for r in q if r.get("kind") == "body"]
    b_ok = len([r for r in bs if r.get("status") in ("body_clean", "body_clean_stored")])
    b_part = len([r for r in bs if r.get("status") == "body_partial"])
    b_un = len([r for r in bs if r.get("status") == "body_unchecked"])
    tr = len([r for r in q if r.get("status") == "translated_skip"])
    return ('الفحص بيشتغل مع كل بناء، ونتيجته بتتنشر هنا: %s صفحة في آخر فحص يومي. '
            'لو الأرقام دي اختفت، يبقى الفحص ما اشتغلش — مش إن كل حاجة تمام. '
            'وفي فحص المتن: %d فحص، منهم %d اتقابل بالكامل و%d جزئي و%d لسه من غير فحص — '
            'فالرقم فوق بيقول اللي اتقارن، مش إن كل حاجة اتقابلت. '
            'والاقتباس «متحقّق» بيضم %d اقتباس مترجم، اتحقّق من معناه مش من لفظه.'
            % (n if n else '—', len(bs), b_ok, b_part, b_un, tr))


'''


def main():
    with open(RD, encoding="utf-8") as f:
        src = f.read()
    if "فحص المتن" in src:
        print("render_design.py: the line is already there")
        return
    m = re.search(r"^def gate_note\(\):\n(?:.*\n)*?(?=^def )", src, re.M)
    assert m, "gate_note() not found in render_design.py"
    old = m.group(0)
    assert "gate_note" in old and "audit" in old, "unexpected gate_note body"
    src = src[:m.start()] + NEW + src[m.end():]
    with open(RD, "w", encoding="utf-8") as f:
        f.write(src)
    print("render_design.py: gate_note() now states the body-check split")


if __name__ == "__main__":
    main()
