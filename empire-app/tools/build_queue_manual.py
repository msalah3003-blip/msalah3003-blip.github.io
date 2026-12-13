#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build queue-manual.json — one row per platform, each shaped for that platform.

Nothing here is invented. Every row is built from a post that is already published:
  * the newest published article whose title is a question  -> Reddit (question title + link)
  * the newest published article                            -> Medium (title + subtitle + first paragraph)
  * the newest public video from the uploads log            -> Rumble (title + short description + link)

The article body for Medium is read from the published page itself (one fetch), never written here.
Output: one JSON file, accounts[] shaped like every other queue shard, plus the post text per row.

Usage: build_queue_manual.py [--out PATH] [--hub PATH]
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import urllib.request

UA = 'Mozilla/5.0 (compatible; one-world-queue-manual/1)'
PLATFORMS = ('reddit', 'medium', 'rumble')


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec='seconds')


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def fetch_text(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def first_paragraph(page):
    """The article's own opening paragraph, as the page publishes it."""
    m = re.search(r'<article[^>]*>(.*?)</article>', page, re.S | re.I)
    scope = m.group(1) if m else page
    for pm in re.finditer(r'<p[^>]*>(.*?)</p>', scope, re.S | re.I):
        txt = re.sub(r'<[^>]+>', ' ', pm.group(1))
        txt = html.unescape(re.sub(r'\s+', ' ', txt)).strip()
        if len(txt) >= 40:
            return txt
    return ''


def page_title(page):
    m = re.search(r'<title[^>]*>(.*?)</title>', page, re.S | re.I)
    if not m:
        return ''
    t = html.unescape(re.sub(r'\s+', ' ', m.group(1))).strip()
    for sep in ('|', '·', '–', '—'):
        if sep in t:
            t = t.split(sep)[0].strip()
    return t


# pages that sit on a blog but are not posts: legal, about, indexes. A post is a dated slug page whose
# title is a sentence, not the file name.
NON_CONTENT = re.compile(r'(privacy|terms|about|contact|index|disclaimer|cookies|refund|shipping|licen[cs]e)', re.I)


def is_content(a):
    link = str(a.get('link') or '')
    title = str(a.get('title') or '').strip()
    m = re.search(r'/([a-z0-9][a-z0-9-]*)\.html$', link)
    if not m:
        return False
    if NON_CONTENT.search(m.group(1)):
        return False
    if title.lower() == m.group(1).lower() or title == m.group(1) + '.html':
        return False
    return len(title) >= 20


def newest_articles(hub, limit=60):
    d = read_json(os.path.join(hub, 'empire-app/data/articles.json'), {}) or {}
    items = [a for a in (d.get('articles') or []) if a.get('link') and a.get('title')]
    dated = [a for a in items if a.get('published_at') and is_content(a)]
    dated.sort(key=lambda a: str(a['published_at']), reverse=True)
    return dated[:limit]


def newest_video(hub):
    path = os.path.join(hub, 'empire-app/data/uploads-log.jsonl')
    rows = []
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        pass
    except Exception:
        return None
    rows = [r for r in rows if r.get('video_id') and r.get('title') and str(r.get('privacy') or 'public') == 'public']
    rows.sort(key=lambda r: str(r.get('published_at') or ''), reverse=True)
    return rows[0] if rows else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='/tmp/queue-manual.json')
    ap.add_argument('--hub', default='/home/sandbox/hub')
    args = ap.parse_args()
    stamp = now_iso()

    arts = newest_articles(args.hub)
    if not arts:
        print('REFUSED: no published article carries a date and a link; nothing to build rows from', file=sys.stderr)
        return 2

    question = next((a for a in arts if str(a.get('title', '')).strip().endswith('?') or str(a.get('title', '')).strip().endswith('؟')), None)
    medium_src = next((a for a in arts if not question or a['link'] != question['link']), arts[0])
    video = newest_video(args.hub)

    rows = []
    notes = []

    # --- Reddit: a question title and the link, nothing else
    if question:
        rows.append({
            'id': 'manual:reddit',
            'name': 'ريديت',
            'platform': 'reddit',
            'mode': 'manual',
            'read_at': stamp,
            'stale_after_minutes': 1800,
            'title': question['title'].strip(),
            'body': 'الرابط بيتحط في حقل URL، ومفيش نص تاني في البوست.',
            'link': question['link'],
            'source': {'title': question['title'], 'link': question['link'], 'site': question.get('site'),
                       'published_at': question.get('published_at')},
        })
    else:
        notes.append('ريديت: مفيش مقال عنوانه سؤال في آخر %d مقال — مفيش صف.' % len(arts))

    # --- Medium: title + subtitle + the article's own first paragraph
    try:
        page = fetch_text(medium_src['link'])
        para = first_paragraph(page)
        subtitle = page_title(page)
        if subtitle == medium_src['title'].strip():
            subtitle = ''
        if not subtitle:
            src_bits = [b for b in (medium_src.get('site'), str(medium_src.get('published_at') or '')[:10]) if b]
            if src_bits:
                subtitle = 'من مدونة ' + ' · '.join(str(b) for b in src_bits)
    except Exception as exc:
        para, subtitle = '', ''
        notes.append('ميديوم: صفحة المقال ما اتقرأتش (%s) — مفيش فقرة أولى.' % type(exc).__name__)
    if not para and not subtitle:
        notes.append('ميديوم: مفيش فقرة أولى مقروءة في صفحة المقال — مفيش صف.')
    if para or subtitle:
        body = '\n\n'.join(x for x in (subtitle, para) if x)
        rows.append({
            'id': 'manual:medium',
            'name': 'ميديوم',
            'platform': 'medium',
            'mode': 'manual',
            'read_at': stamp,
            'stale_after_minutes': 1800,
            'title': medium_src['title'].strip(),
            'body': body,
            'link': medium_src['link'],
            'source': {'title': medium_src['title'], 'link': medium_src['link'], 'site': medium_src.get('site'),
                       'published_at': medium_src.get('published_at')},
        })

    # --- Rumble: a video title, a short description, the link
    if video:
        ch = str(video.get('channel') or '')
        desc = 'فيديو جديد على قناة %s — %s' % (ch, str(video.get('title') or '').strip()) if ch else str(video.get('title') or '').strip()
        rows.append({
            'id': 'manual:rumble',
            'name': 'رامبل',
            'platform': 'rumble',
            'mode': 'manual',
            'read_at': stamp,
            'stale_after_minutes': 1800,
            'title': str(video.get('title') or '').strip(),
            'body': desc,
            'link': 'https://www.youtube.com/watch?v=' + str(video['video_id']),
            'link_kind': 'source',
            'source': {'title': video.get('title'), 'video_id': video.get('video_id'), 'channel': ch,
                       'published_at': video.get('published_at')},
        })
    else:
        notes.append('رامبل: مفيش فيديو عام بتاريخ في uploads-log.jsonl — مفيش صف.')

    out = {
        'schema': 'oneworld.queue-manual/1',
        'generated_at': stamp,
        'source': {
            'articles': 'empire-app/data/articles.json',
            'videos': 'empire-app/data/uploads-log.jsonl',
            'article_page': medium_src['link'],
        },
        'note': ('كل صف مبني على منشور منشور فعلًا، وكل منصة بنصها. ' +
                 (' '.join(notes) if notes else '')),
        'accounts': rows,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('wrote %s | rows %d | %s' % (args.out, len(rows), ', '.join(r['platform'] for r in rows)))
    if notes:
        print('notes: ' + ' '.join(notes))
    return 0 if rows else 1


if __name__ == '__main__':
    sys.exit(main())
