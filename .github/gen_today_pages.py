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


def sources_of(r):
    src = (r.get('langs', {}).get('ar', {}) or {}).get('sources') or []
    return [s for s in src if isinstance(s, dict) and s.get('outlet')]


def page_shell(title, desc, slug, main_html, updated, extra_head=''):
    t = SHELL.read_text(encoding='utf-8')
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
        if age > hours or age < -6:
            continue
        if not is_egypt(r):
            continue
        rows.append((dt, r))
    rows.sort(key=lambda x: x[0], reverse=True)
    if not rows:
        items = ('<p class="lede">مفيش خبر مصري جديد اتنشر على الموقع في آخر %d ساعة. '
                 'الصفحة بتتحدّث لوحدها، ولو ظهر خبر هيتكتب هنا بوقته ومصدره.</p>' % hours)
    else:
        lis = []
        for dt, r in rows:
            srcs = sources_of(r)
            outlet = srcs[0]['outlet'] if srcs else ''
            more = ' + %d' % (len(srcs) - 1) if len(srcs) > 1 else ''
            lis.append(
                '<li><time datetime="%s">%s · %s</time>'
                '<a href="../%s/index.html">%s</a>'
                '<span class="o">%s%s</span></li>'
                % (dt.isoformat(), human(dt), stamp(dt), r['slug'], html.escape(ar_title(r)),
                   html.escape(outlet), more))
        items = ('<ol class="todaylist">' + ''.join(lis) + '</ol>')
    main = ('<div class="wrap"><p class="crumbs"><a href="../index.html">الرئيسية</a>'
            '<span class="sl">›</span><span>أخبار مصر اليوم</span></p>'
            '<header class="ahead"><span class="kick">مصر</span>'
            '<h1>أخبار مصر اليوم</h1>'
            '<div class="stand"><p class="dek">كل خبر مصري نشرناه في آخر %d ساعة، بوقت نشره '
            'وباسم اللي نشره. مفيش رقم هنا من غير تاريخ، ومفيش خبر من غير مصدر.</p></div>'
            '<div class="meta"><time>آخر تحديث للصفحة: {{UPDATED}} بتوقيت القاهرة</time></div></header>'
            '</div><div class="wrap"><div class="abody"><div><div class="prose">%s'
            '<h4>إزاي الصفحة دي بتتبني</h4><p>الصفحة بتتولّد من سجل التحرير بتاع الموقع نفسه، '
            'مش مكتوبة بإيد: كل خبر ليه سطر في السجل فيه وقت النشر ومصادره، والصفحة بتقرا السجل '
            'وترتّب الأخبار المصرية بالأحدث. عشان كده وقت كل خبر هو وقت نشره على الموقع، '
            'والوقت اللي فوق هو وقت آخر بناء للصفحة.</p>'
            '<p>ترتيب الأخبار هنا مش ترتيب أهمية، هو ترتيب وقت. والخبر اللي مالوش مصدر مسجّل '
            'مابيتنشرش على الموقع من الأصل.</p></div></div>'
            '<aside class="aside"><div class="sticky"><div class="blk"><div class="figures">'
            '<div class="row"><span class="k">أخبار مصر في الصفحة</span><span class="v">%d</span></div>'
            '<div class="row"><span class="k">المدة</span><span class="v">آخر %d ساعة</span></div>'
            '<div class="row"><span class="k">وقت البناء</span><span class="v">{{UPDATED}}</span></div>'
            '</div></div><div class="blk"><h3>أقسام قريبة</h3><ul class="more">'
            '<li><a href="../qism/egypt/index.html">كل صفحات مصر<span class="s">مصر</span></a></li>'
            '<li><a href="../qism/world/index.html">عالم<span class="s">عالم</span></a></li>'
            '<li><a href="../all/">كل الصفحات<span class="s">فهرس</span></a></li>'
            '</ul></div></div></aside></div></div>'
            % (hours, items, len(rows), hours))
    css = ('<style>.todaylist{list-style:none;padding:0;margin:18px 0}'
           '.todaylist li{border-bottom:1px solid #e2dbcc;padding:12px 0}'
           '.todaylist time{display:block;font-size:12.5px;color:#7b7266;margin-bottom:3px}'
           '.todaylist a{font-weight:700;color:#9c1d15;text-decoration:none;font-size:17px;line-height:1.6}'
           '.todaylist .o{display:block;font-size:12.5px;color:#7b7266;margin-top:3px}</style>')
    link_from_hub(human(now) + ' · ' + stamp(now))
    return write_page('akhbar-misr-al-yom',
                      'أخبار مصر اليوم — كل خبر مصري بوقته ومصدره',
                      'كل خبر مصري نشرناه في آخر %d ساعة، بوقت النشر واسم المصدر، والأحدث فوق. '
                      'الصفحة بتتحدّث لوحدها.' % hours,
                      main, now), len(rows)


# ---------------------------------------------------------------- الأهلي هيلعب امتى
FILGOAL = ('https://www.filgoal.com/teams/1/matches-fixtures/'
           '%D8%A7%D9%84%D8%A3%D9%87%D9%84%D9%8A')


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
    nxt = fx[0]
    days = (nxt['when'].date() - now.date()).days
    when_txt = 'النهاردة' if days == 0 else ('بكرة' if days == 1 else
                                            'بعد %d يوم' % days if days > 1 else 'امبارح')
    rows = []
    for f in fx:
        rows.append('<li><time datetime="%s">%s · %s</time>'
                    '<b>%s × %s</b><span class="o">%s%s</span></li>'
                    % (f['when'].isoformat(), human(f['when']), stamp(f['when']),
                       html.escape(f['home']), html.escape(f['away']),
                       html.escape(f['champ']),
                       (' · ' + html.escape(f['venue'])) if f['venue'] else ''))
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
                    ''.join(rows), FILGOAL, when_txt,
                    html.escape(nxt['home']), html.escape(nxt['away']),
                    human(nxt['when']), stamp(nxt['when']), html.escape(nxt['champ']),
                    html.escape(nxt['venue']) or 'مش مذكور'))
    link_hub('al-ahly-heylab-emta', 'sport', 'الأهلي هيلعب امتى — مواعيد المباريات القادمة', read_at)
    return write_page('al-ahly-heylab-emta',
                      'الأهلي هيلعب امتى — مواعيد مباريات الأهلي القادمة بوقتها',
                      'المباراة الجاية للأهلي ومواعيد اللي بعدها، بوقت كل مباراة وملعبها وبطولتها، '
                      'من جدول FilGoal مع وقت آخر قراءة.', main_html, now), len(fx)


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
    for p, n in built:
        print('%s -> %s (%d items)' % (p.parent.name, p, n))


if __name__ == '__main__':
    main()
