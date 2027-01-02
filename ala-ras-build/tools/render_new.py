#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_new.py — المحرك الجديد للصفحات، بيتنادى من gen.py مكان render_page/render_board.

    import render_new
    render_new.write_pages(published, site_dir, write)     # مقال + رئيسية + أقسام + بحث

بياخد نفس سجل التحرير اللي البوّابة بتقبله (slug, field, published_at, image, langs.ar)
وبيرسم نفس ماركب البناء المدمج بالظبط، عشان build_share.py وbuild_seo.py يشتغلوا فوقه زي ما هما.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import render as R  # noqa: E402  (helpers)
import render_design as RD  # noqa: E402  (الصفحات على نظام التصميم)

AR = {"tech": "تقنية", "money": "اقتصاد", "science": "علوم", "world": "عالم",
      "egypt": "مصر", "culture": "ثقافة", "sport": "رياضة",
      "faith": "أديان", "build": "تقنية البناء",
      # ٣٠/١٢ ١٦:٢٥ (main): مفاتيح كانت بتقع في «عالم» بالـdefault وهي مش عالم.
      # المقيس على ١٩٣ سجل: ٢٢ سجل بمفاتيح برّه الخريطة (ai ٥ · economy ٥ · technology ٣ ·
      # business ٢ · society · weather · roundup)، وكلهم كانوا بيتحسبوا «عالم».
      "ai": "تقنية", "technology": "تقنية",
      "economy": "اقتصاد", "business": "اقتصاد",
      "society": "عالم", "weather": "عالم", "roundup": "عالم"}

# 2026-12-30 16:25 (main): الـdefault لوحده هو العطل — أي مفتاح جديد بيقع في «عالم» من غير ما
# حد ياخد باله. كل مفتاح برّه الخريطة بيطبع سطر واحد في لوج البناء، مرة واحدة لكل مفتاح.
_UNMAPPED_FIELDS = set()


def section_of(rec):
    f = rec.get("field")
    if f in AR:
        return AR[f]
    if f and f not in _UNMAPPED_FIELDS:
        _UNMAPPED_FIELDS.add(f)
        print("section: مفتاح قسم برّه الخريطة (%r) — الصفحة بتروح «عالم». ضيفه في AR." % (f,))
    return "عالم"


def _as_list(v):
    """حقل المفروض يكون ليست (context/sources/numbers/paras) لو جه نص من السجل، بنلفه في ليست.

    السبب: render_design بيلف على context بـ `for c in context` — والنص بيتلف حرف حرف، فكل حرف
    بقى <li> (٢٠٧ عنصر = ٧٦٤٢ بكسل فراغ في صفحة واحدة). التطبيع هنا في المصدر مش في القالب.
    """
    if v is None:
        return []
    if isinstance(v, str):
        v = v.strip()
        return [v] if v else []
    if isinstance(v, dict):
        return [v]
    return list(v)


def _paras_with_note(ar):
    """المتن + سطر تغطية عربية واحدة لو السجل فيه `coverage_note` (main، ٢/١)."""
    ps = _as_list(ar.get("body"))
    note = (ar.get("coverage_note") or "").strip()
    if note and note not in ps:
        ps = ps + [note]
    return ps


def to_story(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    img = rec.get("image") or {}
    q = ar.get("quote") or {}
    return {
        "slug": rec["slug"],
        "section": section_of(rec),
        "title": ar.get("title", ""),
        "dek": ar.get("dek", ""),
        "published": rec.get("published_at"),
        "first_published": rec.get("first_published_at") or rec.get("published_at"),
        "updates": _as_list(ar.get("updates")),
        "meta": [],
        "hero": False,
        "caption": img.get("credit", ""),
        "caption_url": img.get("source_page", ""),
        "license": img.get("license", ""),
        "alt": img.get("alt", ""),
        "paras": _paras_with_note(ar),
        "update_of": ar.get("update_of") or None,
        "numbers": [[n.get("label", ""), n.get("value", "")] for n in (ar.get("numbers") or [])],
        "quote": ({"qlead": q.get("lead", ""), "text": q.get("text", ""),
                   "text_ar": q.get("text_ar", ""),
                   "orig": (q.get("translation_source_text") or q.get("text") or "").strip().strip("«»").strip(),
                   # ١/١ ١٠:٠٨: العلم ده كان بيضيع هنا، فالقالب ما كانش يعرف إن الاقتباس
                   # مترجم، وكان بيعرضه كأنه نص عربي أصلي (أو بـ«ترجمةً عن» في المسار القديم).
                   "translated": bool(q.get("translated")),
                   "cite_text": q.get("speaker", ""), "cite_outlet": q.get("outlet", ""),
                   "cite_url": q.get("url", ""), "qmean": q.get("meaning", "")}
                  if q.get("text") else None),
        "media": ar.get("media") or None,
        "angle": ar.get("angle", ""),
        "context": _as_list(ar.get("context")),
        "sources": _as_list(ar.get("sources")),
        # 2026-12-28 (agent-01MAYKG8643C94FSDXBBDX2ZYV): السجل بيحط corrections في الجذر،
        # مش جوه langs.ar — فالقراءة من langs.ar كانت بترجع [] دايمًا والبلوك مبيظهرش
        # على أي صفحة (اتقاس: سجل فيه تصحيح واحد، الصفحة 200، ومفيش <aside class="correction">).
        "corrections": _as_list(rec.get("corrections") or ar.get("corrections")),
        "n_sources": len({(u.split("//")[-1].split("/")[0].replace("www.", "")) for u in
                          [x.get("url") or "" for x in (ar.get("sources") or [])] if u}),
        "independence": rec.get("source_independence") or {},
        "sensitive": bool(rec.get("sensitive")),
        "plate": bool(img.get("fallback")),
        "generated": bool(img.get("generated")),
        "audio": rec.get("audio") or None,
        # ٢٠٢٧-٠١-٠٢ (A-119، main 17:03 ثم 09:28): حقل `video` الاختياري لازم يوصل للريندرر.
        # `to_story` بيبني قاموس مفاتيح محددة، فالفيديو كان بيضيع قبل ما `article_page` تشوفه —
        # يعني الباتش كان هينزل ويبقى كود ميت. بيتقرا من الجذر أو من langs.ar.
        "video": rec.get("video") or ar.get("video") or None,
    }


def stories_of(recs):
    out = [to_story(r) for r in recs if r.get("kind") != "roundup" and (r.get("langs") or {}).get("ar")]
    out.sort(key=lambda a: a.get("published") or "", reverse=True)
    return out


def article_html(rec, site_dir, all_recs=None):
    stories = stories_of(all_recs) if all_recs else [to_story(rec)]
    return RD.article_page(site_dir, to_story(rec), stories)


def home_html(recs, site_dir, stamp=""):
    return RD.home_page(site_dir, stories_of(recs))


def section_html(recs, site_dir, name, key):
    return RD.qism_page(site_dir, name, key, stories_of(recs))


def search_html(recs):
    return RD.search_page(stories_of(recs))


# 2026-12-28 (main، ١٢:٥٤): صفحات الترند في جذر الموقع كانت بتظهر كأنها أخبار عادية —
# صفر إشارة إنها من رادار الترند. الشريط ده بيتحط على صفحات `trend-*` بس، فوق المتن
# وتحت فتات الخبز، والتنسيق inline عن قصد: ملف الستايل مش من حق وكيل النشر.
TREND_BADGE = (
    '<p class="trend-badge" style="margin:12px 0 0;padding:9px 13px;border-radius:10px;'
    'background:#f4efe4;border:1px solid #d9cfba;color:#5b4a2f;font-size:14px;font-weight:600;'
    'line-height:1.5">من رادار الترند، مش من غرفة الأخبار</p>')


def _with_trend_badge(html):
    """شريط «من رادار الترند» بعد فتات الخبز وقبل العنوان. مفيش فتات = الصفحة زي ما هي."""
    i = html.find('<p class="crumbs">')
    if i < 0:
        return html
    j = html.find('</p>', i)
    if j < 0:
        return html
    return html[:j + 4] + TREND_BADGE + html[j + 4:]


# ٢٩/١٢ ٢١:٢٦ (main): الصفحات العربية بتترسم من هنا (RD.article_page)، مش من gen.render_page —
# فالسطر اللي اتحط هناك ما كانش بيتنفّذ ولا مرة. الملف ده بقى بتاعي (main، ٢١:٢١).
_AUDIT = [None]


def _audit_rows():
    if _AUDIT[0] is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "quote-audit.json")
        try:
            with open(p, encoding="utf-8") as f:
                _AUDIT[0] = {(r.get("slug"), r.get("lang"), r.get("kind") or "quote"): r
                             for r in json.load(f)}
        except Exception:
            _AUDIT[0] = {}
    return _AUDIT[0]


_UNREAD = {"ar": "مصدر من المصادر المعلنة مش متاح للقراءة من هنا.",
           "en": "One of the declared sources could not be read from here."}
_META_RE = re.compile(r'(<div class="meta">.*?</div>)', re.S)


def _with_unread_note(html, slug, code="ar"):
    """سطر واحد باهت بعد البايلاين لما مصدر معلن ما اتفتحش. مش بانر ومش صندوق."""
    row = _audit_rows().get((slug, code, "body")) or {}
    try:
        declared = int(row.get("sources_declared") or 0)
        fetched = int(row.get("sources_fetched") or 0)
    except (TypeError, ValueError):
        return html
    if not declared or fetched >= declared:
        return html
    m = _META_RE.search(html)
    if not m:
        return html          # مفيش بايلاين نعلّق عليه: منكتبش في مكان عشوائي
    return (html[:m.end()] + '<p class="meta unread">%s</p>' % _UNREAD.get(code, _UNREAD["en"])
            + html[m.end():])


def write_pages(published, site_dir, write, all_recs=None, roundup_writer=None):
    """بيرسم كل الصفحات من السجلات المقبولة. write(path, text) هي كتابة gen.py نفسها."""
    # 2027-01-01 (main): service_offer نوع تالت — عرض خدمي بأسعار. مش خبر ومش roundup،
    # وليه ريندرر خاص بيه (RD.service_offer_page). من غير السطر ده بيدخل article_page
    # وبيكسر لأنه مفيهوش paragraph ولا صورة.
    _SO_KINDS = ("service_offer",)
    recs = [r for r in published if r.get("kind") not in ("roundup",) + _SO_KINDS]
    _so_recs = [r for r in published if r.get("kind") in _SO_KINDS]
    # 2026-12-31 (main 16:30): سجل بلا تاريخ نشر بيسقّط البناء كله في dt()
    # (TypeError: fromisoformat: argument must be str). بنستبعده مرة واحدة هنا — قبل
    # stories_of وكل صفحة قسم — ونعدّه ونطبعه. مفيش تاريخ بديل، والبناء بيكمّل.
    _nodate = [r for r in recs if not (r.get("first_published_at") or r.get("published_at"))]
    if _nodate:
        for _r in _nodate:
            print("[skip] %s — no publish date" % (_r.get("slug") or "?"))
        recs = [r for r in recs if (r.get("first_published_at") or r.get("published_at"))]
    # 2026-12-28 (main): المشغّل بيظهر بس لما السجل فيه audio، ومفيش خط في الريبو
    # بيولّد الملفات — فالصفحات بتتنشر من غير صوت من 25/12. التعديل: أي ملف موجود
    # في <site>/audio/<slug>.mp3 بيتركّب على سجله قبل الرسم، من غير ما حد يلمس السجل.
    _audir = os.path.join(site_dir, "audio")
    # 2026-12-30 23:00 (main): مشغّل بلا ملف = زرار بيضرب 404. السجل ممكن يبقى فيه `audio`
    # والملف مش موجود على القرص (ما اتولّدش أو راح)، فالمشغّل بيتشال قبل الرسم. القاعدة على
    # السجل مش على لستة: الـ166 الشغّالة ما بتتلمسش، وأي ملف يتولّد بعد كده المشغّل يرجع لوحده.
    # ملاحظة: الـloop دي تحضيرية بتعدّل مفتاح `audio` بس — الـcontinue هنا مش بيتخطى كتابة
    # صفحة، لأن loop الرسم اللي تحت (for rec in recs) مابتدورش من هنا.
    for _r in recs:
        _slug = _r.get("slug") or ""
        _has = bool(_slug) and os.path.exists(os.path.join(_audir, "%s.mp3" % _slug))
        if _r.get("audio") and not _has:
            _r.pop("audio", None)
            continue
        if _r.get("audio") or not _has:
            continue
        _r["audio"] = {"src": "audio/%s.mp3" % _slug, "download": "%s.mp3" % _slug}
    stories = stories_of(recs)
    for _sr in _so_recs:
        _page = RD.service_offer_page(site_dir, _sr, stories)
        if _page:
            print("[render] %s bytes=%d kind=service_offer" % (_sr.get("slug"), len(_page.encode("utf-8"))))
            write(_sr["slug"] + "/index.html", _page)
    for rec in recs:
        ar = (rec.get("langs") or {}).get("ar")
        if not ar:
            continue
        _html = RD.article_page(site_dir, to_story(rec), stories)
        if _html is None:            # سجل بلا تاريخ نشر: اتخطى واتطبع، البناء بيكمّل
            continue
        # ٢/١ ١٧:٢٩ (main: «الموقع واقف»): gen.write بيعمل استبدال نصي على
        # `<meta name="robots" content="index,follow…">` عشان يحوّل صفحة فاشلة في
        # البوابة لـnoindex. قالب render_design بيطلع **بلا** وسم robots خالص
        # (build_seo هو اللي بيحطه في آخر البناء)، فالاستبدال مالقيش حاجة والحارس
        # وقف البناء كله على nineveh. بنكتب الوسم القياسي هنا؛ build_seo بيشيله
        # ويحط نسخته في آخر البناء زي ما كان.
        if _html and 'name="robots"' not in _html and '</head>' in _html:
            _html = _html.replace('</head>', '<meta name="robots" content="index,follow,'
                                  'max-image-preview:large,max-snippet:-1,max-video-preview:-1"/>\n</head>', 1)
        _html = _with_unread_note(_html, rec.get("slug"), "ar")
        if str(rec.get("slug") or "").startswith("trend-"):
            _html = _with_trend_badge(_html)
        # 2026-12-30 (main): صفحتين في الموقع بيخدموا نسخة من غير <section class="band">
        # ومحدش عارف مين بيكتبهم ولا إذا كانوا بيتكتبوا أصلًا في الدورة. السطر ده بيخلّي
        # اللوج يقول الحقيقة لكل صفحة: اتبنت بكام بايت وفيه band ولا لأ. تشخيص، مش تغيير سلوك.
        print("[render] %s bytes=%d band=%d" % (rec["slug"], len(_html.encode("utf-8")),
                                                _html.count('class="band"')))
        write(rec["slug"] + "/index.html", _html)
        # النسخة الإنجليزية: /<slug>/en/ — من نفس السجل، وبتتكتب بس لو فيه langs.en
        # المحتوى الإنجليزي بره عن langs: أي مفتاح جوه langs بيشغّل القالب القديم في gen.py،
        # وده مش التصميم اللي الموقع عليه دلوقتي.
        en = rec.get("en_content") or (rec.get("langs") or {}).get("en")
        if en:
            a_en = to_story(rec)
            a_en.update({"title": en.get("title", ""), "dek": en.get("dek", ""),
                         "paras": _as_list(en.get("body")), "numbers": [[n[0], n[1]] for n in (en.get("numbers") or [])],
                         "quote": en.get("quote") or None, "angle": en.get("angle", ""),
                         "context": _as_list(en.get("context")), "sources": _as_list(en.get("sources")),
                         "ar_slug": rec["slug"], "published": rec.get("published_at")})
            write("en/" + rec["slug"] + "/index.html", RD.en_page(site_dir, a_en, stories, "../../"))
    write("index.html", RD.home_page(site_dir, stories))
    for name, key in R.SECTIONS:
        page = RD.qism_page(site_dir, name, key, stories)
        if page is None:
            continue  # قسم من غير صفحات: مفيش صفحة، ومفيش لينك
        write(f"qism/{key}/index.html", page)
    write("search.html", RD.search_page(stories, None, site_dir))
    # فهرس HTML لكل الصفحات: بيتولّد من نفس قايمة الستوريز بتاعة المقالات
    # والخريطة، فما بيقدمش عن البناء، ومفيش نسخة يدوية تتقدم.
    write("all/index.html", RD.all_page(site_dir, stories))
    write("data.html", RD.data_page(stories, site_dir))
    write("feed.xml", R.feed(stories))
    if roundup_writer:
        for rec in published:
            if rec.get("kind") == "roundup":
                roundup_writer(rec)
    return len(recs)
