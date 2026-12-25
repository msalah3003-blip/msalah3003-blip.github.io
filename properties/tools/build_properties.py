#!/usr/bin/env python3
# /properties/ : every property, its URL, the subject it covers, and the matching rule.
import json, os, html, re, datetime

FEED = '/tmp/tl.json'
OUT = '/tmp/gh/properties/index.html'
CSS = '/tmp/gh/properties/style.css'
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
# الصفحة بتقرأ الملف ساعة البناء، فالتاريخ اللي بيتكتب هو تاريخ القراءة فعلًا، ما يتكتبش بإيد
_now = datetime.datetime.now()
TODAY = "%d %s %d" % (_now.day, MONTHS[_now.month - 1], _now.year)

_DESC_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'descriptions-ar.json')
try:
    _D = json.load(open(_DESC_PATH, encoding='utf-8'))
except OSError:
    _D = {}
DESC_AR = _D.get('slugs') or {}
DESC_AR_URL = _D.get('urls') or {}


def ltr(text):
    """يلف المقاطع اللاتينية في bdi عشان اتجاه السطر العربي ما يقلبهاش.

    اللف بيحصل على النص الخام قبل الهروب، فالوسوم نفسها ما بتتهربش والكيانات ما بتتقسمش.
    """
    text = str(text or '')
    out, i = [], 0
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9 .,:;'’&()/%\-]*[A-Za-z0-9]|[A-Za-z]", text):
        out.append(html.escape(text[i:m.start()]))
        out.append('<bdi dir="ltr">%s</bdi>' % html.escape(m.group(0)))
        i = m.end()
    out.append(html.escape(text[i:]))
    return ''.join(out)


def i18n_tag():
    """نفس وسم طبقة اللغة اللي في الصفحة الرئيسية، بنسخة الكاش اللي عليها."""
    try:
        home = open('/tmp/gh/index.html', encoding='utf-8').read()
        m = re.search(r'src="((?:https://msalah3003-blip\.github\.io|\.\.)?/i18n\.js[^"]*)"', home)
        if m:
            src = m.group(1)
            if not src.startswith('http'):
                src = 'https://msalah3003-blip.github.io/' + src.split('/')[-1]
            return '<script src="%s" defer></script>' % src
    except OSError:
        pass
    return '<script src="https://msalah3003-blip.github.io/i18n.js" defer></script>'


d = json.load(open(FEED, encoding='utf-8'))
_PJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'empire-app', 'tools', 'properties.json')
_rows = json.load(open(_PJ, encoding='utf-8'))['properties']
try:
    _feed = {r.get('slug'): r for r in d['properties']['rows']}
except KeyError:
    _feed = {}
rows = []
for _r in _rows:
    _r = dict(_r)
    _f = _feed.get(_r.get('slug')) or {}
    _r['topics'] = _f.get('topics') or []
    _r['topic_count'] = _f.get('topic_count')
    rows.append(_r)
BLOCKED = (d.get('dupcheck') or {}).get('blocked_list') or []


def blocked_id(title):
    """موضوع في قائمة المحجوب في ملف الترند لا يظهر في هذه الصفحة، ولا حتى كإشارة.

    القائمة بتشيل الموضوع من الـpick؛ الصفحة دي بيشوفها الناس، فالموضوع المحجوب يتشال منها كمان.
    """
    s2 = (title or '').lower()
    for b in BLOCKED:
        gs = b.get("all") or []
        if gs and all(any(w.lower() in s2 for w in g) for g in gs):
            return b.get("id")
    return None


dropped = []
for r in rows:
    tp = r.get("topics") or []
    keep = []
    for t in tp:
        ttl = t.get("title") or t.get("topic") or ""
        bid = blocked_id(ttl)
        if bid:
            dropped.append((r.get("slug"), bid, ttl))
        else:
            keep.append(t)
    if len(keep) != len(tp):
        # العدد في الفيد بيغطي كل المواضيع، والقائمة المعروضة مقتصرة على ٦، فبنطرح اللي اتشال
        # من العدد الأصلي بدل ما نستبدله بطول القائمة المقتصرة.
        r["topics"] = keep
        r["topic_count"] = max(0, (r.get("topic_count") or 0) - (len(tp) - len(keep)))

gen = d.get('generated_at', '')
note_props = (d.get('properties') or {}).get('note', '')
e = html.escape

CSS_TEXT = """/* فهرس المواقع · عالم واحد */
:root{--ink:#16211c;--mut:#5b6b63;--line:#dfe6e1;--bg:#f7f8f6;--acc:#14342b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 "Segoe UI",Tahoma,Arial,sans-serif}
a{color:var(--acc)}
.mast{background:var(--acc);color:#fff}
.mast .wrap{max-width:1000px;margin:0 auto;padding:14px 18px;display:flex;gap:14px;align-items:baseline;flex-wrap:wrap}
.mast .brand{color:#fff;text-decoration:none;font-weight:700;font-size:1.1rem}
.mast a.nav{color:#cfe0d7;text-decoration:none;font-size:.9rem}
main{max-width:1000px;margin:0 auto;padding:26px 18px 60px}
h1{font-size:1.55rem;line-height:1.4;margin:.4em 0}
h2{font-size:1.12rem;margin:2em 0 .6em;border-bottom:1px solid var(--line);padding-bottom:.3em}
.crumb{color:var(--mut);font-size:.9rem}
.lead{font-size:1.04rem}
.meta{color:var(--mut);font-size:.9rem}
.count{color:var(--mut);font-weight:400;font-size:.9rem}
.pgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}
.pcard{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px}
.pcard h3{margin:0 0 .35em;font-size:1rem}
.pcard h3 a{text-decoration:none}
.subj{margin:.2em 0;font-size:.95rem}
.none{color:var(--mut);font-size:.9rem;margin:.2em 0}
details summary{cursor:pointer;font-size:.9rem;color:var(--acc)}
details ul{margin:.4em 0;padding-inline-start:1.1em;font-size:.9rem}
code{background:#eef2ef;padding:1px 5px;border-radius:4px;font-size:.85em}
.note{color:var(--mut);font-size:.9rem;border-inline-start:3px solid var(--line);padding-inline-start:10px}
.site{max-width:1000px;margin:0 auto;padding:18px;color:var(--mut);font-size:.88rem;border-top:1px solid var(--line)}
"""


MAIN_PROPERTY = 'ala-ras-kol-daqiqa'  # الموقع الرئيسي: قسم المواقع وأول كارت فيه

def kind(r):
    u = r.get('url', '')
    lang = (r.get('language') or '')
    if r.get('slug') == MAIN_PROPERTY:
        return 'sites'
    if 'blogspot.com' in u:
        return 'blogs'
    if 'فيديو' in lang or 'video' in lang:
        return 'video'
    return 'sites'


groups = {'sites': [], 'blogs': [], 'video': []}
for r in rows:
    groups[kind(r)].append(r)

TITLES = {'sites': 'مواقع', 'blogs': 'مدونات', 'video': 'قنوات فيديو'}


def card(r):
    name = ltr(r.get('name') or r.get('slug'))
    url = e(r.get('url') or '')
    subj = ltr(r.get('subject_ar') or DESC_AR.get(r.get('slug')) or DESC_AR_URL.get((r.get('url') or '').rstrip('/')) or r.get('subject') or '') or 'لم يُكتب وصف بعد'
    lang = e(r.get('language') or '')
    n = r.get('topic_count')
    topics = r.get('topics') or []
    if topics:
        items = ''.join('<li>%s</li>' % ltr(t.get('title') or t.get('topic') or str(t)) for t in topics[:4])
        tlist = '<details><summary>%d موضوعًا في آخر قراءة</summary><ul>%s</ul></details>' % (len(topics), items)
    else:
        tlist = '<p class="none">لا موضوع مطابق في آخر قراءة.</p>'
    return ('<article class="pcard"><h3><a href="%s">%s</a></h3>'
            '<p class="subj">%s</p><p class="meta">%s · %s موضوع اليوم</p>%s</article>'
            % (url, name, subj, lang, n if n is not None else '؟', tlist))


def section(key):
    rs = sorted(groups[key], key=lambda r: (0 if r.get('slug') == MAIN_PROPERTY else 1, -(r.get('topic_count') or 0)))
    if not rs:
        return ''
    return '<h2>%s <span class="count">%d</span></h2>\n<div class="pgrid">%s</div>\n' % (
        TITLES[key], len(rs), ''.join(card(r) for r in rs))


total = len(rows)
if dropped:
    blocked_note = ('<p class="meta">اتشال من العرض %d موضوعًا لأنها في قائمة المحجوب في ملف الترند: موضوع منشور في أكثر من مكان في الشبكة ما بيتعرضش هنا.</p>'
                    % len(dropped))
else:
    blocked_note = ""
body = f'''
<p class="crumb"><a href="/book/all-channels.html">عالم واحد</a> / فهرس المواقع</p>
<h1>فهرس المواقع: كل موقع، وموضوعه، وقاعدة نسب الموضوع إليه</h1>
<p class="lead">هذه هي صفحة الفهرس: كل موقع في الشبكة، رابطه، والموضوع الذي يغطيه بكلماته، وعدد المواضيع التي نسبت إليها المحرك في آخر قراءة. والأرقام من ملف الترند المنشور، لا تقدير من عندنا.</p>
<p class="meta">آخر توليد للملف: <bdi dir="ltr">{e(gen)}</bdi> · قُرئ في {TODAY} · عدد المواقع في الفهرس: {total}</p>
{blocked_note}

<h2>القاعدة المكتوبة: كيف يُنسب موضوع إلى موقع</h2>
<p>الموضوع يُنسب إلى موقع إذا تحققت واحدة من ثلاث: كلمات البذرة المكتوبة في فهرس المواقع لهذا الموقع، أو كلمات الموضوع التي يقرأها المحرك من سطر موضوع الموقع بالعربية والإنجليزية، أو حقل الموضوع نفسه في وصف الموقع. ومع كل موضوع يُذكر أساس النسبة: <code><bdi dir="ltr">index_seed_terms</bdi></code> أي من كلمات الفهرس، أو <code><bdi dir="ltr">engine_lexicon</bdi></code> أي من قراءة المحرك لسطر الموضوع.</p>
<p>والقاعدة تحمل تحذيرها معها، بنص المحرك: هذه النسبة تأتي من كلمات الموضوع لا من مطابقة مثبتة على صفحة منشورة. أي أن الموضوع قريب من صاحب الموقع، وليس دليلًا على أن الموقع نشر عنه.</p>

<h2>القاعدة المكتوبة: موضوع لا يجد له بيتًا</h2>
<p>الموضوع الذي لا يطابق أي موقع في هذا الفهرس لا يُنشر في الشبكة، ولا يُوزَّع على أقرب موقع شبهًا. يُعدّ ضجيجًا لهذه الشبكة مهما كانت درجته العالمية، ويظهر في قسم «ما لا يجد له بيتًا» في <a href="/trends/">نبض الترند</a>. وإذا تكرر موضوع بلا بيت في أكثر من قراءة، فهو إشارة إلى موقع ناقص في الشبكة، لا إذنًا بنشره في موقع قائم.</p>

{section('sites')}
{section('blogs')}
{section('video')}

<h2>من أين تأتي الأرقام</h2>
<p>الملف الخام: <a href="/data/trends/latest.json">data/trends/latest.json</a>، ويُقرأ عند بناء هذه الصفحة. عدد المواضيع في آخر قراءة: {len(d.get('items') or [])}. والصفحة تُبنى من الملف ولا تضيف رقمًا من عندها.</p>
<p class="note">ملاحظة المحرك عن هذا الفهرس: {ltr(note_props[:400])}</p>
'''

page = f'''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>فهرس المواقع: كل موقع وموضوعه وقاعدة النسبة · عالم واحد</title>
<meta name="description" content="فهرس كل مواقع الشبكة: الرابط، والموضوع الذي يغطيه كل موقع، وعدد المواضيع المنسوبة إليه في آخر قراءة، وقاعدة نسب موضوع بلا بيت.">
<link rel="canonical" href="https://msalah3003-blip.github.io/properties/">
<link rel="alternate" hreflang="ar" href="https://msalah3003-blip.github.io/properties/">
<link rel="alternate" hreflang="en" href="https://msalah3003-blip.github.io/properties/en/">
<link rel="alternate" hreflang="x-default" href="https://msalah3003-blip.github.io/properties/">
<meta property="og:site_name" content="عالم واحد">
<meta property="og:type" content="website">
<meta property="og:title" content="فهرس المواقع · عالم واحد">
<meta property="og:description" content="كل موقع في الشبكة، موضوعه، رابطه، وقاعدة نسب موضوع لا يجد له بيتًا.">
<meta property="og:url" content="https://msalah3003-blip.github.io/properties/">
<meta property="og:image" content="https://msalah3003-blip.github.io/assets/brand/one-world-emblem.svg">
<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png">
<meta name="theme-color" content="#14342b">
<link rel="stylesheet" href="/properties/style.css">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"CollectionPage","name":"فهرس المواقع","inLanguage":"ar","url":"https://msalah3003-blip.github.io/properties/","isPartOf":{{"@type":"WebSite","name":"عالم واحد","url":"https://msalah3003-blip.github.io/"}}}}</script>
</head>
<body>
<header class="mast"><div class="wrap">
<a class="brand" href="/book/all-channels.html">عالم واحد</a>
<a class="nav" href="/trends/">نبض الترند</a>
<a class="nav" href="/shop/">المتجر</a>
<a class="nav" href="/about/">من نحن</a>
</div></header>
<main>
{body}
</main>
<footer class="site">عالم واحد · فهرس المواقع · قُرئ الملف في {TODAY}</footer>
{i18n_tag()}
</body>
</html>
'''

os.makedirs('/tmp/gh/properties', exist_ok=True)
open(CSS, 'w', encoding='utf-8').write(CSS_TEXT)
open(OUT, 'w', encoding='utf-8').write(page)
print('wrote', OUT, len(page), 'chars | css', len(CSS_TEXT), '| properties', total,
      '| sites', len(groups['sites']), 'blogs', len(groups['blogs']), 'video', len(groups['video']))
