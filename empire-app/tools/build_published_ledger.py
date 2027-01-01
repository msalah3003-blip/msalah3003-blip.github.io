#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_published_ledger.py - write data/published.json from the platform's own upload feed.

The video section of the app reads data/published.json: a per-day and per-channel count of published
videos. Nothing in this repository wrote it, so it stopped at 9 December and the screen kept showing
a registry that could not contain anything published since. The record of the act is not an
inference: YouTube publishes every channel's uploads as an RSS feed with each video's id and publish
time, and that is what this reads.

Merging rule: the feed carries the recent window only. Dates older than the oldest date the feed
reports are kept from the previous ledger, untouched, and the file says which dates came from where.

  python3 empire-app/tools/build_published_ledger.py [--out PATH] [--json]
"""
import argparse, io, json, os, re, ssl, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT_DEFAULT = os.path.join(REPO, 'data', 'published.json')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return r.read().decode('utf-8', 'replace')


def feed_dates(channel_id):
    x = get('https://www.youtube.com/feeds/videos.xml?channel_id=%s' % channel_id)
    pubs = re.findall(r'<published>([^<]+)</published>', x)
    vids = re.findall(r'<yt:videoId>([^<]+)</yt:videoId>', x)
    out = []
    for i, p in enumerate(pubs):
        d = p[:10]
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', d):
            out.append({'date': d, 'at': p, 'video': vids[i] if i < len(vids) else None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--rows', default='', help='صفوف جاهزة من خط الإنتاج: [{video, published_at, channel}]')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    prev = {}
    if os.path.exists(a.out):
        try:
            prev = json.load(io.open(a.out, encoding='utf-8'))
        except Exception:
            prev = {}

    channels = prev.get('channels') or []
    if not channels:
        print('build_published_ledger: the previous ledger carries no channel list; nothing to read',
              file=sys.stderr)
        return 3

    fresh = {}          # date -> count, from the feeds
    per_channel = {}    # name -> count, from the feeds
    read, failed = 0, []
    recent = []
    oldest = None
    for c in channels:
        cid = c.get('channel_id')
        name = c.get('name') or c.get('handle') or cid
        if not cid:
            failed.append({'channel': name, 'why': 'no channel_id'})
            continue
        try:
            rows = feed_dates(cid)
        except Exception as e:  # noqa: BLE001 - a channel that fails is reported, not invented
            failed.append({'channel': name, 'why': str(e)[:80]})
            continue
        read += 1
        per_channel[name] = len(rows)
        for r in rows:
            fresh[r['date']] = fresh.get(r['date'], 0) + 1
            recent.append({'video': r.get('video'), 'channel': name, 'published_at': r.get('at')})
            if oldest is None or r['date'] < oldest:
                oldest = r['date']

    if not read:
        print('build_published_ledger: no channel could be read, so nothing is written', file=sys.stderr)
        return 3

    # the production line is the primary writer: it logs the row at upload time. Read that log
    # first when it is in the repository, and let the feeds only fill what it does not cover.
    handed = []
    log_path = a.rows
    if not log_path:
        for cand in ('empire-app/data/uploads-log.jsonl', 'data/uploads-log.jsonl',
                     'data/upload-log.json', 'empire-app/data/upload-log.json',
                     'data/published-log.json', 'empire-app/data/published-log.json'):
            if os.path.exists(os.path.join(REPO, cand)):
                log_path = os.path.join(REPO, cand)
                break
    if log_path and os.path.exists(log_path):
        try:
            if log_path.endswith('.jsonl'):
                loaded = []
                for line in io.open(log_path, encoding='utf-8'):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        loaded.append(json.loads(line))
                    except Exception:
                        continue
            else:
                loaded = json.load(io.open(log_path, encoding='utf-8'))
                if isinstance(loaded, dict):
                    loaded = loaded.get('rows') or loaded.get('uploads') or loaded.get('items') or []
            handed = loaded if isinstance(loaded, list) else []
        except Exception:
            handed = []

    _pv = prev.get('videos')
    videos = dict(_pv) if isinstance(_pv, dict) else {}   # id -> {channel, published_at}
    # the old ledger kept a list under `videos`; it is kept as it was, not reinterpreted
    added = 0
    logged_dates = {}
    for r in handed:
        vid = r.get('video_id') or r.get('video') or r.get('id')
        if not vid or vid in videos:
            continue
        at = r.get('published_at') or r.get('at') or ''
        videos[vid] = {'channel': r.get('channel'), 'published_at': at,
                       'title': r.get('title'), 'kind': r.get('kind')}
        added += 1
        d = at[:10]
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', d or ''):
            logged_dates[d] = logged_dates.get(d, 0) + 1

    by_date = {}
    kept_old = 0
    for d, n in (prev.get('by_date') or {}).items():
        if d not in fresh:
            by_date[d] = n
            kept_old += 1
    for d, n in fresh.items():
        by_date[d] = max(by_date.get(d, 0), n) if d in logged_dates else by_date.get(d, 0) + n
    for d, n in logged_dates.items():
        by_date[d] = max(by_date.get(d, 0), n)

    by_channel = {}
    for name, n in (prev.get('by_channel') or {}).items():
        if name not in per_channel:
            by_channel[name] = n
    for name, n in per_channel.items():
        by_channel[name] = n

    # a small summary the app can read without parsing the .jsonl: the log's own count and span
    summary = {
        'schema': 'empire.uploads-summary/1',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S+02:00', time.localtime()),
        'writer': 'empire-app/tools/build_published_ledger.py',
        'source': 'empire-app/data/uploads-log.jsonl',
        'total': len(handed) if handed else len(videos),
        'kinds': {},
        'oldest': None,
        'newest': None,
        'today': 0,
        'note_ar': ('عدد الرفعات المسجّلة في سجل خط الإنتاج. ده نشاط مش جرد: الجرد الكلي بيتقرا من '
                    'YouTube API في channel-stats.json.'),
    }
    _dates = []
    for vid, v in videos.items():
        at = (v or {}).get('published_at') or ''
        if at[:4].isdigit():
            _dates.append(at)
        k = (v or {}).get('kind') or 'unknown'
        summary['kinds'][k] = summary['kinds'].get(k, 0) + 1
    if _dates:
        _dates.sort()
        summary['oldest'] = _dates[0][:10]
        summary['newest'] = _dates[-1]
        _today = time.strftime('%Y-%m-%d', time.localtime())
        summary['today'] = sum(1 for d in _dates if d[:10] == _today)
    _sum_path = os.path.join(REPO, 'data', 'uploads-summary.json')
    with io.open(_sum_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
        f.write('\n')

    doc = {
        'schema': prev.get('schema') or 'empire.published/1',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S+02:00', time.localtime()),
        'writer': 'empire-app/tools/build_published_ledger.py',
        'source': 'YouTube RSS (videos.xml) لكل قناة: معرّف الفيديو ووقت النشر',
        'note': ('العدّاد من الفيد')  if False else
                ('الأيام من %s وطالع محسوبة من فيد كل قناة؛ الأيام الأقدم من كده منقولة من السجل القديم '
                 'زي ما هي (%d يوم). اللي مش مقروء من قناة بيتكتب في failed.' % (oldest, kept_old)),
        'count': sum(by_date.values()),
        'channel_count': len([k for k, v in by_channel.items() if v]),
        'channels': channels,
        'by_date': dict(sorted(by_date.items())),
        'by_channel': dict(sorted(by_channel.items(), key=lambda kv: -kv[1])),
        'channels_read': read,
        'channels_failed': failed,
        'oldest_from_feed': oldest,
        'days_kept_from_previous': kept_old,
        'videos': videos,
        'recent': sorted([r for r in recent if r.get('published_at')],
                         key=lambda r: r['published_at'], reverse=True)[:30],
        'rows_merged_from_production_line': added,
        'production_log_read': bool(handed),
        'production_log_path': (log_path or None),
    }
    with io.open(a.out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')

    if a.json:
        print(json.dumps({k: doc[k] for k in ('generated_at', 'count', 'channel_count',
                                              'oldest_from_feed', 'days_kept_from_previous',
                                              'channels_read')}, ensure_ascii=False, indent=1))
    else:
        print('published ledger: %d videos over %d channels, feed from %s, %d older days kept, '
              '%d rows merged from the production line, %d channels failed'
              % (doc['count'], doc['channel_count'], oldest, kept_old, added, len(failed)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
