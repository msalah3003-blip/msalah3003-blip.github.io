import re, html, json, glob

def txt(s):
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).strip()

pages = {}
for f in sorted(glob.glob('*.html')):
    raw = open(f, encoding='utf-8').read()
    if 'http-equiv="refresh"' in raw:
        continue
    d = {'file': f}
    m = re.search(r'<title>(.*?)</title>', raw, re.S)
    d['title'] = txt(m.group(1)) if m else ''
    m = re.search(r'<meta name="description" content="([^"]*)"', raw)
    d['desc'] = html.unescape(m.group(1)) if m else ''
    m = re.search(r'<h1>(.*?)</h1>', raw, re.S)
    d['h1'] = txt(m.group(1)) if m else ''
    m = re.search(r'<p class="ans">(.*?)</p>', raw, re.S)
    d['ans'] = txt(m.group(1)) if m else ''
    rows = []
    mt = re.search(r'<table>(.*?)</table>', raw, re.S)
    if mt:
        for tr in re.findall(r'<tr>(.*?)</tr>', mt.group(1), re.S):
            cells = [txt(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S)]
            if cells:
                rows.append(cells)
    d['table'] = rows
    parts = re.split(r'<h2[^>]*>(.*?)</h2>', raw, flags=re.S)
    secs = []
    for i in range(1, len(parts), 2):
        head = txt(parts[i])
        chunk = parts[i + 1]
        chunk = re.split(r'<div class="ad|<footer', chunk)[0]
        ps = re.findall(r'<p[^>]*>(.*?)</p>', chunk, re.S)
        faq = []
        if 'أسئلة' in head:
            qs = re.findall(r'<p class="q">(.*?)</p>\s*<p>(.*?)</p>', chunk, re.S)
            faq = [(txt(a), txt(b)) for a, b in qs]
        secs.append({'h': head, 'ps': [txt(p) for p in ps if txt(p)], 'faq': faq})
    d['sections'] = secs
    m = re.search(r'<img src="([^"]+)" alt="([^"]*)"', raw)
    d['img'] = m.group(1) if m else ''
    m = re.search(r'<span class="credit">([^<]*)</span>', raw)
    d['credit'] = m.group(1) if m else ''
    m = re.search(r'<link rel="canonical" href="([^"]+)"', raw)
    d['canonical'] = m.group(1) if m else ''
    d['yt'] = re.findall(r'https://www\.youtube\.com/watch\?v=([\w-]+)', raw)
    pages[f] = d

json.dump(pages, open('content.json', 'w'), ensure_ascii=False, indent=1)
for f, d in pages.items():
    print('##', f, '|', d['h1'], '|', [(s['h'], len(s['ps']), len(s['faq'])) for s in d['sections']], '| rows', len(d['table']))
