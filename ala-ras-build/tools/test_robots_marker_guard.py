#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""الحارس لازم يقول رقمين حقيقيين — مش «X/X» في كل الحالات.

2027-01-02 18:29: السطر كان بيطبع `_ok_src, _ok_src`، يعني المقام = البسط دايمًا، فالسطر
بيقول «كل حاجة تمام» ومستحيل يبان ناقص. الاختبار ده بيبني الحالة المتعمّدة (علامة + robots=index)
ويتأكد إن السطر بيطبع X/Y بـX<Y، وإن الحارس بيرجّع الاسم الصح.

Run: python3 ala-ras-build/tools/test_robots_marker_guard.py
"""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bseo", os.path.join(HERE, "build_seo.py"))
bseo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bseo)

SRC = "<!--trend-nosource-->"
DUP = "<!--trend-duplicate-->"
NI = '<meta name="robots" content="noindex,follow">'
IX = '<meta name="robots" content="index,follow">'


class P:
    def __init__(self, path, rel):
        self.path = path
        self.rel = rel


def page(tmp, name, body):
    p = os.path.join(tmp, name.replace("/", "_"))
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("<html><head>%s</head></html>" % body)
    return P(p, name)


def main():
    tmp = tempfile.mkdtemp()
    fails = []

    # الحالة السليمة: كل علامة معاها noindex
    clean = [
        page(tmp, "a/index.html", SRC + NI),
        page(tmp, "b/index.html", DUP + NI),
        page(tmp, "c/index.html", SRC + DUP + NI),
        page(tmp, "d/index.html", IX),          # مفيش علامة خالص - مش داخل الحساب
    ]
    g = bseo.marker_guard(clean)
    line = bseo.marker_guard_line(g)
    print("سليمة:", line)
    if (g["ok_src"], g["tot_src"], g["ok_dup"], g["tot_dup"]) != (2, 2, 2, 2):
        fails.append("الحالة السليمة: الأرقام غلط %r" % (g,))
    if g["bad_src"] or g["bad_dup"]:
        fails.append("الحالة السليمة: الحارس رفع صفحات سليمة كفاشلة")

    # الحالة المتعمّدة: علامة + index
    dirty = [
        page(tmp, "e/index.html", SRC + IX),
        page(tmp, "f/index.html", DUP + IX),
        page(tmp, "g/index.html", SRC + NI),
    ]
    g2 = bseo.marker_guard(dirty)
    line2 = bseo.marker_guard_line(g2)
    print("متعمّدة:", line2)
    if (g2["ok_src"], g2["tot_src"]) != (1, 2):
        fails.append("متعمّدة (بلا مصدر): المتوقع 1/2، طلع %d/%d" % (g2["ok_src"], g2["tot_src"]))
    if (g2["ok_dup"], g2["tot_dup"]) != (0, 1):
        fails.append("متعمّدة (مكرر): المتوقع 0/1، طلع %d/%d" % (g2["ok_dup"], g2["tot_dup"]))
    if "1/2" not in line2:
        fails.append("السطر مش بيبان فيه النقص: %r" % line2)
    if "بلا مصدر 2/2" in line2:
        fails.append("السطر بيقول 2/2 في حالة فيها صفحة فاشلة — العدّاد بيكدب")

    if fails:
        print("FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("ok — 2/2: الحالة السليمة X/X · المتعمّدة X/Y بـX<Y · الأسماء مرفوعة")
    return 0


if __name__ == "__main__":
    sys.exit(main())
