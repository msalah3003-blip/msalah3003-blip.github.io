#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recurring pages that carry a figure and the time it was read.

main, 2026-12-27 04:23: خمس صفحات متكررة، كل واحدة لازم تقول تاريخ ووقت الرقم ومصدره.
main, 2026-12-27 04:25: الطقس من Open-Meteo بوقت القراءة وسطر إسناد، والدولار من البنك
المركزي بتاريخ البنك نفسه مش بتاريخ النهارده، والذهب ممنوع لحد ما يبقى فيه مصدر مصري مسموح.

كل صفحة بتتولّد من مصدرها عند التشغيل، وبتتكتب في الشجرة، فالبوابات (الفهرس، العدّاد،
الخريطة) بتشوفها زي أي صفحة تانية. لو المصدر ما رجعش، الصفحة مابتتكتبش بقيم قديمة:
بتتكتب بسطر «آخر قراءة ناجحة كانت …» بدل ما تدّعي رقم جديد.

Usage:  python3 .github/gen_today_pages.py [--only SLUG] [--check]
"""
import datetime
import html
import json
import os
import pathlib
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / 'ala-ras-kol-daqiqa'
SHELL = HERE / 'shell-ala-ras.html'
HOST = 'https://msalah3003-blip.github.io/ala-ras-kol-daqiqa'
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
# 2026-12-30 18:50 (main): «التغيّر عن أمس بالقرش» محتاج قراءة سابقة محفوظة. الملف ده بيتكتب
# من المولّد نفسه كل تشغيل، ومفيهوش رقم واحد مش مقروء من جدول البنك المركزي.
DOLLAR_HISTORY = ROOT / 'ala-ras-build' / 'data' / 'dollar-history.json'
FIELD_AR = {'world': 'عالم', 'tech': 'تقنية', 'money': 'اقتصاد', 'science': 'علوم',
            'culture': 'ثقافة', 'sport': 'رياضة', 'faith': 'أديان', 'egypt': 'مصر',
            'economy': 'اقتصاد', 'roundup': 'ملف'}


def now_cairo():
    return datetime.datetime.now(CAIRO)


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': 'ala-ras-kol-daqiqa/1.0 (+editorial)'})
    return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', 'ignore')


def records():
    out = []
    for f in sorted((ROOT / 'ala-ras-build' / 'editorial').glob('*.json')):
        try:
            r = json.loads(f.read_text(encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(r, dict) or 'slug' not in r:
            continue
        out.append(r)
    return out


def ar_title(r):
    return (r.get('langs', {}).get('ar', {}) or {}).get('title') or r.get('title') or r['slug']


def ar_dek(r):
    return (r.get('langs', {}).get('ar', {}) or {}).get('dek') or ''


# 2026-12-30 21:50 (main): صفحة الأهلي كانت من غير ولا لينك داخلي لمقال — خسارة فهرسة مش
# زينة. البلوك ده بيتولّد مع الصفحة في كل تشغيل (نفس منطق gen.py: نفس القسم + تقاطع كلمات)،
# فالـrebuild بيحافظ عليه بدل ما يمسحه. لو مفيش مرشّحين، البلوك مابيتحطش أصلاً.
_RA_STOP = set("""في من على عن إلى الى مع هذا هذه ذلك التي الذي اللي ولا وما وهو وهي كان كانت
مصر القاهرة اليوم أمس غدا بعد قبل بين خلال ضد حول دون حتى لكن أو ثم قد لقد إن أن كما
مباراة مباريات يوم شهر سنة اكثر أكثر""".split())


def _ra_words(s):
    s = re.sub(r"[^\w\u0600-\u06FF ]+", " ", s or "")
    return {w for w in s.split() if len(w) > 2 and w not in _RA_STOP}


def read_also(field, title, exclude_slug, limit=3, max_age_days=120):
    """بلوك «اقرأ كمان»: مقالات نفس القسم، الأقرب لكلمات العنوان الأول، وبعدها الأحدث."""
    now = now_cairo()
    base = _ra_words(title)
    cands = []
    for r in records():
        if r.get("slug") == exclude_slug or r.get("field") != field:
            continue
        try:
            dt = datetime.datetime.fromisoformat(r.get("published_at") or "")
        except Exception:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CAIRO)
        age_days = (now - dt).total_seconds() / 86400.0
        if age_days < -1 or age_days > max_age_days:
            continue
        score = len(base & _ra_words(ar_title(r)))
        cands.append((score, dt, r))
    if not cands:
        return ""
    cands.sort(key=lambda x: (-x[0], -x[1].timestamp()))
    lis = "".join(
        '<li><a href="../%s/index.html">%s</a></li>' % (r["slug"], html.escape(ar_title(r)))
        for _sc, _dt, r in cands[:limit])
    return ('<section class="read-also" style="margin:26px 0 0;padding:16px 18px;'
            'border:1px solid #ddd;border-radius:14px;font-size:15px;line-height:1.9">'
            '<h2 style="font-size:17px;margin:0 0 8px">اقرأ كمان</h2>'
            '<ul style="margin:0;padding-inline-start:20px">' + lis + '</ul></section>')


def sources_of(r):
    src = (r.get('langs', {}).get('ar', {}) or {}).get('sources') or []
    return [s for s in src if isinstance(s, dict) and s.get('outlet')]


def page_shell(title, desc, slug, main_html, updated, extra_head=''):
    t = SHELL.read_text(encoding='utf-8')
    t = re.sub(r'(<span class="date"><b>)[^<]*(</b>)', lambda m: m.group(1) + human(now_cairo().date()) + m.group(2), t, count=1)
    head, tail = t.split('<!--MAIN-->')
    head = head.replace('<!--HEAD-->\n', '')
    tail = tail.split('<!--TAIL-->\n', 1)[1]
    canon = '%s/%s/' % (HOST, slug)
    head = re.sub(r'<title[^>]*>.*?</title>', '<title>%s</title>' % html.escape(title), head, count=1, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="%s">' % html.escape(desc, quote=True), head, count=1)
    head = re.sub(r'<link rel="canonical" href="[^"]*">',
                  '<link rel="canonical" href="%s">' % canon, head, count=1)
    head = re.sub(r'<meta property="og:title" content="[^"]*">',
                  '<meta property="og:title" content="%s">' % html.escape(title, quote=True), head, count=1)
    head = re.sub(r'<meta property="og:description" content="[^"]*">',
                  '<meta property="og:description" content="%s">' % html.escape(desc, quote=True), head, count=1)
    head = re.sub(r'<meta property="og:url" content="[^"]*">',
                  '<meta property="og:url" content="%s">' % canon, head, count=1)
    head = re.sub(r'<meta name="twitter:title" content="[^"]*">',
                  '<meta name="twitter:title" content="%s">' % html.escape(title, quote=True), head, count=1)
    head = re.sub(r'<meta name="twitter:description" content="[^"]*">',
                  '<meta name="twitter:description" content="%s">' % html.escape(desc, quote=True), head, count=1)
    # the donated head is an article page: it carries article:published_time and an article
    # section. This page is a list that is rebuilt, so only the modified time means anything.
    head = re.sub(r'<meta property="article:[a-z_]+" content="[^"]*">', '', head)
    head = head.replace('</head>', extra_head + '</head>', 1)
    main_html = main_html.replace('{{UPDATED}}', updated)
    return head + '<main id="main">' + main_html + '</main>' + tail


def stamp(dt):
    return dt.strftime('%H:%M')


def human(dt):
    days = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
    months = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس',
              'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
    return '%s %d %s %d' % (days[dt.weekday()], dt.day, months[dt.month - 1], dt.year)


HUB = SITE / 'qism' / 'egypt' / 'index.html'
MARK = '<!--akhbar-misr-al-yom-->'
HUB_SPORT = SITE / 'qism' / 'sport' / 'index.html'
MARK_SPORT = '<!--al-ahly-heylab-emta-->'


def link_hub(slug, section, label, updated):
    """A path from a page readers browse, not only from /all-*."""
    hub = SITE / 'qism' / section / 'index.html'
    mark = '<!--%s-->' % slug
    if not hub.exists():
        return False
    s = hub.read_text(encoding='utf-8')
    s = re.sub(re.escape(mark) + r'.*?' + re.escape(mark), '', s, flags=re.S)
    block = (mark + '<div class="wrap"><p style="margin:18px 0;padding:14px 16px;border:1px solid #c9bea9;'
             'border-right:4px solid #9c1d15;border-radius:10px;background:#f1ece1;font-size:14.5px;'
             'line-height:1.8"><a href="../../%s/index.html" style="color:#9c1d15;font-weight:700;'
             'text-decoration:none">%s</a><span style="display:block;font-size:12px;color:#7b7266;'
             'margin-top:4px">آخر تحديث: ' % (slug, label) + updated + '</span></p></div>' + mark)
    if '<main id="main">' not in s:
        return False
    hub.write_text(s.replace('<main id="main">', '<main id="main">' + block, 1), encoding='utf-8')
    return True


def link_from_hub(updated):
    """The page needs a path from somewhere a reader browses, not only from /all-*."""
    if not HUB.exists():
        return False
    s = HUB.read_text(encoding='utf-8')
    s = re.sub(re.escape(MARK) + r'.*?' + re.escape(MARK), '', s, flags=re.S)
    block = (MARK + '<div class="wrap"><p style="margin:18px 0;padding:14px 16px;border:1px solid #c9bea9;'
             'border-right:4px solid #9c1d15;border-radius:10px;background:#f1ece1;font-size:14.5px;'
             'line-height:1.8"><a href="../../akhbar-misr-al-yom/index.html" style="color:#9c1d15;'
             'font-weight:700;text-decoration:none">أخبار مصر اليوم — كل خبر مصري بوقته ومصدره</a>'
             '<span style="display:block;font-size:12px;color:#7b7266;margin-top:4px">آخر تحديث: '
             + updated + '</span></p></div>' + MARK)
    if '<main id="main">' not in s:
        return False
    HUB.write_text(s.replace('<main id="main">', '<main id="main">' + block, 1), encoding='utf-8')
    return True


def write_page(slug, title, desc, main_html, updated_dt):
    d = SITE / slug
    d.mkdir(parents=True, exist_ok=True)
    doc = page_shell(title, desc, slug, main_html, human(updated_dt) + ' · ' + stamp(updated_dt), '')
    (d / 'index.html').write_text(doc, encoding='utf-8')
    return d / 'index.html'


# ---------------------------------------------------------------- أخبار مصر اليوم
EGYPT_WORDS = ('مصر', 'القاهرة', 'الإسكندرية', 'الجيزة', 'الأهلي', 'الزمالك', 'الجنيه',
               'المصري', 'المصرية', 'الصعيد', 'الدلتا', 'سيناء', 'الأزهر', 'الكنيسة المصرية')


def is_egypt(r):
    # العنوان والـslug بس. أول تشغيل (04:31) دخل خبر صاروخ الرياض وخبر كتائب حزب الله لأن
    # كلمة «مصر» كانت في الديك بس — الخبر اللي بيذكر مصر مرة في سياق تاني مش خبر مصري.
    if r.get('field') == 'egypt':
        return True
    if 'egypt' in r['slug'].lower():
        return True
    return any(w in ar_title(r) for w in EGYPT_WORDS)


def build_egypt(now, hours=72):
    rows = []
    for r in records():
        ts = r.get('published_at') or ''
        try:
            dt = datetime.datetime.fromisoformat(ts)
        except Exception:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CAIRO)
        age = (now - dt).total_seconds() / 3600.0
        if age > 336 or age < -6:
            continue
        if not is_egypt(r):
            continue
        rows.append((dt, r))
    rows.sort(key=lambda x: x[0], reverse=True)
    # 2026-12-30 19:15 (main): «٢١ لينك مش كفاية لصفحة اسمها أخبار مصر اليوم». الصفحة بقت
    # قسمين: آخر ٧٢ ساعة (بمجمّعات باليوم)، وأرشيف أسبوعين (٧٢ ساعة → ٣٣٦ ساعة) مكتوب عليه
    # مداه. مفيش خبر قديم بيتحسب على إنه النهاردة، ومفيش رقم جديد — نفس السجلات بس أوسع.
    ARCHIVE_HOURS = 336
    recent_rows = [x for x in rows if (now - x[0]).total_seconds() / 3600.0 <= hours]
    archive_rows = [x for x in rows if hours < (now - x[0]).total_seconds() / 3600.0 <= ARCHIVE_HOURS]
    rows = recent_rows
    _total = len(rows) + len(archive_rows)
    if not rows:
        items = ('<p class="lede">مفيش خبر مصري جديد اتنشر على الموقع في آخر %d ساعة. '
                 'الصفحة بتتحدّث لوحدها، ولو ظهر خبر هيتكتب هنا بوقته ومصدره.</p>' % hours)
    else:
        def _one(dt, r, with_dek=False):
            srcs = sources_of(r)
            outlet = srcs[0]['outlet'] if srcs else ''
            more = ' + %d' % (len(srcs) - 1) if len(srcs) > 1 else ''
            dek = ar_dek(r) if with_dek else ''
            dek_html = ('<span class="d">%s</span>' % html.escape(dek[:180])) if dek else ''
            return ('<li><time datetime="%s">%s · %s</time>'
                    '<a href="../%s/index.html">%s</a>%s'
                    '<span class="o">%s%s</span></li>'
                    % (dt.isoformat(), human(dt), stamp(dt), r['slug'], html.escape(ar_title(r)),
                       dek_html, html.escape(outlet), more))

        _WD = {0: 'الاثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس', 4: 'الجمعة',
               5: 'السبت', 6: 'الأحد'}
        _MO = {1: 'يناير', 2: 'فبراير', 3: 'مارس', 4: 'أبريل', 5: 'مايو', 6: 'يونيو',
               7: 'يوليو', 8: 'أغسطس', 9: 'سبتمبر', 10: 'أكتوبر', 11: 'نوفمبر', 12: 'ديسمبر'}
        _today = now.date()
        groups, order = {}, []
        for dt, r in rows:
            key = dt.date()
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(_one(dt, r, with_dek=True))
        parts = []
        for key in order:
            if key == _today:
                label = 'النهاردة'
            elif ( _today - key).days == 1:
                label = 'امبارح'
            else:
                label = '%s %d %s' % (_WD[key.weekday()], key.day, _MO[key.month])
            # 2026-12-30 21:55 (main): «أول عنصر محتوى في <main> لازم يبقى خبر». مجموعة
            # النهاردة بتطلع من غير عنوان فوقها (كل خبر ليه وقته في <time>)، فالصفحة
            # بتفتح على أول خبر. باقي الأيام بتحتفظ بعنوانها.
            if key == _today:
                parts.append('<ol class="todaylist">%s</ol>' % ''.join(groups[key]))
            else:
                parts.append('<h4>%s</h4><ol class="todaylist">%s</ol>' % (label, ''.join(groups[key])))
        items = ''.join(parts)
        if archive_rows:
            _a = ''.join(_one(dt, r) for dt, r in archive_rows)
            items += ('<h4>مصر في آخر أسبوعين</h4>'
                      '<p style="font-size:14px;color:#555">أخبار مصرية أقدم من ٧٢ ساعة وحديثة '
                      'عن أسبوعين — مكتوب عليها مداها عشان ما تتلبسش على إنها النهاردة.</p>'
                      '<ol class="todaylist">' + _a + '</ol>')
    main = ('<div class="wrap"><p class="crumbs"><a href="../index.html">الرئيسية</a>'
            '<span class="sl">›</span><span>أخبار مصر اليوم</span></p>'
            '<header class="ahead"><span class="kick">مصر</span>'
            '<h1>أخبار مصر اليوم</h1>'
            '</header></div><div class="wrap"><div class="abody"><div><div class="prose">%s'
            '</div></div>'
            '<aside class="aside"><div class="sticky">'
            '<div class="blk"><p class="dek" style="font-family:var(--body,inherit);font-size:15.5px;'
            'line-height:1.85;color:var(--ink-2,#4a433a);margin:0 0 10px">كل خبر مصري نشرناه في آخر %d ساعة، بوقت نشره '
            'وباسم اللي نشره. مفيش رقم هنا من غير تاريخ، ومفيش خبر من غير مصدر.</p>'
            '<div class="meta"><time>آخر تحديث للصفحة: {{UPDATED}} بتوقيت القاهرة</time></div></div>'
            '<div class="blk"><h3>إزاي الصفحة دي بتتبني</h3><p>الصفحة بتتولّد من سجل التحرير '
            'بتاع الموقع نفسه، مش مكتوبة بإيد: كل خبر ليه سطر في السجل فيه وقت النشر ومصادره، '
            'والصفحة بتقرا السجل وترتّب الأخبار المصرية بالأحدث. عشان كده وقت كل خبر هو وقت '
            'نشره على الموقع، ووقت آخر بناء للصفحة مكتوب في البلوك ده.</p>'
            '<p>ترتيب الأخبار هنا مش ترتيب أهمية، هو ترتيب وقت. والخبر اللي مالوش مصدر مسجّل '
            'مابيتنشرش على الموقع من الأصل.</p></div>'
            '<div class="blk"><div class="figures">'
            '<div class="row"><span class="k">أخبار آخر ٧٢ ساعة</span><span class="v">%d</span></div>'
            '<div class="row"><span class="k">أرشيف أسبوعين</span><span class="v">%d</span></div>'
            '<div class="row"><span class="k">المدة</span><span class="v">آخر %d ساعة</span></div>'
            '<div class="row"><span class="k">وقت البناء</span><span class="v">{{UPDATED}}</span></div>'
            '</div></div><div class="blk"><h3>أقسام قريبة</h3><ul class="more">'
            '<li><a href="../qism/egypt/index.html">كل صفحات مصر<span class="s">مصر</span></a></li>'
            '<li><a href="../qism/world/index.html">عالم<span class="s">عالم</span></a></li>'
            '<li><a href="../all/">كل الصفحات<span class="s">فهرس</span></a></li>'
            '</ul></div></div></aside></div></div>'
            % (items, hours, len(rows), len(archive_rows), hours))
    css = ('<style>.todaylist{list-style:none;padding:0;margin:18px 0}'
           '.todaylist li{border-bottom:1px solid #e2dbcc;padding:12px 0}'
           '.todaylist time{display:block;font-size:12.5px;color:#7b7266;margin-bottom:3px}'
           '.todaylist a{font-weight:700;color:#9c1d15;text-decoration:none;font-size:17px;line-height:1.6}'
           '.todaylist .o{display:block;font-size:12.5px;color:#7b7266;margin-top:3px}'
           '.todaylist .d{display:block;font-size:14px;color:#4a433a;margin-top:4px;line-height:1.6}</style>')
    link_from_hub(human(now) + ' · ' + stamp(now))
    return write_page('akhbar-misr-al-yom',
                      'أخبار مصر اليوم — كل خبر مصري بوقته ومصدره',
                      'كل خبر مصري نشرناه في آخر %d ساعة، بوقت النشر واسم المصدر، والأحدث فوق. '
                      'الصفحة بتتحدّث لوحدها.' % hours,
                      main, now), _total


# ---------------------------------------------------------------- الأهلي هيلعب امتى
FILGOAL = ('https://www.filgoal.com/teams/1/matches-fixtures/'
           '%D8%A7%D9%84%D8%A3%D9%87%D9%84%D9%8A')


AH_RECENT = 'https://www.filgoal.com/teams/1/matches-results/'


def ahly_results(limit=2):
    """آخر نتيجة أو اتنين من صفحة النتايج الرسمية على FilGoal — نفس شكل البلوك اللي بنقرا منه
    المواعيد، وزيادة عليه الدرجة وحالة «انتهت».

    2026-12-30 19:05 (main): الصفحة كانت بتقول «الأهلي هيلعب امتى» وخلاص. آخر نتيجتين بيخلّوا
    الصفحة تخدم اللي بيسأل «كسبوا ولا لأ» كمان، من نفس المصدر. لو الشكل اتغير، بترجع [] —
    الصفحة بتشيل القسم بدل ما تخمّن نتيجة.
    """
    try:
        raw = fetch(AH_RECENT, timeout=30)
    except Exception as e:
        print('filgoal results fetch failed: %s' % e)
        return []
    out = []
    for b in raw.split('<div class="cin_cntnr">')[1:]:
        dt = re.search(r'(\d{2})-(\d{2})-(\d{4})\s*-\s*(\d{2}):(\d{2})', b)
        home = re.search(r'<div class="f">.*?<strong>(.*?)</strong>', b, re.S)
        away = re.search(r'<div class="s">.*?<strong>(.*?)</strong>', b, re.S)
        hs = re.search(r'<div class="f">.*?<b>\s*(?:<text>[^<]*</text>)?\s*(\d+)\s*</b>', b, re.S)
        as_ = re.search(r'<div class="s">.*?<b>\s*(?:<text>[^<]*</text>)?\s*(\d+)\s*</b>', b, re.S)
        champ = re.search(r'/championships/\d+/[^"]*">\s*([^<]+?)\s*</a>', b)
        status = re.search(r'<span class="status[^"]*">([^<]*)</span>', b)
        if not (dt and home and away and hs and as_):
            continue
        if status and 'انتهت' not in status.group(1):
            continue
        d, mo, y, hh, mm = dt.groups()
        try:
            when = datetime.datetime(int(y), int(mo), int(d), int(hh), int(mm), tzinfo=CAIRO)
        except ValueError:
            continue
        out.append({'when': when, 'home': html.unescape(home.group(1)).strip(),
                    'away': html.unescape(away.group(1)).strip(),
                    'hs': int(hs.group(1)), 'as': int(as_.group(1)),
                    'champ': html.unescape(champ.group(1)).strip() if champ else ''})
    out.sort(key=lambda x: x['when'], reverse=True)
    return out[:limit]


def ahly_fixtures(now):
    """Read the fixtures from FilGoal's own markup. Returns [] when the shape is not the one
    the parser knows - an empty list writes the honest fallback, never a guessed date."""
    try:
        raw = fetch(FILGOAL, timeout=30)
    except Exception as e:
        print('filgoal fetch failed: %s' % e)
        return []
    blocks = raw.split('<div class="cin_cntnr">')[1:]
    out = []
    for b in blocks:
        champ = re.search(r'/championships/\d+/[^"]*">\s*([^<]+?)\s*</a>', b)
        home = re.search(r'<div class="f">.*?<strong>(.*?)</strong>', b, re.S)
        away = re.search(r'<div class="s">.*?<strong>(.*?)</strong>', b, re.S)
        dt = re.search(r'(\d{2})-(\d{2})-(\d{4})\s*-\s*(\d{2}):(\d{2})', b)
        venue = re.search(r'</svg>([^<]{3,60})</span>', b)
        if venue and re.match(r'\s*\d{2}-\d{2}-\d{4}', venue.group(1)):
            venue = None  # the date sits in the same span shape; a date is not a stadium
        # the match url ends with «في-<البطولة>» and is written by FilGoal per match, so it
        # beats the block header when a block holds more than one competition.
        slug_champ = re.search(r'/matches/\d+/[^"]*?-في-([^"/]+)"', b)
        if not (home and away and dt):
            continue
        d, mo, y, hh, mm = dt.groups()
        try:
            when = datetime.datetime(int(y), int(mo), int(d), int(hh), int(mm), tzinfo=CAIRO)
        except ValueError:
            continue
        if when < now - datetime.timedelta(hours=3):
            continue
        out.append({'when': when, 'home': html.unescape(home.group(1)).strip(),
                    'away': html.unescape(away.group(1)).strip(),
                    'champ': (html.unescape(slug_champ.group(1)).replace('-', ' ').strip()
                              if slug_champ else
                              (html.unescape(champ.group(1)).strip() if champ else '')),
                    'venue': html.unescape(venue.group(1)).strip() if venue else ''})
    out.sort(key=lambda x: x['when'])
    return out


def build_ahly(now):
    fx = ahly_fixtures(now)
    read_at = human(now) + ' · ' + stamp(now)
    if not fx:
        main_html = ('<div class="wrap"><header class="ahead"><span class="kick">رياضة</span>'
                     '<h1>الأهلي هيلعب امتى</h1></header>'
                     '<div class="prose"><p class="lede">مش قادرين نقرا جدول المباريات دلوقتي. '
                     'الصفحة دي مابتكتبش موعد من دماغها، فبدل ما نكتب تاريخ مش متأكدين منه، '
                     'سيبناها فاضية. <a href="%s" rel="noopener nofollow" target="_blank">'
                     'الجدول الرسمي على FilGoal</a>.</p>'
                     '<p>آخر محاولة قراءة: {{UPDATED}} بتوقيت القاهرة.</p></div></div>' % FILGOAL)
        return write_page('al-ahly-heylab-emta', 'الأهلي هيلعب امتى — جدول مباريات الأهلي القادمة',
                          'مواعيد مباريات الأهلي القادمة بوقتها وملعبها وبطولتها، من جدول FilGoal، '
                          'مع وقت آخر قراءة.', main_html, now), 0
    recent = ahly_results(2)
    rrows = ''.join(
        '<tr><td>%s</td><td>%s × %s</td><td><b>%d - %d</b></td><td>%s</td></tr>'
        % (human(r['when']), html.escape(r['home']), html.escape(r['away']),
           r['hs'], r['as'], html.escape(r['champ']))
        for r in recent)
    nxt = fx[0]
    days = (nxt['when'].date() - now.date()).days
    when_txt = 'النهاردة' if days == 0 else ('بكرة' if days == 1 else
                                            'بعد %d يوم' % days if days > 1 else 'امبارح')
    rows = []
    for f in fx[:4]:
        rows.append('<li><time datetime="%s">%s · %s</time>'
                    '<b>%s × %s</b><span class="o">%s%s</span></li>'
                    % (f['when'].isoformat(), human(f['when']), stamp(f['when']),
                       html.escape(f['home']), html.escape(f['away']),
                       html.escape(f['champ']),
                       (' · ' + html.escape(f['venue'])) if f['venue'] else ''))
    _results_section = ''
    if rrows:
        _results_section = (
            '<h4>آخر نتيجتين</h4>'
            '<table style="width:100%;border-collapse:collapse;font-size:15px"><thead><tr>'
            '<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">التاريخ</th>'
            '<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">المباراة</th>'
            '<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">النتيجة</th>'
            '<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">البطولة</th>'
            '</tr></thead><tbody>__ROWS__</tbody></table>'
            '<p style="font-size:14px;color:#555">النتايج من صفحة نتايج الأهلي على FilGoal، '
            'والحالة «انتهت» من عندهم مش من عندنا. لو الصفحة مارجعتش نتايج، القسم ده بيختفي '
            'بدل ما نكتب نتيجة مش مقروءة.</p>').replace('__ROWS__', rrows)
    main_html = ('<div class="wrap"><p class="crumbs"><a href="../index.html">الرئيسية</a>'
                 '<span class="sl">›</span><a href="../qism/sport/index.html">رياضة</a>'
                 '<span class="sl">›</span><span>الأهلي هيلعب امتى</span></p>'
                 '<header class="ahead"><span class="kick">رياضة</span>'
                 '<h1>الأهلي هيلعب امتى</h1>'
                 '<div class="stand"><p class="dek">المباراة الجاية: <b>%s × %s</b> — %s %s '
                 '(%s)، %s. ووراها %s مباريات. المواعيد من جدول FilGoal، والصفحة بتعيد '
                 'القراءة كل ساعة.</p></div>'
                 '<div class="meta"><time>آخر قراءة للجدول: {{UPDATED}} بتوقيت القاهرة</time></div>'
                 '</header></div><div class="wrap"><div class="abody"><div><div class="prose">'
                 '<ol class="todaylist">%s</ol>'
                 '%s'
                 '<h4>المصدر والطريقة</h4><p>المواعيد مأخوذة من صفحة مواعيد مباريات الأهلي على '
                 '<a href="%s" rel="noopener nofollow" target="_blank">FilGoal</a>، ووقت كل '
                 'مباراة هو اللي مكتوب هناك بتوقيت القاهرة. الصفحة بتقرا الجدول كل ساعة؛ '
                 'لو الصفحة اتغيرت أو مارجعتش بيانات، بتمسح المواعيد وتقول إنها مش قادرة '
                 'تقرا، بدل ما تعرض موعد قديم كأنه حالي.</p>'
                 '<p>المواعيد بتتغير: التأجيل والتعديل بيحصلوا في الدوري والكؤوس، فاللي بيمشي '
                 'عليه الملعب هو الإعلان الرسمي مش الصفحة دي.</p></div></div>'
                 '<aside class="aside"><div class="sticky"><div class="blk"><div class="figures">'
                 '<div class="row"><span class="k">المباراة الجاية</span><span class="v">%s</span></div>'
                 '<div class="row"><span class="k">%s × %s</span><span class="v">%s %s</span></div>'
                 '<div class="row"><span class="k">البطولة</span><span class="v">%s</span></div>'
                 '<div class="row"><span class="k">الملعب</span><span class="v">%s</span></div>'
                 '</div></div><div class="blk"><h3>صفحات قريبة</h3><ul class="more">'
                 '<li><a href="../qism/sport/index.html">كل صفحات الرياضة<span class="s">رياضة</span></a></li>'
                 '<li><a href="../all/">كل الصفحات<span class="s">فهرس</span></a></li>'
                 '</ul></div></div></aside></div></div>'
                 % (html.escape(nxt['home']), html.escape(nxt['away']), human(nxt['when']),
                    stamp(nxt['when']), html.escape(nxt['champ']),
                    ('· ' + html.escape(nxt['venue'])) if nxt['venue'] else '',
                    str(max(len(fx) - 1, 0)),
                    ''.join(rows), _results_section, FILGOAL, when_txt,
                    html.escape(nxt['home']), html.escape(nxt['away']),
                    human(nxt['when']), stamp(nxt['when']), html.escape(nxt['champ']),
                    html.escape(nxt['venue']) or 'مش مذكور'))
    _ra = read_also('sport', 'الأهلي هيلعب امتى', 'al-ahly-heylab-emta')
    if _ra:
        main_html += '<div class="wrap">%s</div>' % _ra
    link_hub('al-ahly-heylab-emta', 'sport', 'الأهلي هيلعب امتى — مواعيد المباريات القادمة', read_at)
    return write_page('al-ahly-heylab-emta',
                      'الأهلي هيلعب امتى — مواعيد مباريات الأهلي القادمة بوقتها',
                      'المباراة الجاية للأهلي ومواعيد اللي بعدها، بوقت كل مباراة وملعبها وبطولتها، '
                      'من جدول FilGoal مع وقت آخر قراءة.', main_html, now), len(fx)

# ---------------------------------------------------------------- الطقس في القاهرة
WEATHER_URL = ('https://api.open-meteo.com/v1/forecast?latitude=30.0444&longitude=31.2357'
               '&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code'
               '&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code'
               '&hourly=temperature_2m&timezone=Africa/Cairo&forecast_days=7')
WMO = {0: 'صافي', 1: 'صافي غالبًا', 2: 'غيوم متفرقة', 3: 'غائم', 45: 'شبورة', 48: 'شبورة متجمدة',
       51: 'رذاذ خفيف', 53: 'رذاذ', 55: 'رذاذ كثيف', 61: 'مطر خفيف', 63: 'مطر', 65: 'مطر غزير',
       71: 'تلج خفيف', 73: 'تلج', 75: 'تلج كثيف', 80: 'زخات مطر', 81: 'زخات قوية',
       82: 'زخات عنيفة', 95: 'رعد وبرق', 96: 'رعد وبرق مع تلج', 99: 'رعد قوي مع تلج'}
CREDIT = ('البيانات من <a href="https://open-meteo.com/" rel="noopener nofollow" target="_blank">'
          'Open-Meteo</a>، اللي بيعتمد على خدمات الأرصاد الألمانية DWD والأوروبية ECMWF '
          'والأميركية NOAA.')


def build_weather(now):
    try:
        d = json.loads(fetch(WEATHER_URL, timeout=30))
        cur = d['current']
        read_at = datetime.datetime.fromisoformat(cur['time']).replace(tzinfo=CAIRO)
        temp = cur['temperature_2m']
        feels = cur['apparent_temperature']
        hum = cur['relative_humidity_2m']
        wind = cur['wind_speed_10m']
        code = int(cur.get('weather_code') or 0)
        tmax = d['daily']['temperature_2m_max'][0]
        tmin = d['daily']['temperature_2m_min'][0]
        rain = d['daily']['precipitation_probability_max'][0]
        hours = d['hourly']['time']
        temps = d['hourly']['temperature_2m']
        upcoming = [(t, v) for t, v in zip(hours, temps)
                    if t > cur['time'] and v is not None][:12]
        # 2026-12-30 19:00 (main): توقّع الأسبوع من نفس الخدمة ومن نفس النداء — مش مصدر جديد.
        # التوقّع بيتكتب في قسم منفصل ومكتوب عليه «توقّع»، لأن الصفحة فوق بتقول «قراءة مش توقّع».
        _days = d['daily']['time']
        _dmax = d['daily']['temperature_2m_max']
        _dmin = d['daily']['temperature_2m_min']
        _drain = d['daily']['precipitation_probability_max']
        _dcode = d['daily'].get('weather_code') or [None] * len(_days)
        week = []
        for i, day in enumerate(_days[:7]):
            try:
                _dd = datetime.date.fromisoformat(day)
            except ValueError:
                continue
            week.append((_dd, _dmax[i] if i < len(_dmax) else None,
                         _dmin[i] if i < len(_dmin) else None,
                         _drain[i] if i < len(_drain) else None,
                         int(_dcode[i]) if i < len(_dcode) and _dcode[i] is not None else None))
    except Exception as e:
        print('weather fetch failed: %s' % e)
        main_html = ('<div class="wrap"><header class="ahead"><span class="kick">مصر</span>'
                     '<h1>الطقس في القاهرة</h1></header><div class="prose">'
                     '<p class="lede">مش قادرين نقرا الطقس دلوقتي. الصفحة مابتخمّنش رقم، '
                     'فبدل ما نعرض قراءة قديمة كأنها حاليّة، سايبينها فاضية.</p>'
                     '<p>آخر محاولة قراءة: {{UPDATED}} بتوقيت القاهرة.</p></div></div>')
        return write_page('al-taqs-fi-al-qahira',
                          'الطقس في القاهرة النهاردة — تعذّرت القراءة ' + stamp(now),
                          'الصفحة مابتخمّنش رقم. آخر محاولة قراءة ' + stamp(now) + ' بتوقيت القاهرة.',
                          main_html, now), 0
    hrows = ''.join('<tr><td>%s</td><td>%s°</td></tr>' % (t[11:16], v) for t, v in upcoming)
    _WD = {0: 'الاثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس', 4: 'الجمعة',
           5: 'السبت', 6: 'الأحد'}
    _MO = {1: 'يناير', 2: 'فبراير', 3: 'مارس', 4: 'أبريل', 5: 'مايو', 6: 'يونيو', 7: 'يوليو',
           8: 'أغسطس', 9: 'سبتمبر', 10: 'أكتوبر', 11: 'نوفمبر', 12: 'ديسمبر'}
    wrows = ''.join(
        '<tr><td>%s %d %s</td><td>%s</td><td>%s° / %s°</td><td>%s</td></tr>'
        % (_WD[dd.weekday()], dd.day, _MO[dd.month], WMO.get(code, '—') if code is not None else '—',
           mx if mx is not None else '—', mn if mn is not None else '—',
           ('%s%%' % rn) if rn is not None else '—')
        for dd, mx, mn, rn, code in week)

    main_html = f'''<div class="wrap"><p class="crumbs"><a href="../index.html">الرئيسية</a>
<span class="sl">›</span><a href="../qism/egypt/index.html">مصر</a><span class="sl">›</span>
<span>الطقس في القاهرة</span></p>
<header class="ahead"><span class="kick">مصر</span><h1>الطقس في القاهرة</h1>
<div class="stand"><p class="dek">دلوقتي في القاهرة {temp}° والجو {WMO.get(code, 'مش معروف')}.
باقي النهاردة بين {tmin}° و{tmax}°، واحتمال المطر {rain}%. الأرقام دي قراءة الساعة
{stamp(read_at)} بتوقيت القاهرة، مش توقّع لكلام.</p></div>
<div class="meta"><time>وقت القراءة من المصدر: {human(read_at)} · {stamp(read_at)} بتوقيت القاهرة</time></div>
</header></div><div class="wrap"><div class="abody"><div><div class="prose">
<p class="lede">درجة الحرارة المحسوسة {feels}°، الرطوبة {hum}%، والريح {wind} كم/ساعة.</p>
<h4>الساعات الجاية</h4>
<table style="width:100%;border-collapse:collapse;font-size:15px"><thead><tr>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">الساعة</th>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">الحرارة</th></tr></thead>
<tbody>{hrows}</tbody></table>
<p style="font-size:14px;color:#555">الساعات الجاية دي قراءة الساعة {stamp(read_at)} من نفس الخدمة،
والأرقام بتتحدّث كل ساعة.</p>
<h4>توقّع الأسبوع</h4>
<table style="width:100%;border-collapse:collapse;font-size:15px"><thead><tr>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">اليوم</th>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">الحالة</th>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">العظمى / الصغرى</th>
<th style="text-align:right;border-bottom:1px solid #ddd;padding:6px">احتمال المطر</th></tr></thead>
<tbody>{wrows}</tbody></table>
<p style="font-size:14px;color:#555">الجدول ده <b>توقّع</b> مش قراءة: القراءة فوق لحظة مقيسة،
والتوقّع ده احتمال من نفس الخدمة بيتبدّل كل ما تقرب الميعاد. مفيش رقم هنا من عندنا.</p>
<h4>المصدر والطريقة</h4>
<p>الأرقام من {CREDIT} وقت القراءة مكتوب فوق وهو وقت القراءة نفسها اللي راجع من الخدمة،
مش وقت فتح الصفحة. الصفحة بتتحدّث كل ساعة؛ لو الخدمة مارجعتش بيانات، الصفحة بتقول إنها
مش قادرة تقرا بدل ما تعرض قراءة قديمة على إنها حاليّة.</p>
<p>الطقس بيتغير خلال اليوم، والقراءة دي لحظة واحدة في القاهرة. لو بتسافر أو بعيد عن القاهرة،
الرقم ممكن يختلف.</p>
</div></div><aside class="aside"><div class="sticky"><div class="blk"><div class="figures">
<div class="row"><span class="k">الحرارة دلوقتي</span><span class="v">{temp}°</span></div>
<div class="row"><span class="k">محسوسة</span><span class="v">{feels}°</span></div>
<div class="row"><span class="k">الرطوبة</span><span class="v">{hum}%</span></div>
<div class="row"><span class="k">الريح</span><span class="v">{wind} كم/س</span></div>
<div class="row"><span class="k">وقت القراءة</span><span class="v">{stamp(read_at)}</span></div>
</div></div><div class="blk"><h3>صفحات قريبة</h3><ul class="more">
<li><a href="../akhbar-misr-al-yom/index.html">أخبار مصر اليوم<span class="s">مصر</span></a></li>
<li><a href="../qism/egypt/index.html">كل صفحات مصر<span class="s">مصر</span></a></li>
</ul></div></div></aside></div></div>'''
    link_hub('al-taqs-fi-al-qahira', 'egypt', 'الطقس في القاهرة — قراءة الساعة ' + stamp(read_at),
             human(now) + ' · ' + stamp(now))
    return write_page('al-taqs-fi-al-qahira',
                      'الطقس في القاهرة النهاردة — قراءة الساعة ' + stamp(read_at),
                      f'دلوقتي في القاهرة {temp}°، محسوسة {feels}°، الرطوبة {hum}%، الريح {wind} كم/ساعة. '
                      f'قراءة الساعة {stamp(read_at)} بتوقيت القاهرة من Open-Meteo.', main_html, now), 1


# ---------------------------------------------------------------- الدولار بكام اليوم
# ٣٠/١٢ ٠٩:٠٤ (main): الصفحة الإنجليزية بتعرض **متوسط سعر السوق** («Average Market Rate in EGP»)
# مش السعر الرسمي: الدولار فيها 53.7494/53.8494، والرسمي على الصفحة العربية 53.7375/53.8762.
# الصفحة المنشورة كانت بتقول «سعر الدولار الرسمي عند البنك المركزي» وبتعرض رقم السوق — المصدر
# بقى الصفحة العربية، وهي اللي فيها «أسعار الصرف الرسمية».
CBE_URL = 'https://www.cbe.org.eg/ar/economic-research/statistics/cbe-exchange-rates'
BROWSER_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')


def cbe_dollar():
    req = urllib.request.Request(CBE_URL, headers={
        'User-Agent': BROWSER_UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8'})
    raw = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')
    text = re.sub(r'<[^>]+>', ' ', raw)
    text = re.sub(r'\s+', ' ', text)
    # ٣٠/١٢ ٠٩:٠٤ (main): التاريخ في الصفحة العربية «الأسعار لتاريخ: 29/12/2026»، والصف
    # «دولار أمريكى 53.7375 53.8762» (شراء ثم بيع). لو أي واحد مش موجود بنرجّع None —
    # الصفحة بتقول «مش قادرين نقرا» بدل ما تنشر رقم من مصدر تاني أو تاريخ مخمّن.
    upd = re.search(r'الأسعار لتاريخ:?\s*(\d{1,2})/(\d{1,2})/(\d{4})', text)
    row = re.search(r'دولار أمريكى\s+([\d.]+)\s+([\d.]+)', text)
    if not (upd and row):
        return None
    try:
        when = datetime.datetime(int(upd.group(3)), int(upd.group(2)), int(upd.group(1)),
                                 tzinfo=CAIRO)
    except ValueError:
        return None
    return {'date': when, 'buy': row.group(1), 'sell': row.group(2)}


def _read_dollar_history():
    try:
        doc = json.loads(DOLLAR_HISTORY.read_text(encoding='utf-8'))
        rows = doc.get('readings') or []
        return [r for r in rows if isinstance(r, dict) and r.get('buy') and r.get('sell')]
    except (OSError, ValueError):
        return []


def _write_dollar_history(rows):
    """آخر ٤٠ قراءة، واحدة لكل تاريخ بنك. مفيش تعديل على قراءة قديمة، بس إضافة."""
    seen, keep = set(), []
    for r in rows:
        key = r.get('bank_date') or ''
        if not key or key in seen:
            continue
        seen.add(key)
        keep.append(r)
    keep = keep[:40]
    try:
        DOLLAR_HISTORY.parent.mkdir(parents=True, exist_ok=True)
        DOLLAR_HISTORY.write_text(json.dumps({'note': 'قراءات جدول البنك المركزي المصري، واحدة لكل '
                                              'تاريخ بنك — بيكتبها .github/gen_today_pages.py',
                                              'readings': keep}, ensure_ascii=False, indent=1) + '\n',
                                   encoding='utf-8')
    except OSError as e:
        print('dollar history write failed: %s' % e)
    return keep


def _piasters(delta):
    """الفرق بالقرش، بنص عربي. صفر = «بدون تغيير»، مش «+0»."""
    n = int(round(delta * 100))
    if n == 0:
        return 'بدون تغيير'
    sign = '+' if n > 0 else '-'
    return '%s%d قرش' % (sign, abs(n))


# --- تقويم التداول المصري ---------------------------------------------------------
# ٢٠٢٧-٠١-٠٢ (A-119، main 09:40): السوق المصري بيقفل الجمعة والسبت — ١٠٤ يوم في السنة.
# الصفحة كانت بتعرض آخر سعر معلن كأنه سعر النهاردة، فالقارئ بياخد رقم قديم على إنه جديد.
# الحالة بقت من تقويم تداول: آخر يوم تداول + السبب. و«أقدم من ٢٤ ساعة» لوحدها مقياس غلط،
# لأنها بتعلّم على كل ويكند إنه عطل.
EG_WEEKEND = (4, 5)          # الجمعة والسبت (datetime.weekday: الاثنين = ٠)
EG_HOLIDAYS_FIXED = {        # أعياد رسمية بتاريخ ثابت
    (1, 7): 'عيد الميلاد المجيد',
    (1, 25): 'عيد الشرطة',
    (4, 25): 'عيد تحرير سيناء',
    (5, 1): 'عيد العمال',
    (6, 30): 'ثورة ٣٠ يونيو',
    (7, 23): 'عيد الثورة',
    (10, 6): 'عيد القوات المسلحة',
}
# الأعياد اللي بتتحدد رسميًا كل سنة (الفطر · الأضحى · رأس السنة الهجرية · المولد · شم النسيم)
# **مش مكتوبة هنا** لحد ما الجهة الرسمية تعلنها: تاريخ عيد مخمّن على صفحة فلوس أسوأ من
# «لسه ما اتحدّثش». لما تتعلن، بتتضاف هنا بسطر واحد ومفيش أي كود تاني بيتغيّر.
EG_HOLIDAYS_MOVABLE = {}


def eg_is_trading_day(d):
    """يوم تداول؟ (الجمعة والسبت والأعياد الرسمية لأ)."""
    if d.weekday() in EG_WEEKEND:
        return False
    if (d.month, d.day) in EG_HOLIDAYS_FIXED:
        return False
    if d.isoformat() in EG_HOLIDAYS_MOVABLE:
        return False
    return True


def eg_last_trading_day(today):
    """آخر يوم تداول قبل `today` (أو `today` نفسه لو هو يوم تداول)."""
    d = today
    for _ in range(20):
        if eg_is_trading_day(d):
            return d
        d = d - datetime.timedelta(days=1)
    return today


def eg_closure_reason(d):
    """سبب إغلاق `d`، أو '' لو مش مغلق."""
    if d.weekday() == 4:
        return 'الجمعة'
    if d.weekday() == 5:
        return 'السبت'
    name = EG_HOLIDAYS_FIXED.get((d.month, d.day)) or EG_HOLIDAYS_MOVABLE.get(d.isoformat())
    return ('عطلة رسمية: ' + name) if name else ''


def market_state(now, bank_date):
    """حالة السوق كبيانات: {state, label, stale, last_trading_day}.

    state: 'open' (اتحدّث النهاردة) · 'closed' (السوق مقفول النهاردة) ·
           'not_updated' (يوم تداول والبنك لسه مابعتش).
    stale: السعر أقدم من يوم تداول كامل → يتعرض كسعر مرجعي مش كرقم أساسي.
    """
    today = now.date()
    last_td = eg_last_trading_day(today)
    reason = eg_closure_reason(today)
    if bank_date >= today:
        state, label = 'open', 'السوق مفتوح — آخر تحديث من البنك النهاردة'
    elif reason:
        state = 'closed'
        label = 'السوق مغلق — %s · آخر سعر %s' % (reason, human(datetime.datetime.combine(
            bank_date, datetime.time())))
    else:
        state = 'not_updated'
        # ٢٠٢٧-٠١-٠٢ (main 09:42): في يوم تداول والبنك مابعتش، الفرق ممكن يكون عطلة رسمية
        # لسه ما اتعلنتش (الفطر · الأضحى · المولد · شم النسيم). ده تفسير للفرق، مش اختراع تاريخ.
        label = ('لم يُحدَّث بعد — آخر سعر %s · ممكن يكون عطلة رسمية لم تُعلن بعد'
                 % human(datetime.datetime.combine(bank_date, datetime.time())))
    stale = bank_date < last_td
    return {'state': state, 'label': label, 'stale': stale,
            'last_trading_day': last_td, 'reason': reason}


def build_dollar(now):
    d = None
    try:
        d = cbe_dollar()
    except Exception as e:
        print('cbe fetch failed: %s' % e)
    if not d:
        main_html = ('<div class="wrap"><header class="ahead"><span class="kick">اقتصاد</span>'
                     '<h1>سعر الدولار اليوم في مصر</h1></header><div class="prose">'
                     '<p class="lede">مش قادرين نقرا جدول البنك المركزي دلوقتي. الصفحة '
                     'مابتكتبش سعر من دماغها ولا بتعرض سعر قديم كأنه النهاردة.</p>'
                     '<p>آخر محاولة قراءة: {{UPDATED}} بتوقيت القاهرة. '
                     '<a href="' + CBE_URL + '" rel="noopener nofollow" target="_blank">'
                     'الجدول الرسمي على موقع البنك المركزي</a>.</p></div></div>')
        return write_page('al-dollar-bkam-al-yom', 'سعر الدولار اليوم — الدولار بكام النهاردة؟',
                          'سعر الدولار الرسمي من البنك المركزي المصري، بتاريخ آخر تحديث معلن '
                          'على جدوله.', main_html, now), 0
    lag = (now.date() - d['date'].date()).days
    if lag <= 0:
        why = 'البنك حدّث الجدول النهاردة.'
    elif lag == 1:
        why = 'البنك حدّث الجدول امبارح، ولسه مانزلش رقم النهاردة.'
    else:
        ago = 'يومين' if lag == 2 else ('%d أيام' % lag)
        why = ('البنك المركزي بيحدّث الجدول في أيام العمل بس، وآخر تحديث معلن عليه بتاريخ %s، '
               'يعني %s قبل النهاردة. النهاردة %s.') % (
                   human(d['date']), ago, human(now))
    # --- التغيّر عن آخر قراءة بتاريخ مختلف ------------------------------------------------
    _hist = _read_dollar_history()
    _bank_date = d['date'].date().isoformat()
    _prev = next((r for r in _hist if r.get('bank_date') != _bank_date), None)
    if _prev:
        try:
            _db = float(d['buy']) - float(_prev['buy'])
            _ds = float(d['sell']) - float(_prev['sell'])
            change_rows = (
                '<div class="row"><span class="k">التغيّر في الشراء</span>'
                '<span class="v">%s</span></div>'
                '<div class="row"><span class="k">التغيّر في البيع</span>'
                '<span class="v">%s</span></div>' % (_piasters(_db), _piasters(_ds)))
            change_para = ('<p>والتغيّر محسوب على آخر قراءة محفوظة بتاريخ بنك مختلف (<b>%s</b>): '
                           'الشراء %s والبيع %s. المقارنة دي بين رقمين رسميين، مش بين رقم '
                           'وتوقّع.</p>') % (
                               human(datetime.datetime.fromisoformat(_prev['bank_date']).replace(tzinfo=CAIRO)),
                               _piasters(_db), _piasters(_ds))
        except (KeyError, TypeError, ValueError):
            change_rows = ''
            change_para = ''
    else:
        change_rows = ''
        change_para = ('<p>دي أول قراءة محفوظة، فمفيش تغيّر نعرضه. من التشغيل الجاي الصفحة '
                       'هتقدر تقول الرقم اتحرك كام قرش عن آخر قراءة رسمية.</p>')
    _hist = _write_dollar_history([{'bank_date': _bank_date, 'buy': d['buy'], 'sell': d['sell'],
                                    'read_at': stamp(now)}] + _hist)

    # ٢٠٢٧-٠١-٠٢ (A-119، main 09:40): الحالة من تقويم التداول، والسعر القديم بيتعرض مرجعيًا.
    _ms = market_state(now, d['date'].date())
    _state_html = ('<p class="mkt" style="margin:10px 0 0;font-size:15px;color:#5a5148">'
                   '<b>%s</b></p>' % _ms['label'])
    if _ms['stale']:
        _dek_html = ('<p class="dek">السعر الرسمي المعلن آخر مرة: '
                     '<span class="refp" style="font-size:15px;color:#6b6259">'
                     '<b>%s جنيه للشراء</b> و<b>%s جنيه للبيع</b></span> '
                     'بتاريخ <b>%s</b> — <b>سعر مرجعي، مش سعر النهاردة</b>.</p>'
                     % (d['buy'], d['sell'], human(d['date'])))
    else:
        _dek_html = ('<p class="dek">سعر الدولار الرسمي عند البنك المركزي المصري: '
                     '<b>%s جنيه للشراء</b> و<b>%s جنيه للبيع</b>. الرقم ده بتاريخ '
                     '<b>%s</b>.</p>' % (d['buy'], d['sell'], human(d['date'])))

    main_html = f'''<div class="wrap"><p class="crumbs"><a href="../index.html">الرئيسية</a>
<span class="sl">›</span><a href="../qism/money/index.html">اقتصاد</a><span class="sl">›</span>
<span>سعر الدولار اليوم</span></p>
<header class="ahead"><span class="kick">اقتصاد</span><h1>سعر الدولار اليوم في مصر</h1>
<div class="stand">{_dek_html}{_state_html}</div>
<div class="meta"><time>آخر تحديث من البنك: {human(d['date'])}</time>
<span class="sep">·</span><span>قراءة الصفحة: {human(now)} · {stamp(now)} بتوقيت القاهرة</span></div>
</header></div><div class="wrap"><div class="abody"><div><div class="prose">
<p class="lede">{why}</p>
<p>والرقم دايمًا جنبه تاريخه: السعر اللي فوق هو آخر سعر رسمي معلن، ولو النهاردة يوم أجازة
أو البنك لسه مابعتش تحديث، فالرقم بيفضل بتاع آخر يوم عمل. صفحة بتقول «النهاردة» على رقم
عمره تلات أيام بتعلّم القارئ ما يثقش فيها.</p>
<h4>الأرقام</h4>
<div class="figures"><div class="row"><span class="k">شراء</span><span class="v">{d['buy']} جنيه</span></div>
<div class="row"><span class="k">بيع</span><span class="v">{d['sell']} جنيه</span></div>
<div class="row"><span class="k">تاريخ البنك</span><span class="v">{human(d['date'])}</span></div>
<div class="row"><span class="k">قراءة الصفحة</span><span class="v">{stamp(now)}</span></div>{change_rows}</div>
{change_para}
<h4>المصدر والطريقة</h4>
<p>الرقم من <a href="{CBE_URL}" rel="noopener nofollow" target="_blank">جدول أسعار الصرف
على موقع البنك المركزي المصري</a>، والصفحة بتقرا الجدول كل ساعة وبتنشر تاريخ آخر تحديث
المكتوب عليه. لو الجدول مارجعش، الصفحة بتقول إنها مش قادرة تقرا بدل ما تعرض رقم قديم
على إنه النهاردة.</p>
<p>سعر البنك المركزي هو السعر الرسمي المعلن، مش بالضرورة السعر اللي هتلاقيه في صرافة أو
بنك بعينه، والفرق بيبان أكتر في الأيام اللي مفيش فيها تحديث.</p>
</div></div><aside class="aside"><div class="sticky"><div class="blk"><div class="figures">
<div class="row"><span class="k">الدولار شراء</span><span class="v">{d['buy']}</span></div>
<div class="row"><span class="k">الدولار بيع</span><span class="v">{d['sell']}</span></div>
<div class="row"><span class="k">تاريخ البنك</span><span class="v">{human(d['date'])}</span></div>
<div class="row"><span class="k">قراءة الصفحة</span><span class="v">{stamp(now)}</span></div>
</div></div><div class="blk"><h3>صفحات قريبة</h3><ul class="more">
<li><a href="../akhbar-misr-al-yom/index.html">أخبار مصر اليوم<span class="s">مصر</span></a></li>
<li><a href="../qism/money/index.html">كل صفحات الاقتصاد<span class="s">اقتصاد</span></a></li>
</ul></div></div></aside></div></div>'''
    link_hub('al-dollar-bkam-al-yom', 'money',
             'سعر الدولار اليوم — آخر رقم رسمي بتاريخ ' + human(d['date']),
             human(now) + ' · ' + stamp(now))
    # العنوان بيحمل الصيغتين بقصد: «سعر الدولار اليوم» هي الكلمة اللي عليها الطلب في
    # البحث، و«الدولار بكام النهاردة؟» هي اللي المصري بيقولها في الكلام. نفس السؤال
    # بكلمتين، فمفيش سبب نختار واحدة. السبب ده بتاعنا، مكانه هنا مش في الصفحة.
    return write_page('al-dollar-bkam-al-yom',
                      'سعر الدولار اليوم — الدولار بكام النهاردة؟',
                      'سعر الدولار الرسمي شراء وبيع من البنك المركزي المصري، بتاريخ آخر تحديث '
                      'معلن، مع وقت قراءة الصفحة.', main_html, now), 1


def main():
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    now = now_cairo()
    built = []
    if only in (None, 'akhbar-misr-al-yom'):
        p, n = build_egypt(now)
        built.append((p, n))
    if only in (None, 'al-ahly-heylab-emta'):
        p, n = build_ahly(now)
        built.append((p, n))
    if only in (None, 'al-taqs-fi-al-qahira'):
        p, n = build_weather(now)
        built.append((p, n))
    if only in (None, 'al-dollar-bkam-al-yom'):
        p, n = build_dollar(now)
        built.append((p, n))
    for p, n in built:
        print('%s -> %s (%d items)' % (p.parent.name, p, n))


if __name__ == '__main__':
    main()
