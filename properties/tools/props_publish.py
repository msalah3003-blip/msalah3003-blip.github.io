import json, re, html, os, sys, urllib.request

EN = {
 'ala-ras-kol-daqiqa': 'Every story that matters on one page: the event in Arabic, its sources, a quote from the publisher, and background with our own angle. Publishing is automated behind a quality gate.',
 'fb-groups': 'Posts ready to copy into Facebook groups: 12 posts, four groups, updated weekly.',
 'fiqh-bebasata': 'Real fiqh questions, each with the schools positions and their own evidence, with no preference and no fatwa.',
 'qasas-al-anbiya': 'The prophets stories as they come in the Quran and authentic hadith: every hadith with its book and number, every verse with its sura.',
 'petro': 'An oil and gas guide in Arabic and English, with sourced numbers.',
 'sallaha-codes': 'An index of home appliance fault codes: brand, model and code, with the explanation and how to check.',
 'ci': 'Two pages on the difference between what shows inside the app and what shows after it is closed.',
}
KIND = {'ala-ras-kol-daqiqa': 'site', 'fb-groups': 'site', 'fiqh-bebasata': 'site', 'qasas-al-anbiya': 'site',
        'petro': 'video', 'sallaha-codes': 'video', 'ci': 'video'}
VID = 'video \u00b7 \u0627\u0644\u0639\u0631\u0628\u064a\u0629'

PJ = 'empire-app/tools/properties.json'
GP = 'properties/tools/build_properties.py'

# 1) الصفوف الناقصة: الاسم والوصف العربي من الصفحة المخدومة نفسها
u = 'https://msalah3003-blip.github.io/properties/'
s = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode('utf-8')
found = {}
for c in re.findall(r'<article class="pcard">.*?</article>', s, re.S):
    a = re.search(r'<h3><a href="([^"]+)"', c)
    n = re.search(r'<bdi dir="ltr">(.*?)</bdi>', c)
    j = re.search(r'<p class="subj">(.*?)</p>', c, re.S)
    if not a or not j:
        continue
    url = a.group(1)
    m = re.match(r'https://msalah3003-blip\.github\.io/([^/"]+)/?$', url)
    slug = m.group(1) if m else ('ci' if '/ci/point22' in url else None)
    if slug in EN:
        found[slug] = (html.unescape(re.sub('<[^>]+>', '', n.group(1))).strip() if n else slug,
                       url, html.unescape(re.sub('<[^>]+>', '', j.group(1))).strip())
print('served cards found for %d of %d slugs' % (len(found), len(EN)))

d = json.load(open(PJ, encoding='utf-8'))
rows = d['properties']
have = {r.get('slug') for r in rows}
added = 0
for slug in EN:
    if slug in have or slug not in found:
        continue
    name, url, ar = found[slug]
    rows.append({'slug': slug, 'name': name, 'url': url, 'kind': KIND[slug],
                 'language': VID if KIND[slug] == 'video' else '\u0627\u0644\u0639\u0631\u0628\u064a\u0629',
                 'lang_code': 'ar', 'subject': EN[slug], 'not_for': '', 'match_terms': [],
                 'fields': [], 'fields_source': 'manual',
                 'fields_basis': 'the page itself', 'subject_ar': ar})
    added += 1
print('properties.json: %d rows, added %d' % (len(rows), added))

fixed = 0
for r in rows:
    t = r.get('subject_ar') or ''
    if '<!--count:pages-->' in t:
        r['subject_ar'] = t.replace('<!--count:pages-->', '').replace('<!--/count:pages-->', '')
        fixed += 1
json.dump(d, open(PJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('properties.json: placeholder tags removed from %d row(s)' % fixed)

# 2) المولّد: الصفوف من الملف، والمواضيع من الفيد بالـslug
g = open(GP, encoding='utf-8').read()
if 'properties.json' in g:
    print('generator: already reads properties.json')
else:
    old = "d = json.load(open(FEED, encoding='utf-8'))\nrows = d['properties']['rows']"
    new = ("d = json.load(open(FEED, encoding='utf-8'))\n"
           "_PJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'empire-app', 'tools', 'properties.json')\n"
           "_rows = json.load(open(_PJ, encoding='utf-8'))['properties']\n"
           "try:\n    _feed = {r.get('slug'): r for r in d['properties']['rows']}\nexcept KeyError:\n    _feed = {}\n"
           "rows = []\nfor _r in _rows:\n    _r = dict(_r)\n    _f = _feed.get(_r.get('slug')) or {}\n"
           "    _r['topics'] = _f.get('topics') or []\n    _r['topic_count'] = _f.get('topic_count')\n    rows.append(_r)")
    if old not in g:
        print('::error::generator rows anchor not found')
        sys.exit(1)
    g = g.replace(old, new, 1)
    g = g.replace("note_props = d['properties'].get('note', '')", "note_props = (d.get('properties') or {}).get('note', '')", 1)
    o = "    subj = ltr(DESC_AR.get(r.get('slug')) or DESC_AR_URL.get((r.get('url') or '').rstrip('/')) or r.get('subject') or '') or '\u0644\u0645 \u064a\u064f\u0643\u062a\u0628 \u0648\u0635\u0641 \u0628\u0639\u062f'"
    n2 = "    subj = ltr(r.get('subject_ar') or DESC_AR.get(r.get('slug')) or DESC_AR_URL.get((r.get('url') or '').rstrip('/')) or r.get('subject') or '') or '\u0644\u0645 \u064a\u064f\u0643\u062a\u0628 \u0648\u0635\u0641 \u0628\u0639\u062f'"
    if o in g:
        g = g.replace(o, n2, 1)
    open(GP, 'w', encoding='utf-8').write(g)
    print('generator: rows from properties.json, subject_ar first')
