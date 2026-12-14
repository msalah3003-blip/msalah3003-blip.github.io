#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبارات الفاحص — حالات معروفة النتيجة. تتشغّل مع كل تعديل: python3 test_check.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check

# (النص، المتوقع لجملة الحساب بأي عملية، المتوقع للمعيار القديم × أو ÷)
CASES = [
    # ---- حالات صح ----
    ("المسافة 1.5 متر × 2 = 3 متر من الحائط.", True, True),
    ("الكثافة 0.92 × 1000 = 920 كجم في المتر المكعب.", True, True),
    ("الفرق 100 − 96.8 = 3.2 درجة مئوية عند 914 متر.", True, False),
    ("الدورة 90 دقيقة × 4 = 360 دقيقة، يعني 6 ساعات.", True, True),
    ("1,440 دقيقة ÷ 60 = 24 ساعة في اليوم.", True, True),
    ("2,500 ÷ 5 = 500 ريال لكل لتر.", True, True),
    ("1.8 مليار ÷ 18 = 100 مليون جنيه في السنة.", True, True),
    ("عند 25 درجة: 331 + 0.6 × 25 = 346 متر/ثانية.", True, True),
    ("الفرق بين 6 و5 على مقياس ريختر: 10 × 10 = 100 ضعف.", True, True),
    ("20% من 150 = 30 تلميذ.", False, False),  # نسبة من غير عملية (+ − × ÷) مش جملة حساب بالتعريف
    ("3.75 + 1.25 = 5 لتر.", True, False),
    ("1 ÷ 0.9167 = 1.09", True, True),
    ("445 × 9.46 = 4210", True, True),
    ("9.46 × 10 = 94.6", True, True),
    ("الكثافة 1 ÷ 0.9167 = 1.09 جرام/سم٣ والنتيجة النهائية 0.30.", True, True),
    ("١ ÷ ٠٫٩١٦٧ = ١٫٠٩", True, True),
    # ---- حالات غلط ----
    ("المسافة 1.5 متر من الحائط.", False, False),
    ("النسبة 0.92 من الكثافة الطبيعية.", False, False),
    ("المقال ده بيتكلم عن الحساب والرياضيات بشكل عام.", False, False),
    ("سنة 2026 فيها 365 يوم.", False, False),
    ("الرقم 10 والرقم 20 والرقم 30.", False, False),
    ("", False, False),
]

# ---- اختبارات استخراج النص (عدّاد الكلمات) ----
HTML_CASES = [
    ('<html><body><article><p>واحد اثنان ثلاثة أربعة خمسة</p></article></body></html>', 5),
    # النطاق بيسقط على body لما <article> و<main> أقصر من 500 حرف: 5 كلمات
    ('<html><body><article><p>مقال</p></article><main><p>محتوى رئيسي بعد المقال</p></main></body></html>', 5),
    ('<html><body><div><p>قبل</p><p class="related">ده مش محتوى</p><p>بعد المحتوى</p></div></body></html>', 3),
    # المحتوى بعد class="share" لازم يتحسب (ده الباج الأصلي): "قبل" + "بعد" = 2
    ('<html><body><div><p>قبل</p><div class="share">مش محتوى</div><p>بعد</p></div></body></html>', 2),
    ('<html><body><table><tr><td>خانة واحدة</td><td>خانة تانية</td></tr></table></body></html>', 4),
    # الأرقام العشرية مش كلمات (العدّ بالحروف): "الكثافة" "والمسافة" "متر" = 3
    ('<html><body><article><p>الكثافة 0.92 والمسافة 1.5 متر</p></article></body></html>', 3),
]

def test_extract():
    import re as _re
    bad = 0
    for html, exp in HTML_CASES:
        d = check.Doc(); d.feed(check.scope_html(html)); d.close()
        got = check.words_of(_re.sub(r"\s+", " ", " ".join(d.text)).strip())
        if got != exp:
            bad += 1
            print("FAIL html: %r -> %d (متوقع %d)" % (html[:60], got, exp))
    return bad

# ---- اختبار حلقة السايت ماب: الاكتشاف من الموقع مش من السايت ماب ----
def test_discovery():
    """موقع فيه 30 صفحة، السايت ماب فيه 3 بس: لازم الفاحص يشوف الـ30."""
    root = "https://example.test"
    pages = {root + "/": ["%s/p%d.html" % (root, i) for i in range(1, 31)]}
    for i in range(1, 31):
        pages["%s/p%d.html" % (root, i)] = ["%s/" % root]
    orig = check.fetch
    def fake(url, ua=None, timeout=25, follow=True):
        return {"url": url, "status": 200 if url in pages else 404, "final_url": url, "headers": {},
                "body": "<html><body><article><p>نص</p>%s</article></body></html>" % "".join(
                    '<a href="%s">x</a>' % l for l in pages.get(url, [])), "chain": [], "error": ""}
    check.fetch = fake
    try:
        got = check.crawl_discover(root, limit=80, depth=2)
    finally:
        check.fetch = orig
    sm = ["%s/p%d.html" % (root, i) for i in range(1, 4)]
    universe = list(dict.fromkeys(got + sm))
    ok = len(universe) >= 30
    if not ok:
        print("FAIL discovery: شاف %d من 30 (السايت ماب فيه 3)" % len(universe))
    return 0 if ok else 1

def main():
    bad = 0
    for text, any_exp, leg_exp in CASES:
        a, l = check.calc_any(text), check.calc_legacy(text)
        ok = (a == any_exp) and (l == leg_exp)
        if not ok:
            bad += 1
            print("FAIL: %r -> any=%s (متوقع %s) legacy=%s (متوقع %s)" % (text, a, any_exp, l, leg_exp))
    # حالات وحدات العدّ
    checks = [
        (check.etld1("www.example.co.uk"), "example.co.uk"),
        (check.etld1("news.bbc.co.uk"), "bbc.co.uk"),
        (check.etld1("commons.wikimedia.org"), "wikimedia.org"),
        (check.words_of("مرحبا بالعالم"), 2),
        (check.words_of("hello world"), 2),
        (check.words_of("こんにちは"), 5),
    ]
    for got, exp in checks:
        if got != exp:
            bad += 1
            print("FAIL: %r -> %r (متوقع %r)" % ("case", got, exp))
    total = len(CASES) + len(checks)
    bad += test_extract()
    bad += test_discovery()
    total += len(HTML_CASES) + 1
    print("%d/%d حالة صح" % (total - bad, total))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())

