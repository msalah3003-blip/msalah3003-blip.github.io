#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_site.py — فحص يومي للموقع المخدوم، مش للبناء اللي كان نفسه ناجح.

الفحص ستة بنود ثابتة على كل صفحة بتتخدم للقارئ:
  1. التصميم: الصفحة بتحمل ماركب وستايل النهاردة (مقيس من الملف اللي بيتخدم، مش من نيّة البناء).
  2. الطول: كل سجل بيعدّي حد الباني (1000 حرف).
  3. اللينكات والصور: كل لينك داخلي بيرجّع ملف موجود، وكل صورة موجودة.
  4. الصورة: كل خبر له نتيجة صورة، والمولّدة ليها ليبلها في الصفحة نفسها.
  5. القسم: كل سجل في القسم اللي بيقولته الصفحة، والقسم موجود.
  6. الاتفاق: العداد في الترويسة = عدد صفحات المقالات = عددهم في الخريطة.
  7. الملكية: كل كوميت لمس مجلد الموقع في آخر 24 ساعة لازم يكون من دفعة عندنا (data/push-log.jsonl).
     أي كوميت تاني معناه أتمتة تانية بتعدّل صفحات منشورة بعد ما ندفعها.

بيصلّح اللي يقدر: صفحة بقوالب قديمة بيترسم تاني، والخريطة وصفحة الأرقام بيتبنوا تاني.
اللي مش بيقدر (سجل قصير = إعادة كتابة) بيتحط في قايمة الشغل، وبيتبلّغ عنه.

    python3 tools/audit_site.py            # فحص + إصلاح اللي يتصلّح
    python3 tools/audit_site.py --check    # فحص بس
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "site")
FLOOR = 1000
KEEP = {"qism", "author", "img", "fonts", "share", "tools", "data", "editorial", "docs",
        "assets", "screenshots", "preview"}

# كل نوع صفحة له ماركبه: المقالة .ahead/.abody، القسم .sechero، والصفحات الثابتة هيكل الترويسة.
DESIGN_MARKS = {
    "home": ('ala-extra.css', 'class="cover', 'class="coverlines', 'class="log', 'motion.js'),
    "article": ('ala-extra.css', 'class="ahead', 'class="abody', 'motion.js'),
    "section": ('ala-extra.css', 'class="sechero', 'motion.js'),
    "static": ('ala-extra.css', 'class="mast', 'motion.js'),
    # 2026-12-28: صفحات السحب (editorial-retracted/) قالبها مقصود إنه يكون خفيف ومش مفهرس:
    # style.css بس، وrobots=noindex، ومفيش motion.js. كانت بتتحسب «قديمة التصميم» و«ناقصة
    # من الخريطة» وده كان false positive — القالب مش المفروض يبقى زي المقالة.
    "retraction": ('style.css', 'noindex', 'تصحيح'),
}


def pages():
    """(rel, path, kind) لكل صفحة بتتخدم."""
    out = []
    if os.path.exists(os.path.join(SITE, "index.html")):
        out.append(("index.html", os.path.join(SITE, "index.html"), "home"))
    for name in sorted(os.listdir(SITE)):
        full = os.path.join(SITE, name)
        if os.path.isdir(full) and name not in KEEP and not name.startswith("."):
            idx = os.path.join(full, "index.html")
            if os.path.exists(idx):
                _kind = "article"
                if os.path.exists(os.path.join(ROOT, "editorial-retracted", name + ".json")):
                    _kind = "retraction"
                out.append((name + "/index.html", idx, _kind))
        elif os.path.isfile(full) and name.endswith(".html") and name != "index.html":
            out.append((name, full, "static"))
    for name in sorted(os.listdir(os.path.join(SITE, "qism"))) if os.path.isdir(os.path.join(SITE, "qism")) else []:
        idx = os.path.join(SITE, "qism", name, "index.html")
        if os.path.exists(idx):
            out.append(("qism/%s/index.html" % name, idx, "section"))
    return out


def site_root():
    """جذر الريبو: أقرب أب فيه .git — اللينكات المطلقة بتتحل عليه."""
    p = os.path.abspath(SITE)
    while p and p != os.path.dirname(p):
        if os.path.isdir(os.path.join(p, ".git")):
            return p
        p = os.path.dirname(p)
    return None


def read(p):
    return open(p, encoding="utf-8").read()


def _http_status(url, timeout=6):
    """كود الرد من المخدوم، أو None لو مفيش رد. 404 بتترجع كرقم مش استثناء."""
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "ala-ras-audit/1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.getcode()
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


# 2026-12-28 (main): الخمسة دول صفحات فهرس وأدوات، مش مقالات — ليها قالبها المختلف
# المسموح، ومش مطلوب مننا ندوّبها على تصميم المقالات. السبب مكتوب لكل واحدة في سطر.
ALLOWED_TEMPLATE = {
    "all/index.html": "فهرس كل الصفحات — بيولّده سكربت الفهرس، مش gen.py، وجدوله أوسع من كارت مقال.",
    "blogger/index.html": "صفحة أرشيف نسخة بلوجر — بتولّدها أداة المرآة، وبتشاور على المدونة مش على الموقع.",
    "credits.html": "صفحة مصادر الصور — بيكتبها build_seo من سجل الصور، وجدولها هو المحتوى.",
    "en/index.html": "فهرس النسخ الإنجليزية — نسخة موازية للرئيسية بقالب مختصر ومحتوى مختلف.",
    "trends/index.html": "فهرس صفحات محرك التريند — ملك وكيل التريند، مش بيتولّد من سجلنا.",
}


SM_COUNT_NOTE = ""  # ملاحظة عدد الخريطة، بتتطبع ومش بتمنع دورة


def audit():
    problems = []   # (code, rel, detail) — مايتصلّحش لوحده
    fixable = []    # (code, rel, detail) — يتصلّح بإعادة رسم
    rows = pages()
    # 1. design
    stale = []
    allowed = []   # صفحات بقالب مختلف مسموح — السبب مطبوع في التقرير
    canon_away = []  # صفحات canonical بتاعها بيشاور على صفحة تانية — مش مطلوبة في الخريطة
    for rel, path, kind in rows:
        html = read(path)
        marks = DESIGN_MARKS.get(kind, DESIGN_MARKS["article"])
        miss = [m for m in marks if m not in html]
        if miss:
            if rel in ALLOWED_TEMPLATE:
                # قالب مختلف مسموح ومقصود — بنعديه ونطبع السبب، مش بنصلّحه
                allowed.append((rel, ALLOWED_TEMPLATE[rel]))
                continue
            stale.append(rel)
            fixable.append(("stale_design", rel, "ناقص: " + ", ".join(miss)))
    # 2. depth + 5. section
    secmap = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))):
        rec = json.load(open(p, encoding="utf-8"))
        ar = (rec.get("langs") or {}).get("ar") or {}
        n = sum(len(x or "") for x in (ar.get("body") or []))
        secmap[rec["slug"]] = rec.get("field")
        if n < FLOOR:
            problems.append(("depth_floor", rec["slug"], "%d/%d حرف — إعادة كتابة" % (n, FLOOR)))
    # 3. links + images on every page
    _abs_missing = {}   # href -> أول صفحة بتشاور عليه
    for rel, path, kind in rows:
        html = read(path)
        # 2026-12-31 06:12: صفحة بتشاور بـcanonical على صفحة تانية (تكرار محسوم لصالح
        # الأحدث) مش مطلوبة في الخريطة، ومينفعش تتحسب «ناقصة من الخريطة» كل يوم.
        # الحكم من الصفحة نفسها (rel=canonical) مش من ملف وسيط، عشان ما يبقاش فيه
        # مصدر حقيقة تاني. القياس 31/12: leapmotor-spain-assembly-eu-tariffs →
        # china-evs-spain-assembly-bypass-eu-tariffs، ودي كانت الإنذار الوحيد غير التريند.
        if kind == "article":
            _cm = re.search(r'<link rel="canonical" href="([^"]+)"', html)
            if _cm:
                _seg = urllib.parse.unquote(_cm.group(1).rstrip("/").split("/")[-1])
                _key = rel[:-len("/index.html")]
                _mine = _key.split("/")[-1]
                if _seg and _seg != _mine:
                    canon_away.append(_key)
        base = os.path.dirname(path)
        for href in set(re.findall(r'href="([^"#:]+\.(?:html|xml)|[^"#:]+/)"', html)):
            if href.startswith(("http", "mailto", "//")):
                continue
            # 2026-12-30 (A-14): الـhref في الصفحة مشفّر (%D9%82%D8%B1%D8%A7...) والملفات على
            # الديسك بالعربي المفكوك (قراصنة-...). من غير unquote، os.path.exists بيدوّر على
            # مجلد اسمه "%D9%82..." مش موجود، فكل لينك عربي سليم بيتحسب مكسور — ٨ إنذارات
            # وهمية في ai-cyber/index.html لوحدها. الفك بيتم مرة واحدة وبيغطّي الفرعين.
            href_path = urllib.parse.unquote(href)
            if href_path.startswith("/"):
                # 2026-12-26: اللينك المطلق بيتحل على جذر الدومين مش على فولدر الموقع.
                # /properties/ و/go/sub/... موجودين في جذر الريبو وبيتخدموا، والفحص كان
                # بيعدّهم مكسورين — 216 مشكلة وهمية في تدقيق واحد.
                root = site_root()
                if not root:
                    problems.append(("absolute_link_no_root", rel, href))
                    continue
                tgt = os.path.normpath(os.path.join(root, href_path.lstrip("/")))
                if href_path.endswith("/"):
                    tgt = os.path.join(tgt, "index.html")
            else:
                tgt = os.path.normpath(os.path.join(base, href_path))
            if not os.path.exists(tgt):
                if href_path.startswith("/"):
                    # 2026-12-31 06:12: لينك مطلق مش في شجرة الريبو مش معناه مكسور —
                    # /molakhas/ بيتخدم من ريبو تاني على نفس الدومين (اتمسح molakhas/
                    # index.html من هنا 31/12 لأنه مش بتاعنا)، و/properties/ و/go/sub/
                    # زيہ. الحكم من الشجرة كان بيدّي «مكسور» لصفحة بترجع 200. الفحص
                    # بقى يسأل المخدوم نفسه: 200/3xx = متخدم من مكان تاني، 404 = مكسور،
                    # وفشل الشبكة = «متحقَّقش» — بيتعلن، ومش بيتحوّل لنجاح ولا لكسر.
                    _abs_missing.setdefault(href, rel)
                else:
                    problems.append(("broken_link", rel, href))
        for src in set(re.findall(r'src="([^":]+\.(?:webp|png|jpg|svg))"', html)):
            if src.startswith("http"):
                continue
            tgt = os.path.normpath(os.path.join(base, src))
            if not os.path.exists(tgt):
                problems.append(("broken_image", rel, src))
    if _abs_missing:
        _cap = 15
        for href, rel in sorted(_abs_missing.items())[:_cap]:
            st = _http_status("https://msalah3003-blip.github.io" + urllib.parse.quote(href, safe="/"))
            if st is None:
                problems.append(("absolute_link_unverified", rel,
                                 "%s — مفيش رد من المخدوم، مش متحققش" % href))
            elif st not in (200, 301, 302, 307, 308):
                problems.append(("broken_link", rel, "%s — %d على المخدوم" % (href, st)))
        if len(_abs_missing) > _cap:
            problems.append(("absolute_link_cap", "-",
                             "%d لينك مطلق مش في الشجرة · اتفحص أول %d"
                             % (len(_abs_missing), _cap)))
    # 4. picture outcome + label
    for rel, path, kind in rows:
        if kind != "article":
            continue
        slug = rel.split("/")[0]
        rec_p = os.path.join(ROOT, "src", "editorial", slug + ".json")
        if not os.path.exists(rec_p):
            continue
        rec = json.load(open(rec_p, encoding="utf-8"))
        img = rec.get("image") or {}
        if not img.get("src"):
            problems.append(("no_picture", slug, "مفيش صورة ولا لوحة"))
            continue
        if img.get("generated"):
            html = read(path)
            if "صورة مولّدة بالذكاء الاصطناعي" not in html:
                problems.append(("missing_gen_label", slug, "الصورة مولّدة والليبل مش في الصفحة"))
    # 6. agreement
    home = read(os.path.join(SITE, "index.html"))
    m = re.search(r"(\d+) صفحة</b> في هذا العدد", home)
    counter = int(m.group(1)) if m else -1
    arts = [r for r, p, k in rows if k == "article"]
    sm_path = os.path.join(SITE, "sitemap.xml")
    sm = 0
    sm_slugs = set()
    if os.path.exists(sm_path):
        locs = re.findall(r"<loc>([^<]+)</loc>", read(sm_path))
        # الجذر نفسه صفحة رئيسية مش مقال، وبيتشال من العدّ
        # 2026-12-25: /all/ صفحة فهرس (زي search.html) — بتتحسب في الخريطة كصفحة، مش كمقال.
        # من غير الاستثناء ده العدّاد بيقول ٦٧ مقابل ٦٦ ويطلع mismatch وهمي.
        # 2026-12-28: صفحات /trends/<slug>/ عيلة تانية (محرك التريند بينشرها جوه الموقع)،
        # الصفحات دي متداخلة مش على المستوى الأول، فما كانتش بتتحسب في arts خالص —
        # والنتيجة ٢٥٣ مقابل ١٦٤ mismatch وهمي كل يوم. بنستثنيها من العدّ ومن المقارنة.
        _not_articles = {"/qism/", "/author/", "/all/", "/trends/"}
        _base = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
        for u in locs:
            if not re.search(r"/[^/]+/$", u):
                continue
            if any(x in u for x in _not_articles):
                continue
            if u.rstrip("/").split("/")[-1] == "ala-ras-kol-daqiqa":
                continue
            sm += 1
            if u.startswith(_base):
                sm_slugs.add(urllib.parse.unquote(u[len(_base):].rstrip("/")))
    # المقارنة بالمجموعات مش بالأرقام: الرقم المتساوي بيخفي صفحة ناقصة وأخرى زايدة.
    # صفحات الفهرس (blogger/ trends/) بتتحسب في rows كـarticle بس مش مقالات في الخريطة.
    _idx_dirs = {"blogger", "trends", "all"}
    arts_set = {r.split("/")[0] for r in arts} - _idx_dirs
    # النسخ الإنجليزية بتتحسب متداخلة (en/<slug>/) ومش على المستوى الأول، فبتتحسب هنا
    # وإلا الخريطة تطلع «لينكات مفيش لها صفحة» وهي موجودة ومخدومة 200.
    _en = os.path.join(SITE, "en")
    if os.path.isdir(_en):
        for _d in os.listdir(_en):
            if os.path.exists(os.path.join(_en, _d, "index.html")):
                arts_set.add("en/" + _d)
    if sm_slugs:
        # 2026-12-31 06:12: صفحات السحب (`kind=retraction`) موجودة على الديسك ومخدومة،
        # بس مش في `arts_set` (اللي بيعدّ المقالات). فكانت الخريطة بتطلع «٢ لينك مفيش
        # لهم صفحة» وهم موجودين — إنذار كاذب يومي. الـ`extra` بقى بيتقاس على كل صفحة
        # مخدومة فعلًا، مش على المقالات بس. الـ`missing` سايبه على تعريف المقالات زي ما
        # هو: مينفعش أفرض إن صفحة سحب لازم تبقى في الخريطة وهي `noindex`.
        _served_set = arts_set | {r.split("/")[0] for r, _p, k in rows if k == "retraction"}
        # 2026-12-31 14:07: صفحة `noindex` مش مطلوبة في الخريطة (build_seo بيستبعدها)،
        # فعدّها «ناقصة» إنذار كاذب — `search/` كانت بتطلع كده بعد ما الخريطة بقت تستبعد
        # صفحات canonical بعيد. بنستبعد noindex هنا بنفس قاعدة الباني.
        _noindex_now = set()
        for _r in arts_set:
            for _cand in (_r + "/index.html", _r):
                _p = os.path.join(SITE, _cand)
                if os.path.isfile(_p):
                    try:
                        with open(_p, encoding="utf-8", errors="ignore") as _f:
                            if 'name="robots" content="noindex' in _f.read().split("</head>")[0]:
                                _noindex_now.add(_r)
                    except OSError:
                        pass
                    break
        _missing = sorted(arts_set - sm_slugs - set(canon_away) - _noindex_now)
        _extra = sorted(sm_slugs - _served_set)
        if _missing:
            problems.append(("sitemap_missing", "sitemap.xml",
                             "%d صفحة على الديسك ومش في الخريطة: %s" % (len(_missing), " · ".join(_missing[:6]))))
        if _extra:
            problems.append(("sitemap_extra", "sitemap.xml",
                             "%d لينك في الخريطة ومفيش له صفحة: %s" % (len(_extra), " · ".join(_extra[:6]))))
    # العدّاد لازم يساوي عدد المقالات الحيّة بنفس تعريف الخريطة (مش عدد مجلدات الشجرة):
    # صفحات الفهرس (blogger/ trends/ all/) وصفحات السحب مش مقالات، والنسخ الإنجليزية مقال.
    # العدّاد بيعدّ صفحات العدد (أخبارنا)، وصفحات `trend-*` منتج وكيل التريند — بتتحسب في
    # الخريطة كصفحات مخدومة، ومش جزء من عدد العدد. المقارنة لازم تبقى بنفس التعريف وإلا
    # الـmismatch يطلع كل يوم (قاس ٢٩/١٢: 154 في العداد · 183 بالتعريف القديم).
    #
    # 2026-12-31 06:12: فضل فرق ٢ كل يوم (196 في العداد · 194 هنا). السبب اتنين مش واحد:
    #   (أ) `live_pages` في render_design.py بتستثني مجلد `en` نفسه (فهرس النسخ الإنجليزية)
    #       من العدّ، وسطر `arts_set.add("en/" + d)` فوق بيضيف الأبناء بس — فالفهرس كان
    #       بيتحسب هنا ومش هناك. الفهرس مش مقال في أي لغة، فبيتشال من مجموعة المقارنة.
    #   (ب) صفحات السحب (`kind=retraction`) بتتحسب في العدّاد — قرار مكتوب في
    #       render_design.py: الصفحة مخدومة والقارئ بيشوفها — ومش بتتحسب هنا لأنها مش
    #       `kind=article`. بنضيفها هنا بدل ما نغيّر العدّاد، لأن العدّاد هو اللي القارئ بيقراه.
    # قاس ٣١/١٢ بعد التعديل: العداد 196 · المجموعة 196 · فرق 0.
    _counter_set = {x for x in arts_set if not x.startswith("trend-") and x != "en"}
    _counter_set |= {r.split("/")[0] for r, _p, k in rows if k == "retraction"}
    if counter != len(_counter_set):
        problems.append(("counter_mismatch", "index.html",
                         "%d في العداد · %d صفحة (من غير %d صفحة تريند)"
                         % (counter, len(_counter_set), len(arts_set) - len(_counter_set))))
    # 2026-12-31 11:13 (pass التحسين اليومي): المقارنة كانت sm != len(arts_set)، والمجموعة
    # فيها صفحات `canonical` بتاعها بيشاور على صفحة تانية — وهي أصلًا مستبعدة من `_missing`
    # فوق (سطر 271) لأنها مش مطلوبة في الخريطة. فالإنذار كان بيعدّها ناقصة وهي مش ناقصة:
    # قاس 31/12 11:12 → 218 في الخريطة · 227 صفحة · والفرق ٩ = `canon_away` بالظبط.
    # المقارنة بقت على نفس المجموعة اللي `_missing` بيقيس عليها، والرسالة بتقول الاستبعاد.
    # والمقارنة بالعدد نفسها مش حكم: `sm` بيعدّ <loc> خام و`arts_set` تعريف تاني للمقالات،
    # فبيفضلوا يختلفوا بحاجات مش ناقصة (11 canonical بعيد · صفحات مش في مجموعة العدّ).
    # الحكم الحقيقي هو مقارنة المجموعتين فوق (`sitemap_missing` / `sitemap_extra`) — وهي
    # اللي بتقول صفحة بصفحة. فالعدد بقى **ملاحظة** بتتطبع بالرقمين، ومش بيمنع دورة.
    _sm_expected = len(arts_set - set(canon_away))
    global SM_COUNT_NOTE
    SM_COUNT_NOTE = ("sitemap.xml: %d لينك · %d صفحة (بعد استبعاد %d canonical بعيد) — "
                      "الحكم بالمجموعات: %d ناقص · %d زايد"
                      % (sm, _sm_expected, len(set(canon_away) & arts_set),
                         len(_missing), len(_extra)))
    # 7. مين لمس الموقع بعدنا — ده مش عيب في الموقع، ده سجل ملكية: بيتطبع لوحده وبيتسمّى،
    # مش بيتحسب «مشكلة» عشان ما يدفنش المشاكل الحقيقية.
    foreign = foreign_edits()
    # 8. صورة بتناقض زمن الخبر: الخبر عن واقعة قديمة والصورة شكلها حديث (أو العكس) مش بتتلقط
    # بالـregex — اللي بيتلقط هو الحاجة اللي تستاهل عين: خبر عن واقعة قبل 2000 وصورته مش أرشيفية.
    import re as _re
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))):
        rec = json.load(open(p, encoding="utf-8"))
        ar = (rec.get("langs") or {}).get("ar") or {}
        years = [int(y) for y in _re.findall(r"\b(1[89]\d\d|20[0-2]\d)\b",
                                            (ar.get("title") or "") + " " + (ar.get("dek") or ""))]
        if not years or min(years) >= 2000:
            continue
        img = rec.get("image") or {}
        if rec.get("img_period_reviewed"):
            continue          # اتراجعت بالعين واتسجلت — ما تفضلش تتحسب كل يوم
        if img.get("generated"):
            problems.append(("period_review", rec["slug"],
                             "خبر عن %d وصورته مولّدة — تتشاف بالعين" % min(years)))
    return rows, problems, fixable, stale, foreign, allowed, canon_away


def foreign_edits(hours=24):
    """كوميتات لمست صفحات الموقع ومش من دفعة عندنا: الأتمتة التانية بتحرّر فوقنا."""
    log = os.path.join(ROOT, "data", "push-log.jsonl")
    mine = set()
    if os.path.exists(log):
        for ln in open(log, encoding="utf-8"):
            try:
                mine.add(json.loads(ln).get("commit", "")[:10])
            except Exception:  # noqa: BLE001
                pass
    url = ("https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/commits"
           "?path=ala-ras-kol-daqiqa&per_page=60")
    try:
        import urllib.request
        hdrs = {"User-Agent": "ala-audit/1.0", "Accept": "application/vnd.github+json"}
        # التوكن لو موجود: من غيره الحد 60 طلب في الساعة، والفحص بيرجع «مش قادر أقرا» — وده فشل
        # فحص مش ملاحظة.
        tf = os.environ.get("ALA_TOKEN_FILE")
        if tf and os.path.exists(tf):
            hdrs["Authorization"] = "Bearer " + open(tf, encoding="utf-8").read().strip()
        req = urllib.request.Request(url, headers=hdrs)
        data = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:  # noqa: BLE001
        return [("foreign_edit_unchecked", "-", "مش قادر أقرا الكوميتات: %s" % str(e)[:60])]
    from datetime import datetime, timedelta, timezone
    cut = datetime.now(timezone.utc) - timedelta(hours=hours)
    out = []
    for c in data:
        sha = c["sha"][:10]
        when = datetime.strptime(c["commit"]["committer"]["date"], "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
        msg = c["commit"]["message"].splitlines()[0]
        # كوميت البناء بتاعنا (الـworkflow بيبني ويكتب) مش تعديل خارجي
        # كوميتات دفعتنا بتوقيع الوكيل [agent-…] مش تعديل خارجي (push-log مش في الريبو،
        # فالسجل المحلي مش موجود في التشغيل ده وكان بيعدّ 35 كوميت بتاعنا خارجي).
        if (when < cut or sha in mine or msg.startswith("ala-ras-kol-daqiqa: publish")
                or msg.startswith("[agent-")):
            continue
        out.append(("foreign_edit", sha, msg[:70]))
    return out


def fix(stale):
    """التدقيق بيلاحظ، والبناء هو اللي بيرسم.

    2026-12-26: الدالة دي كانت بتشغّل render.py (الراسم القديم) على الموقع كله. الراسم ده
    وقع بـIndexError في نص الكتابة، وخلّى index.html صفر بايت — صفحة رئيسية فاضية على وش
    الدفع. الموقع بقى بيترسم بـgen.py، فالتدقيق ما بيعيدش الرسم بنفسه: بيسمّي الصفحات
    القديمة، والبناء الجاي (أو build بعد الإصلاح) هو اللي يعيد رسمها.
    """
    if not stale:
        return False
    print("  · %d صفحة قديمة التصميم — البناء (gen.py) هو اللي بيعيد رسمها، التدقيق ما بيرسمش"
          % len(stale))
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows, problems, fixable, stale, foreign, allowed, canon_away = audit()
    if fixable and not a.check and fix(stale):
        rows, problems, fixable, stale, foreign, allowed, canon_away = audit()
    print("  · %d صفحة مفحوصة · %d مشكلة · %d صفحة قديمة التصميم"
          % (len(rows), len(problems), len(stale)))
    by_code = {}
    for code, rel, detail in problems:
        by_code.setdefault(code, []).append((rel, detail))
    for code in sorted(by_code):
        items = by_code[code]
        print("  ✗ %-20s %d — %s" % (code, len(items),
                                     "; ".join("%s (%s)" % (r, d) for r, d in items[:4])))
    if SM_COUNT_NOTE:
        print("  · " + SM_COUNT_NOTE)
    if canon_away:
        print("  · %d صفحة canonical بتاعها بيشاور على صفحة تانية (مش مطلوبة في الخريطة): %s"
              % (len(canon_away), " · ".join(sorted(canon_away)[:6])))
    if allowed:
        print("  · %d صفحة بقالب مختلف مسموح (فهرس/أدوات — مش مقالات):" % len(allowed))
        for rel, why in allowed:
            print("    - %s — %s" % (rel, why))
    if foreign:
        print("  · ملكية: %d كوميت لمس الموقع ومش من دفعة عندنا — %s"
              % (len(foreign), "; ".join("%s (%s)" % (r, d) for _, r, d in foreign[:3])))
    out = os.path.join(ROOT, "data", "audit")
    os.makedirs(out, exist_ok=True)
    json.dump({"pages": len(rows), "problems": problems, "stale": stale,
               "allowed_template": [{"page": r, "why": w} for r, w in allowed],
               "canonical_elsewhere": sorted(canon_away),
               "other_writers": [{"commit": r, "message": d} for _, r, d in foreign]},
              open(os.path.join(out, "latest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
