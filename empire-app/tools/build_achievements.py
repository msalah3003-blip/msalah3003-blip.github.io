#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds empire-app/data/achievements.json — what actually changed, today and cumulatively.

Why a generated file and not a screen written by hand: a list maintained by hand is empty two days
later. Everything here comes from a published record of work that already exists, and every number
carries the timestamp it was read at. Anything without a source is listed as "مش مقيس" instead of a
zero, and anything not verified never enters the list at all.

Sources, and nothing else:
  empire-app/data/construction/feed.json   one entry per piece of construction work, dated, with files
  empire-app/status/stages.json            measured upload activity and social counts (read timestamps)
  empire-app/data/channel-stats.json       public YouTube totals and the time they were read

Run: python3 empire-app/tools/build_achievements.py [--out PATH]
"""
import argparse
import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CAIRO = datetime.timezone(datetime.timedelta(hours=2))

SECTION = {
    'خط الفراغات': 'إنشاءات',
    'خط اللاندسكيب': 'إنشاءات',
    'خط المنتجات الإنشائية': 'إنشاءات',
    'خط المعمار': 'إنشاءات',
    'MAS · حزمة فيلا — خط الإنشاء': 'إنشاءات',
    'construction line': 'إنشاءات',
    'خط الإنشاءات': 'إنشاءات',
    'construction products and standards line': 'إنشاءات',
    'خط الالتزام': 'حسابات',
    'خط التطبيق': 'تطوير',
    'خط التطبيق — كاتب فيد الإنشاء': 'تطوير',
    'خط التطبيق — شاشة اللاندسكيب': 'تطوير',
}


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'empire-app/data/achievements.json'))
    args = ap.parse_args()

    feed = load(os.path.join(ROOT, 'empire-app/data/construction/feed.json'), {}) or {}
    stages = load(os.path.join(ROOT, 'empire-app/status/stages.json'), {}) or {}
    stats = load(os.path.join(ROOT, 'empire-app/data/channel-stats.json'), {}) or {}

    today = datetime.datetime.now(CAIRO).date().isoformat()
    entries = [e for e in (feed.get('entries') or []) if isinstance(e, dict)]

    def item(e):
        src = str(e.get('source') or '')
        return {'text': str(e.get('title') or '').strip(),
                'section': SECTION.get(src, 'مش مقيس القسم'),
                'date': str(e.get('date') or ''),
                'at': str(e.get('at') or ''),
                'source': src}

    seen, cumulative = set(), []
    for e in entries:
        it = item(e)
        if not it['text'] or it['text'] in seen:
            continue          # one item per thing done, never the same work twice
        seen.add(it['text'])
        cumulative.append(it)
    cumulative.sort(key=lambda x: (x['date'], x['at']))

    todays = [x for x in cumulative if x['date'] == today]

    # Measured numbers, each with the time it was read. Missing source -> not measured, never zero.
    measured, not_measured = [], []
    s5 = None
    for st in (stages.get('stages') or []):
        if isinstance(st, dict) and 'uploads_last_24h' in json.dumps(st, ensure_ascii=False):
            s5 = st.get('fields') or {}
            break
    if s5 and s5.get('uploads_last_24h') is not None:
        measured.append({'label': 'رفع على يوتيوب في آخر ٢٤ ساعة', 'value': s5.get('uploads_last_24h'),
                         'read_at': stages.get('generated_at'), 'source': 'empire-app/status/stages.json'})
        if s5.get('social_today') and s5['social_today'].get('total') is not None:
            measured.append({'label': 'منشورات السوشيال النهاردة', 'value': s5['social_today']['total'],
                             'read_at': s5.get('social_last_at') or stages.get('generated_at'),
                             'source': 'Worker /status عبر stages.json'})
    else:
        not_measured.append('نشاط الرفع والسوشيال — الملف مش مقروء الساعة دي')

    if stats.get('generated_at'):
        ch = stats.get('channels') or []
        tot_v = sum((c.get('views') or 0) for c in ch) if ch else None
        tot_vid = sum((c.get('videos') or 0) for c in ch) if ch else None
        if tot_vid is not None:
            measured.append({'label': 'فيديوهات على القنوات', 'value': tot_vid,
                             'read_at': stats.get('generated_at'), 'source': 'empire-app/data/channel-stats.json'})
        if tot_v is not None:
            measured.append({'label': 'مشاهدات القنوات', 'value': tot_v,
                             'read_at': stats.get('generated_at'), 'source': 'empire-app/data/channel-stats.json'})
    else:
        not_measured.append('أرقام القنوات — القراءة الساعية ما وصلتش')

    for missing in ('مقالات المدونات المنشورة النهاردة', 'صفحات المواقع المفهرسة'):
        not_measured.append(missing + ' — مفيش مصدر بيقيسها كل ساعة')

    by_section = {}
    for it in cumulative:
        by_section.setdefault(it['section'], []).append(it)
    sections = [{'name': k, 'count': len(v),
                 'items': [dict(x, n=i + 1) for i, x in enumerate(v)]}
                for k, v in sorted(by_section.items(), key=lambda kv: -len(kv[1]))]

    out = {
        'schema': 'empire.achievements/1',
        'generated_at': datetime.datetime.now(CAIRO).isoformat(timespec='seconds'),
        'today': {'date': today, 'count': len(todays),
                  'items': [dict(x, n=i + 1) for i, x in enumerate(todays)]},
        'measured': measured,
        'cumulative': {'count': len(cumulative), 'sections': sections},
        'not_measured': not_measured,
        'note_ar': ('كل بند هنا اتأكد في واقع المشروع: بند في فيد الإنشاء منشور، أو رقم مقروء من ملف '
                    'بوقت قراءته. اللي مش متحقق مش بيدخل. اللي مش مقيس مكتوب «مش مقيس» مش صفر.'),
        'sources': ['empire-app/data/construction/feed.json', 'empire-app/status/stages.json',
                    'empire-app/data/channel-stats.json'],
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('wrote %s | today %d items | cumulative %d in %d sections | measured %d | not measured %d'
          % (args.out, len(todays), len(cumulative), len(sections), len(measured), len(not_measured)))


if __name__ == '__main__':
    main()
