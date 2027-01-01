#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""from_brief.py — يحوّل صف الفيد (brief) لسجل تحريري، أو يرفضه ويقول السبب.

main، ٢٦/١٢ ٠٤:٤٩: الخطوة الوسيطة شغل الموقع، مش الفيد. الفيد بيطلّع مادة خام (مصدر · منافذ ·
زاوية)، والسجل التحريري محتاج بوابات: صورة مرخّصة · اقتباس منسوب · مصدرين على نطاقين · عمق.

  python3 tools/from_brief.py --feed ../data/trends/latest.json            # يقيس ويرفض/يعدّي
  python3 tools/from_brief.py --feed ../data/trends/latest.json --write     # يكتب السجلات اللي عدّت

المخرج دايمًا: صف لكل بريف بحالته والبوابة اللي وقّفته. مفيش نشر لصفحة ضعيفة عشان «ننشر».
"""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = 'Mozilla/5.0 (compatible; AlaRasDesk/1.0)'



# 2027-01-01: رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه Request والاستثناء
# بيتسجل `other`. الترميز بقى في مكان واحد (urlsafe.encode_url) — مسار بس، ومن غير ترميز مزدوج.
try:
    from urlsafe import encode_url
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from urlsafe import encode_url
def get(url):
    req = urllib.request.Request(encode_url(url), headers={'User-Agent': UA, 'Accept-Language': 'ar,en;q=0.4'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode(r.headers.get_content_charset() or 'utf-8', 'replace')


def strip_tags(html):
    html = re.sub(r'<(script|style|nav|footer|header|aside|form|noscript)[^>]*>.*?</\1>', ' ', html,
                  flags=re.S | re.I)
    return html


def paragraphs(html):
    body = strip_tags(html)
    ps = re.findall(r'<p[^>]*>(.*?)</p>', body, re.S | re.I)
    out = []
    for p in ps:
        txt = re.sub(r'<[^>]+>', ' ', p)
        txt = re.sub(r'\s+', ' ', txt).strip()
        if len(txt.split()) >= 8:
            out.append(txt)
    return out


def numbers(text):
    pats = re.findall(r'[\d٠-٩][\d٠-٩.,٪%]*\s*(?:مليار|مليون|ألف|الف|دولار|جنيه|ين|كم|كيلومتر|%|٪|ساعة|دقيقة)?', text)
    return [p.strip() for p in pats if any(c.isdigit() or c in '٠١٢٣٤٥٦٧٨٩' for c in p)][:8]


def quote_of(text):
    m = re.search(r'[«"]([^»"]{40,300})[»"]', text)
    return m.group(1).strip() if m else None


def image_of(html):
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if not m:
        return None
    return {'src': m.group(1), 'alt': '', 'credit': '', 'license': '', 'source_page': '',
            'generated': False, 'fallback': False}


def domain(url):
    m = re.match(r'https?://([^/]+)', url or '')
    return m.group(1).replace('www.', '') if m else ''


def evaluate(row, item):
    """بيرجّع (status, reason, record) — الرفض بيسمّي البوابة اللي وقّفت."""
    src = item.get('source_url')
    if not src:
        return 'rejected', 'مفيش source_url في الصف', None
    try:
        html = get(src)
    except Exception as exc:
        return 'rejected', 'المصدر مش بيتحمّل (%s)' % type(exc).__name__, None
    ps = paragraphs(html)
    text = ' '.join(ps)
    if len(text.split()) < 120:
        return 'rejected', 'متن المصدر قصير (%d كلمة) — مش كفاية للعمق' % len(text.split()), None
    # main, 2026-12-26 23:32 / 23:48: a quote is required only when a source actually carries one.
    # Rejecting the brief here is what pushed the writer to invent one, so a brief whose source has
    # no direct statement moves on and the piece says so in one line instead.
    q = quote_of(text)
    # main، ٣١/١٢ ٠٠:١١: `outlet_count` في الفيد بيعدّ النسخ المنقولة كأنها منافذ مستقلة.
    # العدّ بقى من النطاق القابل للتسجيل + مقارنة المتن، والمصدر اللي مش مقروء مايتعدّش مستقل.
    from source_independence import classify_live
    outs = item.get('outlets') or []
    _srcs = [{'outlet': o, 'url': o if '://' in str(o) else ''} for o in outs]
    _srcs.append({'outlet': domain(src), 'url': src})
    indep = classify_live(_srcs, title=item.get('title_ar') or '', max_sources=3)
    if indep['independent_sources'] < 2:
        return ('rejected',
                'مصدر مستقل واحد بس (%d مستقل · %d نسخة · %d مش مقروء) — بوابة المصدرين'
                % (indep['independent_sources'], indep['copies'], len(indep['unreadable'])), None)
    img = image_of(html)
    if not img or not img.get('src'):
        return 'rejected', 'مفيش صورة في المصدر — بوابة الصور', None
    rec = {
        'slug': slug_of(item),
        'field': item.get('field') or 'world',
        'published_at': item.get('published_at') or datetime.datetime.now().isoformat(),
        'langs': {'ar': {
            'title': item.get('title_ar') or '',
            'dek': '',
            'body': [],
            'numbers': [{'label': 'من المصدر', 'value': n} for n in numbers(text)[:6]],
            'quote': ({'text': q, 'speaker': '', 'outlet': outs[0] if outs else '', 'url': src}
                      if q else {}),
            'sources': [{'url': src, 'title': item.get('title_ar') or '', 'outlet': outs[0] if outs else domain(src)}],
            'angle': item.get('angle_ar') or '',
        }},
        'image': img,
        # ٣٠/١٢ ١٢:٣٠ (main): «الاقتباس اختياري». السجل بلا اقتباس حالة سليمة معلَّمة مش نقص:
        # `no_quote: true` هو الوسم اللي `gen.py` بيعرفه (سطر 4906)، والبوّابة بتحجب المخترع
        # وغير المتحقق بس. مقيس: ٢٨ صفحة من ٢١٥ منشورة مفيهاش بلوك اقتباس أصلًا.
        'no_quote': (not q),
        'independent_sources': indep['independent_sources'],
        'independent_domains': indep['domains'],
        'copies': indep['copies'],
        '_needs': (['body', 'dek', 'quote.speaker', 'مصدر تاني على نطاق مستقل'] if q else
                   ['body', 'dek', 'سطر: المصادر مفيهاش اقتباس مباشر من شخص مسمّى',
                    'مصدر تاني على نطاق مستقل']),
    }
    if q:
        return 'needs_writer', 'المادة الميكانيكية كاملة (مصدر · اقتباس · صورة · أرقام) — ناقص المتن والزاوية', rec
    return 'needs_writer', 'المصدر مفيهوش اقتباس مباشر — المتن لازم يقولها في سطر بدل ما يُخترع اقتباس', rec


def site_last_post(ttl_hours=6):
    """آخر بوست لكل موقع في السجل — من فيد بلوجر، بكاش ٦ ساعات.

    main، ٣٠/١٢ ١٢:٢٦: ٧ صفوف جاهزة كانت رايحة لمواقع مش بتنشر (واحد ٦٨ ساعة، واحد ٧٤،
    واتنين صفر بوستات). الصف الجاهز الموجّه لموقع آخر بيتحوّل للموقع لو آخر بوست هناك
    أقدم من ٢٤ ساعة أو مفيش بوستات خالص.
    «مش قادر أقيس» ≠ «مفيش بوستات»: فشل الجلب بيرجّع None للموقع ده، والتوجيه بيفضل زي ما هو
    ومكتوب في اللوج ليه.
    """
    cache_path = os.path.join(ROOT, 'data', 'site-last-post.json')
    now = datetime.datetime.now(datetime.timezone.utc)
    cache = {}
    try:
        cache = json.load(open(cache_path, encoding='utf-8')) or {}
    except Exception:
        cache = {}
    try:
        reg = json.load(open(os.path.join(ROOT, '..', 'publications_registry.json'),
                             encoding='utf-8')).get('blogs') or {}
    except Exception:
        reg = {}
    feeds = {}
    for _k, v in reg.items():
        url = (v.get('url') or '').rstrip('/')
        if not url:
            continue
        slug = re.sub(r'^https?://', '', url).split('.')[0]
        feeds[slug] = v.get('feed') or (url + '/feeds/posts/default?alt=json&max-results=1')
    out = {}
    for slug, feed in feeds.items():
        c = cache.get(slug) or {}
        at = c.get('at') or ''
        fresh = False
        if at:
            try:
                fresh = (now - datetime.datetime.fromisoformat(at)).total_seconds() < ttl_hours * 3600
            except Exception:
                fresh = False
        if fresh and 'last_post' in c:
            out[slug] = c['last_post']
            continue
        try:
            d = json.loads(get(feed))
            ent = (d.get('feed', {}).get('entry') or [])
            if not ent:
                out[slug] = ''
                cache[slug] = {'last_post': '', 'at': now.isoformat(timespec='seconds')}
                continue
            pub = ent[0]['published']['$t']
            out[slug] = pub
            cache[slug] = {'last_post': pub, 'at': now.isoformat(timespec='seconds')}
        except Exception:
            out[slug] = None   # مش قادر أقيس — مش «مفيش بوستات»
    try:
        json.dump(cache, open(cache_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except OSError:
        pass
    return out


def _age_hours(iso):
    if not iso:
        return None
    try:
        dt = datetime.datetime.fromisoformat(iso.replace('Z', '+00:00'))
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 3600.0


# ٣٠/١٢ ١٢:٣١ (main): الـslug البايظ مش حالة نادرة — أي عنوان عربي بيرجّع شرطات متكررة
# (`harry-potter-----------hbo`)، والـslug بيدخل الرابط والفهرسة. الترتيب: slug الفيد لو لاتيني
# مفهوم → ترانسليتريشن للعنوان العربي → رقم ثابت من العنوان. مفيش شرطات متكررة في أي مسار.
_AR2LAT = {
    'ا': 'a', 'أ': 'a', 'إ': 'e', 'آ': 'aa', 'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j',
    'ح': 'h', 'خ': 'kh', 'د': 'd', 'ذ': 'dh', 'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh',
    'ص': 's', 'ض': 'd', 'ط': 't', 'ظ': 'z', 'ع': 'a', 'غ': 'gh', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n', 'ه': 'h', 'و': 'w', 'ي': 'y', 'ى': 'a',
    'ة': 'a', 'ء': '', 'ئ': 'e', 'ؤ': 'o', 'ـ': '',
}


def translit(text):
    """العربي → لاتيني مقروء، والباقي بيتشال."""
    out = []
    for ch in (text or ''):
        if ch in _AR2LAT:
            out.append(_AR2LAT[ch])
        elif re.match(r'[A-Za-z0-9]', ch):
            out.append(ch)
        else:
            out.append(' ')
    return re.sub(r'\s+', ' ', ''.join(out)).strip()


def slug_of(item):
    """slug لاتيني مفهوم أو رقم ثابت — مش شرطات."""
    import hashlib
    raw = (item.get('slug') or '').strip()
    # slug الفيد بيتقبل بس لو نظيف: مجموعات حروف/أرقام مفصولة بشرطة واحدة، بلا `--`،
    # وبلا شرطة في الطرف. `harry-potter-----------hbo` كان بيعدّي قبل كده لأنه كله [a-z0-9-].
    if re.match(r'^[a-z0-9]+(-[a-z0-9]+)+$', raw) and len(raw) >= 4:
        return raw[:60]
    def _mk(t):
        c = translit(t or '')
        return re.sub(r'[^a-z0-9]+', '-', c.lower()).strip('-')[:60].strip('-')
    # الـslug المكسور (`--`) بيتحوّل لفراغ في الترانسليتريشن، فبنكمّل بالعنوان مش بالهاش.
    cand = _mk(raw) or _mk(item.get('title_ar')) or _mk(item.get('title'))
    if len(cand) >= 6 and not re.search(r'-{2,}', cand):
        return cand
    seed = (item.get('topic_id') or item.get('title_ar') or item.get('title') or '')
    return 'news-' + hashlib.sha1(seed.encode('utf-8')).hexdigest()[:10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--feed', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--limit', type=int, default=5)
    args = ap.parse_args()

    feed = json.load(open(args.feed, encoding='utf-8'))
    items = {i.get('topic_id'): i for i in (feed.get('items') or [])}
    # main, 2026-12-29 17:52: the writer read shortlist[:5] and nothing else. A row the publisher
    # routed to the site reached it only by accident - on the 15:10:12Z feed one of the seven ready
    # rows was in the shortlist, and the site was taking rows whose standing was not ok. The site's own
    # ready rows (route_to the site, publishable, standing ok, source loaded) now come first, then the
    # shortlist as before. The cap stays five and no gate below is touched: a row that fails a gate is
    # still rejected with its reason.
    def _ready(it):
        return (it.get('publishable') is True
                and (it.get('standing') or {}).get('ok') is True
                and (it.get('source_verdict') or '') == 'loaded')
    # ٣٠/١٢ ١٢:٢٦ (main): صف جاهز موجّه لموقع مش بينشر (آخر بوست > ٢٤ ساعة أو مفيش بوستات)
    # بيتحوّل للموقع، والتوجيه الأصلي وسببه بيتكتبوا على الصف.
    _last = site_last_post()
    _diverted = []

    def _divert(it):
        tgt = it.get('route_to') or ''
        if not tgt or tgt == 'ala-ras-kol-daqiqa':
            return False
        if not _ready(it):
            return False
        if tgt not in _last:
            # ٣٠/١٢ ١٤:٠٧ (main): موقع مش في سجل المواقع عندنا = زي الموقع اللي مش بينشر.
            # القصة جاهزة والصف موجّه لمكان مش متسجّل (arabeytak مثلاً)، فبيتحوّل للموقع.
            it['routed_from'] = tgt
            it['route_reason'] = 'no_site_record'
            _diverted.append(it)
            return True
        last = _last.get(tgt)
        if last is None:
            return False            # متسجّل ومش قادر أقيس — التوجيه بيفضل زي ما هو
        age = _age_hours(last)
        if last == '' or (age is not None and age > 24):
            it['routed_from'] = tgt
            it['route_reason'] = ('no_posts' if last == ''
                                  else 'last_post_%.1fh' % age)
            _diverted.append(it)
            return True
        return False

    _front = [it for it in (feed.get('items') or [])
              if ((it.get('route_to') or '') == 'ala-ras-kol-daqiqa' or _divert(it)) and _ready(it)]
    _ours_ready = sum(1 for it in (feed.get('items') or [])
                      if (it.get('route_to') or '') == 'ala-ras-kol-daqiqa' and _ready(it))
    print('from_brief: متاح للموقع قبل التحويل %d · اتحوّل %d · بعد التحويل %d'
          % (_ours_ready, len(_diverted), len(_front)))
    for _it in _diverted:
        print('  ↪ تحويل: %-40s من %-24s (%s)'
              % ((_it.get('title_ar') or '')[:40], _it['routed_from'], _it['route_reason']))
    _front_ids = {it.get('topic_id') for it in _front}
    rows = (_front + [r for r in (feed.get('shortlist') or []) if r.get('topic_id') not in _front_ids]
            )[:args.limit]
    print('from_brief: %d صف موّجه للموقع وجاهز، %d في الشورت ليست، الاختيار %d'
          % (len(_front), len(feed.get('shortlist') or []), len(rows)))
    out, counts = [], {'in': len(rows), 'needs_writer': 0, 'rejected': 0, 'written': 0}
    for row in rows:
        item = items.get(row.get('topic_id'), {})
        status, reason, rec = evaluate(row, item)
        counts[status] = counts.get(status, 0) + 1
        if status == 'needs_writer' and args.write and rec and rec['slug']:
            path = os.path.join(ROOT, 'editorial', rec['slug'] + '.json')
            if not os.path.exists(path):
                json.dump(rec, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                counts['written'] += 1
        out.append({'topic_id': row.get('topic_id'), 'title': (row.get('title_ar') or '')[:60],
                    'age_h': row.get('story_age_hours'), 'status': status, 'reason': reason})
        print('%-14s %-58s %s' % (status, (row.get('title_ar') or '')[:58], reason))
    print('\nدخل: %(in)d · محتاج كاتب: %(needs_writer)d · مرفوض: %(rejected)d · اتكتب: %(written)d' % counts)
    json.dump({'counts': counts, 'rows': out}, open(os.path.join(ROOT, 'data', 'brief-intake.json'), 'w',
                                                    encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
