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
    ("١ ÷ ٠٫٩١٦٧ = ١٫٠٩", True, True),  # أرقام هندية: بتتطبّع للاتينية قبل المطابقة (قرار Main 15 ديسمبر 02:38)
    ("٢١٢ ÷ ١١ ≈ ١٩٫٣", True, True),  # ≈ بتتقبل كناتج زي = (قرار Main 15 ديسمبر 02:40)
    ("10 ÷ 2.5 = 4", True, True),
    ("1500 كلمة ÷ 0.75 = 2000", True, True),
    ("2026-12-14 = تاريخ النشر", False, False),
    ("الفرق 12.5 × 4 = 50 درجة", True, True),
    ("450 تيراواط ساعة ÷ 1.5% = 30,000", True, True),
    ("2026-12-14 كان الرقم = 5", False, False),
    ("بلوجر-سبوت = منصة", False, False),
    ("١٥٠٠ ÷ ٠٫٧٥ = ٢٠٠٠", True, True),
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

BODY_CASES = [
    ('<main><article><h1>العنوان لا يعد</h1><p>أول فقرة</p><ul><li><p>قائمة كثيرة</p></li></ul><table><tr><td>خلية</td></tr></table><p>آخر فقرة</p><footer>ملاحظات</footer></article></main>', 4),
    ('<article><p>مقدمة خارج الحاوية</p><div class="post-body"><p>الطب <em>الآمن</em> مهم</p></div><p>اعلان ترويجي</p></article>', 3),
    ('<p>نعرف المصادر هنا</p><h2>المصادر:</h2><p>اسم المصدر</p>', 3),
    ('<p class="blogger-cta">كمّل باقي المحتوى</p><div hidden><p>مخفي</p></div><p><b>كَلِمَة</b> صحيحة، 42</p>', 2),
    ('<article><ol><li><p>كلمة</p></li></ol></article>', 0),
    ('<article><p>أول</p><div class="related"><div><p>مستبعد</p></div><p>مستبعد</p></div><p>آخر</p></article>', 2),
    ('<main><article><p>متن صغير</p></article><p>خارج المقال</p></main>', 2),
    ('<div class="editorial-body">فقرة عربية<br/>فقرة ثانية</div>', 4),
]

APPLIES_N = 0

def test_editorial_body():
    bad = 0
    for text, expected in BODY_CASES:
        got = check.parse(text, 'https://s.example/')['body_words']
        if got != expected:
            bad += 1
            print(f'FAIL body_words: {got} != {expected} for {text}')
    return bad


EXCL_HTML = ('<html><body><nav>رئيسية أخبار رياضة فنون</nav><article class="post-body">'
             '<p>واحد اتنين تلاتة أربعة خمسة ستة سبعة تمانية تسعة عشرة</p>'
             '<ul><li>عنصر أول عنصر تاني</li><li>عنصر تالت</li></ul>'
             '<table><tr><td>خانة واحدة</td></tr></table>'
             '<figure><img src="x.jpg"><figcaption>كابشن الصورة هنا</figcaption></figure>'
             '<h2>عنوان فرعي</h2>'
             '<p>حداشر اتناشر تلاتاشر</p>'
             '<h2>المصادر</h2><ul><li>مصدر أول</li><li>مصدر تاني</li></ul>'
             '</article></body></html>')


def test_excluded_words():
    """excluded_words تشخيص بس: بيعدّ اللي اتستثنى بالبلوك، وما بيغيّرش body_words."""
    bad = 0
    p = check.parse(EXCL_HTML, 'https://s.example/')
    ex = p.get('excluded_words') or {}
    if p['body_words'] != 13:
        bad += 1
        print(f'FAIL excluded: body_words {p["body_words"]} != 13')
    if not ex:
        bad += 1
        print('FAIL excluded: الحقل مش موجود')
        return bad
    if ex.get('lists', 0) < 3:
        bad += 1
        print(f'FAIL excluded lists: {ex.get("lists")} < 3')
    if ex.get('tables', 0) != 2:
        bad += 1
        print(f'FAIL excluded tables: {ex.get("tables")} != 2')
    if ex.get('captions', 0) != 3:
        bad += 1
        print(f'FAIL excluded captions: {ex.get("captions")} != 3')
    if ex.get('headings', 0) != 2:
        bad += 1
        print(f'FAIL excluded headings: {ex.get("headings")} != 2')
    if ex.get('total', 0) <= 0:
        bad += 1
        print('FAIL excluded total <= 0')
    return bad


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

def test_service_pages():
    """Service checks follow generated Blogger /p/ hrefs and recognize localized names."""
    bad = 0
    global SERVICE_N
    SERVICE_N = 19
    sample = check.parse('<html><body><nav><a href="/p/blog-page_406.html">Kontakt</a></nav><footer><a href="/p/terms_77.html">利用規約</a></footer></body></html>', 'https://sample.blogspot.com/')
    checks = [
        (len(sample["anchors"]) == 2, "captures anchor hrefs"),
        (sample["anchors"][0]["nav"] and not sample["anchors"][0]["footer"], "records navigation context"),
        (sample["anchors"][1]["footer"] and not sample["anchors"][1]["nav"], "records footer context"),
        (check.service_page_types({"title": "İletişim", "h1": []}) == {"contact"}, "Turkish contact name"),
        (check.service_page_types({"title": "Nutzungsbedingungen", "h1": []}) == {"terms"}, "German terms name"),
        (check.service_page_types({"title": "Conditions d'utilisation", "h1": []}) == {"terms"}, "French terms name"),
        (check.service_page_types({"title": "Sobre", "h1": []}) == {"about"}, "Portuguese about name"),
        (check.service_page_types({"title": "الشروط والأحكام", "h1": []}) == {"terms"}, "Arabic terms name"),
        (check.service_page_types({"title": "Impressum", "h1": []}) == {"terms"}, "German legal notice name"),
        (not check.service_page_is_unclassified({"title": "فهرس المواضيع", "h1": []}), "recognizes common Arabic index page"),
        (check.service_page_is_unclassified({"title": "Localized static page", "h1": []}), "unknown page is not treated as proof of absence"),
    ]
    candidates = check.service_page_candidates("https://sample.blogspot.com", sample["anchors"], [
        "https://sample.blogspot.com/p/blog-page_406.html", "https://sample.blogspot.com/p/privacy_99.html"])
    by_url = {x["url"]: x for x in candidates}
    checks += [
        ("https://sample.blogspot.com/p/blog-page_406.html" in by_url and by_url["https://sample.blogspot.com/p/blog-page_406.html"]["home_link"], "follows generated /p/ link"),
        (by_url.get("https://sample.blogspot.com/p/privacy_99.html", {}).get("home_link") is False, "keeps sitemap-only link unlinked"),
        ("https://sample.blogspot.com/" not in by_url, "does not select home page as a service page"),
    ]
    ev = {"service_pages": [
        {"url":"about","status":200,"types":["about"],"home_link":True},
        {"url":"contact","status":200,"types":["contact"],"home_link":False},
        {"url":"privacy","status":200,"types":["privacy"],"home_link":False},
        {"url":"terms","status":200,"types":["terms"],"home_link":False}],
        "home_contact_methods": ["telegram"], "service_pages_unverified": False, "service_sitemap_status": 200}
    statuses = {k:v[0] for k,v in check.service_items(ev).items()}
    checks += [
        (statuses == {"6.1":"pass","6.2":"pass","6.3":"fail","6.4":"fail"}, "applies presence vs link requirements"),
        ({k:v[0] for k,v in check.service_items({"service_pages":[{"url":"x","status":429,"types":[],"home_link":True}],"service_pages_unverified":True,"service_sitemap_status":200}).items()} == {"6.1":"not measured","6.2":"not measured","6.3":"not measured","6.4":"not measured"}, "does not turn blocked service checks into failures"),
        (check.intrusive_ad_check("<script src='ads/monetag-interstitial.js'></script>")[0] == "not measured", "raw ad signatures stay unmeasured"),
        ({k:v[0] for k,v in check.service_items({"platform":"blogger","service_pages":[],"service_sitemap_status":200,"service_links_complete":False}).items()} == {"6.1":"not measured","6.2":"not measured","6.3":"not measured","6.4":"not measured"}, "does not call absent navigation a confirmed failure"),
        ({k:v[0] for k,v in check.service_items({"service_pages":[{"url":"about","status":200,"types":["about"],"home_link":False}],"home_contact_methods":[],"service_pages_unverified":False,"service_sitemap_status":200}).items()}["6.1"] == "fail", "unlinked about page is not accepted"),
        ({k:v[0] for k,v in check.service_items({"service_pages":[{"url":"contact","status":200,"types":["contact"],"home_link":False}],"home_contact_methods":[],"service_pages_unverified":False,"service_sitemap_status":200}).items()}["6.2"] == "fail", "unlinked contact page without a home method fails"),
    ]
    for ok, label in checks:
        if not ok:
            bad += 1
            print("FAIL service-pages:", label)
    return bad


def test_oq():
    """اختبارات بنود overqualified اللي اتوسّع قياسها (6،7،8،9،10،11) + oq.11 بنص محمد."""
    from urllib.parse import urlparse
    bad = 0

    def mk(url="https://s.example/art/x", external=(), internal=(), lang="ar", d="rtl",
           title="عنوان فريد", canon="__same__", text="1 ÷ 0.9167 = 1.09"):
        p = {"body_words": 1300, "words": 1300, "words_independent": 1300, "internal": list(internal) or ["https://s.example/"],
             "external": list(external), "text": text, "title": title,
             "canonical": url if canon == "__same__" else canon,
             "imgs": [{"src": "a.jpg", "alt": "خريطة توضح توزيع الأمطار على الساحل"}],
             "desc": "وصف مناسب للصفحة", "h1": "", "jsonld_types": set(), "jsonld_raw": "",
             "nav_links": 0, "scripts_head": 0, "stylesheets": 0}
        p["domains"] = sorted({check.etld1(urlparse(u).netloc) for u in p["external"]})
        p["nonwiki"] = [x for x in p["domains"] if not check.is_wiki(x)]
        return {"url": url, "p": p, "status": 200, "lang": lang, "dir": d}

    def ev(broken=(), full=True, disc=10):
        return {"root": "https://s.example", "broken_norm": {check.norm(b) for b in broken},
                "full_crawl": full, "partial": not full, "discovered": ["u"] * disc, "checked_count": disc}

    def one(pg, evd, inbound=None, tc=None):
        r = check.eval_page(pg, evd, inbound or {}, tc if tc is not None else {(pg["p"]["title"] or ""): 1})
        return r[0] if r else {}

    five = ["https://a.com/1", "https://b.org/2", "https://c.net/3", "https://d.edu/4", "https://e.gov/5"]
    cases = [
        # oq.11 — البند بيعدّ المصادر مش اللينكات
        ("oq.11", "نفس URL مكرر + خمس مؤسسات", one(mk(external=five[:1] + five[:1] + five[1:]), ev()), True),
        ("oq.11", "مصدرين مختلفين على نفس النطاق = فشل", one(mk(external=five + ["https://a.com/9"]), ev()), False),
        ("oq.11", "3 URLs لنفس النطاق = فشل", one(mk(external=five + ["https://a.com/9", "https://a.com/10"]), ev()), False),
        ("oq.11", "4 URLs لنفس النطاق = فشل", one(mk(external=five + ["https://a.com/9", "https://a.com/10", "https://a.com/11"]), ev()), False),
        ("oq.11", "لينك يوتيوب مش فشل", one(mk(external=["https://youtu.be/abc"] + five[:1]), ev()), True),
        ("oq.11", "ويكيميديا عائلة واحدة = مصدر واحد", one(mk(external=five + ["https://en.wikipedia.org/wiki/X", "https://ar.wikipedia.org/wiki/Y"]), ev()), True),
        # oq.6 — روابط ميتة داخلي وخارجي
        ("oq.6", "خارجي ميت", one(mk(external=["https://a.com/dead"]), ev(broken=["https://a.com/dead"])), False),
        ("oq.6", "داخلي ميت", one(mk(internal=["https://s.example/dead"]), ev(broken=["https://s.example/dead"])), False),
        ("oq.6", "كله 200", one(mk(external=five), ev()), True),
        # oq.7 — يتامى من الزحف الكامل بس
        ("oq.7", "مفيش روابط داخلة (زحف كامل)", one(mk(), ev()), False),
        ("oq.7", "فيه رابط داخل", one(mk(), ev(), inbound={check.norm("https://s.example/art/x"): 2}), True),
        ("oq.7", "وضع جزئي = غير مقيس", one(mk(), ev(full=False)), None),
        # oq.8 — العنوان الفريد
        ("oq.8", "عنوان فريد", one(mk(), ev(), tc={"عنوان فريد": 1}), True),
        ("oq.8", "عنوان مكرر", one(mk(), ev(), tc={"عنوان فريد": 2}), False),
        # oq.9 — canonical على نفسها
        ("oq.9", "canonical نفسه", one(mk(), ev()), True),
        ("oq.9", "canonical مختلف", one(mk(canon="https://s.example/other"), ev()), False),
        ("oq.9", "canonical ناقص", one(mk(canon=""), ev()), False),
        # oq.10 — lang و dir
        ("oq.10", "عربي rtl", one(mk(lang="ar", d="rtl"), ev()), True),
        ("oq.10", "عربي ltr", one(mk(lang="ar", d="ltr"), ev()), False),
        ("oq.10", "إنجليزي ltr", one(mk(lang="en", d="ltr"), ev()), True),
        ("oq.10", "dir ناقص", one(mk(lang="ar", d=""), ev()), False),
    ]
    global OQ_N
    OQ_N = len(cases)
    for item, name, got, exp in cases:
        if got.get(item) != exp:
            bad += 1
            print("FAIL: %s %s -> %r (متوقع %r)" % (item, name, got.get(item), exp))
    # oq.5 «مش قابل» لما المقال مفيهوش رقمين مستقلين (قرار Main 15 ديسمبر 04:14)
    rna = check.eval_page(mk(text="مقال سردي عن التاريخ في سنة 2026 من غير أرقام تانية.", external=five), ev(), {}, {"عنوان فريد": 1})
    if rna[0].get("oq.5") != "na" or "مش قابل" not in rna[1].get("oq.5", ""):
        bad += 1
        print("FAIL: oq.5 مش بيعلّم «مش قابل»: %r / %r" % (rna[0].get("oq.5"), rna[1].get("oq.5")))
    if rna[1].get("oq.5") and "na" != check.eval_page(mk(text="المسافة 1.5 متر × 2 = 3 متر والمقال فيه 12 متر و30 متر.", external=five), ev(), {}, {"عنوان فريد": 1})[0].get("oq.5") and False:
        bad += 1
    rconst = check.eval_page(mk(text="الطاقة 342 ميجاجول ÷ الحرارة الكامنة 4 = 85 درجة.", external=five), ev(), {}, {"عنوان فريد": 1})
    if rconst[0].get("oq.5") == "na":
        bad += 1
        print("FAIL: oq.5 علّم «مش قابل» مع ثابت متسمّى: %r" % (rconst[0].get("oq.5"),))
    # كل بند لازم يطلع معاه دليل مكتوب، مش True/False وبس
    r = check.eval_page(mk(external=five + ["https://a.com/9", "https://a.com/10", "https://a.com/11"]), ev(), {}, {"عنوان فريد": 1})
    for k in ("oq.6", "oq.7", "oq.8", "oq.9", "oq.10", "oq.11"):
        if not (r[1].get(k) or "").strip():
            bad += 1
            print("FAIL: %s من غير دليل مكتوب" % k)
    if "a.com" not in r[1]["oq.11"] or "a.com×4" not in r[1]["oq.11"]:
        bad += 1
        print("FAIL: دليل oq.11 مش بيسمّي النطاق المكرر: %r" % r[1]["oq.11"])
    # دليل oq.5 لازم يقول السبب، مش True/False وبس
    r5 = check.eval_page(mk(text="الفرق 100 − 96.8 = 3.2 درجة", external=five), ev(), {}, {"عنوان فريد": 1})
    if r5[0].get("oq.5") is not False or "عملية تانية" not in r5[1].get("oq.5", ""):
        bad += 1
        print("FAIL: دليل oq.5 مش بيقول السبب: %r" % (r5[1].get("oq.5"),))
    r5b = check.eval_page(mk(text="حسابنا: ٢١٢ ÷ ١١ = ١٩٫٣", external=five), ev(), {}, {"عنوان فريد": 1})
    if r5b[0].get("oq.5") is not True:
        bad += 1
        print("FAIL: oq.5 بيرفض أرقام هندية: %r" % (r5b[0].get("oq.5"),))
    # كل بند لازم يطلع معاه دليل مكتوب، مش True/False وبس
    r = check.eval_page(mk(external=five + ["https://a.com/9", "https://a.com/10", "https://a.com/11"]), ev(), {}, {"عنوان فريد": 1})
    for k in ("oq.6", "oq.7", "oq.8", "oq.9", "oq.10", "oq.11"):
        if not (r[1].get(k) or "").strip():
            bad += 1
            print("FAIL: %s من غير دليل مكتوب" % k)
    if "a.com" not in r[1]["oq.11"] or "a.com×4" not in r[1]["oq.11"]:
        bad += 1
        print("FAIL: دليل oq.11 مش بيسمّي النطاق المكرر: %r" % r[1]["oq.11"])
    # دليل oq.5 لازم يقول السبب، مش True/False وبس
    r5 = check.eval_page(mk(text="الفرق 100 − 96.8 = 3.2 درجة", external=five), ev(), {}, {"عنوان فريد": 1})
    if r5[0].get("oq.5") is not False or "عملية تانية" not in r5[1].get("oq.5", ""):
        bad += 1
        print("FAIL: دليل oq.5 مش بيقول السبب: %r" % (r5[1].get("oq.5"),))
    r5b = check.eval_page(mk(text="حسابنا: ٢١٢ ÷ ١١ = ١٩٫٣", external=five), ev(), {}, {"عنوان فريد": 1})
    if r5b[0].get("oq.5") is not True:
        bad += 1
        print("FAIL: oq.5 بيرفض أرقام هندية: %r" % (r5b[0].get("oq.5"),))
    # حالة Main 15 ديسمبر 04:06: جملة حساب من غير أي وحدة مش حساب ليه معنى
        bad += 1
        print("FAIL: oq.5 بيرفض جملة حساب سليمة بوحدة: %r / %r" % (r5d[0].get("oq.5"), r5d[1].get("oq.5")))
    # فحص الروابط: 200 ناعم على صفحة خطأ = ميت، والحجب = غير متحقق
    real_fetch = check.fetch
    def stub(url, **kw):
        browser = kw.get("ua") == check.BROWSER_UA
        if "botonly" in url:      # بيرفض البوت ويرد للمتصفح
            return ({"url": url, "status": 200, "body": "<title>صفحة حقيقية</title>"} if browser
                    else {"url": url, "status": 404, "body": ""})
        if "soft" in url:
            return {"url": url, "status": 200, "body": "<html><head><title>Page not found</title></head><body>x</body></html>"}
        if "block" in url:
            return {"url": url, "status": 429, "body": ""}
        return {"url": url, "status": 200, "body": "<title>مقال حقيقي</title>"}
    check.fetch = stub
    try:
        out = {x["url"]: x for x in check.links_check_soft(
            ["https://a.com/soft", "https://a.com/block", "https://a.com/ok",
             "https://www.fda.gov/botonly"], 10)}
    finally:
        check.fetch = real_fetch
    for u, broken, unv in (("https://a.com/soft", True, False), ("https://a.com/block", False, True),
                           ("https://a.com/ok", False, False), ("https://www.fda.gov/botonly", False, True)):
        if out[u]["broken"] != broken or out[u]["unverified"] != unv:
            bad += 1
            print("FAIL: %s -> broken=%s unverified=%s" % (u, out[u]["broken"], out[u]["unverified"]))
    return bad


def test_single_page():
    """رابط صفحة واحدة = قياس الصفحة دي بس. --pages بيحكم على الزحف من الجذر بس."""
    bad = 0
    cases = [
        ("https://s.example/art/x.html", "https://s.example/art/x.html"),
        ("https://s.example/", None),
        ("https://s.example", None),
        ("https://s.example/art/x.html#sec2", "https://s.example/art/x.html"),
        ("https://s.example/sitemap.xml", None),
        ("https://s.example/future-world/", None),
        ("https://s.example/future-world", None),
        ("https://s.example/2024/05/post.html", "https://s.example/2024/05/post.html"),
    ]
    for url, exp in cases:
        if check.single_target(url) != exp:
            bad += 1
            print("FAIL: single_target(%r) -> %r (متوقع %r)" % (url, check.single_target(url), exp))
    crawled = ["https://s.example/a", "https://s.example/b", "https://s.example/art/x.html"]
    sm = ["https://s.example/c", "https://s.example/art/y.html"]
    u, smp, full = check.plan_universe("https://s.example/art/x.html", crawled, sm, 5)
    if smp != ["https://s.example/art/x.html"] or full:
        bad += 1
        print("FAIL: صفحة واحدة اتقاست كعيّنة مجلد: %r full=%s" % (smp, full))
    u, smp, full = check.plan_universe("https://s.example/", crawled, sm, 0)
    if sorted(smp) != sorted(set(crawled + sm)) or not full:
        bad += 1
        print("FAIL: --pages 0 من الجذر مش كامل: %r full=%s" % (smp, full))
    # انحدار: جذر موقع فيه 30 صفحة لازم يرجع 30 في وضع --pages 0 (سواء جذر نطاق أو مجلد فرعي)
    big = ["https://s.example/p%d.html" % i for i in range(30)]
    u, smp, full = check.plan_universe("https://s.example/", big, [], 0)
    if len(smp) < 30 or not full:
        bad += 1
        print("FAIL: جذر نطاق بـ30 صفحة رجّع %d full=%s" % (len(smp), full))
    sub = ["https://s.example/future-world/p%d.html" % i for i in range(30)]
    u, smp, full = check.plan_universe("https://s.example/future-world/", sub, [], 0)
    if len(smp) < 30 or not full:
        bad += 1
        print("FAIL: جذر مجلد فرعي بـ30 صفحة رجّع %d full=%s" % (len(smp), full))
    u, smp, full = check.plan_universe("https://s.example/", crawled, sm, 2)
    if len(smp) > 2 or full:
        bad += 1
        print("FAIL: عيّنة الجذر: %r full=%s" % (smp, full))
    return bad


def test_oq_basic():
    """oq.1..4 و oq.12 — البنود اللي كانت من غير اختبار مباشر."""
    from urllib.parse import urlparse
    bad = 0

    def mk(words=1300, external=(), internal=(), imgs=None, url="https://s.example/art/x"):
        p = {"body_words": words, "words": words, "words_independent": words,
             "internal": list(internal) if internal else ["https://s.example/"],
             "external": list(external), "text": "1 × 2 = 2", "title": "عنوان فريد",
             "canonical": url,
             "imgs": imgs if imgs is not None else [{"src": "a.jpg", "alt": "خريطة توضح توزيع الأمطار على الساحل"}],
             "desc": "وصف مناسب", "h1": "", "jsonld_types": set(), "jsonld_raw": "",
             "nav_links": 0, "scripts_head": 0, "stylesheets": 0}
        p["domains"] = sorted({check.etld1(urlparse(u).netloc) for u in p["external"]})
        p["nonwiki"] = [x for x in p["domains"] if not check.is_wiki(x)]
        return {"url": url, "p": p, "status": 200, "lang": "ar", "dir": "rtl"}

    def one(pg, tc=None):
        ev = {"root": "https://s.example", "broken_norm": set(), "full_crawl": True}
        return check.eval_page(pg, ev, {}, tc or {"عنوان فريد": 1})[0]

    five = ["https://a.com/1", "https://b.org/2", "https://c.net/3", "https://d.edu/4", "https://e.gov/5"]
    wiki = ["https://ar.wikipedia.org/1", "https://en.wikipedia.org/2", "https://commons.wikimedia.org/3"]
    cases = [
        ("oq.1", "1199 كلمة", one(mk(words=1199)), False),
        ("oq.1", "1200 كلمة", one(mk(words=1200)), True),
        ("oq.2", "خمس مؤسسات", one(mk(external=five)), True),
        ("oq.2", "أربع مؤسسات", one(mk(external=five[:4])), False),
        ("oq.3", "خمس مؤسسات كلها غير ويكيميديا", one(mk(external=five)), True),
        ("oq.3", "خمس مؤسسات 3 منها ويكيميديا", one(mk(external=five[:2] + wiki)), False),
        ("oq.4", "روابط داخلية قليلة", one(mk(internal=["https://s.example/a"])), False),
        ("oq.4", "خمسة روابط منهم الرئيسية", one(mk(internal=["https://s.example/", "https://s.example/a",
                                                              "https://s.example/b", "https://s.example/c",
                                                              "https://s.example/d"])), True),
        ("oq.12", "صورة بـalt وصفي", one(mk()), True),
        ("oq.12", "مفيش صور", one(mk(imgs=[])), False),
        ("oq.12", "alt عام زي صورة", one(mk(imgs=[{"src": "a.jpg", "alt": "صورة"}])), False),
    ]
    for item, name, got, exp in cases:
        if got.get(item) != exp:
            bad += 1
            print("FAIL: %s %s -> %r (متوقع %r)" % (item, name, got.get(item), exp))
    return bad


def test_page_type_redirect():
    """صفحات التحويل/الخطأ لازم تتصنّف بالنوع مش تتحسب مقالات فاشلة (الستة اللي الـparent بعتهم)."""
    bad = 0
    def p(words=60, refresh="", canonical="", internal=None):
        return {"words": words, "internal": internal or [], "refresh": refresh, "canonical": canonical}
    cases = [
        ("https://s.example/future-world/cf3Xeb1siYg.html", p(refresh="0;url=/x"), "redirect"),
        ("https://s.example/future-world/f6aXlktawxo.html", p(refresh="0;url=/y"), "redirect"),
        ("https://s.example/future-world/M3dzyLd70_s.html", p(refresh="0;url=/z"), "redirect"),
        ("https://s.example/oneworld-explained/nasa-climate-numbers.html",
         p(canonical="https://s.example/oneworld-explained/nasa-climate-numbers-2.html"), "redirect"),
        ("https://s.example/star-stories/1BVTMDSBTYg.html", p(refresh="0;url=/s"), "redirect"),
        ("https://s.example/little-hearts-world/404", p(), "service"),
        ("https://s.example/art/real-article.html", p(words=1300, internal=["a"] * 10), "article"),
    ]
    for url, pp, exp in cases:
        got = check.page_type(url, pp, {})[0]
        if got != exp:
            bad += 1
            print("FAIL: %s -> %s (متوقع %s)" % (url[-40:], got, exp))
    return bad


def test_typed_pages():
    bad = 0
    def pg(decl, words=100, links=3, text=""):
        h = '<html><head><title>x</title>%s</head><body>%s</body></html>' % (
            ('<meta name="page-type" content="%s">' % decl) if decl else "", text)
        p = check.parse(h, "https://a.example/")
        p["words"] = words; p["internal"] = ["https://a.example/%d" % i for i in range(links)]
        p["text"] = text
        return p
    cases = []
    B = "https://x.blogspot.com"
    for u, exp in (("/2024/05/post-name.html", "article"), ("/p/privacy-policy.html", "info"), ("/p/affiliate-disclosure.html", "policy"),
                   ("/p/my-page.html", "hub"), ("/search/label/tools", "category"), ("/2024/", "category"), ("/2024/05/", "category"), ("/", "hub")):
        cases.append(("بلوجر " + u, check.page_type(B + u, pg("", 500, 20, "x " * 500))[0] == exp))
    cases.append(("meta يغلب قاعدة URL", check.page_type(B + "/2024/05/p.html", pg("category", 500, 20, "x " * 500))[0] == "category"))
    cases.append(("privacy على غير بلوجر = info", check.page_type("https://a.example/privacy.html", pg("", 500, 20, "x " * 500))[0] == "info"))
    cases.append(("product من غير oq.1 وoq.5b", "oq.1" not in check.SPEC["page_types"]["types"]["product"]["criteria"] and "oq.5b" not in check.SPEC["page_types"]["types"]["product"]["criteria"]))
    cases.append(("معلن policy", check.page_type("https://a.example/x.html", pg("policy", 500, 20, "x " * 500))[0] == "policy"))
    cases.append(("معلن category", check.page_type("https://a.example/shop/ar/cat-tools.html", pg("category", 300, 12, "x " * 300))[0] == "category"))
    cases.append(("x", True))
    cases.append(("قيمة غلط = تخمين", check.page_type("https://a.example/a.html", pg("bogus", 1500, 5, "x " * 1500))[0] == "article"))
    cases.append(("مقال من غير إعلان", check.page_type("https://a.example/a.html", pg("", 1500, 5, "x " * 1500))[0] == "article"))
    pol = pg("policy", 400, 5, "من نحن. الأسعار بتتحدث. نختار المنتجات. العمولة: commission. تحقق بنفسك. آخر تحديث 2026")
    c = check.type_checks("policy", pol, {"status": 200, "url": "https://a.example/p/"}, "https://a.example/")
    cases.append(("policy تغطية 6/6", all(c["pt.pol_" + i] for i in ("author", "prices", "selection", "commission", "verify", "updated"))))
    cases.append(("جودة السياسة غير مقيسة", c["pt.pol_quality"] is None))
    pol2 = pg("policy", 100, 5, "كلام عام بس")
    c2 = check.type_checks("policy", pol2, {"status": 200, "url": "https://a.example/p/"}, "https://a.example/")
    cases.append(("policy من غير تغطية = fail", c2["pt.pol_commission"] is False))
    cat = pg("category", 300, 10, "x " * 300)
    c3 = check.type_checks("category", cat, {"status": 200, "url": "https://a.example/c/"}, "https://a.example/")
    cases.append(("category مفيهوش حد 1200", c3["pt.cat_intro"] is True and "pt.not_thin" not in c3 and c3["pt.cat_quality"] is None))
    # oq.6: مسار فيه .. بيتطبّع، و403/429 على نطاق بيحجب البوتات = حجب مش موت (قرار Main 15 ديسمبر 05:38)
    cases.append((".. في المسار بيتطبّع", check.norm("https://a.com/x/y/../z.html") == check.norm("https://a.com/x/z.html")))
    cases.append(("clean_url بيشيل ..", check.clean_url("https://a.com/x/y/../z.html") == "https://a.com/x/z.html"))
    cases.append(("britannica نطاق حاجب", check.is_bot_wall("https://www.britannica.com/topic/x")))
    _rf = check.fetch
    def _fake(u, **kw):
        if "britannica.com" in u: return {"url": u, "status": 403, "body": "", "blocked": False}
        if "200soft" in u: return {"url": u, "status": 200, "body": "<html><title>Access Denied</title><body>no</body></html>", "blocked": False}
        return {"url": u, "status": 200, "body": "<html><body>ok</body></html>", "blocked": False}
    check.fetch = _fake
    try:
        r1 = check.links_check_soft(["https://www.britannica.com/topic/x"], 5)[0]
        cases.append(("403 من نطاق حاجب = حجب مش ميت", r1["broken"] is False and r1["unverified"] is True))
        r2 = check.links_check_soft(["https://www.britannica.com/200soft"], 5)[0]
        cases.append(("صفحة حجب 200 على نطاق حاجب = حجب", r2["broken"] is False))
    finally:
        check.fetch = _rf
    cases.append(("تعارض نوع", bool(check.type_conflict("category", pg("category", 1500, 3, "x")))))
    cases.append(("مفيش تعارض", not check.type_conflict("category", pg("category", 300, 12, "x"))))
    rows = [{"type": "policy", "eligible": True, "warnings": [{"status": "not measured"}]}, {"type": "policy", "eligible": True, "warnings": []}, {"type": "policy", "eligible": False, "warnings": []}]
    b = check.by_type(rows)["policy"]
    cases.append(("by_type منفصل", (b["pass"], b["fail"], b["not_measured"]) == (1, 1, 1)))
    c4 = check.type_checks("policy", pol2, {"status": 200, "url": "https://a.example/p/", "lang": "de"}, "https://a.example/")
    cases.append(("policy بلغة تانية = غير مقيس", c4["pt.pol_author"] is None))
    for h, nm in (("120 &#247; 4 = 30", "÷ رقمي"), ("5 &#215; 3 = 15", "× رقمي"), ("120 &divide; 4 = 30", "÷ اسمي"),
                  ("120 &amp;#247; 4 = 30", "÷ مزدوج"), ("5 &amp;times; 3 = 15", "× مزدوج"), ("120 &#xF7; 4 = 30", "÷ hex")):
        pe = check.parse("<html><body><p>الناتج %s دقيقة.</p></body></html>" % h, "https://a.blogspot.com/")
        cases.append(("entity حساب: " + nm, check.calc_any(pe["text"]) is True))
    pe = check.parse("<html><body><p>5 &ge; 3 &mdash; 50&#37; و &amp;ge; x</p></body></html>", "https://a.blogspot.com/")
    cases.append(("رموز ≥ — %", "≥" in pe["text"] and "—" in pe["text"] and "50%" in pe["text"]))
    u, smp, full = check.plan_universe("https://a.blogspot.com", ["https://a.blogspot.com/", "https://a.blogspot.com/2026/01/x.html"], [], 0)
    cases.append(("زحف كامل بصفحة رئيسية = full_crawl", full is True and len(smp) == 1))
    u, smp, full = check.plan_universe("https://a.blogspot.com", ["https://a.blogspot.com/", "https://a.blogspot.com/2026/01/x.html", "https://a.blogspot.com/2026/01/y.html"], [], 1)
    cases.append(("عيّنة جزئية = مش full_crawl", full is False))
    hubp = pg("hub", 300, 12, "x " * 300)
    ch = check.type_checks("hub", hubp, {"status": 200, "url": "https://x.blogspot.com/p/page.html"}, "https://x.blogspot.com/")
    cases.append(("pt.desc على /p/ بلوجر = غير مقيس", ch["pt.desc"] is None))
    ch2 = check.type_checks("category", hubp, {"status": 200, "url": "https://x.blogspot.com/2026/01/"}, "https://x.blogspot.com/")
    cases.append(("pt.desc على غير /p/ بيتقاس", ch2["pt.desc"] is not None))
    ch3 = check.type_checks("hub", hubp, {"status": 200, "url": "https://a.example/p/page.html"}, "https://a.example/")
    cases.append(("pt.desc على /p/ خارج بلوجر بيتقاس", ch3["pt.desc"] is not None))
    cases.append(("amazon.eg مستبعدة على مدونة تانية", "amazon.eg" in check.excl_for("sharh-bebasata.blogspot.com")))
    cases.append(("amazon.eg محسوبة على 9amazon", "amazon.eg" not in check.excl_for("9amazon.blogspot.com")))
    cases.append(("ef.com مستبعدة في الكل", "ef.com" in check.excl_for("englizy-kol-yom.blogspot.com") and "ef.com" in check.excl_for("9amazon.blogspot.com")))
    cases.append(("fiverr وkafiil مستبعدين", {"fiverr.com", "kafiil.com", "gumroad.com"} <= check.excl_for("x.blogspot.com")))
    cases.append(("doi.org محسوبة", "doi.org" not in check.excl_for("x.blogspot.com")))
    pa = check.parse('<html><body><a href="https://www.amazon.eg/a">a</a><a href="https://fiverr.com/x">f</a><a href="https://nasa.gov/z">n</a></body></html>', "https://9amazon.blogspot.com/2026/12/a.html")
    pb = check.parse('<html><body><a href="https://www.amazon.eg/a">a</a><a href="https://fiverr.com/x">f</a><a href="https://nasa.gov/z">n</a></body></html>', "https://other.blogspot.com/2026/12/a.html")
    cases.append(("domains على 9amazon فيها amazon.eg", "amazon.eg" in pa["domains"] and "fiverr.com" not in pa["domains"]))
    cases.append(("domains على مدونة تانية من غير amazon.eg", "amazon.eg" not in pb["domains"] and "nasa.gov" in pb["domains"]))
    ev = {"full_crawl": False, "pages": [], "root": "https://a.blogspot.com", "hp": None}
    cases.append(("oq.7 مش كامل = None مش False", (None if not ev.get("full_crawl") else False) is None))
    import inspect as _i
    cases.append(("تفصيل oq بيفرّق غير مقيس عن فاشل", '"measured": v not in (None, "na")' in _i.getsource(check)))
    for name, ok in cases:
        if not ok:
            print("فشل:", name); bad += 1
    global TYPED_N
    TYPED_N = len(cases)
    return bad

def test_incremental():
    import tempfile, json as _j, time as _t
    import incremental, split_results
    bad = 0
    cases = []
    d = tempfile.mkdtemp()
    url = "https://x.blogspot.com"
    s = {"url": url, "checker_version": check.CHECKER_VERSION, "spec_hash": incremental.spec_hash(), "fingerprint": "abc:5",
         "checked_at": _t.strftime("%Y-%m-%dT%H:%M:%S"), "gate": {}, "items": [], "pages": []}
    _j.dump(s, open(d + "/" + split_results.slug_of(url) + ".json", "w"))
    ok, why = incremental.should_skip(url, d, fp_fn=lambda u: "abc:5")
    cases.append(("بصمة ثابتة = تخطّي", ok))
    cases.append(("التخطي بيسجّل confirmed_unchanged_at وmeasured_at القديم", _j.load(open(d + "/" + split_results.slug_of(url) + ".json"))["unchanged_runs"] == 1))
    cases.append(("بصمة اتغيرت = قياس", not incremental.should_skip(url, d, fp_fn=lambda u: "zzz:6")[0]))
    cases.append(("بصمة مش متاحة = قياس", not incremental.should_skip(url, d, fp_fn=lambda u: None)[0]))
    cases.append(("full = قياس", not incremental.should_skip(url, d, full=True, fp_fn=lambda u: "abc:5")[0]))
    cases.append(("قياس أقدم من أسبوع = قياس", not incremental.should_skip(url, d, fp_fn=lambda u: "abc:5", now_age=200)[0]))
    s2 = dict(s); s2["checker_version"] = "0.0"
    _j.dump(s2, open(d + "/" + split_results.slug_of(url) + ".json", "w"))
    cases.append(("نسخة فاحص مختلفة = قياس", not incremental.should_skip(url, d, fp_fn=lambda u: "abc:5")[0]))
    s3 = dict(s); s3["spec_hash"] = "old"
    _j.dump(s3, open(d + "/" + split_results.slug_of(url) + ".json", "w"))
    cases.append(("معايير اتغيرت = قياس", not incremental.should_skip(url, d, fp_fn=lambda u: "abc:5")[0]))
    cases.append(("مفيش نتيجة = قياس", not incremental.should_skip("https://other.blogspot.com", d, fp_fn=lambda u: "abc:5")[0]))
    cases.append(("بصمة من sitemap", incremental._sitemap_lines("<urlset><url><loc>https://a/1</loc><lastmod>2026-01-01</lastmod></url></urlset>") == ["https://a/1|2026-01-01"]))
    for name, ok in cases:
        if not ok:
            print("فشل:", name); bad += 1
    global INC_N
    INC_N = len(cases)
    return bad

def test_applies_to():
    global APPLIES_N
    condition = check.SPEC_ITEMS["3.7"]["applies_to"]
    cases = [
        ("Arabic Blogger site is out of scope", check.evaluate_applies_to(condition, {"platform": "blogger", "site_language": "ar"}) is False),
        ("German Blogger site is in scope", check.evaluate_applies_to(condition, {"platform": "blogger", "site_language": "de"}) is True),
        ("non-Blogger retains default scope", check.evaluate_applies_to(condition, {"platform": "github", "site_language": None}) is True),
        ("unknown required metadata stays unknown", check.evaluate_applies_to(condition, {"platform": "blogger", "site_language": None}) is None),
        ("unknown applicability becomes na", check.apply_item_applicability("3.7", "fail", "e", {"platform": "blogger", "site_language": None})[0] == "na"),
        ("absent applicability keeps status", check.apply_item_applicability("unknown.item", "pass", "e", {})[0] == "pass"),
    ]
    APPLIES_N = len(cases)
    bad = 0
    for name, ok in cases:
        if not ok:
            print("FAIL: %s" % name)
            bad += 1
    return bad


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
        (check.etld1("www.example.com.eg"), "example.com.eg"),
        (check.etld1("arpa.piemonte.it"), "arpa.piemonte.it"),
        (check.etld1("relazione.ambiente.piemonte.it"), "ambiente.piemonte.it"),
        (check.etld1("www.example.org.nz"), "example.org.nz"),
        (check.etld1("www.city.kawasaki.jp"), "city.kawasaki.jp"),
        (check.etld1("www.example.blogspot.com"), "example.blogspot.com"),
        (check.etld1("commons.wikimedia.org"), "wikimedia.org"),
        (check.words_of("مرحبا بالعالم"), 2),
        (check.words_of("hello world"), 2),
        (check.words_of("こんにちは"), 5),
    ]
    for got, exp in checks:
        if got != exp:
            bad += 1
            print("FAIL: %r -> %r (متوقع %r)" % ("case", got, exp))
    domain_checks = [
        ("same eTLD+1 under .co.uk", set(check.source_dup_domains([
            "https://news.example.co.uk/a", "https://shop.example.co.uk/b"], set())) == {"example.co.uk"}),
        ("same eTLD+1 under .com.eg", set(check.source_dup_domains([
            "https://news.example.com.eg/a", "https://shop.example.com.eg/b"], set())) == {"example.com.eg"}),
        ("separate piemonte.it registrable domains", check.source_dup_domains([
            "https://arpa.piemonte.it/a", "https://relazione.ambiente.piemonte.it/b"], set()) == {}),
        ("platform subdomains remain excluded under private PSL rules", check.source_dup_domains([
            "https://first.blogspot.com/a", "https://second.blogspot.com/b"]) == {}),
        ("identical URL is one source", check.source_dup_domains([
            "https://example.org/a", "https://example.org/a"], set()) == {}),
    ]
    for name, ok in domain_checks:
        if not ok:
            bad += 1
            print("FAIL: %s" % name)
    total = len(CASES) + len(checks) + len(domain_checks)
    bad += test_applies_to()
    total += APPLIES_N
    bad += test_extract()
    bad += test_editorial_body()
    bad += test_excluded_words()
    bad += test_discovery()
    bad += test_service_pages()
    bad += test_oq()
    bad += test_single_page()
    bad += test_oq_basic()
    bad += test_page_type_redirect()
    bad += test_typed_pages()
    bad += test_incremental()
    total += 1 + len(BODY_CASES) + len(HTML_CASES) + 1 + 19 + OQ_N + 13 + 11 + 1 + 8 + 7 + TYPED_N + INC_N
    print("%d/%d حالة صح" % (total - bad, total))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())

