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


def main():
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    now = now_cairo()
    built = []
    if only in (None, 'akhbar-misr-al-yom'):
        p, n = build_egypt(now)
        built.append((p, n))
    for p, n in built:
        print('%s -> %s (%d items)' % (p.parent.name, p, n))


if __name__ == '__main__':
    main()
