import io, json, os, re, sys

root = sys.argv[1]
pat = re.compile(r'youtube\.com/(@[A-Za-z0-9_.\-]+|channel/UC[A-Za-z0-9_-]+)\?sub_confirmation=1')

# 1) خريطة الهاندل -> صفحة /go/sub/ الموجودة
slug_by_handle = {}
gosub_dir = os.path.join(root, 'go', 'sub')
if os.path.isdir(gosub_dir):
    for slug in sorted(os.listdir(gosub_dir)):
        p = os.path.join(gosub_dir, slug, 'index.html')
        if not os.path.isfile(p):
            continue
        body = io.open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'youtube\.com/(@[A-Za-z0-9_.\-]+|channel/UC[A-Za-z0-9_-]+)', body)
        if m:
            slug_by_handle[m.group(1).lower()] = slug

# 2) كل ملف HTML فيه لينك اشتراك مباشر
files = []
total = 0
for dirpath, dirnames, filenames in os.walk(root):
    if '/.git' in dirpath:
        continue
    for fn in filenames:
        if not fn.endswith('.html'):
            continue
        p = os.path.join(dirpath, fn)
        rel = os.path.relpath(p, root)
        try:
            body = io.open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        hits = pat.findall(body)
        if not hits:
            continue
        total += len(hits)
        rows = {}
        for h in hits:
            slug = slug_by_handle.get(h.lower())
            key = (h, slug)
            rows[key] = rows.get(key, 0) + 1
        files.append({
            'file': rel,
            'links': len(hits),
            'targets': [{'handle': h, 'gosub': ('/go/sub/%s/' % s) if s else None, 'count': c}
                        for (h, s), c in sorted(rows.items())],
        })

files.sort(key=lambda r: -r['links'])
covered = sum(t['count'] for f in files for t in f['targets'] if t['gosub'])
missing_handles = sorted({t['handle'] for f in files for t in f['targets'] if not t['gosub']})

out = {
    'schema': 'audience/sub-link-targets/1',
    'date': sys.argv[2] if len(sys.argv) > 2 else '',
    'source': 'كل ملفات *.html في ريبو msalah3003-blip.github.io على main',
    'note': 'gosub = صفحة /go/sub/ موجودة بالفعل للهاندل ده؛ null = محتاجة صفحة جديدة قبل التحويل',
    'totals': {
        'files': len(files),
        'links': total,
        'links_with_existing_gosub_page': covered,
        'links_needing_new_page': total - covered,
        'handles_without_page': missing_handles,
        'gosub_pages': len(slug_by_handle),
    },
    'files': files,
}
print(json.dumps(out, ensure_ascii=False, indent=1))
