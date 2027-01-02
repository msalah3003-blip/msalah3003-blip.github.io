#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_design.py — الصفحات على نظام التصميم الكامل، مش على قوالبه القديمة.

الحقيقة اللي الملف ده موجود عشانها: الستايل شيت بتاع التصميم هو التخطيط، مش سكين فوق ماركب تاني.
كل كلاس بيطلع من هنا موجود في style.css بتاع التصميم (wrap, mast, nav, cover, card, sechead, log,
plate, ahead, abody, prose, pull, aside, srcs, seclist, sres ...)، والقوالب القديمة (render.py)
تفضل موجودة للرجوع وللـfeed، ومش بتتنادى على صفحات.

اللي بنضيفه فوق التصميم — ومفيش غيره — في ala-extra.css: مساحة الإعلان، تنبيه الصفحة الحساسة،
وسطر «صورة مولّدة» تحت الصورة المولّدة. تلات حاجات، مش تخطيط.

    python3 tools/render_design.py --check      # كل كلاس في المخرَج موجود في الستايل شيت؟
"""
import json
import os
import re
import urllib.parse
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import render as R  # noqa: E402  (helpers: esc, attr, dt, date_ar, ...)

esc, attr = R.esc, R.attr
dt, date_ar, day_ar, time_ar = R.dt, R.date_ar, R.day_ar, R.time_ar
n_src, read_time, srcset = R.n_src, R.read_time, R.srcset
has_image, img_tag, wmask = R.has_image, R.img_tag, R.wmask
SECTIONS, SECKEY, SECINTRO = R.SECTIONS, R.SECKEY, R.SECINTRO

# مفتاح Adsterra 300x250 — نفس مفتاح gen.py:1819 (article_ad).
AD_KEY = "8447dd9fe112fc63f9d6cfebd56a6566"   # 2026-12-26: قرار اللوحة #436 — أدسترا راجع

# الإعلانات مقفولة افتراضيًا: المفتاح موجود في الكود، بس مفيش إعلان بيتملّى، فالصفحة كانت بتطلع
# صندوق رمادي فاضي مكتوب عليه «إعلان» في كل مقال — وده أوضح حاجة غلط في الموقع.
# لما إعلان يشتغل فعلاً: ADS_ON = True. ساعتها البناء بيطبع عدد المساحات كتحذير معدود،
# والـCSS في ala-extra.css بيخفي أي مساحة ما اتملّتش بدل ما تسيب صندوق فاضي.
# Adsterra off since 2026-12-25 (overlay "System Warning Detected" on 3/5 mobile loads at 390px;
# Adsterra spans 34 sites, so one Safe Browsing warning stops them all), confirmed by main 2026-12-26.
# Monetag stays. No agent re-adds Adsterra without a new decision from the owner.
ADS_ON = False
AD_SLOTS = 0

# 2026-12-24: أدستيرا مفيش عندها إعداد تكرار ولا تأخير ولا استثناء مسارات — الوحدة زرين بس.
# فالقاعدة بتتكتب هنا: مرة واحدة في اليوم لكل زائر، بعد ١٥ ثانية، ومش على الصفحات
# الثابتة ولا على المقالات الحساسة. لو localStorage مش متاح (وضع خاص) منحقنش خالص:
# الأفضل نضيّع ظهور على إننا نزعج زائر.
SOCIAL_SRC = ""
SENSITIVE_PAGE = False
NATIVE_SRC = ""
NATIVE_ID = ""

# 2026-12-24 — البوبندر ممنوع بقرار main. السبب قابل للفحص: بيفتح نافذة الزائر مطلبهاش،
# والنمط ده مذكور بالاسم في سياسات AdSense كتنفيذ مرفوض، والموقع مستهدِف AdSense.
# الحارس في gen.py: بيفحص المخرَج بعد البناء وبيوقع لو لقى abscloud.org في أي صفحة.
POPUNDER_OK = False   # مفيش بوبندر. الراية باقية False ومفيش كود بيرسمها.

# Social Bar: وحدة تالتة على نفس دومين الـNative. مفيش إعداد في اللوحة، فالمكان هنا.
# بتتحط قبل </body> زي ما أدستيرا بتقول، ومش على المقالات الحساسة (نفس قاعدة بقية الوحدات).
SOCIAL_TAG = ''   # 2026-12-25: اتشال مع بقية أدستيرا (scareware على الموبايل).


def ad_slots():
    return AD_SLOTS


def ad_aside():
    """وحدة الإعلان في أي مكان في الصفحة — نفس الوحدة ونفس الوسم.

    2026-12-24: الرئيسية وصفحات الأقسام كانت بتخرج بصفر إعلان، وهي أعلى صفحات الزيارة.
    الصندوق مخفي بالـCSS لحد ما الشبكة ترد بإطار فعلي (.ad:has(iframe))، فلو الإعلان
    ما اتملاش مفيش مساحة رمادية فاضية.
    """
    global AD_SLOTS
    return ''   # 2026-12-25: أدستيرا اتشالت — scareware على الموبايل. راجع §٦.


def native_aside():
    """Native Banner — نفس ستايل الإعلان، حاوية واحدة بس في الصفحة."""
    return ''   # 2026-12-25: الإعلانات اتشالت من الدومين بقرار main — الكود الميت اتشال.

SITE_NAME, TAGLINE, BASE, CAIRO = R.SITE_NAME, R.TAGLINE, R.BASE, R.CAIRO

GEN_LABEL = 'صورة مولّدة بالذكاء الاصطناعي — ليست صورة للحدث'
PLATE_LABEL = 'لوحة مصممة داخل التحرير — ليست صورة للحدث'  # اللوحة مش صورة مولّدة: الوصف الغلط في الكريدت أسوأ من مفيش كريدت

MARK = ('<svg class="mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
        '<path class="arc" pathLength="1" d="M14.91 4.01A8.5 8.5 0 1 1 9.09 4.01" fill="none" '
        'stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>'
        '<g class="hand"><path class="stem" pathLength="1" d="M12 12.4V7.2" fill="none" '
        'stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>'
        '<circle class="cap" cx="12" cy="4.55" r="1.95" fill="currentColor"/></g></svg>')

THEME_BTN = ('<button class="themebtn" type="button" id="themebtn" aria-label="تبديل الوضع الليلي" '
             'aria-pressed="false">'
             '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
             'aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.6v2.2M12 19.2v2.2'
             'M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6" '
             'stroke-linecap="round"/></svg>'
             '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
             'aria-hidden="true"><path d="M20 14.5A8.2 8.2 0 019.5 4a8.5 8.5 0 1010.5 10.5z" '
             'stroke-linejoin="round"/></svg></button>')

SEARCH_ICON = ('<a class="icon" href="{p}search.html" aria-label="بحث في الموقع">'
               '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
               'stroke-width="1.8"><circle cx="11" cy="11" r="7"/>'
               '<path d="M20 20l-4.3-4.3" stroke-linecap="round"/></svg></a>')


# ------------------------------------------------------------------ chrome

# 2026-12-25 (main): الوحدة تترسم بس لو الصفحة فيها لودر AdSense فعلي *و* مسار خدمة يقدر يملاها.
# الاتنين مش موجودين دلوقتي: مفيش adsbygoogle.js في القالب، ومفيش ads.txt على جذر الدومين لأن جذر
# الدومين مش بتاعنا. فالماركب اللي الخط التاني كتبه بيفضل زي ما هو، بس ما بيتولدش في الصفحة.
# اللي عايز يشغّلها: يحط ADSENSE_LOADER (مسار السكربت) ويخلي ADSENSE_SERVING_OK = True، وساعتها
# بوابة gen.py هتسمح بالـadslot، وصفحة الخصوصية تتعدل في نفس الدفعة.
ADSENSE_LOADER = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"  # 2026-12-29: مفعّل — ads.txt مخدوم على الجذر (200)
ADSENSE_SERVING_OK = True    # 2026-12-29: ads.txt موجود ومخدوم على https://msalah3003-blip.github.io/ads.txt (200)


def adsense_live():
    """الوحدة تشتغل بس بالشرطين. شرط واحد مش كفاية."""
    return bool(ADSENSE_LOADER) and ADSENSE_SERVING_OK


ADSENSE_CLIENT = "ca-pub-3196295792867801"
ADSENSE_SLOT = "1182861638"


def adsense_unit(lazy=False):
    if not adsense_live():
        return ""
    ins = ('<aside class="adslot" aria-label="إعلان"><span class="adlab">إعلان</span>'
           '<ins class="adsbygoogle" style="display:block" data-ad-client="%s" data-ad-slot="%s" '
           'data-ad-format="auto" data-full-width-responsive="true"></ins></aside>'
           % (ADSENSE_CLIENT, ADSENSE_SLOT))
    if not lazy:
        return ins + '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
    return (ins + '<script>(function(){var e=document.currentScript.previousElementSibling;'
            'function go(){(adsbygoogle=window.adsbygoogle||[]).push({});}'
            'if("IntersectionObserver" in window){var o=new IntersectionObserver(function(ns){'
            'for(var i=0;i<ns.length;i++){if(ns[i].isIntersecting){o.disconnect();go();break;}}},'
            '{rootMargin:"250px"});o.observe(e);}else{go();}})();</script>')


PRO_MOTION_CSS = (
    # ٣٠/١٢ ١٥:٤٠ (محمد عبر main): «أي صفحة تتعمل تبقى بروفيشنال… الجرافيك والانيميشن».
    # الحركة على الرئيسية وصفحات الأقسام بس (الثمانية المفهرسين). كلها transform/opacity،
    # فمفيش layout shift والـCLS يفضل ٠. لو الجافاسكريبت ما اشتغلش، الكلاس ala-mo بيتشال
    # بعد ٤ ثواني فالمحتوى بيظهر — مفيش صفحة بتفضل مخفية.
    '<style>'
    'html.ala-mo .secblk,html.ala-mo .sec-list>li{opacity:0;transform:translate3d(0,14px,0)}'
    'html.ala-mo .secblk.in,html.ala-mo .sec-list>li.in{opacity:1;transform:none;'
    'transition:opacity .34s cubic-bezier(.19,.9,.24,1),transform .34s cubic-bezier(.19,.9,.24,1);'
    'transition-delay:calc(var(--i,0)*55ms)}'
    '.secblk .sec-list a,.sec-list a{transition:color .18s ease,background-color .18s ease}'
    '.secblk .sec-list a:hover,.sec-list a:hover{background-color:var(--paper-3,#efe9dc)}'
    '.secblk .sec-list a:focus-visible,.sec-list a:focus-visible{'
    'outline:2px solid var(--accent,#d9503f);outline-offset:3px;border-radius:2px}'
    '[data-count]{font-variant-numeric:tabular-nums;display:inline-block;min-width:2ch;text-align:center}'
    '@media (max-width:380px){.secblk .top{grid-template-columns:1fr}'
    '.secblk h3{flex-wrap:wrap;gap:4px 10px}.secblk h3 a.m{margin-inline-start:0}}'
    '@media (prefers-reduced-motion:reduce){html.ala-mo .secblk,html.ala-mo .sec-list>li{'
    'opacity:1;transform:none;transition:none}}'
    '</style>'
    '<script>(function(){var d=document.documentElement;'
    'd.className+=(d.className?" ":"")+"ala-mo";'
    'setTimeout(function(){if(!window.__alaMo)d.classList.remove("ala-mo")},4000)})();</script>'
)

PRO_MOTION_JS = (
    '<script>(function(){'
    'var d=document.documentElement;'
    'if(!("IntersectionObserver" in window)){d.classList.remove("ala-mo");return}'
    'var rm=false;try{rm=window.matchMedia("(prefers-reduced-motion: reduce)").matches}catch(e){}'
    'if(rm){d.classList.remove("ala-mo");return}'
    'window.__alaMo=1;'
    'var els=[];'
    '[].slice.call(document.querySelectorAll(".secblk")).forEach(function(b){'
    'els.push(b);'
    '[].slice.call(b.querySelectorAll(".sec-list>li")).forEach(function(li,i){'
    'li.style.setProperty("--i",String(Math.min(i,8)));els.push(li)})});'
    '[].slice.call(document.querySelectorAll("main .sec-list")).forEach(function(u){'
    'if(u.closest&&u.closest(".secblk"))return;'
    '[].slice.call(u.children).forEach(function(li,i){'
    'li.style.setProperty("--i",String(Math.min(i,8)));els.push(li)})});'
    'var io=new IntersectionObserver(function(es){es.forEach(function(e){'
    'if(e.isIntersecting){e.target.classList.add("in");io.unobserve(e.target)}})},'
    '{rootMargin:"0px 0px -6% 0px",threshold:0.05});'
    'els.forEach(function(el){io.observe(el)});'
    'var AR="\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669";'
    'function ar(n){return String(n).replace(/[0-9]/g,function(c){return AR.charAt(+c)})}'
    '[].slice.call(document.querySelectorAll("[data-count]")).forEach(function(el){'
    'var t=parseInt(el.getAttribute("data-count"),10);if(isNaN(t)||t<2)return;'
    'var s=null;el.textContent=ar(0);'
    'function step(ts){if(s===null)s=ts;var p=(ts-s)/650;if(p>1)p=1;'
    'var v=Math.round(t*(1-Math.pow(1-p,3)));el.textContent=ar(v);'
    'if(p<1)requestAnimationFrame(step);else el.textContent=ar(t)}'
    'requestAnimationFrame(step)});'
    '})();</script>'
)


def head(prefix, title, desc, ld=None, extra=''):
    # 2026-12-25 (main): اللودر اتشال من الهيد. سكربت جوجل بيتحمّل على كل صفحة وما بيخدمش حاجة =
    # وزن على كل قارئ وطلب لجوجل من كل زائر مقابل صفر. اللودر بيرجع بنفس الشرطين بتوع الوحدة
    # (ADSENSE_LOADER + ADSENSE_SERVING_OK)، يعني مع مسار الخدمة في نفس الدفعة، مش لوحده.
    _ldr = (f'<script async crossorigin="anonymous" src="{ADSENSE_LOADER}?client={ADSENSE_CLIENT}"></script>'
            if adsense_live() else '')
    # 2026-12-26 (A-14): the three Adsterra units in the head were the last ad code the
    # generator still emitted (ad_slot/article_ad/ad_aside already return ''). main's rule is
    # zero ad networks on GitHub Pages, and the ownership gate reverts any HTML commit that
    # still carries one, so this line was undoing every page fix. Emptied at the source.
    AD_BLOCK = ''
    add = ('<meta content="#f8f5ee" name="theme-color"/>'
           f'<link href="{prefix}ala-share.css" rel="stylesheet"/>' + _ldr
           + f'<link as="font" crossorigin="" href="{prefix}fonts/naskh-ar-sub.woff2" rel="preload" type="font/woff2"/>'
           f'<link href="{prefix}ala-extra.css" rel="stylesheet"/>' + AD_BLOCK + extra)
    return R.head(prefix, title, desc, ld, add)


def top(prefix, today):
    return (f'<div class="top"><div class="wrap">'
            f'<span class="date"><b>{day_ar(today)}</b>'
            f'<span class="dot"></span>القاهرة</span>'
            f'<nav class="nav-mini" aria-label="روابط الموقع">'
            f'<a href="{prefix}search.html">بحث</a>'
            f'<a class="hidesm" href="{prefix}about.html">عن الموقع</a>'
            f'<a class="hidesm" href="{prefix}data.html">أرقام التحرير</a>'
            f'<a href="{prefix}feed.xml">RSS</a></nav></div></div>')


_STAMP = None


def content_stamp():
    """ختم «آخر بناء» من المحتوى مش من الساعة (main، ٢/١ ٠٤:٤٦).
    المشكلة: `datetime.now()` جوه كل صفحة كان بيخلّي كل بناء يغيّر ٥٣٧ صفحة بسطر واحد،
    فـgit وIndexNow وlastmod يقولوا «الموقع اتغيّر كله» والصح «صفر».
    الحل: أحدث `published_at` في editorial/ — البناء بلا تغيير محتوى = نفس الختم = صفر diff.
    الاختبار: بناءين ورا بعض من غير تغيير → المرة التانية ٠ ملف متغيّر."""
    global _STAMP
    if _STAMP is None:
        import glob
        best = ""
        ed = os.path.join(os.path.dirname(HERE), "editorial")
        for f in glob.glob(os.path.join(ed, "*.json")):
            try:
                r = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(r, dict):
                continue
            v = r.get("published_at") or ""
            if v and v > best:
                best = v
        d = None
        if best:
            try:
                d = datetime.fromisoformat(best)
            except Exception:
                d = None
        _STAMP = time_ar(d.astimezone(CAIRO)) if d else time_ar(datetime.now(CAIRO))
    return _STAMP


def mast(prefix, today, count, small=False):
    words = ''.join(
        f'<span class="w" style="--w:{i}"><span class="wi">{w}</span></span>' + (' ' if i < 3 else '')
        for i, w in enumerate(SITE_NAME.split()))
    cls = 'mast small' if small else 'mast'
    return (f'<header class="{cls}"><div class="wrap"><div class="inner">'
            f'<div class="side r"><b>صحيفة مستقلة</b>الخبر بمصادره<br>والزاوية عندنا</div>'
            f'<a aria-label="{SITE_NAME} — الصفحة الرئيسية" class="brand" href="{prefix}index.html">'
            f'{MARK}<span class="word">{words}<span aria-hidden="true" class="dot"></span></span></a>'
            f'<div class="side l"><b>عدد {day_ar(today).split()[0]}</b>'
            f'آخر بناء {content_stamp()}</div>'
            f'<p class="tag">كل حدث يستاهل صفحة: الخبر بالعربي، بمصادره، وزاويتنا</p>'
            f'<p class="edition">{MARK}<span><b>{count} صفحة</b> في هذا العدد</span>'
            f'<span>القاهرة</span><span>يوميّاً</span></p>'
            f'<div class="rule2"></div></div></div></header>')


def nav(prefix, active='', present=None):
    links = [f'<a class="s" href="{prefix}index.html" style="--i:0">الرئيسية</a>']
    for i, (name, key) in enumerate(SECTIONS, 1):
        if present is not None and name not in present:
            continue
        cur = ' aria-current="page"' if name == active else ''
        links.append(f'<a class="s"{cur} href="{prefix}qism/{key}/index.html" style="--i:{i}">{name}</a>')
    # 2026-12-25: لينك الفهرس في الهيدر على كل صفحة: جوجل مبتجيبش الخريطة من الهوست،
    # فالاكتشاف بيبقى باللينكات واللينك ده هو الباب.
    links.append(f'<a class="s idx" href="{prefix}all/">كل الصفحات</a>')
    # 2026-12-31 (مسار ١٠، وكيل ١٢٤): لينك «الفهرس الكامل» (all-pages.html) بيتولّد هنا مع الـnav.
    # قبل كده كان بيتحط بعد البناء بسكربت .github/ala_ras_all_pages.py، وأي rebuild بيعيد توليد
    # الـnav فبيمسحه — قياس 31/12: اللينك موجود 8:56م ومختفي 9:57م. توليده هنا بيخليه ثابت.
    links.append(f'<a class="s idx" href="{prefix}all-pages.html">الفهرس الكامل</a>')
    # ٢/١ ٠٩:٣١ (main): صفحات الترند كانت مقطوعة — مفيش لينك من الموقع ليها. الفهرس اللي
    # وكيل الترند بيولّده (`trends/`) بيوصل لـ٢٩٨ من ٣٠٧، فلينك واحد من الـnav بيخلي
    # كل صفحة ترند على بُعد خطوتين من الرئيسية (الرئيسية → فهرس الترند → الصفحة).
    links.append(f'<a class="s idx" href="{prefix}trends/">ترند</a>')
    return (f'<nav aria-label="الأقسام" class="nav"><div class="wrap">' + ''.join(links)
            + f'<span class="grow">{THEME_BTN}{SEARCH_ICON.format(p=prefix)}</span></div></nav>')


def footer(prefix, present=None):
    # قسم من غير ولا صفحة مش بيتحط في التذييل: اللينك المكسور أسوأ من غياب القسم
    secs = ''.join(f'<li><a href="{prefix}qism/{k}/index.html">{n}</a></li>'
                   for n, k in SECTIONS if present is None or n in present)
    return (f'</main><footer><div class="wrap"><div class="fgrid">'
            f'<div><a class="fbrand" href="{prefix}index.html">{SITE_NAME}'
            f'<span aria-hidden="true" class="dot"></span></a>'
            f'<p>صفحة لكل حدث يستاهل، مش لكل خبر. كل صفحة بتتنشر بعد بوابة تحريرية: عنوان عربي، '
            f'مصدرين مستقلين، اقتباس منسوب لو المصدر فيه، وزاوية مكتوبة عندنا. مفيش زاوية = مفيش صفحة.</p></div>'
            f'<div><h4>الأقسام</h4><ul>{secs}</ul></div>'
            f'<div><h4>الموقع</h4><ul>'
            f'<li><a href="{prefix}about.html">عن الموقع وقواعد النشر</a></li>'
            # ٢٩/١٢: صفحة المحرر المسؤول كانت يتيمة — about.html مش في الخريطة، فكل
            # لينكاتها ما بتتحسبش. الربط من فوتر المقال (وهو في الخريطة) بيحلها من كل صفحة.
            f'<li><a href="{prefix}author/mohamed-salah/index.html">المحرر المسؤول</a></li>'
            f'<li><a href="/properties/">فهرس المواقع</a></li>'
            f'<li><a href="{prefix}editorial-method.html">طريقة التحرير والمصادر</a></li>'
            f'<li><a href="{prefix}privacy.html">الخصوصية والكوكيز</a></li>'
            f'<li><a href="{prefix}terms.html">شروط الاستخدام</a></li>'
            f'<li><a href="{prefix}disclaimer.html">إخلاء المسؤولية</a></li>'
            f'<li><a href="{prefix}search.html">بحث في الصفحات</a></li>'
            f'<li><a class="hidesm" href="{prefix}data.html">أرقام التحرير</a></li>'
            f'<li><a href="{prefix}sitemap.xml">خريطة الموقع</a></li>'
            f'<li><a href="{prefix}credits.html">مصادر الصور وحقوقها</a></li>'
            f'<li><a href="{prefix}share-cards.html">كروت المشاركة</a></li>'
            f'<li><a href="{prefix}feed.xml">خلاصة RSS</a></li></ul></div>'
            f'<div><h4>التحرير</h4><ul>'
            f'<li>تصحيحات: <a href="{prefix}contact.html">صفحة التواصل</a></li>'
            f'<li>الصور بترخيص حر أو مولّدة ومكتوب عليها</li>'
            f'<li>عدّاد زيارات مجمّع بدون كوكيز (GoatCounter)</li></ul></div></div>'
            f'<div class="fbottom"><span>© {datetime.now(CAIRO).year} {SITE_NAME} — كل الحقوق محفوظة</span>'
            f'<span>الصفحات ثابتة، مفيش تسجيل دخول، والعدّاد بدون كوكيز أو تعريف شخصي</span>'
            f'<span class="mail"><a href="{prefix}contact.html">تواصل مع التحرير</a></span>'
            f'</div></div></footer>'
            f'<div class="toast" id="toast" role="status" aria-live="polite"></div>'
            f'<script src="{prefix}app.js" defer></script>'
            f'<script src="{prefix}motion.js" defer></script>'
            + (SOCIAL_TAG if (ADS_ON and not SENSITIVE_PAGE) else '')
            + f'<script data-goatcounter="https://alasrkol-daqiqa.goatcounter.com/count"'
            f' async src="//gc.zgo.at/count.js"></script>'
            f'<script src="{prefix}ala-share.js" defer></script></body></html>')


# ------------------------------------------------------------------ pictures

def live_pages(site):
    """عدد الصفحات الحيّة على الشجرة — نفس اللي الخريطة بتعدّه، مش عدد اللي اترسم في الجولة دي.
    صفحة موجودة ومخدّمة للقارئ بتتحسب، حتى لو سجلها لسه محتاج شغل."""
    # 2026-12-28: العدّاد كان بيعدّ صفحات الفهرس (blogger/ trends/ all/) وصفحات السحب
    # (editorial-retracted/ بقالب noindex) كأنها مقالات، فيطلع 164 مقابل 163 في التدقيق
    # mismatch كل يوم. العدّاد بقى بيعدّ اللي القارئ بيعتبره صفحة خبر: مش فهرس.
    # الـ`noindex` مش استثناء من العدّ: الصفحة على الموقع بتتحسب.
    # 2026-12-28 19:03 (main): 'en' joins the list. The English editions hub is an index page -
    # it lists the translated articles - and the counter read it as one more news page, so the
    # number stayed 142 while the audit said 141. An index is not an article in either language.
    keep = {'qism', 'author', 'img', 'fonts', 'share', 'tools', 'data', 'editorial', 'docs',
            'assets', 'screenshots', 'preview', 'blogger', 'trends', 'all', 'en'}
    site = site or '.'
    n = 0
    try:
        for name in os.listdir(site):
            full = os.path.join(site, name)
            if (not os.path.isdir(full) or name in keep or name.startswith('.')
                    or name.startswith('trend-')):
                continue
            idx = os.path.join(full, 'index.html')
            if not os.path.exists(idx):
                continue
            try:
                head = open(idx, encoding='utf-8').read(4000)
            except OSError:
                head = ''
            # 2026-12-28 20:49 (main 19:28، باتش ٢٥-د): noindex توجيه لجوجل، مش عدّاد صفحات.
            # صفحة سحب التحقيق (`jurf-al-sakhar-drone-strike`) موجودة والقارئ بيشوفها،
            # فبتتحسب. الفهارس (`blogger`, `all`, `trends`, `en` نفسها) مستثناة من `keep` فوق،
            # فمفيش فهرس بيتحسب مقال.
            n += 1
        # النسخ الإنجليزية متداخلة (en/<slug>/) وبتتحسب في الخريطة كمقال، فبتتحسب هنا كمان
        # وإلا العدّاد يطلع 160 والخريطة 162 والتدقيق mismatch كل يوم.
        en = os.path.join(site, 'en')
        if os.path.isdir(en):
            for name in os.listdir(en):
                if os.path.exists(os.path.join(en, name, 'index.html')):
                    n += 1
    except OSError:
        pass
    return n or len([])



_LIVE_SEC = {}


def live_section_counts(site):
    """عدد الصفحات المخدّمة في كل قسم، وكل صفحة بتتحسب مرة واحدة بالظبط.

    2026-12-28 19:29 (باتش ٢٥-ج، معاد تطبيقه بعد ما الملف اترجع لنسخة أقدم): الدالة كانت بتستثني
    أي صفحة فيها `noindex`، و`blogger` و`jurf-al-sakhar-drone-strike` (صفحة سحب تحقيق) الاتنين
    noindex — فالاتنين كانوا بيختفوا من الجدول، والجدول قال ١٣٨ والإجمالي ١٤١. المشكلة كانت
    **تصنيف ناقص**، مش حساب غلط. كل مجلد فيه `index.html` بيتحسب مرة واحدة: قسمه من الـcrumb،
    وإلا من خريطة الباني (للنسخ الإنجليزية اللي ملهاش crumb قسم)، وإلا من `data/daily-services.json`
    (الصفحات اليومية بتعلن قسمها بالعربي هناك)، وإلا «تصحيح»، وإلا «خدمة» —
    ومفيش صفحة بتختفي ومفيش صفحة بتتحسب مرتين.
    """
    key_site = site or '.'
    if key_site in _LIVE_SEC:
        return _LIVE_SEC[key_site]
    counts = {k: 0 for _, k in SECTIONS}
    counts['تصحيح'] = 0
    counts['خدمة'] = 0
    keep = {'qism', 'author', 'img', 'fonts', 'share', 'tools', 'data', 'editorial', 'docs',
            'assets', 'screenshots', 'preview', 'blogger', 'trends', 'all', 'en'}
    # الخريطة بتتكتب في `ala-ras-build/data/` (اللي gen.py بيكتب فيه)، مش في مجلد الموقع —
    # بنجرّب المكانين، ولو مش موجودة بنكمّل بالـcrumb لوحده بدل ما نقع ساكت.
    _secmap = {}
    for _cand in (os.path.join(key_site, 'data', 'page-sections.json'),
                  os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'data', 'page-sections.json')):
        try:
            _secmap = json.load(open(_cand, encoding='utf-8')).get('sections') or {}
        except (OSError, ValueError):
            continue
        if _secmap:
            break
    # 2026-12-28 21:16: الصفحات اليومية (الدولار · الطقس · أخبار مصر) بتعلن قسمها بالعربي
    # في data/daily-services.json. من غير الشاهد ده بتسقط في «خدمة» مع إن قسمها مكتوب على الموقع.
    # نفس ترتيب البحث بتاع `_secmap`: الملف بيتكتب في `ala-ras-build/data/` مش في مجلد الموقع،
    # فبنحاول المكانين. من غير كده الشاهد بيسقط ساكت و«خدمة» بيفضل زي ما هو.
    _ar2key = {name: key for name, key in SECTIONS}
    _daily = {}
    for _cand in (os.path.join(key_site, 'data', 'daily-services.json'),
                  os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'data', 'daily-services.json')):
        try:
            _pages = json.load(open(_cand, encoding='utf-8')).get('pages') or []
        except (OSError, ValueError):
            continue
        for _p in _pages:
            _k = _ar2key.get(str(_p.get('section') or '').strip())
            if _k:
                _daily[str(_p.get('slug') or '')] = _k
        if _daily:
            break
    def _classify(html, slug):
        m2 = re.search(r'class="crumbs">.{0,400}?qism/([a-z-]+)/index\.html', html, re.S)
        if m2 and m2.group(1) in counts:
            return m2.group(1)
        if _secmap.get(slug) in counts:
            return _secmap[slug]
        if _daily.get(slug) in counts:
            return _daily[slug]
        if re.search(r'class="crumbs">.{0,400}?تصحيح', html, re.S):
            return 'تصحيح'
        return 'خدمة'
    try:
        for name in sorted(os.listdir(key_site)):
            full = os.path.join(key_site, name)
            if (not os.path.isdir(full) or name in keep or name.startswith('.')
                    or name.startswith('trend-')):
                continue
            idx = os.path.join(full, 'index.html')
            if not os.path.exists(idx):
                continue
            try:
                html = open(idx, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            counts[_classify(html, name)] += 1
        en = os.path.join(key_site, 'en')
        if os.path.isdir(en):
            for name in sorted(os.listdir(en)):
                idx = os.path.join(en, name, 'index.html')
                if not os.path.exists(idx):
                    continue
                try:
                    html = open(idx, encoding='utf-8', errors='ignore').read()
                except OSError:
                    continue
                counts[_classify(html, 'en/' + name)] += 1
    except OSError:
        pass
    _LIVE_SEC[key_site] = counts
    return counts

def is_plate(a):
    """لوحة مصممة؟ السجل بيقولها في الترخيص، ومحرك السجلات بيقولها في plate."""
    lic = a.get('license') or ''
    cap = a.get('caption') or ''
    return (bool(a.get('plate')) or bool(a.get('fallback'))
            or 'لوحة مصممة' in lic or 'من صنعنا' in lic or 'تصميم داخلي' in lic
            or 'لوحة' in cap)


def shot(a, prefix, site, ratio='r32', sizes='(max-width:760px) 100vw, 620px', loading='', widths=(400, 800, 1200)):
    """الصورة في إطار التصميم. المولّدة بتاخد سطرها تحت الصورة في نفس مكان الكريدت."""
    inner = img_tag(site, a, sizes, prefix, loading, widths=widths)
    if not has_image(site, a):
        return ('<div class="shot r32"><div class="genplate" role="img" '
                'aria-label="لا توجد صورة مرخّصة لهذا الخبر">'
                '<span class="gmark">ع</span></div></div>')
    return f'<div class="shot {ratio}">{inner}</div>'


def genline(a):
    if is_plate(a):
        return f'<span class="cap gen">{esc(PLATE_LABEL)}</span>'
    return f'<span class="cap gen">{esc(GEN_LABEL)}</span>' if a.get('generated') else ''


# ------------------------------------------------------------------ cards & lists

def n_src_num(a):
    return a.get("n_sources") or len(a.get("sources") or [])


def src_label(a):
    """الليبل اللي بيقول القارئ إيه: تغطية مستقلة ولا بيان واحد منقول في موقعين."""
    ind = (a.get("independence") or {})
    if ind.get("verdict") == "same_copy":
        return "بيان منقول في موقعين"
    return "%d مصادر" % n_src_num(a)


def card(a, prefix, site, i=0):
    return (f'<article class="card" data-reveal="img" style="--i:{i}">'
            f'<a class="shotlink" href="{prefix}{a["slug"]}/index.html" tabindex="-1" aria-hidden="true">'
            f'{shot(a, prefix, site, "r32", "(max-width:720px) 100vw, 380px", "lazy", widths=(400,))}</a>'
            f'<span class="kick">{esc(a["section"])}</span>'
            f'<h3><a href="{prefix}{a["slug"]}/index.html" '
            f'style="view-transition-name:vtt-{a["slug"]}">{esc(a["title"])}</a></h3>'
            f'<p class="dek">{esc(a["dek"])}</p>'
            f'<div class="meta"><time datetime="{attr(a["published"])}">{date_ar(dt(a))}</time>'
            f'<span class="sep">·</span><span class="src">{src_label(a)}</span></div>'
            f'{genline(a)}</article>')


def card_grid(stories, prefix, site, cols=3):
    return (f'<div class="grid{cols}">'
            + ''.join(card(a, prefix, site, i) for i, a in enumerate(stories)) + '</div>')


def sechead(title, more_href='', more_text=''):
    more = (f'<a class="more" href="{more_href}">{more_text} <i>←</i></a>' if more_href else '')
    return (f'<div class="sechead" data-reveal="rule"><h2>{title}</h2>{more}</div>')


def cover(a, prefix, site):
    """الغلاف: نفس الهوكس اللي motion.js بيدوّر عليها — cover-scene/data-scene، cover-media،
    cover-shade، cover-txt. من غير .cover-txt الطبقات مبتتحركش والنص بيفضل مخفي في الوضع المتحرك."""
    img = img_tag(site, a, '100vw', prefix, widths=(400, 800))
    # LCP: the hero is the largest element on the homepage and it was loading after
    # the fonts. Priority is set here, once, for every page that renders a cover.
    img = img.replace('<img ', f'<img fetchpriority="high" loading="eager" '
                               f'style="view-transition-name:vt-{a["slug"]}" ', 1)
    return (f'<section class="cover-scene" data-scene="cover">'
            f'<div class="cover"><div class="cover-media">{img}</div>'
            f'<div class="cover-shade"></div>'
            f'<div class="cover-in"><div class="top-line">'
            f'<div class="edition-rail"><span>العدد اليومي</span>'
            f'<b>{date_ar(datetime.now(CAIRO))}</b></div>'
            f'<div class="folio-c"><b>ع</b><span>على رأس كل دقيقة</span></div></div>'
            f'<div class="cover-txt"><span class="kick">{esc(a["section"])}</span>'
            f'<h1><a href="{a["slug"]}/index.html" style="view-transition-name:vtt-{a["slug"]}">'
            f'{wmask(a["title"])}</a></h1>'
            f'<p class="dek">{esc(a["dek"])}</p>'
            f'<div class="meta"><time datetime="{attr(a["published"])}">'
            f'{day_ar(dt(a))} · {time_ar(dt(a))}</time>'
            f'<span class="sep">·</span><span class="src">{src_label(a)}</span>'
            f'<span class="sep">·</span><span>{read_time(a)} دقايق قراءة</span></div>'
            + (f'<div class="meta"><span class="gen">{esc(GEN_LABEL)}</span></div>'
               if a.get('generated') else '')
            + f'<a class="cue" href="{a["slug"]}/index.html">اقرأ الصفحة <i>←</i></a></div>'
            f'</div></div></section>')


def coverlines(stories, prefix):
    """أربع سطور تحت الغلاف — .coverlines، أربع أعمدة على الديسكتوب واتنين على الموبايل."""
    rows = ''.join(
        f'<a href="{prefix}{a["slug"]}/index.html"><span class="t">{esc(a["title"])}</span>'
        f'<span class="s"><b>{esc(a["section"])}</b> · {src_label(a)}</span></a>'
        for a in stories[:4])
    return f'<div class="coverlines">{rows}</div>'


def leadside(stories, prefix):
    rows = ''.join(
        f'<a href="{prefix}{a["slug"]}/index.html">'
        f'<span class="s">{esc(a["section"])}</span>'
        f'<span class="t">{esc(a["title"])}</span></a>' for a in stories)
    return f'<div class="leadside">{rows}</div>'


def log_block(stories, prefix):
    # تقسيم بالتتابع مش بالتناوب: التناوب كان بيحط الأحدث في العمود الأول والتاني بالتبادل،
    # فالأرشيف كان بيقرا 24 ديسمبر ثم 23 ثم 24 تاني. كل عمود دلوقتي مقطع متصل من الأحدث للأقدم.
    n = len(stories)
    per = (n + 2) // 3 if n else 0
    cols = [stories[i * per:(i + 1) * per] for i in range(3)] if per else [[], [], []]
    html = []
    # last_day برّه حلقة الأعمدة: السجل مقطوع لثلاث أعمدة بس هو قائمة واحدة،
    # فكان كل عمود بيفتح بيوم جديد ويكتب «الخميس» تاني لنفس اليوم.
    last_day = None
    for col in cols:
        items = []
        for a in col:
            d = dt(a).date()
            if d != last_day:
                # التاريخ كان بيتكتب مرتين في نفس الليبل (يوم الأسبوع + التاريخ، وبعده التاريخ تاني).
                items.append(f'<li class="daylab">{day_ar(datetime(d.year, d.month, d.day, tzinfo=CAIRO))}</li>')
                last_day = d
            items.append(f'<li><time>{time_ar(dt(a))}</time><div>'
                         f'<a href="{prefix}{a["slug"]}/index.html">{esc(a["title"])}</a>'
                         f'<span class="s">{esc(a["section"])} · {src_label(a)}</span></div></li>')
        html.append(f'<div class="logcol"><ul>{"".join(items)}</ul></div>')
    return ('<section class="log"><div class="wrap">'
            + sechead('السجل — كل ما نشرناه', f'{prefix}search.html', 'بحث في الصفحات')
            + f'<div class="stamp"><span class="pulse"></span>آخر بناء {content_stamp()} '
              f'بتوقيت القاهرة · الصفحة بتتحدّث كل ساعة</div>'
            + f'<div class="loggrid">{"".join(html)}</div></div></section>')


def plate(stories, prefix):
    """لوحة الرقم: رقم محسوب من الصفحات نفسها، مش رقم تصميم. الرابط لصفحة الأرقام."""
    srcs = sum(n_src(a) for a in stories)
    n = len(stories)
    return (f'<section class="plate" data-reveal="plate"><div class="wrap"><div class="plate-in">'
            f'<div class="plab">{MARK}<span>رقم العدد</span></div>'
            f'<div><div class="pnum">{srcs}<small>مصدر</small></div>'
            f'<p class="pcap">مجموع المصادر المربوطة في {n} صفحة منشورة. كل مصدر مربوط بموضعه في '
            f'الصفحة، ومفيش صفحة بتنشر بمصدر واحد.</p>'
            f'<div class="psrc">الأرقام محسوبة من الموقع نفسه'
            f'<a href="{prefix}data.html">صفحة أرقام التحرير</a></div></div>'
            f'<a class="pgo" href="{prefix}data.html">شوف الأرقام</a>'
            f'</div></div></section>')


def tape(stories, prefix):
    items = ''.join(f'<a href="{prefix}{a["slug"]}/index.html">{esc(a["title"])}</a>'
                    f'<span class="dash">·</span>' for a in stories[:12])
    return (f'<div class="tape" aria-hidden="true"><div class="tape-shift">'
            f'<div class="tape-in">{items}</div><div class="tape-in">{items}</div></div></div>')


def angle_strip(a, prefix):
    return (f'<section class="angle-strip"><div class="wrap"><div class="in">'
            f'<div class="lab">زاوية «{SITE_NAME}»<span>الزاوية اللي مكتوبة عندنا</span></div>'
            f'<p>{esc(a["angle"])}</p>'
            f'<a class="go" href="{prefix}{a["slug"]}/index.html">اقرأ الصفحة</a>'
            f'</div></div></section>')


def river(stories, prefix, site):
    out = []
    for name, key in SECTIONS:
        sec = [a for a in stories if a['section'] == name][:3]
        if not sec:
            continue
        top = sec[0]
        rest = ''.join(f'<li><a href="{prefix}{a["slug"]}/index.html"><span class="t">'
                       f'{esc(a["title"])}</span><span class="s">{time_ar(dt(a))}</span></a></li>'
                       for a in sec[1:])
        out.append(f'<div class="secblk"><h3><a href="{prefix}qism/{key}/index.html">{name}</a>'
                   f'<a class="m" href="{prefix}qism/{key}/index.html">كل {name} ←</a></h3>'
                   f'<div class="top"><div><h4><a href="{prefix}{top["slug"]}/index.html">'
                   f'{esc(top["title"])}</a></h4><p>{esc(top["dek"])}</p></div>'
                   f'<a class="shotlink" href="{prefix}{top["slug"]}/index.html">{shot(top, prefix, site, "r43", "150px", widths=(400,))}</a>'
                   f'</div><ul>{rest}</ul></div>')
    return f'<div class="river">{"".join(out)}</div>'


# ------------------------------------------------------------------ pages

EN_CHROME = {
    'home': 'Home', 'all': 'All pages', 'sources': 'Sources', 'numbers': 'Key numbers',
    'context': 'Background', 'angle': "Our angle", 'related': 'Related pages',
    'read': 'min read', 'published': 'Published', 'meaning': 'What it means',
    'menu': 'Sections', 'ar': '\u0627\u0642\u0631\u0623 \u0628\u0627\u0644\u0639\u0631\u0628\u064a',
}


def en_page(site, a, stories, prefix='../'):
    """صفحة المقال بالإنجليزية: LTR، نفس الكلاسات، chrome إنجليزي قصير."""
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = True   # مفيش إعلانات ولا وحدات على الصفحات الإنجليزية لحد ما تتراجع
    d = dt(a)
    paras = ''.join(('<p class="lede">%s</p>' % esc(p)) if i == 0 else ('<p>%s</p>' % esc(p))
                    for i, p in enumerate(a.get('paras') or []))
    nums = ''
    if a.get('numbers'):
        nums = ('<div class="figures">' + ''.join(
            '<div class="row"><span class="k">%s</span><span class="v">%s</span></div>'
            % (esc(k), esc(v)) for k, v in a['numbers']) + '</div>')
    q = a.get('quote') or {}
    quote = ''
    if q.get('text'):
        # اقتباس أجنبي: الترجمة في البلوك، والأصل في سطر مختصر + details معلَّم إنه ترجمة.
        _qt = q.get('text_ar') or q['text']
        _mean = re.sub(r'^\s*(?:يعني\s*إيه|المعنى|يعني)\s*[:：]\s*', '', (q.get('meaning') or ''))
        _tr = ''
        if q.get('translated'):
            # ١/١ ١٠:٠٨ (main، ١/١ ٠٣:٣٠): الترجمة في البلوك، ومعاها في نفس المكان لافتة
            # «مترجم عن المصدر» + النص الأصلي + لينك المصدر. قبل كده كانت «ترجمةً عن X»
            # والنص الأصلي في details مقفول، واللينك في الـcite بس.
            _o = (q.get('translation_source_text') or q.get('orig') or '').strip()
            _ou = (q.get('url') or q.get('cite_url')
                   or ((q.get('translation_of') or {}).get('url')) or '').strip()
            _ol = (f' — <a href="{attr(_ou)}" rel="noopener nofollow" target="_blank">'
                   f'النص الأصلي عند المصدر</a>') if _ou.startswith('http') else ''
            _tr = ('<p class="qtr"><span class="trlab">مترجم عن المصدر</span>' + _ol + '</p>'
                   # النص الأصلي إنجليزي في صفحة عربية: من غير اتجاه صريح بيطلع مقلوب.
                   # الستايل هنا مش في CSS لأن `ala-extra.css` مش من ملفاتي.
                   + (f'<p class="qorig" dir="ltr" lang="en" style="direction:ltr;text-align:left;'
                      f'font-size:13px;line-height:1.75;color:#57534b;margin:2px 0 8px">{esc(_o)}</p>'
                      if _o else ''))
        elif q.get('text_ar'):
            _orig = (q.get('orig') or q.get('text') or '')
            _tr = ('<p class="qtr"><span class="trlab">ترجمةً عن %s</span> · النص الأصلي: «%s»</p>'
                   '<details class="qorig"><summary>الأصل الكامل</summary><p dir="ltr" lang="en">%s</p></details>'
                   % (esc(q.get('outlet') or ''), esc(_orig), esc(_orig)))
        quote = ('<div class="pull"><span class="qmark">”</span><blockquote>%s</blockquote>'
                 '<cite>%s%s</cite>%s%s</div>') % (
            esc(_qt), esc(q.get('speaker') or ''),
            (f' · <a href="{attr(q["url"])}" rel="noopener nofollow" target="_blank">{esc(q.get("outlet") or "")}</a>'
             if q.get('url') else ''), _tr,
            (f'<p class="mean"><b>{EN_CHROME["meaning"]}</b>{esc(_mean)}</p>'
             if _mean else ''))
    srcs = ''.join(
        '<li><div><div class="t"><a href="%s" rel="noopener nofollow" target="_blank">%s</a></div>'
        '<div class="o">%s</div></div></li>' % (attr(s['url']), esc(s['title']), esc(s.get('outlet') or ''))
        for s in (a.get('sources') or []))
    sources = (f'<div class="srcs"><h4>{EN_CHROME["sources"]}</h4><ol>{srcs}</ol></div>') if srcs else ''
    angle = (f'<div class="ang"><span class="lab">{EN_CHROME["angle"]}</span><p>{esc(a["angle"])}</p></div>'
             if a.get('angle') else '')
    ctx = ''
    if a.get('context'):
        ctx = ('<div class="context"><h4>%s</h4><ul>%s</ul></div>' % (
            EN_CHROME['context'], ''.join('<li>%s</li>' % esc(c) for c in
                                           ([a['context']] if isinstance(a['context'], str) else a['context']))))
    hero = ('<div class="hero"><figure><div class="shot r219"><div class="genplate">'
            '<span class="gmark">ع</span></div></div><figcaption>'
            '<span class="credit">Design panel by the site — not a picture of the event</span>'
            '</figcaption></figure></div>')
    ar_href = (prefix + a["ar_slug"] + "/") if a.get('ar_slug') else prefix
    body = (head(prefix, f'{a["title"]} · {SITE_NAME}', a.get('dek') or a['title'])
            + '</head>\n<body class="sensitive">'
            + f'<a class="skip" href="#main">Skip to content</a>'
            + f'<div class="top"><div class="wrap"><div class="nav-mini">'
              f'<a href="{prefix}">{EN_CHROME["home"]}</a>'
              f'<a href="{prefix}all/">{EN_CHROME["all"]}</a>'
              f'<a href="{ar_href}" hreflang="ar" lang="ar">{EN_CHROME["ar"]}</a></div></div></div>'
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + f'<main id="main"><div class="wrap"><p class="crumbs">'
              f'<a href="{prefix}">{EN_CHROME["home"]}</a><span class="sl">›</span>'
              f'<span>{esc(a.get("section_en") or a.get("section") or "")}</span></p>'
              f'<header class="ahead"><span class="kick">{esc(a.get("section_en") or "")}</span>'
              f'<h1>{esc(a["title"])}</h1>'
              f'<div class="stand"><p class="dek">{esc(a.get("dek") or "")}</p></div>'
              f'<div class="meta"><time datetime="{attr(a["published"])}">{d.strftime("%d %B %Y")}</time>'
              f'<span class="sep">·</span><span>{max(1, round(len(" ".join(a.get("paras") or [])) / 900))} {EN_CHROME["read"]}</span>'
              f'</div></header></div>'
            + hero
            + f'<div class="wrap"><div class="abody"><div><div class="prose">{paras}</div>'
              f'{quote}{ctx}{nums}{sources}{angle}</div></div></div>'
            + f'<footer><div class="wrap"><div class="fbottom">'
              f'<span>© {datetime.now(CAIRO).year} {SITE_NAME}</span>'
              f'<span><a href="{ar_href}" hreflang="ar" lang="ar">{EN_CHROME["ar"]}</a></span>'
              f'</div></div></footer></main></body></html>')
    # head() بيكتب <html dir="rtl" lang="ar"> واحد للموقع كله؛ الصفحة دي LTR.
    body = body.replace('<html dir="rtl" lang="ar">', '<html dir="ltr" lang="en">', 1)
    return body


def bulletin_block(prefix=''):
    """ملخص صوتي واحد في الرئيسية: مشغّل + النص المكتوب. البيانات من data/bulletins.json.
    الارتفاع محجوز في ala-extra.css قبل التحميل، فالمشغّل مايحصلش بيه إزاحة لما يوصل."""
    rows = _audit_json("../data/bulletins.json") or []
    if not isinstance(rows, list) or not rows:
        return ''
    # 2026-12-28 (main، ١٢:٥٤): «ملخص اليوم» كان بيعرض نشرة ٢٥/١٢ والقارئ بيدوس play
    # فيسمع الخميس. القاعدة: البلوك بيظهر بس لو النشرة بتاريخ النهاردة (القاهرة)،
    # وإلا بيتخفي بدل ما يعلن نفسه كاذب.
    today = datetime.now(CAIRO).strftime('%Y-%m-%d')
    rows = [r for r in rows if isinstance(r, dict) and (r.get('date') or '') == today]
    if not rows:
        return ''
    b = rows[0]
    if not b.get('file'):
        return ''
    paras = ''.join('<p>%s</p>' % esc(t) for t in (b.get('transcript') or []))
    return ('<section class="band tight bulletin"><div class="wrap"><div class="bcard">'
            '<div class="btop"><span class="bkick">ملخص صوتي</span>'
            '<h2>%s</h2><span class="bmeta">%s · %s</span></div>'
            '<audio controls preload="metadata" src="%s%s"></audio>'
            '<details class="btrans"><summary>النص المكتوب للملخص</summary>%s</details>'
            '</div></div></section>') % (
        esc(b.get('title') or 'ملخص اليوم'),
        esc(b.get('date') or ''), esc(b.get('duration') or ''),
        prefix, attr(b['file']), paras)


def brief_player(prefix=''):
    """مشغّل الموجز الصوتي اليومي على الرئيسية. الملف بيتحدد من data/brief-audio.json لو موجود."""
    try:
        cfg = json.load(open(os.path.join(HERE, '..', 'data', 'brief-audio.json'), encoding='utf-8'))
    except Exception:
        return ''
    src = (cfg.get('src') or '').strip()
    if not src:
        return ''
    dur = int(cfg.get('duration') or 0)
    mm, ss = divmod(dur, 60)
    title = esc(cfg.get('title') or 'الموجز الصوتي اليومي')
    ep = esc(cfg.get('episode') or '')
    return (f'<section class="band tight" aria-labelledby="ala-brief-h"><div class="wrap">'
            f'<div class="ala-listen ala-listen--hero" data-playing="false" data-src="{attr(prefix + src)}" '
            f'data-duration="{dur}" data-download="{attr(src.rsplit("/", 1)[-1])}">'
            f'<div class="ala-listen__head"><span class="ala-listen__lab"><i></i>الموجز الصوتي اليومي</span>'
            f'<span class="ala-listen__time" data-time>0:00 / {mm}:{ss:02d}</span></div>'
            f'<p class="ala-listen__ep" id="ala-brief-h">{ep}</p>'
            f'<p class="ala-listen__title">{title}</p>'
            '<div class="ala-listen__row">'
            '<button class="ala-listen__play" type="button" aria-label="تشغيل الموجز">'
            '<svg class="ala-ico-play" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>'
            '<svg class="ala-ico-pause" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>'
            '</button>'
            '<div class="ala-listen__seekwrap"><input class="ala-listen__seek" type="range" min="0" max="100" '
            'step="0.1" value="0" aria-label="شريط التقدّم" aria-valuetext="0:00"></div>'
            '<div class="ala-listen__tools">'
            '<button class="ala-listen__sp" type="button" data-rate="0.75" aria-pressed="false">0.75×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1" aria-pressed="true">1×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1.25" aria-pressed="false">1.25×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1.5" aria-pressed="false">1.5×</button>'
            f'<a class="ala-listen__dl" href="{attr(prefix + src)}" download="{attr(src.rsplit("/", 1)[-1])}" aria-label="تحميل الموجز الصوتي">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16"/></svg>'
            '<span>تحميل</span></a></div>'
            f'<audio preload="metadata" src="{attr(prefix + src)}"></audio>'
            '</div></div></div></section>')


# 2026-12-27 (main): الصفحات اليومية (الدولار/الطقس/الأهلي/أخبار مصر) كانت بتظهر بس كسطر في
# قايمة زمنية، فمفيش مكان ثابت ليها والزائر ما بيلاقيهاش. البلوك ده بيديها لينك ثابت من
# الرئيسية ومن صفحة قسمها. البيانات في data/daily-services.json: لينك واحد لكل slug،
# والستايل inline لأن ala-extra.css بتاع وكيل تاني ومش بتاعي.
DAILY_SERVICES_FILE = os.path.join(os.path.dirname(HERE), 'data', 'daily-services.json')


def daily_services(section=None):
    try:
        with open(DAILY_SERVICES_FILE, encoding='utf-8') as f:
            rows = json.load(f).get('pages') or []
    except (OSError, ValueError):
        return []
    if section:
        rows = [r for r in rows if r.get('section') == section]
    return rows


def daily_services_block(prefix, section=None):
    """بلوك ثابت للصفحات اليومية. كل عنوان هو عنوان الصفحة نفسه، واللينك صيغة المجلد."""
    rows = daily_services(section)
    if not rows:
        return ''
    items = ''.join(
        '<li style="list-style:none">'
        f'<a href="{prefix}{r["slug"]}/" style="display:block;padding:12px 14px;border:1px solid '
        'rgba(128,128,128,.35);border-radius:10px;text-decoration:none">'
        f'<b style="display:block;font-size:1.05rem">{esc(r["title"])}</b>'
        f'<span style="display:block;font-size:.85rem;opacity:.75;margin-top:4px">{esc(r.get("note") or "")}</span>'
        '</a></li>'
        for r in rows)
    return ('<section class="band tight"><div class="wrap">'
            + sechead('خدمات يومية')
            + '<ul style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));'
              f'gap:10px;margin:0;padding:0">' + items + '</ul></div></section>')


def own_sites_block():
    """٢٩/١٢ (main): تلات أقسام على مواقعها — اللينك في نص الصفحة مش في الفوتر.
    المسارات مطلقة من الجذر لأن الموقع ده متفرّع تحت /ala-ras-kol-daqiqa/."""
    rows = [
        ('/molakhas/', 'ملخّص', 'ملخصات ودروس وبنك أسئلة لكل مادة وسنة دراسية، من الابتدائي للثانوي'),
        ('/shop/', 'أوبن شيلف', 'منتجات بمواصفات المصنّع نفسه، مقارنة بالموديل والرقم'),
        ('/eyadtek/', 'عيادتك', 'دليل العيادات والمراكز الطبية في مصر بالتخصص والمحافظة'),
    ]
    items = ''.join(
        '<li style="list-style:none">'
        f'<a href="{href}" style="display:block;padding:12px 14px;border:1px solid '
        'rgba(128,128,128,.35);border-radius:10px;text-decoration:none">'
        f'<b style="display:block;font-size:1.05rem">{esc(name)}</b>'
        f'<span style="display:block;font-size:.85rem;opacity:.75;margin-top:4px">{esc(note)}</span>'
        '</a></li>'
        for href, name, note in rows)
    return ('<section class="band tight"><div class="wrap">'
            + sechead('أقسام بموقعها المستقل')
            + '<p style="margin:0 0 12px;line-height:1.9">'
              'تلات أقسام بتتحدّث على مواقعها، وكل واحد فيهم له صفحته الكاملة.</p>'
            + '<ul style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));'
              'gap:10px;margin:0;padding:0">' + items + '</ul></div></section>')


def home_page(site, stories):
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    global POPUNDER_OK
    POPUNDER_OK = True
    prefix = ''
    present = {a['section'] for a in stories}
    # ٣٠/١٢ ١٢:١٤ (main): الرئيسية ترتيبها تاريخي — «موقع أخبار بيعرض خبر أمس فوق خبر النهاردة
    # بيدّي القارئ انطباع إن الموقع واقف». قبل كده الـlead كان بيتخطى أي خبر صورته لوحة مولّدة
    # أو مصممة، فخبر أمس بصورة حقيقية كان بيقعد فوق خبر النهاردة. اتقاس على المخدوم 12:14:
    # أول <time> في الرئيسية 2026-12-29T06:04 والتاني 2026-12-30T11:15.
    # القاعدة: التاريخ الأول، والـscore كسر تعادل بس. الصورة مش سبب لتقديم خبر أقدم.
    lead = stories[0]
    rest = [a for a in stories if a['slug'] != lead['slug']]
    side = rest[:4]
    latest = rest[:3]
    with_angle = next((a for a in stories if a.get('angle')), None)
    # 2026-12-25 (main): الموجز اليومي الصوتي لخط تاني — مشغّل واحد على الرئيسية، وهو بتاعهم.
    # مشغّلنا اتشال من الرئيسية، وملف audio/daily-brief-…mp3 بيفضل، ومشغّلات المقالات زي ما هي.
    body = [bulletin_block(prefix), cover(lead, prefix, site), coverlines(side, prefix)]
    body.append(daily_services_block(prefix))
    body.append(own_sites_block())
    body.append('<section class="band tight"><div class="wrap">'
                + sechead('أحدث الصفحات', 'search.html', 'بحث في الموقع')
                + card_grid(latest, prefix, site) + '</div></section>')
    # ٣٠/١٢ ١٥:٣٠ (وكيل ١١٩): الرئيسية من الثمانية المفهرسين، وكانت الوحيدة من غير بلوك
    # «أحدث المقالات». اتقاس على المخدوم 15:26: ٧ من ٨ أقسام عندها البلوك، الرئيسية لأ.
    body.append('<section class="band tight"><div class="wrap">'
                + _latest_block(prefix, stories[:5]) + '</div></section>')
    _ad = ad_aside()
    if _ad:
        body.append('<section class="band tight"><div class="wrap">' + _ad + '</div></section>')
    body.append(log_block(stories[:15], prefix))
    body.append(tape(stories, prefix))
    body.append(plate(stories, prefix))
    if with_angle:
        body.append(angle_strip(with_angle, prefix))
    body.append('<section class="band"><div class="wrap">'
                + sechead('الأقسام', '', '') + river(stories, prefix, site) + '</div></section>')
    title = f'{SITE_NAME} — آخر الأخبار المشروحة بالعربي'
    return (head(prefix, title, TAGLINE, extra=PRO_MOTION_CSS) + '</head>\n<body>\n'
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories))
            + nav(prefix, '', present)
            + '<main id="main">' + ''.join(body) + PRO_MOTION_JS + footer(prefix, present))


def _audio_present(src):
    """الملف الصوتي موجود فعلًا؟ مشغّل على ملف مش موجود = رابط ميت على الصفحة."""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    dirs = [os.path.join(root, os.path.dirname(src)),
            os.path.join(os.path.dirname(root), 'ala-ras-kol-daqiqa', os.path.dirname(src))]
    if not any(os.path.isdir(d) for d in dirs):
        return True
    return any(os.path.exists(os.path.join(d, os.path.basename(src))) for d in dirs)


def listen_block(a, prefix='../'):
    """مشغّل الصوت للمقالة — ماركب الخط الصوتي (ala-listen)، بيظهر بس للسجلات اللي ليها audio.

    الماركب (HTML) هنا. السلوك (تشغيل، سحب، سرعة، تحميل) في ala-ras-kol-daqiqa/app.js
    في بلوك ala-listen — مش هنا، ومش جوه app.js كـHTML. اتلزق مرة جوه app.js وكسر الملف
    كله (SyntaxError) ووقّف البحث والثيم على ٦٦٨ صفحة.
    """
    au = a.get('audio') or {}
    src = (au.get('src') or '').strip()
    if not src:
        return ''
    if not _audio_present(src):
        return ''
    # ٣١/١٢: ٢٥ صفحة كانت بتطلع بمشغّل صوت وملفه ٤٠٤ — المشغّل بيعمل زرار وما بيسمعش حاجة،
    # وده أسوأ من مفيش مشغّل. مايتركبش غير لما الملف يكون موجود فعلاً على القرص.
    # لو مجلد الصوت نفسه مش موجود (بيئة مختلفة) السلوك القديم زي ما هو.
    _audio_dir = os.path.join(HERE, '..', '..', 'ala-ras-kol-daqiqa', 'audio')
    if os.path.isdir(_audio_dir) and not os.path.isfile(os.path.join(_audio_dir, src.rsplit('/', 1)[-1])):
        return ''
    dur = int(au.get('duration') or 0)
    mm, ss = divmod(dur, 60)
    dl = au.get('download') or src.rsplit('/', 1)[-1]
    title = esc(a.get('title') or '')
    return (f'<div class="ala-listen" data-playing="false" data-src="{attr(prefix + src)}" '
            f'data-duration="{dur}" data-download="{attr(dl)}">'
            f'<div class="ala-listen__head"><span class="ala-listen__lab"><i></i>اسمع الخبر</span>'
            f'<span class="ala-listen__time" data-time>0:00 / {mm}:{ss:02d}</span></div>'
            f'<p class="ala-listen__title">{title}</p>'
            '<div class="ala-listen__row">'
            '<button class="ala-listen__play" type="button" aria-label="تشغيل الصوت">'
            '<svg class="ala-ico-play" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>'
            '<svg class="ala-ico-pause" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>'
            '</button>'
            '<div class="ala-listen__seekwrap"><input class="ala-listen__seek" type="range" min="0" max="100" '
            'step="0.1" value="0" aria-label="شريط التقدّم" aria-valuetext="0:00"></div>'
            '<div class="ala-listen__tools">'
            '<button class="ala-listen__sp" type="button" data-rate="0.75" aria-pressed="false">0.75×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1" aria-pressed="true">1×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1.25" aria-pressed="false">1.25×</button>'
            '<button class="ala-listen__sp" type="button" data-rate="1.5" aria-pressed="false">1.5×</button>'
            f'<a class="ala-listen__dl" href="{attr(prefix + src)}" download="{attr(dl)}" aria-label="تحميل الملف الصوتي">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16"/></svg>'
            '<span>تحميل</span></a></div>'
            f'<audio preload="metadata" src="{attr(prefix + src)}"></audio>'
            '</div></div>')

def ar_clock12(hhmm):
    """«18:10» → «٦:١٠ م» — عرض بس؛ التخزين في السجل 24 ساعة."""
    try:
        h, m = [int(x) for x in str(hhmm).split(':')[:2]]
    except Exception:
        return str(hhmm)
    return '%d:%02d %s' % (h % 12 or 12, m, 'ص' if h < 12 else 'م')


def updates_block(ups):
    """بلوك «تحديثات» فوق المتن (main، ٢٨/١٢ ١٨:١٢).

    الأحدث فوق، كل تحديث: وقته بتوقيت القاهرة + سطر وصف + مصدره. البلوك ما بياخدش
    أكتر من ٤ سطور قبل «اقرأ التفاصيل»؛ الأقدم بيتلم في <details> تحته.
    """
    def _short(t, n=2):
        """أول جملتين بس — البلوك ملخص، مش نسخة تانية من المتن."""
        parts = [x for x in re.split(r'(?<=[.!؟])\s+', (t or '').strip()) if x]
        return ' '.join(parts[:n])

    def li(u):
        src = u.get('source') or ''
        txt = _short(u.get('text') or '')
        return ('<li><time>%s</time><b>%s</b>%s%s</li>' % (
            esc(ar_clock12(u.get('at') or '')), esc(u.get('line') or ''),
            (' ' + esc(txt)) if txt else '',
            (' <span class="usrc">%s</span>' % esc(src)) if src else ''))

    shown = ''.join(li(u) for u in ups[:4])
    rest = ''.join(li(u) for u in ups[4:])
    extra = ('<details class="umore"><summary>تحديثات أقدم</summary><ul>%s</ul></details>' % rest) if rest else ''
    return ('<section class="updates"><h2>تحديثات</h2><ul>%s</ul>%s'
            '<a class="umorelink" href="#story">اقرأ التفاصيل</a></section>' % (shown, extra))


SKIPPED_NO_DATE = []   # سجلات اتخطّت لعدم وجود تاريخ نشر — تُطبع في اللوج


def article_page(site, a, stories):
    # 2026-12-31 (main 16:30): سجل بلا تاريخ نشر كان بيسقّط البناء كله في dt()
    # (TypeError: fromisoformat: argument must be str). بنتخطاه ونعدّه ونطبعه — مفيش تاريخ بديل.
    if not (a.get('first_published') or a.get('published')):
        SKIPPED_NO_DATE.append(a.get('slug') or '?')
        print('[skip] %s — no publish date' % (a.get('slug') or '?'))
        return None
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    global POPUNDER_OK
    POPUNDER_OK = True
    if a.get('sensitive'):
        POPUNDER_OK = False   # مقال حساس: لا بوبندر ولا native ولا social bar
        SENSITIVE_PAGE = True
    prefix = '../'
    present = {x['section'] for x in stories}
    # ٣٠/١٢ (#1754، main): التاريخ اللي القارئ بيشوفه هو تاريخ النشر الأول، مش وقت آخر
    # تحديث. قبل كده البايلاين كان بياخد a['published'] (= published_at اللي بيتحرّك مع
    # كل تحديث) بينما JSON-LD بيعلن first_published_at في datePublished — تاريخين
    # لنفس الخبر على نفس الصفحة. اتقاس: 2026-12-28T05:07 في datePublished و21:10 في
    # <time> على finland-confirms-shot-down-russian-cruise-missile-kh-101.
    _first = a.get('first_published') or a.get('published')
    d = dt({'published': _first})
    # وقت التحديث حقل منفصل، وبيظهر بس لما يختلف فعلًا عن النشر الأول.
    _upd = ''
    if (a.get('published') or '') != (_first or ''):
        _upd = ('<span class="sep">·</span><span class="upd">آخر تحديث '
                + time_ar(dt(a)) + '</span>')
    cap = (a.get('caption') or '').strip()
    cap_url = (a.get('caption_url') or '').strip()
    credit_html = (f'<span class="credit">{esc(cap)}'
                   + (f' · <a href="{attr(cap_url)}" rel="noopener nofollow" target="_blank">صفحة المصدر</a>'
                      if cap_url else '') + '</span>')
    if a.get('generated') and not is_plate(a):
        credit_html = f'<span class="credit gen">{esc(GEN_LABEL)}</span>'
    elif is_plate(a):
        credit_html = f'<span class="credit gen">{esc(PLATE_LABEL)}</span>'
    hero_img = img_tag(site, a, '(max-width:760px) 100vw, 720px', prefix, widths=(400, 800))
    hero_img = hero_img.replace('<img ', f'<img style="view-transition-name:vt-{a["slug"]}" ', 1)
    once = (not cap) or cap == (a.get('credit_text') or cap) or (cap in credit_html and len(cap) > 40)
    cap_span = '' if once else f'<span class="cap">{esc(cap)}</span>'
    hero = (f'<div class="hero"><figure>{shot(a, prefix, site, "r219", "(max-width:900px) 100vw, 1100px", widths=(400, 800))}'
            f'<figcaption>{cap_span}{credit_html}</figcaption>'
            f'</figure></div>') if has_image(site, a) else ''
    if not has_image(site, a):
        hero = (f'<div class="hero"><figure><div class="shot r219"><div class="genplate">'
                f'<span class="gmark">ع</span></div></div>'
                f'<figcaption><span class="cap">لا توجد صورة مرخّصة لهذا الخبر</span>'
                f'<span class="credit">اللوحة من تصميم الموقع</span></figcaption></figure></div>')

    prose = []
    # 2026-12-26 (main): تحديث لحدث متدحرج — الصفحة بتقول صراحة إنها تحديث لصفحة سابقة،
    # وبتنزل بلينك ليها، وبالرقم الجديد اللي برّر النشر. القاعدة في gen.update_ok.
    _up = a.get('update_of') or {}
    if _up.get('slug'):
        _old_title = esc(_up.get('old_title') or _up['slug'])
        _num = esc(_up.get('new_number') or '')
        prose.append(
            '<p class="update-note" style="margin:0 0 18px;padding:12px 14px;border-right:4px solid #F5C451;'
            'background:rgba(245,196,81,.10);font-size:15px;line-height:1.7">'
            '<strong>تحديث لصفحة سابقة، مش خبر مستقل.</strong> '
            'الصفحة دي بتضيف رقماً جديداً على تغطيتنا السابقة: <a href="../%s/">«%s»</a> — '
            'الرقم الجديد: <strong>%s</strong>.</p>' % (attr(_up['slug']), _old_title, _num))
    _ups = a.get('updates') or []
    if _ups:
        prose.append(updates_block(_ups))
    paras = a.get('paras') or []
    for i, p in enumerate(paras):
        cls = ' class="lede"' if i == 0 else ''
        _id = ' id="story"' if i == 0 else ''
        prose.append(f'<p{_id}{cls}>{esc(p)}</p>')
        if i == 1 and not a.get('sensitive'):
            prose.append(adsense_unit())
        if i == 1:
            if a.get('sensitive'):
                prose.append('<!-- إعلانات موقوفة: صفحة حساسة (article-sensitivity) -->')
            # 2026-12-25: Adsterra off — no ad markup is written into article bodies.

    # صورة تانية أو فيديو مدمج في المتن: بتتحط بعد الفقرة التالتة، أو في الآخر لو النص قصير.
    # الفيديو بمربع 16:9 محجوز قبل التحميل عشان مايحصلش إزاحة، وlazy عشان مايتحملش غير لما يقرب من الشاشة.
    body_media = ''
    _m = a.get('media') or {}
    # 2027-01-01 (main 17:03): حقل `video` في السجل — `youtube_id` أو `mp4`، واختياري.
    # السجل من غيره بيفضل زي ما هو بالحرف. الإمبيد كسول ومحجوز 16:9 قبل التحميل،
    # وما بيتحمّلش قبل ما القارئ يدوس (iframe lazy / video preload=none).
    # مش بنلمس `media` القديم: لو موجود هو اللي بيحكم.
    _vfield = a.get('video') or {}
    if _vfield and not (_m.get('video') or _m.get('file') or _m.get('mp4')):
        if _vfield.get('youtube_id'):
            _m = {'video': 'https://www.youtube-nocookie.com/embed/%s' % _vfield['youtube_id'],
                  'caption': _vfield.get('caption') or '',
                  'credit': _vfield.get('credit') or '',
                  '_kind': 'youtube', '_id': _vfield['youtube_id']}
        elif _vfield.get('mp4'):
            _m = {'mp4': _vfield['mp4'],
                  'caption': _vfield.get('caption') or '',
                  'credit': _vfield.get('credit') or '',
                  'poster': _vfield.get('poster') or '',
                  '_kind': 'mp4', '_id': _vfield['mp4']}
    if _m.get('video'):
        _vtitle = attr(_m.get("caption") or "فيديو")
        body_media = ('<figure class="bodyvid" data-video-kind="youtube" '
                      f'data-video-id="{attr(_m.get("_id") or "")}"><div class="vbox">'
                      f'<iframe src="{attr(_m["video"])}" title="{_vtitle}" '
                      'loading="lazy" frameborder="0" allow="accelerometer; clipboard-write; encrypted-media; '
                      'gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
                      f'<figcaption>{esc(_m.get("caption") or "")}'
                      + (f' · <span class="credit">{esc(_m.get("credit"))}</span>' if _m.get('credit') else '')
                      + '</figcaption></figure>')
    elif _m.get('mp4'):
        # mp4 محلي: preload=none يعني مفيش بايت واحد بيتحمّل قبل الدوس. poster صورة
        # عادية (نفس لوحة الصفحة) فالشكل ثابت قبل التشغيل.
        _poster = (' poster="%s"' % attr(_m['poster'])) if _m.get('poster') else ''
        body_media = ('<figure class="bodyvid" data-video-kind="mp4" '
                      f'data-video-id="{attr(_m["mp4"])}"><div class="vbox">'
                      f'<video src="{attr(_m["mp4"])}" controls preload="none" playsinline{_poster}'
                      f' style="width:100%;height:100%"></video></div>'
                      f'<figcaption>{esc(_m.get("caption") or "")}'
                      + (f' · <span class="credit">{esc(_m.get("credit"))}</span>' if _m.get('credit') else '')
                      + '</figcaption></figure>')
    elif _m.get('file'):
        _src = esc(_m['file'])
        _w = _m.get('widths') or [400, 800, 1200]
        _base = _m['file'].rsplit('-', 1)[0]
        _srcset = ', '.join(f'{prefix}{_base}-{w}.webp {w}w' for w in _w)
        body_media = ('<figure class="bodyfig">'
                      f'<img src="{prefix}{_src}" srcset="{_srcset}" '
                      f'sizes="(max-width:760px) 100vw, 720px" width="{_w[-1]}" height="{(int(_w[-1])*2)//3}" '
                      f'alt="{attr(_m.get("alt") or _m.get("caption") or "")}" loading="lazy" decoding="async"/>'
                      f'<figcaption>{esc(_m.get("caption") or "")}'
                      + (f' · <span class="credit">{esc(_m.get("credit"))}</span>' if _m.get('credit') else '')
                      + (f' · <a href="{attr(_m["source_page"])}" rel="noopener nofollow" target="_blank">صفحة المصدر</a>'
                         if _m.get('source_page') else '')
                      + '</figcaption></figure>')
    if body_media:
        # 2027-01-01 (main 17:03): الفيديو تحت أول فقرة. الصورة التانية بتفضل زي ما هي.
        if _m.get('video') or _m.get('mp4'):
            _at = 1 if len(paras) > 1 else len(paras)
        else:
            _at = 3 if len(paras) > 4 else len(paras)
        _parts = []
        for _i, _p in enumerate(prose):
            _parts.append(_p)
        # بنحسب موضع الإدخال بعد عدد فقرات مش بعد عدد عناصر، لأن في عناصير إعلان واقتباس متداخلة.
        _seen = 0
        _ins = None
        for _i, _p in enumerate(prose):
            if _p.startswith('<p'):
                _seen += 1
                if _seen == _at:
                    _ins = _i + 1
                    break
        if _ins is None:
            _ins = len(prose)
        prose.insert(_ins, body_media)

    if not a.get('sensitive'):
        prose.append(adsense_unit(lazy=True))
    pull = ''
    q = a.get('quote') or {}
    if q.get('text'):
        cite = esc(q.get('cite_text') or '')
        if q.get('cite_url'):
            cite += (f' — <a href="{attr(q["cite_url"])}" rel="noopener nofollow" target="_blank">'
                     f'{esc(q.get("cite_outlet") or "")}</a>')
        _lead = esc(q.get('qlead') or '')
        _mean = esc(q.get('qmean') or '')
        _fold = ''
        # «يعني إيه» كانت بتتطبع مرتين: مرة كلافتة ومرة في أول نص المعنى نفسه.
        _mean = re.sub(r'^\s*(?:يعني\s*إيه|المعنى|يعني)\s*[:：]\s*', '', _mean)
        if _lead or _mean:
            _fold = ('<details class="qmore"><summary>'
                     'اقرأ السياق والمعنى</summary>'
                     + (f'<p class="qlead">{_lead}</p>' if _lead else '')
                     + (f'<p class="mean"><b>يعني إيه</b>{_mean}</p>' if _mean else '')
                     + '</details>')
        # اقتباس أجنبي: الترجمة في البلوك، والأصل الإنجليزي في سطر صغير معلَّم إنه ترجمة.
        _qt = q.get('text_ar') or q['text']
        _tr = ''
        # اقتباس مترجم: القارئ لازم يشوف الترجمة، ولافتة إنها مترجمة، والنص الأصلي في نفس
        # المكان، ولينك المصدر (main، ١/١ ٠٣:٣٠). الاقتباس المترجم من غير التلاتة دول
        # بيبقى نص عربي منسوب لجهة أجنبية من غير دليل.
        if q.get('translated'):
            # المفاتيح هنا بعد `from_editorial`: `orig` و`cite_url`، مش أسماء السجل الخام.
            _o = (q.get('translation_source_text') or q.get('orig') or '').strip()
            _ou = (q.get('url') or q.get('cite_url')
                   or ((q.get('translation_of') or {}).get('url')) or '').strip()
            _olink = (f' — <a href="{attr(_ou)}" rel="noopener nofollow" target="_blank">'
                      f'النص الأصلي عند المصدر</a>') if _ou.startswith('http') else ''
            _tr = ('<p class="qtr"><span class="trlab">مترجم عن المصدر</span>'
                   + _olink + '</p>'
                   + (f'<p class="qorig" dir="ltr" lang="en" style="direction:ltr;text-align:left;'
                      f'font-size:13px;line-height:1.75;color:#57534b;margin:2px 0 8px">{esc(_o)}</p>'
                      if _o else ''))
        if q.get('text_ar') and not q.get('translated'):
            _orig = q.get('orig') or ''
            _tr = ('<p class="qtr"><span class="trlab">ترجمةً عن %s</span>'
                   ' · النص الأصلي: «%s»</p>'
                   '<details class="qorig"><summary>الأصل الكامل</summary>'
                   '<p dir="ltr" lang="en">%s</p></details>'
                   % (esc(q.get('cite_outlet') or ''), esc(_orig), esc(_orig)))
        pull = (f'<div class="pull"><span class="qmark">”</span>'
                f'<blockquote>{esc(_qt)}</blockquote>'
                f'<cite>{cite}</cite>' + _tr + _fold + '</div>')

    context = ''
    if a.get('context'):
        items = ''.join(f'<li>{esc(c)}</li>' for c in a['context'])
        context = f'<div class="context"><h4>الخلفية</h4><ul>{items}</ul></div>'

    def _src_item(s):
        # مصدر من غير رابط صالح بيتكتب نص عادي، مش لينك بيفتح صفحة عامة أو صفحة ميتة.
        u = (s.get("url") or "").strip()
        # 2026-12-31 10:08 (main): مفيش رابط مصدر بلا نص. العنوان لو موجود، وبعده اسم الجهة،
        # وبعده النطاق. قبل كده كان العنوان بس، فسجل مصادره بلا `title` كان بيطلع <a></a>
        # فاضي — 10 صفحات و18 رابط في الـ24 صفحة الجديدة. القارئ وجوجل بيشوفوا رابط من غير
        # جهة، وده انطباع «محتوى منسوخ» — والخطر مع أدسنس.
        _raw_u = s.get("url") or ""
        _dom = urllib.parse.urlsplit(_raw_u).netloc.replace("www.", "") if _raw_u else ""
        _label = (s.get("title") or "").strip() or (s.get("outlet") or "").strip() or _dom or _raw_u
        t = esc(urllib.parse.unquote(_label))
        o = esc(s.get("outlet") or "")
        head = (f'<a href="{attr(u)}" rel="noopener nofollow" target="_blank">{t}</a>'
                if u.startswith("http") else f'<span>{t}</span>')
        # main، ٢٨/١٢ ١٩:٢٥: مصدر مقروء من ملخص فيد لازم يتقال للقارئ صريح.
        kind = ('<span class="srckind">ملخص فيد</span>'
                if (s.get("source_kind") or "") == "feed_summary" else "")
        return f'<li><div><div class="t">{head}{kind}</div><div class="o">{o}</div></div></li>'

    srcs = ''.join(_src_item(s) for s in (a.get('sources') or []))
    sources = (f'<div class="srcs"><h4>المصادر <span>{src_label(a)}</span></h4>'
               f'<ol>{srcs}</ol></div>')

    figures = ''
    if a.get('numbers'):
        rows = ''.join(f'<div class="row"><span class="k">{esc(k)}</span>'
                       f'<span class="v">{esc(v)}</span></div>' for k, v in a['numbers'])
        figures = f'<div class="figures">{rows}</div>'

    ang = (f'<div class="ang"><span class="lab">زاوية «{SITE_NAME}»</span>'
           f'<p>{esc(a["angle"])}</p></div>') if a.get('angle') else ''

    others = [x for x in stories if x['slug'] != a['slug']]
    same = [x for x in others if x['section'] == a['section']]
    # ٣٠/١٢ ١٦:٢٥ (main): «مقال ← مقال». القاعدة القديمة كانت بتاخد أحدث ٣ في القسم لكل مقال،
    # فكل اللينكات بتتجمّع على نفس التلات صفحات والباقي بياخد صفر. المقيس على ١٩٣ سجل:
    # ١٦١ مقال مالهمش ولا لينك وارد من مقال، وصفحة واحدة واخدة ١٠٤. الجديد: أقرب ٣ في الوقت
    # جوه نفس القسم، فكل مقال بياخد لينكات من جيرانه في الزمن.
    def _gap(x):
        try:
            return abs((dt(x) - dt(a)).total_seconds())
        except Exception:
            return 9e18
    try:
        from related_map import pick as _pick_related
        _mapped = _pick_related(a['slug'], others)
    except Exception:
        _mapped = None
    related = _mapped if _mapped else sorted(same, key=_gap)[:3]
    if not _mapped and len(related) < 3:
        related = related + sorted([x for x in others if x['section'] != a['section']],
                                   key=_gap)[:3 - len(related)]
    more = ''.join(f'<li><a href="{prefix}{x["slug"]}/index.html">{esc(x["title"])}'
                   f'<span class="s">{esc(x["section"])}</span></a></li>' for x in related)

    aside = ('<aside class="aside"><div class="sticky">'
             + (f'<div class="blk">{figures}</div>' if figures else '')
             + (f'<div class="blk">{ang}</div>' if ang else '')
             + f'<div class="blk"><h3>صفحات قريبة</h3><ul class="more">{more}</ul></div>'
             + '</div></aside>')

    # 2026-12-27 (main 15:08): the card page under trends/<slug>/ and this article are one story
    # in two places. The card now canonicalises here and links here; this links back, so the pair
    # reads as one cluster instead of two pages that never meet.
    card_slug = a['slug'][6:] if str(a.get('slug') or '').startswith('trend-') else ''
    card_file = (os.path.join(site, 'trends', card_slug, 'index.html')
                 if card_slug and isinstance(site, str) else '')
    cardlink = ''
    if card_file and os.path.exists(card_file):
        cardlink = (f'<p class="story-card-link"><a href="{prefix}trends/{card_slug}/">'
                    f'بطاقة الخبر والمصادر</a></p>')
    share = (f'<div class="sharebar"><span class="lab">شارك</span>'
             f'<button class="sbtn" type="button" data-share="wa" aria-pressed="false">واتساب</button>'
             f'<button class="sbtn" type="button" data-share="x" aria-pressed="false">إكس</button>'
             f'<button class="sbtn" type="button" data-share="fb" aria-pressed="false">فيسبوك</button>'
             f'<button class="sbtn" type="button" data-share="copy" aria-pressed="false">نسخ الرابط</button>'
             f'<button class="sbtn" type="button" data-share="save" aria-pressed="false">حفظ</button></div>')

    pubbox = (f'<div class="pubbox"><div class="mark">ع</div><p><strong>{SITE_NAME}</strong> — '
              f'صفحة تحريرية مستقلة: كل صفحة بتتنشر بعد بوابة تحريرية — عنوان عربي حقيقي، مصدرين '
              f'مستقلين على الأقل، اقتباس منسوب لو المصدر فيه، ولو مفيش تصريح بنقولها في سطر، وزاوية مكتوبة عندنا. '
              f'<a href="{prefix}about.html">قواعد النشر</a></p></div>')

    sens = ''
    if a.get('sensitive'):
        sens = ('<div class="sens-note">صفحة حساسة: الإعلانات موقوفة عليها، والمحتوى بيتعامل بحسب '
                'قواعد النشر للحالات الإنسانية.</div>')

    # تصحيح بتاريخ تحت المقال (main، ٢٧/١٢): يظهر **بس** لما مصدر من المصادر اللي استشهدنا
    # بيها هو اللي عدّل نفسه. خلاف بين مواقع مختلفة مش تصحيح.
    #
    # تاريخ البلوك، بالمقاس مش بالذاكرة: اتضاف في f4f13544e، وبوابة الملكية رجّعته في
    # b0c62ab00 (15:11:47Z) لأن الكوميت كان فيه ala-ras-kol-daqiqa/ala-extra.css، والملف
    # ده ملك A-14 ومش في صفي. يعني البلوك ما كانش موجود أصلًا حوالين 30719cb8 — التلاتة
    # اللي أنا كتبتهم في التعليق القديم كانوا غلط، والتصحيح هنا.
    # عشان كده التنسيق هنا inline مش في ala-extra.css: البلوك لازم يشتغل من غير ملف مش بتاعي.
    def _corr_when(v):
        """تاريخ التصحيح للقارئ: ISO من السجل → «25 ديسمبر 2026». من غير وقت → التاريخ بس."""
        s = str(v or "").strip()
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
        if not m:
            return s
        try:
            return date_ar(datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                    tzinfo=CAIRO))
        except ValueError:
            return s
    corr = ''
    for _c in (a.get('corrections') or []):
        corr += ('<aside class="correction" style="border-inline-start:3px solid #b3261e;'
                 'background:rgba(179,38,30,.06);padding:12px 16px;margin:22px 0;'
                 'border-radius:10px;font-size:16px;line-height:1.9">'
                 f'<p style="margin:0"><strong>تصحيح {esc(_corr_when(_c.get("date") or _c.get("at")))}:</strong> '
                 f'{esc(_c.get("text") or _c.get("why") or "")}</p></aside>')

    head_ld = R.article_ld(a, prefix, has_image(site, a))
    sensitive_meta = ('<meta content="sensitive" name="article-sensitivity"/>\n'
                      '<meta content="off" name="page-ads"/>\n') if a.get('sensitive') else ''
    body_open = '<body data-sensitive="true" class="sensitive">' if a.get('sensitive') else '<body>'
    title = f"{a['title']} · {SITE_NAME}"
    # 30 Dec (main, #1754): a trend page is analysis, not news, and the reader has to know that before
    # reading it. The kick becomes a filled «تحليل» badge (`.kick.dark` already exists in the site's
    # own stylesheet); the section stays where it is, in the crumbs above the headline.
    _is_trend = str(a.get("slug") or "").startswith("trend-")
    _kick = "تحليل" if _is_trend else a["section"]
    _trend_cls = " dark" if _is_trend else ""

    return (head(prefix, title, a['dek'], head_ld, sensitive_meta + REL_CSS) + '</head>\n' + body_open
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + nav(prefix, a['section'], present)
            + f'<main id="main"><article class="story"><div class="wrap"><p class="crumbs">'
              f'<a href="{prefix}index.html">الرئيسية</a><span class="sl">›</span>'
              f'<a href="{prefix}qism/{SECKEY.get(a["section"], "world")}/index.html">{esc(a["section"])}</a>'
              f'<span class="sl">›</span><span>{esc(a["title"][:48])}</span></p>'
              f'<header class="ahead"><span class="kick{_trend_cls}">{esc(_kick)}</span>'
              f'<h1 style="view-transition-name:vtt-{a["slug"]}">{wmask(a["title"])}</h1>'
              f'<div class="stand"><p class="dek">{esc(a["dek"])}</p></div>'
              f'<div class="meta"><time datetime="{attr(_first)}">{day_ar(d)} · {time_ar(d)} '
              f'بتوقيت القاهرة</time>{_upd}<span class="sep">·</span><span>{read_time(a)} دقايق قراءة</span>'
              f'<span class="sep">·</span><span class="src">{src_label(a)}</span></div></header></div>'
            + hero + sens
            + f'<div class="wrap"><div class="abody"><div>'
              + listen_block(a, '../')
              + f'<div class="prose">{"".join(prose)}</div>{corr}{pull}{context}{sources}{cardlink}{share}{pubbox}</div>'
              + aside + '</div></div></article>'
            + related_block(related, prefix)
            + footer(prefix, present))


REL_CSS = (
    # ٣٠/١٢ ١٦:٢٥ (main): «عنوان + سطر واحد لكل واحد. مش قائمة لينكات.» التنسيق هنا مش في
    # style.css لأن ملف الستايل مش ملفي؛ والبلوك بيتحط على صفحات المقال بس.
    '<style>'
    '.rel-list{list-style:none;display:grid;gap:0;border-top:1px solid var(--rule)}'
    '.rel-list li{border-bottom:1px solid var(--rule)}'
    '.rel-list a{display:block;padding:14px 0;text-decoration:none;transition:color .18s ease}'
    '.rel-list h3{font-size:19px;line-height:1.45;margin:0 0 4px;font-family:var(--body);font-weight:700}'
    '.rel-list a:hover h3{color:var(--accent)}'
    '.rel-list a:focus-visible{outline:2px solid var(--accent,#d9503f);outline-offset:3px}'
    '.rel-list .d{margin:0;font-size:14px;line-height:1.7;color:var(--muted)}'
    '@media (max-width:380px){.rel-list h3{font-size:17px}}'
    '</style>'
)



# ─────────────────────────────────────── service offer (kind = service_offer) ──
# 2027-01-01 (main): نوع محتوى جديد — عرض خدمي بأسعار، مش خبر ومش مقال. اتقاس على ثلاث
# صفحات منافسة: ولا واحدة بتعرض الأسعار في جدول، ولا واحدة بتقول العرض بيخلص إمتى.
# الفرق اللي بنكسبه: جدولين باتجاه واحد + تاريخ انتهاء ظاهر + عملة كل سوق مكتوبة.
# الصور مش مطلوبة: جدول نضيف أسرع وأخف من ٣٠ كارت بصور.
_SO_CSS = '<style>\n.so-end{display:flex;flex-wrap:wrap;gap:6px 20px;align-items:baseline;border:1px solid rgba(15,92,70,.35);\nbackground:rgba(15,92,70,.07);border-radius:12px;padding:12px 16px;margin:20px 0;font-size:16px;line-height:1.8}\n.so-end b{font-size:18px}\n.so-end .so-read{font-size:14px;color:#555}\n.so-note{font-size:14.5px;line-height:1.9;color:#4a4a4a;margin:0 0 6px}\n.so-wrap{position:relative;margin:26px 0 0}\n.so-table{width:100%;border-collapse:collapse;margin:0 0 4px;font-size:16px}\n.so-table caption{text-align:right;font-weight:700;font-size:18px;padding:0 0 10px}\n.so-table th,.so-table td{padding:10px 12px;border-bottom:1px solid rgba(0,0,0,.10);text-align:right;vertical-align:top}\n.so-table th{background:rgba(0,0,0,.045);font-weight:700;font-size:15px}\n.so-table td.so-price,.so-table th.so-h{font-weight:700;text-align:left;font-variant-numeric:tabular-nums;white-space:nowrap}\n.so-toggle{position:absolute;opacity:0;pointer-events:none;width:0;height:0}\n.so-btn{display:none}\n@media(max-width:720px){\n  .so-toggle:not(:checked) ~ .so-table tbody tr:nth-child(n+7){display:none}\n  .so-btn{display:block;width:100%;margin:8px 0 0;padding:12px;border:1px solid rgba(0,0,0,.18);\n  border-radius:10px;background:transparent;font:inherit;font-weight:700;cursor:pointer;text-align:center}\n}\n</style>'

_SO_CUR_AR = {'SAR': 'ريال سعودي', 'USD': 'دولار', 'AED': 'درهم إماراتي', 'EUR': 'يورو',
              'GBP': 'جنيه إسترليني', 'IDR': 'روبية إندونيسية', 'MYR': 'رينغيت ماليزي',
              'THB': 'بات تايلاندي', 'INR': 'روبية هندية', 'PKR': 'روبية باكستانية'}


def _so_date(s):
    """تاريخ ISO → «٧ يناير ٢٠٢٧». أي شكل تاني بيرجع زي ما هو، مش بيرمي."""
    try:
        return date_ar(datetime.fromisoformat(str(s)).astimezone(CAIRO))
    except (ValueError, TypeError):
        return str(s or '')


def _so_when(s):
    """ISO بتاريخ ووقت → (تاريخ، ساعة) بتوقيت القاهرة."""
    try:
        d = datetime.fromisoformat(str(s)).astimezone(CAIRO)
        return date_ar(d), time_ar(d)
    except (ValueError, TypeError):
        return str(s or ''), ''


def _so_price(p):
    """سعر واحد: الرقم + العملة بكودها. الأرقام بفواصل بتفضل زي ما المصدر كتبها."""
    num = str(p.get('price') or '').strip()
    cur = str(p.get('currency') or '').strip()
    if not num:
        return '—'
    # نص واحد، من غير span خالص. الـspan كان بيدي العملة font-size مختلف فبتقعد على
    # baseline تاني والصف بيتقري سطرين (اتشاف في ١٢٨٠px و٣٩٠px). الرقم الأول عشان
    # الأرقام تبدأ من نفس النقطة، والعملة بعده بنفس الحجم.
    return esc(num) + (' ' + esc(cur) if cur else '')


def _so_table(rows, title, cid):
    """جدول اتجاه واحد. على الموبايل أول ٦ صفوف + زرار «كل الاتجاهات» (بدون JS)."""
    if not rows:
        return ''
    body = ''
    for r in rows:
        prices = r.get('prices') or [{}]
        cell = ' / '.join(_so_price(p) for p in prices)
        body += '<tr><td>%s</td><td class="so-price">%s</td></tr>' % (esc(r.get('route') or ''), cell)
    n = len(rows)
    return ('<div class="so-wrap">'
            '<input type="checkbox" id="%s" class="so-toggle">'
            '<table class="so-table"><caption>%s</caption>'
            '<thead><tr><th scope="col">الاتجاه</th><th scope="col" class="so-h">السعر</th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<label class="so-btn" for="%s">كل الاتجاهات (%d)</label></div>'
            % (cid, esc(title), body, cid, n))


def _so_ld(rec, ar):
    """Product/Offer مش NewsArticle — عرض، مش خبر. validThrough = تاريخ انتهاء العرض."""
    fares = ar.get('fares') or {}
    offers = []
    for grp in ('from_riyadh', 'to_riyadh'):
        for r in fares.get(grp) or []:
            for p in r.get('prices') or []:
                num = str(p.get('price') or '').replace(',', '').strip()
                o = {'@type': 'Offer', 'name': r.get('route') or '',
                     'priceCurrency': p.get('currency') or '',
                     'availability': 'https://schema.org/InStock'}
                try:
                    float(num)
                    o['price'] = num
                except ValueError:
                    pass
                if rec.get('expires'):
                    # ٢٠٢٧-٠١-٠١ (A-119، main 18:59): جوجل بيقرا `priceValidUntil` على الـOffer،
                    # و`validThrough` هي الصح في schema.org — بنكتب الاتنين، مش بدل.
                    o['validThrough'] = str(rec['expires'])
                    o['priceValidUntil'] = str(rec['expires'])
                offers.append(o)
    brand = ''
    for src in (ar.get('sources') or []):
        if src.get('official'):
            brand = src.get('outlet') or ''
            break
    ld = {'@type': 'Product',
          'name': ar.get('title') or rec.get('title') or '',
          'description': ar.get('dek') or '',
          'inLanguage': 'ar'}
    if brand:
        ld['brand'] = {'@type': 'Organization', 'name': brand}
    if offers:
        ld['offers'] = offers
    # ٢٠٢٧-٠١-٠١ (A-119، main 18:59): الصفحة عرض مش خبر (تعمّد، مش سهو) — فمفيش NewsArticle.
    # اللي ناقص فعلًا إن `WebPage` كانت بلا أي تاريخ: جوجل مش شايف امتى الصفحة اتنشرت ولا
    # امتى الأسعار اتقرت. بنكتب عقدة WebPage بالتاريخين، و`build_seo` بينقلهم على عقدته هو
    # لما يبني الـhead (الريندرر بيتبني من جديد كل دورة، والـhead بتاعه بيتبني من جديد كذلك).
    # datePublished = published_at · dateModified = prices_read_at (اللي بيتغيّر مع الأسعار).
    _pub = str(rec.get('published_at') or '').strip()
    _mod = str(rec.get('prices_read_at') or _pub).strip()
    # 2027-01-01 19:40 (main): «آخر تعديل» مايكونش أقدم من «النشر». السجل بيقول الحقيقة
    # (الأسعار اتقرت ١١:١٧ والنشر ١١:٢٠)، والغلط إننا بنكتب تاريخ تعديل قبل النشر. الحد
    # الأقصى بيمنعها في كل سجل — دلوقتي وبعدين — ومن غير ما نلمس البيانات.
    if _pub and _mod and _mod < _pub:
        _mod = _pub
    web = {'@type': 'WebPage'}
    if _pub:
        web['datePublished'] = _pub
    if _mod:
        web['dateModified'] = _mod
    return {'@context': 'https://schema.org', '@graph': [web, ld]}


def service_offer_page(site, rec, stories):
    """صفحة عرض خدمي: أسعار في جدولين باتجاه واحد، وتاريخ انتهاء ظاهر، وعملة كل سوق مكتوبة.

    السجل بيوصل بـ kind=service_offer ولازم يكون فيه langs.ar.fares. من غير fares مفيش
    صفحة — صفحة بتوعد بأسعار ومفيهاش أسعار أسوأ من ٤٠٤.
    """
    ar = (rec.get('langs') or {}).get('ar') or {}
    fares = ar.get('fares') or {}
    rows_from = fares.get('from_riyadh') or []
    rows_to = fares.get('to_riyadh') or []
    if not (rows_from or rows_to):
        print('[skip] %s — service_offer بلا fares' % (rec.get('slug') or '?'))
        return None
    prefix = '../'
    present = {x['section'] for x in stories}
    title = ar.get('title') or rec.get('title') or ''
    dek = ar.get('dek') or ''
    section = ar.get('section') or 'عروض'
    expires = rec.get('expires') or ''
    _rd, _rt = _so_when(rec.get('prices_read_at'))
    official = next((x for x in (ar.get('sources') or []) if x.get('official')), None)
    _read_line = ''
    if _rd:
        _read_line = ('الأسعار مقروءة من ' + esc((official or {}).get('outlet') or 'الصفحة الرسمية')
                      + ' في ' + _rd + ('، ' + _rt + ' بتوقيت القاهرة' if _rt else ''))
    end_box = ''
    if expires:
        end_box = ('<div class="so-end"><span>العرض لحد <b>%s</b></span>'
                   '<span class="so-read">%s</span></div>' % (esc(_so_date(expires)), _read_line))
    note = fares.get('currency_note') or ''
    dir_note = fares.get('direction_note') or ''
    prose = ''.join('<p>%s</p>' % esc(x) for x in (ar.get('body') or []))
    q = ar.get('quote') or {}
    quote_html = ''
    if q.get('text'):
        quote_html = ('<blockquote class="pull" style="margin:26px 0;padding:16px 20px;'
                      'border-inline-start:3px solid #0f5c46;background:rgba(15,92,70,.06);border-radius:10px">'
                      '<p style="margin:0 0 8px;font-size:17px;line-height:1.9">%s</p>'
                      '<footer style="font-size:14px;color:#555">— %s%s</footer></blockquote>'
                      % (esc(q.get('text')), esc(q.get('speaker') or ''),
                         (' · <a href="%s" rel="nofollow noopener" target="_blank">%s</a>'
                          % (attr(q.get('url')), esc(q.get('outlet') or ''))) if q.get('url') else ''))
    srcs = ''
    for src in (ar.get('sources') or []):
        if not src.get('url'):
            continue
        srcs += ('<li><a href="%s" rel="nofollow noopener" target="_blank">%s</a>%s</li>'
                 % (attr(src['url']), esc(src.get('outlet') or src.get('title') or src['url']),
                    ' <span class="so-cur">رسمي</span>' if src.get('official') else ''))
    sources_html = ('<section style="margin:30px 0 0"><h2 style="font-size:17px">المصادر</h2>'
                    '<ul>%s</ul></section>' % srcs) if srcs else ''
    ld_json = ('<script type="application/ld+json">'
               + json.dumps(_so_ld(rec, ar), ensure_ascii=False) + '</script>')
    page_title = '%s · %s' % (title, SITE_NAME)
    return (head(prefix, page_title, dek, None, _SO_CSS + ld_json) + '</head>\n<body>'
            + '<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + nav(prefix, section, present)
            + ('<main id="main"><article class="story"><div class="wrap"><p class="crumbs">'
               '<a href="%sindex.html">الرئيسية</a><span class="sl">›</span>'
               '<span>%s</span><span class="sl">›</span><span>%s</span></p>'
               '<header class="ahead"><span class="kick">عرض</span>'
               '<h1>%s</h1><div class="stand"><p class="dek">%s</p></div></header></div>'
               % (prefix, esc(section), esc(title[:48]), wmask(title), esc(dek)))
            + '<div class="wrap"><div class="abody"><div>'
            + end_box
            + (('<p class="so-note">%s</p>' % esc(note)) if note else '')
            + _so_table(rows_from, 'من الرياض', 'so-from')
            + _so_table(rows_to, 'إلى الرياض', 'so-to')
            + (('<p class="so-note" style="margin-top:16px">%s</p>' % esc(dir_note)) if dir_note else '')
            + ('<div class="prose" style="margin-top:26px">%s</div>' % prose)
            + quote_html + sources_html
            + '</div></div></div></article>'
            + footer(prefix, present))


def related_block(related, prefix):
    """٣ مقالات من نفس القسم (الأقرب في الوقت) — عنوان + سطر واحد لكل واحد."""
    if not related:
        return ''
    items = ''.join(
        f'<li><a href="{prefix}{x["slug"]}/index.html">'
        f'<h3>{esc(x["title"])}</h3><p class="d">{esc(x.get("dek") or "")}</p></a></li>'
        for x in related)
    return ('<section class="band"><div class="wrap">'
            '<div class="sechead"><h2>مقالات ذات صلة</h2></div>'
            f'<ul class="rel-list">{items}</ul></div></section>')



def _far_canonical_slugs(site):
    """٢/١ ١٢:٠٥ (تحسين يومي): صفحات نسخة مكررة — canonical بتاعها بيشاور على صفحة تانية.
    كانت بتتحط في `all/` وصفحات الأقسام، فالقارئ والكراولر بيتوجّهوا للنسخة المكررة بدل الأصل.
    بنستبعدها من قوائم اللينكات؛ الأصل نفسه موجود ومربوط. القراءة من الديسك مش من السجلات."""
    import os as _os, re as _re
    out = set()
    base = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
    try:
        names = _os.listdir(site or ".")
    except OSError:
        return out
    for _n in names:
        _p = _os.path.join(site or ".", _n, "index.html")
        if not _os.path.isfile(_p):
            continue
        try:
            _h = open(_p, encoding="utf-8", errors="ignore").read(6000)
        except OSError:
            continue
        _m = _re.search(r'<link rel="canonical" href="([^"]+)"', _h)
        if not _m:
            continue
        _c = _m.group(1).rstrip("/")
        if _c.startswith(base) and _c != (base + _n).rstrip("/"):
            out.add(_n)
    return out

def all_page(site, stories):
    """صفحة فهرس HTML: كل صفحة على الموقع في مكان واحد، مرتبة بالأقسام.
    السبب: جوجل مبتجيبش الخريطة من الهوست ده، فالاكتشاف لازم يبقى باللينكات.
    لينك واحد لكل slug (صيغة المجلد بس: slug/)، ومفيش تكرار."""
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    prefix = '../'
    present = {a['section'] for a in stories}
    order = [n for n, k in SECTIONS]
    _dups = _far_canonical_slugs(site)
    seen, groups = set(), {}
    for a in stories:
        if a['slug'] in seen or a['slug'].startswith('trend-') or a['slug'] in _dups:
            continue
        seen.add(a['slug'])
        groups.setdefault(a.get('section') or 'عالم', []).append(a)
    secs = [n for n in order if n in groups] + [n for n in groups if n not in order]
    blocks = []
    for name in secs:
        key = SECKEY.get(name, 'world')
        items = ''.join(
            f'<li><a href="{prefix}{a["slug"]}/">{esc(a["title"])}</a>'
            f'<span class="d">{date_ar(dt(a))}</span></li>'
            for a in groups[name])
        blocks.append(f'<section class="allsec"><h2>{esc(name)} <span class="n">{len(groups[name])}</span>'
                      f'<a class="more" href="{prefix}qism/{key}/">صفحة القسم</a></h2>'
                      f'<ol class="alllist">{items}</ol></section>')
    # ٣٠/١٢ ١٤:٠٦ (#1754 بند ٣ — «تلات أرقام لحاجة واحدة»): الفهرس كان بيعدّ السجلات (١٧٧)
    # والعدّاد في الهيدر بيعدّ الشجرة (٢١٥)، فالصفحة الواحدة بتقول رقمين. المصدر بقى الشجرة
    # (live_pages) — نفس اللي الخريطة بتعدّه — وأي صفحة موجودة ومش في السجلات بتتضاف في قسم
    # أخير بعنوانها من `<h1>` بتاعها، عشان الرقم والمحتوى يتفقوا.
    _keep = {'qism', 'author', 'img', 'fonts', 'share', 'tools', 'data', 'editorial', 'docs',
             'assets', 'screenshots', 'preview', 'blogger', 'trends', 'all', 'en'}
    _extra = []
    try:
        for _n in sorted(os.listdir(site or '.')):
            _full = os.path.join(site or '.', _n)
            if (not os.path.isdir(_full) or _n in _keep or _n.startswith('.')
                    or _n.startswith('trend-') or _n in seen):
                continue
            _idx = os.path.join(_full, 'index.html')
            if not os.path.exists(_idx):
                continue
            try:
                _h = open(_idx, encoding='utf-8').read(4000)
                _m = re.search(r'<h1[^>]*>(.*?)</h1>', _h, re.S)
                _t = re.sub(r'<[^>]+>', '', _m.group(1)).strip() if _m else _n
            except OSError:
                _t = _n
            _extra.append((_n, _t))
    except OSError:
        _extra = []
    # ٢/١ ١٢:٠٧: صفحات النسخة المكررة (canonical بعيد) ما تدخلش الفهرس ده كمان — الأصل مربوط.
    _extra = [(n, t) for (n, t) in _extra if n not in _dups]
    if _extra:
        items = ''.join('<li><a href="%s%s/">%s</a></li>' % (prefix, esc(n), esc(t))
                        for n, t in _extra)
        blocks.append('<section class="allsec"><h2>صفحات أخرى <span class="n">%d</span></h2>'
                      '<ol class="alllist">%s</ol></section>' % (len(_extra), items))
    total = live_pages(site) or (len(seen) + len(_extra))
    now = datetime.now(CAIRO)
    body = (f'<main id="main"><div class="wrap">'
            f'<p class="crumbs"><a href="{prefix}index.html">الرئيسية</a>'
            f'<span class="sl">›</span><span>كل الصفحات</span></p>'
            f'<header class="ahead"><span class="kick">فهرس</span>'
            f'<h1>كل الصفحات في «{SITE_NAME}»</h1>'
            f'<div class="stand"><p class="dek">{live_pages(site) or total} صفحة، مرتبة بالقسم والأحدث أولًا. كل سطر لينك واحد لصفحة واحدة، والمجموع بيتجدد مع كل بناء.</p></div>'
            f'</header>'
            f'<div class="allwrap">{"".join(blocks)}'
            f'<section class="allsec"><h2>خدمات يومية <span class="n">{len(daily_services())}</span></h2><ol class="alllist">'
            + ''.join(f'<li><a href="{prefix}{r["slug"]}/">{esc(r["title"])}</a>'
                      f'<span class="d">{esc(r.get("note") or "")}</span></li>' for r in daily_services())
            + f'</ol></section>'
            f'<section class="allsec"><h2>صفحات الموقع</h2><ol class="alllist">'
            f'<li><a href="{prefix}author/mohamed-salah/">صفحة الكاتب</a></li>'
            f'<li><a href="{prefix}about.html">عن الموقع وقواعد النشر</a></li>'
            f'<li><a href="/properties/">فهرس المواقع</a></li>'
            f'<li><a href="{prefix}editorial-method.html">طريقة التحرير والمصادر</a></li>'
            f'<li><a href="{prefix}data.html">أرقام التحرير</a></li>'
            f'<li><a href="{prefix}search.html">بحث في الصفحات</a></li>'
            f'<li><a href="{prefix}credits.html">مصادر الصور وحقوقها</a></li>'
            f'<li><a href="{prefix}privacy.html">الخصوصية والكوكيز</a></li>'
            f'<li><a href="{prefix}terms.html">شروط الاستخدام</a></li>'
            f'<li><a href="{prefix}disclaimer.html">إخلاء المسؤولية</a></li>'
            f'<li><a href="{prefix}contact.html">التواصل</a></li></ol></section>'
            f'</div></div></main>')
    # 2026-12-29 01:18 (main): the archive is a way in for a reader, not a page that competes in
    # the index. noindex, follow: the links still carry, the page does not rank.
    return (head(prefix, f'كل الصفحات · {SITE_NAME}',
                 f'{total} صفحة من «{SITE_NAME}»، مرتبة بالقسم والتاريخ.',
                 extra='<meta name="robots" content="noindex, follow">')
            + '</head>\n<body>'
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, now) + mast(prefix, now, live_pages(site) or total, small=True)
            + nav(prefix, '', present) + body + footer(prefix, present))


# 2026-12-30 (A-119, main 14:25): Google indexes 8 pages of this site and every one of them is a
# section page - measured in Search Console at 14:24, not one article. A section page is the only
# page here with any authority, so each one now recommends articles from other sections too, and
# every article that came back from noindex is named on three different section pages. A link from
# a page Google already trusts is worth more than another request in Search Console.
CROSS_LINKS = {
    # ٣٠/١٢ ١٥:٣٠ (وكيل ١١٩): اللينك على صفحة مكررة (canonical على غيرها) مش بينفع الصفحة الأصلية.
    # `leapmotor-spain-assembly-eu-tariffs` بتشاور canonical على `china-evs-…`، فشيلناها من كل قسم
    # وحطينا الصفحة الأصلية. و`ai-cyberattacks-…` مكانتش موجودة خالص. اتقاس على المخدوم 15:26:
    # ٢ من ٨ مقالات كان عندهم أقل من ٣ أقسام (ai-cyberattacks و china-evs، الاتنين ٢).
    # science وsport مكانوش ليهم مدخل، فمكانوش بيوصّلوا لأي مقال من بره القسم.
    'world': ['hezbollah-confirms-commander-killed-funeral-airport-road',
              'egypt-household-food-share-40-percent-capmas',
              'nikkei-chip-rally-cuba-strike-shrug',
              'cuba-airspace-closed-faa-cuba-president-un-appeal',
              'china-evs-spain-assembly-bypass-eu-tariffs'],
    'egypt': ['hezbollah-confirms-commander-killed-funeral-airport-road',
              'egypt-household-food-share-40-percent-capmas',
              'dar-alifta-ai-attribution',
              'cuba-airspace-closed-faa-cuba-president-un-appeal',
              'china-evs-spain-assembly-bypass-eu-tariffs'],
    'culture': ['hezbollah-confirms-commander-killed-funeral-airport-road',
                'ai-startup-collapse-2027-moritz-new-cloud-warning',
                'dar-alifta-ai-attribution',
                'cuba-airspace-closed-faa-cuba-president-un-appeal',
                'ai-cyberattacks-banks-q4-90-percent'],
    'money': ['egypt-household-food-share-40-percent-capmas',
              'ai-startup-collapse-2027-moritz-new-cloud-warning',
              'nikkei-chip-rally-cuba-strike-shrug',
              'china-evs-spain-assembly-bypass-eu-tariffs',
              'ai-cyberattacks-banks-q4-90-percent'],
    'tech': ['ai-startup-collapse-2027-moritz-new-cloud-warning',
             'dar-alifta-ai-attribution',
             'nikkei-chip-rally-cuba-strike-shrug',
             'china-evs-spain-assembly-bypass-eu-tariffs',
             'ai-cyberattacks-banks-q4-90-percent'],
    'science': ['ai-cyberattacks-banks-q4-90-percent',
                'ai-startup-collapse-2027-moritz-new-cloud-warning',
                'nikkei-chip-rally-cuba-strike-shrug',
                'egypt-household-food-share-40-percent-capmas',
                'cuba-airspace-closed-faa-cuba-president-un-appeal'],
    'sport': ['hezbollah-confirms-commander-killed-funeral-airport-road',
              'cuba-airspace-closed-faa-cuba-president-un-appeal',
              'nikkei-chip-rally-cuba-strike-shrug',
              'egypt-household-food-share-40-percent-capmas',
              'china-evs-spain-assembly-bypass-eu-tariffs'],
}


def _latest_block(prefix, latest):
    """The five newest pages of this section, named together."""
    latest = [a for a in latest if a]
    if not latest:
        return ''
    items = ''.join(
        f'<li><a href="{prefix}{a["slug"]}/index.html">{esc(a["title"])}</a>'
        f'<span class="s">{esc(a["section"])}</span></li>' for a in latest)
    return ('<section class="secblk"><h3>أحدث المقالات</h3><ul class="sec-list">'
            + items + '</ul></section>')


def _cross_block(prefix, key, stories):
    """Articles from other sections, so a section page recommends more than itself."""
    slugs = CROSS_LINKS.get(key) or []
    by = {a.get('slug'): a for a in stories}
    items = ''.join(
        f'<li><a href="{prefix}{s}/index.html">{esc(by[s]["title"])}</a>'
        f'<span class="s">{esc(by[s]["section"])}</span></li>'
        for s in slugs if s in by)
    if not items:
        return ''
    return ('<section class="secblk"><h3>اقرأ من أقسام تانية</h3><ul class="sec-list">'
            + items + '</ul></section>')


_TREND_MAP = None


def trend_map(site):
    """{section_key: [(title, slug)]} من صفحات الترند نفسها (لينك qism) + سجلاتنا trend-*."""
    global _TREND_MAP
    if _TREND_MAP is not None:
        return _TREND_MAP
    import glob as _g
    m = {}
    base = site or "."
    for f in _g.glob(os.path.join(base, "trends", "*", "index.html")):
        slug = os.path.basename(os.path.dirname(f))
        try:
            h = open(f, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        mm = re.search(r"qism/([a-z-]+)/", h)
        t = re.search(r"<h1>(.*?)</h1>", h, re.S)
        if not (mm and t):
            continue
        m.setdefault(mm.group(1), []).append((re.sub(r"\s+", " ", t.group(1)).strip(), slug))
    _TREND_MAP = m
    return m


def trend_block(prefix, key, site, limit=8):
    """بلوك «ترند القسم» — مسار في المتن لصفحات الترند. قسم بلا صفحات ترند = مفيش بلوك."""
    items = trend_map(site).get(key) or []
    if not items:
        return ""
    items = items[:limit]
    lis = "".join(f'<li><a href="{prefix}trends/{slug}/index.html">{esc(t)}</a></li>' for t, slug in items)
    return ('<section class="secblk trendblk"><h3>ترند القسم</h3>'
            f'<ul class="sec-list">{lis}</ul>'
            f'<p class="more"><a href="{prefix}trends/">كل الترند ←</a></p></section>')


def qism_page(site, name, key, stories):
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    global POPUNDER_OK
    POPUNDER_OK = True
    prefix = '../../'
    present = {a['section'] for a in stories}
    _dups = _far_canonical_slugs(site)
    sec = [a for a in stories if a['section'] == name and a['slug'] not in _dups]
    # 2027-01-02 (main 10:00): سجل بقسم مش من التمانية (زي «سفر») كان بيتكتب بصفحة
    # وفتات خبزه يشاور على qism/world، بس ما بيتحطش في أي صفحة قسم — يعني صفحة يتيمة
    # بلينك واحد. بنضمّه لقسم عالم (نفس اللي الفتات بيشاور عليه) بدل ما يتوه.
    # دفعة 2027-01-02 10:21 — نفس الإصلاح اللي اتحط في جذر الريبو بالغلط.
    if key == 'world':
        _known = set(SECKEY)
        _orph = [a for a in stories if (a.get('section') or '') not in _known
                 and a['slug'] not in {b['slug'] for b in sec}]
        if _orph:
            sec = sec + _orph
            sec.sort(key=lambda a: (a.get('first_published') or a.get('published') or ''), reverse=True)
    if not sec:
        return None  # قسم فاضي: مفيش صفحة، والمحرّك بيشيل المجلد القديم
    lead = sec[0]
    # 2027-01-02 (main): صفحة القسم كانت بتاخد ألت أقدم مقال حرفيًا، فبقى على الموقع
    # ألتين متطابقين (qism/science وjwst-red-eyes). صفحة القسم ليها وصفها هي.
    _lead_shot = dict(lead)
    _lead_shot["alt"] = "صفحة قسم %s — كل مقالات %s على %s" % (name, name, SITE_NAME)
    # 2026-12-31 (main 16:30): سجل بلا تاريخ نشر بيسقّط القسم كله في dt(). بنشيله من الصفوف
    # ونعدّه ونطبعه — البناء بيكمّل، ومفيش تاريخ بديل.
    rest = [a for a in sec[1:] if (a.get('first_published') or a.get('published'))]
    _nodate = [a.get('slug') for a in sec[1:] if not (a.get('first_published') or a.get('published'))]
    for _s in _nodate:
        SKIPPED_NO_DATE.append(_s or '?')
        print('[skip] %s — no publish date' % (_s or '?'))
    rows = ''.join(
        f'<li><a href="{prefix}{a["slug"]}/index.html">'
        f'<span class="shot">{img_tag(site, a, "96px", prefix, "lazy", widths=(400,))}</span>'
        f'<div><h3>{esc(a["title"])}</h3><p class="d">{esc(a["dek"])}</p>'
        f'<div class="meta"><time datetime="{attr(a["published"])}">{date_ar(dt(a))}</time>'
        f'<span class="sep">·</span><span class="src">{src_label(a)}</span></div></div></a></li>'
        for a in rest)
    _ad = ad_aside()
    title = f'{name} · {SITE_NAME}'
    return (head(prefix, title, SECINTRO.get(name, ''), extra=PRO_MOTION_CSS) + '</head>\n<body>\n'
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + nav(prefix, name, present)
            + f'<main id="main"><div class="wrap"><header class="sechero">'
              f'<h1>{name}</h1>'
              f'<p class="sub"><span>{SECINTRO.get(name, "")}</span>'
              f'<span>·</span><b data-count="{live_section_counts(site).get(key, 0)}">{R.count_ar(live_section_counts(site).get(key, 0))}</b></p></header>'
              f'<div class="sec-lead"><div><h2><a href="{prefix}{lead["slug"]}/index.html">'
              f'{esc(lead["title"])}</a></h2><p class="dek">{esc(lead["dek"])}</p>'
              f'<div class="meta"><time datetime="{attr(lead["published"])}">{date_ar(dt(lead))}</time>'
              f'<span class="sep">·</span><span class="src">{n_src(lead)} مصادر</span></div></div>'
              f'<a class="shotlink" href="{prefix}{lead["slug"]}/index.html">'
              f'{shot(_lead_shot, prefix, site, "r32", "(max-width:760px) 100vw, 560px", widths=(400, 800))}</a></div>'
              f'{_ad}<ul class="sec-list">{rows}</ul>'
            + _latest_block(prefix, sec[1:6])
            + trend_block(prefix, key, site)
            + _cross_block(prefix, key, stories)
            + daily_services_block(prefix, name)
            + '</div>'
            + PRO_MOTION_JS
            + footer(prefix, present))


def search_page(stories, present=None, site=None):
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    global POPUNDER_OK
    POPUNDER_OK = True
    prefix = ''
    present = present or {a['section'] for a in stories}
    rows = ''.join(
        f'<li><a href="{a["slug"]}/index.html"><div><span class="kick">{esc(a["section"])}</span>'
        f'<h3>{esc(a["title"])}</h3><p class="d">{esc(a["dek"])}</p></div>'
        f'<div class="m"><b>{esc(a["section"])}</b>{date_ar(dt(a))}</div></a></li>'
        for a in stories)
    return (head(prefix, f'بحث · {SITE_NAME}', 'بحث في كل صفحات الموقع') + '</head>\n<body>\n'
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + nav(prefix, '', present)
            + f'<main id="main"><div class="wrap"><div class="searchwrap">'
              f'<h1>بحث في الصفحات</h1>'
              f'<p class="hint">اكتب كلمة من العنوان أو الوصف. البحث بيشتغل على الصفحات نفسها، '
              f'من غير سيرفر.</p>'
              f'<form class="searchform" role="search" action="search.html">'
              f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
              f'<circle cx="11" cy="11" r="7"/><path d="M20 20l-4.3-4.3" stroke-linecap="round"/></svg>'
              f'<input id="q" name="q" type="search" placeholder="اكتب هنا…" autocomplete="off"/>'
              f'<button class="clear" type="button" id="clearq">مسح</button></form></div>'
              f'<div class="sres"><div class="count" id="count">{R.count_ar(len(stories))}</div>'
              f'<ol id="results">{rows}</ol></div></div>'
            + footer(prefix, present))


def notfound_page(present=None, site=None):
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    global POPUNDER_OK
    POPUNDER_OK = True
    prefix = ''
    return (head(prefix, f'الصفحة مش موجودة · {SITE_NAME}', 'الصفحة اللي طلبتها مش موجودة') + '</head>\n<body>\n'
            + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + nav(prefix, '', present)
            + f'<main id="main"><div class="wrap"><div class="empty">'
              f'<div class="glyph">٤٠٤</div><h1>الصفحة دي مش موجودة</h1>'
              f'<p>يمكن الرابط قديم، أو الصفحة اتغيّر عنوانها. جرّب من الرئيسية أو من البحث.</p>'
              f'<div class="chips"><a class="chip" href="{prefix}index.html">الرئيسية</a>'
              f'<a class="chip" href="{prefix}search.html">بحث</a></div></div></div>'
            + footer(prefix, present))


def doc_page(page, site=None, present=None):
    """صفحة نصية (الخصوصية وغيرها) على تصميم الموقع: .doc و .head، مش قالب قديم لوحده."""
    global POPUNDER_OK
    POPUNDER_OK = False   # الصفحات الثابتة (عن الموقع، الخصوصية، الشروط…) بدون بوبندر
    prefix = ''
    stories = []
    body = []
    for sec in page.get("sections") or []:
        body.append(f'<h2>{esc(sec.get("h") or "")}</h2>')
        for para in sec.get("p") or []:
            body.append(f'<p>{esc(para)}</p>')
    # 2026-12-29 01:18 (main): four places build a title; this is the second. A page whose own
    # title is the site name says it once, not "X · X".
    _pt = (page.get("title") or "").strip()
    _title = _pt if _pt == SITE_NAME.strip() else f'{_pt} · {SITE_NAME}'
    return (head(prefix, _title, page.get("lead") or page["title"])
            + '</head>\n<body>\n' + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site), small=True)
            + nav(prefix, '', present)
            + f'<main id="main"><div class="wrap"><div class="doc"><div class="head">'
              f'<span class="kick">{esc(page.get("kicker") or "عن الموقع")}</span>'
              f'<h1>{esc(page["title"])}</h1>'
              f'<p class="dek">{esc(page.get("lead") or "")}</p></div>'
              f'<div class="prose">{"".join(body)}</div></div></div>'
            + footer(prefix, present))


def _audit_json(rel):
    for base in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "site")):
        pass
    p = os.path.join(os.path.dirname(HERE), "data", rel)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            return None
    return None


def gate_figs():
    """أرقام البوّابات على صفحة عامة: القارئ (والمراجع) يشوف 60 فحص من «مفيش فحص»."""
    q = _audit_json("quote-audit.json") or []
    a = _audit_json(os.path.join("audit", "latest.json")) or {}
    qs = [r for r in q if r.get("kind") != "body"]
    bs = [r for r in q if r.get("kind") == "body"]
    ok = len([r for r in qs if r.get("status") in ("verbatim", "verbatim_evidence",
                                                    "translated_skip", "verbatim_stored")])
    # «مقارن في بيئة قادرة على الفتح» بيتحسب، واللي ما اتقارنش بيتقال باسمه.
    body_ok = len([r for r in bs if r.get("status") in ("body_clean", "body_clean_stored")])
    bad = len([r for r in q if r.get("status") in ("NOT_FOUND", "BODY_OVERLAP")])
    # «مش قادر أفتح الصفحة» مش إخفاق، بس مش نجاح برضه: بيتقال باسمه عشان القارئ يفرّق.
    unchecked = len([r for r in q if r.get("status") == "unverified_fetch"])
    probs = len(a.get("problems") or [])
    return ''.join('<div class="fig"><b>%s</b><span>%s</span></div>' % (v, k) for v, k in (
        (len(qs), 'اقتباس مفحوص'), (ok, 'اقتباس متحقّق'), (body_ok, 'متن مفحوص'),
        (bad, 'إخفاق في الفحص'), (unchecked, 'مش قادر يتفتح'), (probs, 'ملاحظة في الفحص اليومي')))


def gate_note():
    a = _audit_json(os.path.join("audit", "latest.json")) or {}
    n = a.get("pages")
    q = _audit_json("quote-audit.json") or []
    bs = [r for r in q if r.get("kind") == "body"]
    b_ok = len([r for r in bs if r.get("status") in ("body_clean", "body_clean_stored")])
    b_part = len([r for r in bs if r.get("status") == "body_partial"])
    b_un = len([r for r in bs if r.get("status") == "body_unchecked"])
    tr = len([r for r in q if r.get("status") == "translated_skip"])
    return ('الفحص بيشتغل مع كل بناء، ونتيجته بتتنشر هنا: %s صفحة اتفحصت في آخر فحص يومي. '
            'لو الأرقام دي اختفت، يبقى الفحص ما اشتغلش — مش إن كل حاجة تمام. '
            'وفي فحص المتن: %d فحص، منهم %d اتقابل بالكامل و%d جزئي و%d لسه من غير فحص — '
            'فالرقم فوق بيقول اللي اتقارن، مش إن كل حاجة اتقابلت. '
            'والاقتباس «متحقّق» بيضم %d اقتباس مترجم، اتحقّق من معناه مش من لفظه.'
            % (n if n else '—', len(bs), b_ok, b_part, b_un, tr))


def data_page(stories, site=None):
    """أرقام التحرير — كل رقم محسوب من الصفحات المنشورة، مش رقم مكتوب بالإيد."""
    prefix = ''
    present = {a['section'] for a in stories}
    n = len(stories)
    srcs = sum(n_src(a) for a in stories)
    days = sorted({dt(a).date() for a in stories})
    hours = [0] * 24
    for a in stories:
        hours[dt(a).hour] += 1
    peak = max(hours) or 1
    _live_sec = live_section_counts(site)
    sec_counts = [(name, _live_sec.get(key, 0)) for name, key in SECTIONS]
    # 2026-12-28 19:29 (٢٥-ج): صفحة التصحيح وصفحات الخدمة صفحات مخدومة، والجدول بيقولهم
    # بسطرين بدل ما يخليهم يختفوا من المجموع.
    sec_counts += [('تصحيح', _live_sec.get('تصحيح', 0)),
                   ('صفحات خدمة', _live_sec.get('خدمة', 0))]
    topmax = max(sec_counts, key=lambda x: x[1])[1] or 1
    with_img = sum(1 for a in stories if has_image(site, a))
    gen = sum(1 for a in stories if a.get('generated'))
    sens = sum(1 for a in stories if a.get('sensitive'))
    gaps = []
    ordered = sorted(stories, key=lambda a: a['published'])
    for x, y in zip(ordered, ordered[1:]):
        gaps.append((dt(y) - dt(x)).total_seconds() / 3600.0)
    med = sorted(gaps)[len(gaps) // 2] if gaps else 0

    nlive = live_pages(site) or n
    figs = ''.join(f'<div class="fig"><b>{v}</b><span>{k}</span></div>' for v, k in (
        (nlive, 'صفحة منشورة'), (srcs, 'مصدر مربوط'), (len(days), 'يوم نشر'), (f'{med:.1f}', 'ساعة، الوسيط بين صفحتين')))
    hb = ''.join(
        f'<div class="hb{" zero" if c == 0 else ""}{" peak" if c == peak and c else ""}">'
        f'<span class="hb-n">{c}</span><span class="hb-b" style="height:{int(100 * c / peak)}%"></span>'
        f'<span class="hb-h">{h}</span></div>' for h, c in enumerate(hours))
    sbs = ''.join(f'<div class="sb"><span class="sb-k">{name}</span>'
                  f'<span class="sb-t"><i style="width:{int(100 * c / topmax)}%"></i></span>'
                  f'<span class="sb-v">{c}</span></div>' for name, c in sec_counts if c)
    tl = ''.join(
        f'<div class="tl-row"><span class="tl-day">{date_ar(datetime(d.year, d.month, d.day, tzinfo=CAIRO))}</span>'
        f'<span class="tl-track">' + ''.join(
            f'<span class="dot" style="left:{int(100 * dt(a).hour / 24)}%"></span>'
            for a in stories if dt(a).date() == d) + '</span>'
        f'<span class="tl-n">{len([a for a in stories if dt(a).date() == d])}</span></div>'
        for d in days)
    return (head(prefix, f'أرقام التحرير · {SITE_NAME}',
                 'كل رقم في الصفحة دي محسوب من صفحات الموقع نفسه: مواعيد النشر، الأقسام، والمصادر.')
            + '</head>\n<body>\n' + f'<a class="skip" href="#main">تخطى إلى المحتوى</a>'
            + top(prefix, datetime.now(CAIRO))
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or n, small=True)
            + nav(prefix, '', present)
            + f'<main id="main"><div class="wrap"><header class="datahead">'
              f'<span class="kick">أرقام التحرير</span><h1>الصفحة دي بتتحسب من الموقع نفسه</h1>'
              f'<p class="stand">مفيش رقم هنا مكتوب بالإيد: العدد والمصادر والساعات كلها مقروءة من '
              f'سجلات النشر وقت بناء الصفحة.</p></header></div>'
            f'<section class="band"><div class="wrap"><div class="sechead" data-reveal="rule">'
            f'<h2>العدد</h2></div><div class="figrow">{figs}</div></div></section>'
            f'<section class="band dplate"><div class="wrap">'
            + sechead('مواعيد النشر على اليوم') + f'<div class="tl"><div class="tl-head">'
              f'<span></span><div class="tl-axis"><span>00</span><span>06</span><span>12</span>'
              f'<span>18</span><span>24</span></div><span></span></div>{tl}</div>'
              f'<p class="dnote">كل نقطة صفحة منشورة، على محور الساعة بتوقيت القاهرة.</p>'
              f'</div></section>'
            f'<section class="band dplate"><div class="wrap">'
            + sechead('الصفحات على مدار الساعة') + f'<div class="hbars">{hb}</div>'
              f'<p class="dnote">عدد الصفحات المنشورة في كل ساعة من اليوم. الساعات الفاضية بتفضل '
              f'فاضية: مفيش نشر عشان نكمّل عدد.</p></div></section>'
            f'<section class="band dplate"><div class="wrap dgrid"><div>'
            + sechead('الأقسام') + f'<div class="sbars">{sbs}</div>'
              f'<p class="dnote">التوزيع على الأقسام السبعة، وصفحة تصحيح، وصفحة خدمة. مجموع السطور هنا = عدد الصفحات المخدومة على الموقع.</p></div><div>'
            + sechead('الصور والتنبيهات')
            + f'<div class="sbars">'
              f'<div class="sb"><span class="sb-k">صور مرخّصة</span><span class="sb-t">'
              f'<i style="width:{int(100 * (with_img - gen) / max(with_img, 1))}%"></i></span>'
              f'<span class="sb-v">{with_img - gen}</span></div>'
              f'<div class="sb"><span class="sb-k">صور مولّدة</span><span class="sb-t">'
              f'<i style="width:{int(100 * gen / max(with_img, 1))}%"></i></span>'
              f'<span class="sb-v">{gen}</span></div>'
              f'<div class="sb"><span class="sb-k">صفحات حساسة</span><span class="sb-t">'
              f'<i style="width:{int(100 * sens / max(n, 1))}%"></i></span>'
              f'<span class="sb-v">{sens}</span></div></div>'
              f'<p class="dnote">الصورة المولّدة بتتكتب تحتها إنها مولّدة وليست صورة للحدث، في نفس '
              f'مكان كريدت الصورة.</p></div></div></section>'
            f'<section class="band dplate"><div class="wrap">'
            + sechead('فحص الاقتباس والفحص اليومي')
            + f'<div class="figrow">{gate_figs()}</div>'
              f'<p class="dnote">{gate_note()}</p></div></section>'
            f'<section class="band dmethod"><div class="wrap">'
            + sechead('الطريقة') + '<div class="mrow">'
              f'<p><b>منين الأرقام</b>من سجلات النشر نفسها اللي الصفحات بتتبني منها: كل صفحة ليها '
              f'وقت نشر، وقسم، وقائمة مصادر.</p>'
              f'<p><b>إيه اللي مش هنا</b>مفيش زوار، ولا مشاهدات، ولا تحليلات: الموقع مش بيحط '
              f'كوكيز تتبّع، فالأرقام عن التحرير بس.</p>'
              f'<p><b>امتى بتتحدّث</b>كل مرة الموقع بيتبني — يعني مع كل دورة نشر، مش على جدول '
              f'منفصل.</p></div></div></section>'
            + footer(prefix, present))


# ------------------------------------------------------------------ feed

def feed(stories):
    return R.feed(stories)


def main():
    ap_check = '--check' in sys.argv
    if not ap_check:
        print(__doc__)
        return 0
    import glob
    import re
    css = open(os.path.join(R.__dict__.get('SITE', '.') if False else
                            os.path.join(os.path.dirname(HERE), 'src', 'design', 'style.css')),
               encoding='utf-8').read() if os.path.exists(
        os.path.join(os.path.dirname(HERE), 'src', 'design', 'style.css')) else ''
    if not css:
        print('no src/design/style.css to check against')
        return 2
    design = set(re.findall(r'\.([a-zA-Z][\w-]*)', css))
    extra = os.path.join(os.path.dirname(HERE), 'src', 'design', 'ala-extra.css')
    if os.path.exists(extra):
        design |= set(re.findall(r'\.([a-zA-Z][\w-]*)', open(extra, encoding='utf-8').read()))
    used = set()
    for f in glob.glob(os.path.join(os.path.dirname(HERE), 'site', '**', '*.html'), recursive=True):
        for m in re.findall(r'class="([^"]+)"', open(f, encoding='utf-8').read()):
            used |= set(m.split())
    miss = sorted(used - design)
    print('classes used: %d · missing from stylesheet: %d' % (len(used), len(miss)))
    for c in miss:
        print('  ✗ .%s' % c)
    return 1 if miss else 0


if __name__ == '__main__':
    raise SystemExit(main())
