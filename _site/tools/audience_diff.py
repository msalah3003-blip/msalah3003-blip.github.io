#!/usr/bin/env python3
"""فرق بين آخر لقطتين لصفحات القنوات — يعني «إيه اللي اتغيّر من امبارح».

السبب: ٧ فيديوهات اختفوا من قنواتنا ومحدش عرف غير لما حد بص في جرد قديم.
السكربت بيقارن لقطتين ويطلّع: مشتركين · عدد فيديوهات · لينك الموقع اتحط
ولا اتشال · قناة بقت unread · قناة ظهرت أو اختفت.

  python3 tools/audience_diff.py <قبل.json> <بعد.json> [> changes.json]

بيفشل (exit 1) لو قناة **فقدت** لينك الموقع أو عدد فيديوهاتها قل — دي إشارة
اختفاء فيديوهات أو لينك اتشال بالغلط.
"""
import json
import sys


def load(p):
    d = json.load(open(p, encoding='utf-8'))
    return {c['handle']: c for c in d.get('channels', [])}, {u['handle'] for u in d.get('unread', [])}, d.get('date')


def main():
    if len(sys.argv) < 3:
        print('الاستخدام: audience_diff.py <قبل.json> <بعد.json>', file=sys.stderr)
        return 2
    a, a_unread, a_date = load(sys.argv[1])
    b, b_unread, b_date = load(sys.argv[2])

    changes, lost_links, lost_videos = [], [], []
    for h in sorted(set(a) | set(b)):
        if h not in a:
            changes.append({'handle': h, 'event': 'channel_added'})
            continue
        if h not in b:
            changes.append({'handle': h, 'event': 'channel_missing', 'was': a[h].get('subscribers')})
            continue
        x, y = a[h], b[h]
        row = {'handle': h}
        moved = False
        for f in ('subscribers', 'videos'):
            if isinstance(x.get(f), int) and isinstance(y.get(f), int) and x[f] != y[f]:
                row[f] = {'from': x[f], 'to': y[f], 'delta': y[f] - x[f]}
                moved = True
        old, new = set(x.get('site_links') or []), set(y.get('site_links') or [])
        if old - new:
            row['site_links_removed'] = sorted(old - new)
            lost_links.append(h)
            moved = True
        if new - old:
            row['site_links_added'] = sorted(new - old)
            moved = True
        if moved:
            changes.append(row)

    data = {
        'schema': 'audience/diff/1',
        'from': a_date, 'to': b_date,
        'totals': {
            'channels_before': len(a), 'channels_after': len(b),
            'changed': len(changes),
            'lost_site_link': len(lost_links),
            'videos_decreased': len(lost_videos),
            'newly_unread': sorted(b_unread - a_unread),
        },
        'changes': changes,
    }
    for c in changes:
        if c.get('videos', {}).get('delta', 0) < 0:
            lost_videos.append(c['handle'])
            print('::warning::%s: عدد الفيديوهات قل %d — راجع لو فيديو اختفى' % (c['handle'], c['videos']['delta']), file=sys.stderr)
    for h in lost_links:
        print('::error::%s: لينك الموقع اتشال من القناة' % h, file=sys.stderr)
    data['totals']['videos_decreased'] = len(lost_videos)
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 1 if (lost_links or lost_videos) else 0


if __name__ == '__main__':
    sys.exit(main())
