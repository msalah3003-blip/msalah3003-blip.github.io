#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render.py — محرّك الرسم اليومي لموقع «على رأس كل دقيقة».

بيبني صفحات الموقع من سجل المحتوى src/content.json على نفس قالب البناء الحالي
(نفس الكلاسات والماركب)، من غير ما يمسح الفولدر. الصفحات القديمة اللي محتواها
ما اتغيّرش ما بتتكتبش تاني، عشان طبقات المشاركة والسيو اللي عليها تفضل زي ما هي.

    python3 tools/render.py --site site --content src/content.json
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta

CAIRO = timezone(timedelta(hours=2))
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
          'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
DAYS = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
SECTIONS = [('تقنية', 'tech'), ('اقتصاد', 'money'), ('علوم', 'science'), ('عالم', 'world'),
            ('مصر', 'egypt'), ('ثقافة', 'culture'), ('رياضة', 'sport'),
            ('أديان', 'faith'), ('تقنية البناء', 'build')]
SECKEY = dict(SECTIONS)
SECINTRO = {
    'تقنية': 'الذكاء الاصطناعي والمنصات والأجهزة',
    'اقتصاد': 'البورصة والأسواق والأعمال',
    'علوم': 'علوم وفضاء وصحة',
    'عالم': 'ما يحدث خارج المنطقة',
    'مصر': 'داخل مصر: قرارات ومؤسسات وحياة يومية',
    'ثقافة': 'فنون ومجتمع وترفيه',
    'رياضة': 'كرة ومباريات',
    'أديان': 'المؤسسات والطقوس والنصوص: ما تقوله الجهة نفسها',
    'تقنية البناء': 'عالم البناء المشيّد: مواد وطرق ومعدات ومشروعات كبرى وبنية تحتية',
}
BASE = 'https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/'
SITE_NAME = 'على رأس كل دقيقة'
TAGLINE = 'كل حدث يستاهل صفحة: الخبر بالعربي، بمصادره، وزاويتنا'


# ------------------------------------------------------------------ helpers

def wmask(text):
    """كل كلمة في ماسك: .w > .wi — الدخول كلمة كلمة. من غير JS بتفضل نص عادي."""
    out = []
    for n, word in enumerate((text or "").split()):
        out.append('<span class="w" style="--w:%d"><span class="wi">%s</span></span>'
                   % (n, esc(word)))
    return " ".join(out)


def esc(s):
    return (s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def attr(s):
    return esc(s).replace('"', '&quot;')


def dt(a):
    return datetime.fromisoformat(a['published']).astimezone(CAIRO)


def date_ar(d):
    return f"{d.day} {MONTHS[d.month-1]} {d.year}"


def day_ar(d):
    return f"{DAYS[d.weekday()]} {date_ar(d)}"


def time_ar(d):
    return f"{d.hour:02d}:{d.minute:02d}"


def n_src(a):
    return len(a.get('sources') or [])


def read_time(a):
    meta = a.get('meta') or []
    for m in meta:
        mm = re.search(r'(\d+)\s*دقايق', m)
        if mm:
            return int(mm.group(1))
    return max(1, round(sum(len(p) for p in a.get('paras') or []) / 900))


def srcset(slug, root='', widths=(400, 800, 1200)):
    return ', '.join(f'{root}img/{slug}-{w}.webp {w}w' for w in widths)


_SITE = None


def _img_dims(site, slug, w):
    """(width, height) of img/<slug>-<w>.webp, so the page reserves the real box."""
    base = site or _SITE or '.'
    path = os.path.join(base, 'img', "%s-%d.webp" % (slug, w))
    try:
        from PIL import Image
        with Image.open(path) as im:
            iw, ih = im.size
        if iw <= 0 or ih <= 0:
            return w, 500
        return w, int(round(ih * w / float(iw)))
    except Exception:
        return w, 500


def has_image(site, a):
    site = site or _SITE or '.'
    return os.path.exists(os.path.join(site, 'img', f"{a['slug']}-800.webp"))


def img_tag(site, a, sizes, root='', loading='', cls='', widths=(400, 800, 1200)):
    """<img> بنفس شكل البناء الحالي، أو لوحة البديل لو مفيش صورة مرخّصة."""
    if not has_image(site, a):
        return ('<div class="hero-ph ph-fallback" role="img" aria-label="لا توجد صورة متاحة بترخيص يسمح بالنشر">'
                '<span class="ph-mark">ع</span>'
                '<span class="ph-text">لا توجد صورة متاحة بترخيص يسمح بإعادة النشر لهذا الخبر</span></div>')
    ld = f' loading="{loading}"' if loading else ''
    _w = max(widths)
    _w, _h = _img_dims(site, a['slug'], _w)
    return (f'<img alt="{attr(a.get("alt") or a["title"])}" class="{cls}" height="{_h}"{ld} '
            f'sizes="{sizes}" src="{root}img/{a["slug"]}-{_w}.webp" '
            f'srcset="{srcset(a["slug"], root, widths)}" width="{_w}"/>')


# ------------------------------------------------------------------ chrome

def nav(prefix, active='', present=None):
    items = [f'<li><a href="{prefix}index.html">الرئيسية</a></li>']
    for name, key in SECTIONS:
        if present is not None and name not in present:
            continue
        cur = ' aria-current="page"' if name == active else ''
        items.append(f'<li><a{cur} href="{prefix}qism/{key}/index.html">{name}</a></li>')
    return ('<nav aria-label="الأقسام" class="sections"><div class="wrap"><ul>'
            + ''.join(items) + '</ul></div></nav>')


def topbar(prefix, today):
    return f'''<div class="topbar"><div class="wrap">
<span class="date">{day_ar(today)} · القاهرة</span>
<span class="tools"><a href="{prefix}search.html">بحث</a><a class="hide-sm" href="{prefix}about.html">عن الموقع</a><a href="{prefix}feed.xml">RSS</a></span>
</div></div>
<header class="masthead"><div class="wrap">
<a class="brand" href="{prefix}index.html">{SITE_NAME}</a>
<p class="tag">{TAGLINE}</p>
</div></header>
'''


def footer(prefix):
    secs = ''.join(f'<li><a href="{prefix}qism/{k}/index.html">{n}</a></li>' for n, k in SECTIONS)
    return f'''</main><footer class="site"><div class="wrap">
<div class="cols">
<div>
<h3>{SITE_NAME}</h3>
<p style="font-family:var(--serif);font-size:15px;line-height:1.8;color:#3a3a35;margin:0 0 10px">
      صفحة لكل حدث يستاهل: الخبر بالعربي، بمصدرين مستقلين على الأقل، باقتباس منسوب، وزاوية مكتوبة عندنا.
      اللي ما يعدّيش البوابة ما ينشرش.</p>
<p style="font-size:12.5px;color:var(--muted);margin:0">تصحيح أو ملاحظة: <a href="{prefix}contact.html" style="text-decoration:underline">راسل التحرير</a></p>
</div>
<div><h3>الأقسام</h3><ul>{secs}</ul></div>
<div><h3>الموقع</h3><ul>
<li><a href="{prefix}about.html">عن الموقع وقواعد النشر</a></li>
<li><a href="{prefix}privacy.html">الخصوصية والكوكيز</a></li>
<li><a href="{prefix}search.html">بحث</a></li><li><a href="{prefix}share-cards.html">كروت المشاركة</a></li>
<li><a href="{prefix}feed.xml">خلاصة RSS</a></li>
<li><a href="{prefix}sitemap.xml">خريطة الموقع</a></li>
</ul></div>
</div>
<p class="note">© {datetime.now(CAIRO).year} {SITE_NAME}. الصفحات مكتوبة بمراجعة تحريرية، والمصادر مربوطة في كل صفحة.
الصور منسوبة لأصحابها. الموقع لا يستخدم أدوات تتبّع، ويعتمد على إعلانات جوجل أدسنس لعرض الإعلانات.</p>
</div></footer>
<script src="{prefix}app.js" defer></script>
<script src="{prefix}motion.js" defer></script>
</body></html>
'''


def head(prefix, title, desc, ld=None, extra=''):
    ldblock = ''
    if ld:
        ldblock = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>'
    return f'''<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8"/>
<meta content="width=device-width,initial-scale=1" name="viewport"/>
<title>{esc(title)}</title>
<meta content="{attr(desc)}" name="description"/>
<script>try{{var t=localStorage.getItem('ard.theme');if(t)document.documentElement.dataset.theme=t;else if(matchMedia('(prefers-color-scheme:dark)').matches)document.documentElement.dataset.theme='dark';if(!matchMedia('(prefers-reduced-motion:reduce)').matches)document.documentElement.classList.add('mo');setTimeout(function(){{var r=document.querySelectorAll('[data-reveal]:not(.in)');for(var i=0;i<r.length;i++)r[i].classList.add('in')}},1600)}}catch(e){{}}</script>
<link href="{prefix}style.css" rel="stylesheet"/>
<link href="{prefix}feed.xml" rel="alternate" title="{SITE_NAME}" type="application/rss+xml"/>
{ldblock}{extra}'''


# ------------------------------------------------------------------ cards

def card(a, prefix, site=None):
    return f'''<div class="card" data-reveal="img">
<a href="{prefix}{a['slug']}/index.html">{img_tag(site, a, '(max-width:720px) 100vw, 380px', prefix, 'lazy')}</a>
<span class="kicker">{esc(a['section'])}</span>
<h3><a href="{prefix}{a['slug']}/index.html">{esc(a['title'])}</a></h3>
<p>{esc(a['dek'])}</p>
<p class="meta">{date_ar(dt(a))} · {time_ar(dt(a))}<span class="dot">·</span><span class="src">{n_src(a)} مصادر</span></p>
</div>'''


def card_grid(stories, prefix, site=None):
    return '<div class="grid three">' + ''.join(card(a, prefix, site) for a in stories) + '</div>'


# ------------------------------------------------------------------ article

def article_ld(a, prefix, has_img=True):
    """JSON-LD مبسّط — build_seo بيعيد بناء الهيد كامل بعد كده، بس لازم يلاقي NewsArticle."""
    ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": a['title'],
        "description": a['dek'],
        "inLanguage": "ar",
        "datePublished": a.get('first_published') or a['published'],
        "dateModified": a['published'],
        "articleSection": a['section'],
        "isBasedOn": [s['url'] for s in a.get('sources') or []],
    }
    if has_img:
        ld["image"] = [BASE + f"img/{a['slug']}-1200.webp"]
    return ld


def article_page(site, a, stories):
    prefix = '../'
    present = {x['section'] for x in stories}
    d = dt(a)
    rt = read_time(a)
    body = []

    fig_cap_url = a.get('caption_url') or ''
    fig_cap = (a.get('caption') or '').strip()
    if fig_cap:
        fig_cap_html = (f'<figcaption>{esc(fig_cap)}\n'
                        + (f'        · <a href="{attr(fig_cap_url)}" rel="noopener nofollow" target="_blank">صفحة المصدر</a>' if fig_cap_url else '')
                        + '</figcaption>')
    else:
        fig_cap_html = ''
    hero_img = img_tag(site, a, "(max-width:760px) 100vw, 720px", prefix)
    hero_img = hero_img.replace('<img ', '<img style="view-transition-name:vt-%s" ' % a['slug'], 1)
    fig = (f'<figure class="hero" data-reveal="plate">{hero_img}\n'
           f'{fig_cap_html}</figure>')

    # المتن + مساحة الإعلان بعد الفقرة التانية (وبتتشال في الصفحات الحساسة)
    prose = []
    for i, p in enumerate(a.get('paras') or []):
        prose.append(f'<p>{esc(p)}</p>')
        if i == 1:
            if a.get('sensitive'):
                prose.append('<!-- إعلانات موقوفة: صفحة حساسة (article-sensitivity) -->')
            else:
                prose.append('<aside aria-label="إعلان" class="ad"><span class="lab">إعلان</span>\n'
                             '<div class="slot">مساحة إعلان — 336×280، بعد الفقرة التانية ومش قبلها</div></aside>')

    numbers = ''
    if a.get('numbers'):
        rows = ''.join(f'<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in a['numbers'])
        numbers = f'<div class="numbers"><h2>الأرقام</h2><table>{rows}</table></div>'

    quote = ''
    q = a.get('quote')
    if q and q.get('text'):
        cite = esc(q.get('cite_text') or '')
        if q.get('cite_url'):
            cite += f' — <a href="{attr(q["cite_url"])}" rel="noopener nofollow" target="_blank">{esc(q.get("cite_outlet") or "")}</a>'
        # اقتباس أجنبي: الترجمة العربية في البلوك، والأصل الإنجليزي في سطر صغير تحته معلَّم
        # إنه ترجمة — الاقتباس المترجم من غير تعليم بيقدّم كلامًا للمتحدث ما قالهوش بالعربي.
        _qt = q.get("text_ar") or q["text"]
        quote = (f'<div class="quote"><p class="qlead">{esc(q.get("qlead") or "")}</p>'
                 f'<blockquote>{esc(_qt)}</blockquote>\n'
                 f'<cite>{cite}</cite>')
        if q.get("text_ar"):
            quote += (f'<p class="qtr"><span class="trlab">ترجمةً عن {esc(q.get("cite_outlet") or "")}</span>'
                      f' · النص الأصلي: «{esc(q.get("orig") or "")}»</p>')
        quote += f'<p class="qmean">{esc(q.get("qmean") or "")}</p></div>'

    angle = ''
    if a.get('angle'):
        angle = f'<section class="box angle"><h2>زاوية «{SITE_NAME}»</h2><p>{esc(a["angle"])}</p></section>'

    context = ''
    if a.get('context'):
        items = ''.join(f'<li>{esc(c)}</li>' for c in a['context'])
        context = f'<section class="box context"><h2>الخلفية</h2><ul>{items}</ul></section>'

    srcs = ''.join(
        f'<li><a href="{attr(s["url"])}" rel="noopener nofollow" target="_blank">{esc(s["title"])}</a>\n'
        f'<span class="out">{esc(s.get("outlet") or "")}</span></li>'
        for s in a.get('sources') or [])
    sources = f'<section class="sources"><h2>المصادر</h2><ol>{srcs}</ol></section>'

    # صفحات ذات صلة: نفس القسم الأول، وبعدها الأحدث
    others = [x for x in stories if x['slug'] != a['slug']]
    same = [x for x in others if x['section'] == a['section']]
    related = (same + [x for x in others if x['section'] != a['section']])[:3]

    head_ld = article_ld(a, prefix, has_image(None, a))
    title = f"{a['title']} · {SITE_NAME}"
    desc = a['dek']

    sensitive_meta = ''
    body_open = '<body>'
    if a.get('sensitive'):
        sensitive_meta = '<meta name="article-sensitivity" content="sensitive">\n<meta name="page-ads" content="off">\n'
        body_open = '<body data-sensitive="true" class="sensitive">'

    return (head(prefix, title, desc, head_ld, sensitive_meta)
            + '</head>\n' + body_open + '\n'
            + topbar(prefix, datetime.now(CAIRO))
            + nav(prefix, a['section'], present)
            + f'''<main class="wrap" id="main">
<article class="post">
<p class="crumbs"><a href="{prefix}index.html">الرئيسية</a><span>›</span><a href="{prefix}qism/{SECKEY.get(a['section'],'world')}/index.html">{esc(a['section'])}</a></p>
<span class="kicker">{esc(a['section'])}</span>
<h1 style="view-transition-name:vtt-{a['slug']}">{wmask(a['title'])}</h1>
<p class="dek">{esc(a['dek'])}</p>
<div class="postmeta">
<span class="mi">{day_ar(d)} · {time_ar(d)} بتوقيت القاهرة</span>
<span class="dot">·</span><span class="mi">{rt} دقايق قراءة</span>
<span class="dot">·</span><span class="mi src">{n_src(a)} مصادر</span>
</div>
{fig}
<div class="prose">{''.join(prose)}</div>
{numbers}
{quote}
{angle}
{context}
{sources}
<div class="pubbox">
<div class="mark">ع</div>
<p><strong>{SITE_NAME}</strong>
    صفحة تحريرية مستقلة: كل صفحة بتتنشر بعد بوابة تحريرية — عنوان عربي حقيقي، مصدرين مستقلين على الأقل،
    اقتباس منسوب لو المصدر فيه، ولو المصادر مفيهاش تصريح بنقولها في سطر، وزاوية مكتوبة عندنا. <a href="{prefix}about.html" style="text-decoration:underline">قواعد النشر</a></p>
</div>
</article>
<section class="related"><h2 class="sechead"><span>صفحات ذات صلة</span></h2>{card_grid(related, prefix, site)}</section>
''' + footer(prefix))


# ------------------------------------------------------------------ home

def lead_block(a, prefix, site=None, sizes='(max-width:760px) 100vw, 620px'):
    return f'''<section class="lead">
<div>
<span class="kicker">{esc(a['section'])}</span>
<h2><a href="{prefix}{a['slug']}/index.html">{esc(a['title'])}</a></h2>
<p class="dek">{esc(a['dek'])}</p>
<p class="meta"><span class="mi">{date_ar(dt(a))} · {time_ar(dt(a))}</span><span class="dot">·</span>
<span class="mi src">{n_src(a)} مصادر</span><span class="dot">·</span><span class="mi">{read_time(a)} دقايق قراءة</span></p>
</div>
<div class="pic"><a href="{prefix}{a['slug']}/index.html">{img_tag(site, a, sizes, prefix)}</a></div>
</section>'''


def home_page(site, stories):
    prefix = ''
    present = {a['section'] for a in stories}
    lead = stories[0]
    latest = stories[1:4]

    # 2026-12-30 (A-119, main): the home page's only <h1> was the lead story's headline, so the
    # page title was today's news and og:image:alt inherited it. The section pages already carry
    # <header class="sechero"><h1>SECTION</h1> and an <h2> lead; the home page now matches them.
    hero = ('<header class="sechero"><h1>%s</h1><p class="sub"><span>%s</span></p></header>'
            % (esc(SITE_NAME), esc(TAGLINE)))
    blocks = [f'<main class="wrap" id="main">\n{hero}\n{lead_block(lead, prefix, site)}']
    blocks.append('<section class="section-block"><h2 class="sechead"><span>أحدث الصفحات</span>'
                  f'<a href="search.html">بحث في الموقع ←</a></h2>{card_grid(latest, prefix, site)}</section>')

    # السجل — بالوقت
    log = ['<section class="section-block"><h2 class="sechead"><span>السجل — بالوقت</span></h2>']
    by_day = {}
    for a in stories:
        by_day.setdefault(dt(a).date(), []).append(a)
    for day in sorted(by_day, reverse=True):
        log.append(f'<h2 class="daymark">{day_ar(datetime(day.year, day.month, day.day, tzinfo=CAIRO))}</h2>')
        log.append('<ul class="timeline">')
        for a in by_day[day]:
            d = dt(a)
            log.append(f'<li><time>{time_ar(d)}</time><div>\n'
                       f'<div class="t"><a href="{a["slug"]}/index.html">{esc(a["title"])}</a></div>\n'
                       f'<div class="s">{esc(a["section"])} · {n_src(a)} مصادر · {read_time(a)} دقايق قراءة</div></div></li>')
        log.append('</ul>')
    log.append('</section>')
    blocks.append(''.join(log))

    for name, key in SECTIONS:
        sec = [a for a in stories if a['section'] == name][:3]
        if not sec:
            continue
        blocks.append(f'<section class="section-block"><h2 class="sechead"><span>{name}</span>'
                      f'<a href="qism/{key}/index.html">كل {name} ←</a></h2>{card_grid(sec, prefix, site)}</section>')

    title = f'{SITE_NAME} — آخر الأخبار المشروحة بالعربي'
    return (head(prefix, title, TAGLINE)
            + '</head>\n<body>\n' + topbar(prefix, datetime.now(CAIRO)) + nav(prefix, '', present)
            + ''.join(blocks) + footer(prefix))


# ------------------------------------------------------------------ section

def count_ar(n):
    if n == 1:
        return 'صفحة واحدة'
    if n == 2:
        return 'صفحتان'
    if 3 <= n <= 10:
        return f'{n} صفحات'
    return f'{n} صفحة'


def qism_page(site, name, key, stories):
    prefix = '../../'
    present = {a['section'] for a in stories}
    sec = [a for a in stories if a['section'] == name]
    title = f'{name} · {SITE_NAME}'
    intro = f'<p style="font-family:var(--serif);font-size:15px;color:var(--muted);margin:16px 0 0">{SECINTRO.get(name,"")} — {count_ar(len(sec))}</p>'
    if not sec:
        return None  # قسم من غير صفحات ما بيتنشرش أصلاً
    body = [f'<main class="wrap" id="main">\n{intro}\n{lead_block(sec[0], prefix, site)}',
            f'<section class="section-block"><h2 class="sechead"><span>كل صفحات {name}</span></h2>'
            f'{card_grid(sec[1:] or sec[:1], prefix, site)}</section>']
    return (head(prefix, title, f'{SECINTRO.get(name,"")} — كل صفحات {name} في {SITE_NAME}')
            + '</head>\n<body>\n' + topbar(prefix, datetime.now(CAIRO)) + nav(prefix, name, present)
            + ''.join(body) + footer(prefix))


# ------------------------------------------------------------------ 404

def notfound_page(present):
    prefix = ''
    body = f'''<main class="wrap" id="main">
<div class="post" style="padding:60px 0 40px;max-width:760px;margin:0 auto;text-align:center">
<span class="kicker">خطأ 404</span>
<h1 style="font-size:clamp(26px,5vw,40px);margin:0 0 14px">الصفحة دي مش موجودة</h1>
<p class="dek">يمكن اللينك قديم، أو الصفحة اتشالت، أو الرابط فيه غلطة. اللي بتدور عليه غالباً لسه على الموقع، وده أسرع طريق توصله.</p>
<p><a href="index.html" style="display:inline-block;background:#8a1c1c;color:#faf7f0;padding:12px 22px;border-radius:6px;text-decoration:none;font-weight:700">الرئيسية</a>
<a href="search.html" style="display:inline-block;margin-right:10px;padding:12px 22px;border:1px solid #8a1c1c;color:#8a1c1c;border-radius:6px;text-decoration:none;font-weight:700">ابحث في الموقع</a></p>
</div>'''
    return (head(prefix, f'الصفحة مش موجودة · {SITE_NAME}', 'خطأ 404: الصفحة المطلوبة مش موجودة على «على رأس كل دقيقة». جرّب البحث في الموقع أو ارجع للرئيسية.')
            + '</head>\n<body>\n' + topbar(prefix, datetime.now(CAIRO)) + nav(prefix, '', present)
            + body + footer(prefix))


# ------------------------------------------------------------------ search

def search_page(stories, present=None):
    idx = [{"t": a['title'], "d": a['dek'], "u": f"{a['slug']}/index.html",
            "s": a['section'], "dt": date_ar(dt(a))} for a in stories]
    js = '''<script>
var IDX = ''' + json.dumps(idx, ensure_ascii=False) + ''';
var q = document.getElementById('q'), hits = document.getElementById('hits');
function render(term){
  term = (term||'').trim();
  if(!term){ hits.innerHTML = '<p class="empty">اكتب كلمة للبحث في ' + IDX.length + ' صفحة.</p>'; return; }
  var t = term.replace(/[أإآ]/g,'ا');
  var res = IDX.filter(function(x){
    var hay = (x.t + ' ' + x.d + ' ' + x.s).replace(/[أإآ]/g,'ا');
    return hay.indexOf(t) > -1;
  });
  if(!res.length){ hits.innerHTML = '<p class="empty">مفيش نتائج لـ «' + term + '».</p>'; return; }
  hits.innerHTML = '<p class="empty">' + res.length + ' نتيجة</p>' + res.map(function(x){
    return '<div class="card"><span class="kicker">' + x.s + '</span>' +
           '<h3><a href="' + x.u + '">' + x.t + '</a></h3>' +
           '<p>' + x.d + '</p><p class="meta">' + x.dt + '</p></div>';
  }).join('');
}
q.addEventListener('input', function(){ render(q.value); });
var m = location.search.match(/[?&]q=([^&]*)/);
if(m){ q.value = decodeURIComponent(m[1].replace(/\\+/g,' ')); render(q.value); }
</script>'''
    body = f'''<main class="wrap" id="main">
<div class="post" style="padding-top:22px;max-width:860px;margin:0 auto">
<h1 style="font-size:clamp(24px,4.6vw,34px);margin:0 0 14px;color:var(--ink)">بحث في الموقع</h1>
<div class="searchbox"><input aria-label="بحث" id="q" placeholder="اكتب كلمة… مثال: الذكاء الاصطناعي، غزة، البورصة" type="search"/></div>
<div id="hits"><p class="empty">اكتب كلمة للبحث في {len(idx)} صفحة.</p></div>
</div>'''
    return (head('', f'بحث في الموقع · {SITE_NAME}', f'ابحث في {len(idx)} صفحة من {SITE_NAME}')
            + '</head>\n<body>\n' + topbar('', datetime.now(CAIRO)) + nav('', '', present)
            + body + footer('').replace('</main>', '') .replace('</body></html>', '') + js + '</body></html>')


# ------------------------------------------------------------------ feed

def feed(stories):
    items = []
    for a in stories:
        d = dt(a)
        items.append(f'''<item>
  <title>{esc(a['title'])}</title>
  <link>{BASE}{a['slug']}/</link>
  <guid isPermaLink="true">{BASE}{a['slug']}/</guid>
  <pubDate>{d.strftime('%a, %d %b %Y %H:%M:%S +0200')}</pubDate>
  <category>{esc(a['section'])}</category>
  <description>{esc(a['dek'])}</description>
</item>''')
    newest = dt(stories[0]).strftime('%a, %d %b %Y %H:%M:%S +0200')
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>{SITE_NAME}</title>
<link>{BASE}</link>
<atom:link href="{BASE}feed.xml" rel="self" type="application/rss+xml"/>
<description>{esc(TAGLINE)}</description>
<language>ar-eg</language>
<lastBuildDate>{newest}</lastBuildDate>
{''.join(items)}
</channel></rss>
'''


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='site')
    ap.add_argument('--content', default='src/content.json')
    ap.add_argument('--state', default='src/render-state.json')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()

    import render_design as D  # noqa: E402  الصفحات على نظام التصميم

    global _SITE
    site = os.path.abspath(args.site)
    _SITE = site
    stories = json.load(open(args.content, encoding='utf-8'))
    stories.sort(key=lambda a: a['published'], reverse=True)

    state = {}
    if os.path.exists(args.state):
        state = json.load(open(args.state, encoding='utf-8'))

    written, skipped = [], []
    for a in stories:
        html = D.article_page(site, a, stories)
        h = hashlib.sha256(html.encode()).hexdigest()
        path = os.path.join(site, a['slug'], 'index.html')
        if not args.force and state.get(a['slug']) == h and os.path.exists(path):
            skipped.append(a['slug'])
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w', encoding='utf-8').write(html)
        state[a['slug']] = h
        written.append(a['slug'])

    open(os.path.join(site, 'index.html'), 'w', encoding='utf-8').write(D.home_page(site, stories))
    present = {a['section'] for a in stories}
    for name, key in SECTIONS:
        d = os.path.join(site, 'qism', key)
        page = D.qism_page(site, name, key, stories)
        if page is None:
            stale = os.path.join(d, 'index.html')
            if os.path.exists(stale):
                os.remove(stale)
                print(f'  - قسم فاضي اتشال: {key}')
            continue
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page)
    open(os.path.join(site, 'search.html'), 'w', encoding='utf-8').write(D.search_page(stories, present, site))
    open(os.path.join(site, '404.html'), 'w', encoding='utf-8').write(D.notfound_page(present, site))
    open(os.path.join(site, 'data.html'), 'w', encoding='utf-8').write(D.data_page(stories, site))
    pagesdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'pages')
    if os.path.isdir(pagesdir):
        for fn in sorted(os.listdir(pagesdir)):
            if fn.endswith('.json'):
                page = json.load(open(os.path.join(pagesdir, fn), encoding='utf-8'))
                open(os.path.join(site, page['slug']), 'w', encoding='utf-8').write(D.doc_page(page, site, {a['section'] for a in stories}))
    open(os.path.join(site, 'feed.xml'), 'w', encoding='utf-8').write(feed(stories))

    json.dump(state, open(args.state, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'رسم: {len(written)} صفحة جديدة/متغيّرة · {len(skipped)} صفحة زي ما هي · '
          f'الرئيسية + {len(SECTIONS)} أقسام + بحث + feed · إجمالي {len(stories)} قصة')
    for s in written:
        print('  + ' + s)


if __name__ == '__main__':
    sys.exit(main())
