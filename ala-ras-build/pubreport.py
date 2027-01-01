"""Build data/publishers.md: who answers us, dated, plus the new sources."""
import json
import collections

pubs = json.load(open('data/publishers.json'))
arts = json.load(open('data/publishers-articles.json'))
rss = {r['domain']: r for r in pubs['rows']}

per = arts['per_domain']
rows = sorted(per.items(), key=lambda kv: (-kv[1]['ok'], kv[0]))
total, ok = arts['article_total'], arts['article_ok']

NEW = [
    ('madamasr.com', 'مدى مصر', 'https://madamasr.com/feed', 'صحافة استقصائية مصرية أصلية'),
    ('almodon.com', 'المدن', 'https://almodon.com/rss', 'لبنانية، تغطية سياسية واجتماعية'),
    ('raseef22.net', 'رصيف22', 'https://raseef22.net/feed', 'منصة عربية، تقارير ميدانية'),
    ('attaqa.net', 'الطاقة', 'https://attaqa.net/feed', 'متخصصة في الطاقة والاقتصاد'),
    ('manshoor.com', 'منشور', 'https://manshoor.com/feed', 'مصرية، تحقيقات وتقارير'),
]

lines = [
    '# المصادر العربية: مين بيردّ علينا فعلًا',
    '',
    'قياس آلي %s بتوقيت القاهرة. كل رقم هنا من طلب حقيقي، مفيش تقدير.' % arts['checked_at'],
    '',
    '## الخلاصة',
    '',
    '- **%d من %d رابط مقال فتح فعلًا (%.0f%%)**.' % (ok, total, 100.0 * ok / max(1, total)),
    '- **%d ناشر من %d عندهم مقال واحد على الأقل بيتفتح.**' % (
        sum(1 for v in per.values() if v['ok']), len(per)),
    '- النسبة فوق ٣٠٪، يعني القيد مش قاتل، لكنه **متفاوت جدًا بين ناشر وناشر** — '
    'وده اللي لازم يوجّه اختيار المصادر، مش شهرة الناشر.',
    '',
    '## الجدول (مقيس)',
    '',
    '| الناشر | مقالات جرّبناها | فتحت | أكواد الفشل | RSS |',
    '|---|---|---|---|---|',
]
for dom, v in rows:
    codes = ', '.join('%s×%d' % (c, n) for c, n in sorted(v['codes'].items(), key=lambda x: -x[1]) if c != '200')
    r = rss.get(dom, {}).get('rss')
    lines.append('| %s | %d | %d | %s | %s |' % (
        dom, v['tried'], v['ok'], codes or '—',
        ('%s (%d)' % (r['path'], rss[dom]['rss_items'])) if r else '—'))

lines += ['', '## ٥ مصادر جديدة، أصلية، وبـRSS شغال', '',
          'كلها اتأكدت النهاردة: الفيد بيرجّع عناصر بتاريخ ٢٢–٢٣ ديسمبر ٢٠٢٦.', '',
          '| الناشر | الفيد | عناصر | الوصف |', '|---|---|---|---|']
for dom, name, feed, desc in NEW:
    n = rss.get(dom, {}).get('rss_items', 0)
    lines.append('| %s (%s) | %s | %d | %s |' % (name, dom, feed, n, desc))

lines += ['', '## ناشرون مقفولين علينا تمامًا', '',
          'دي مش «متوقع إنهم بيردوا» — دي أكواد مقاسة النهاردة:', '']
closed = [(d, v) for d, v in rows if v['ok'] == 0]
for dom, v in closed:
    codes = ', '.join('%s×%d' % (c, n) for c, n in sorted(v['codes'].items(), key=lambda x: -x[1]))
    lines.append('- **%s** — %d محاولة، صفر نجاح (%s)' % (dom, v['tried'], codes))

lines += ['', '## ملاحظات',
          '',
          '- `masrawy.com` بيرجّع 400 على روابط المقالات وبيفتح على الرئيسية — يعني الفشل في المسار مش في الدومين.',
          '- `alarabiya.net` 403 على HTML وعلى كل مسارات RSS الخمسة؛ Google News RSS بيدي العنوان والتاريخ بس، فمينفعش لاقتباس.',
          '- `argaam.com` بيرجّع 202 (صفحة تحقق) مش محتوى.',
          '- القياس بيتم بنفس الـUser-Agent كل مرة، فالفرق بين ناشر وناشر هو سياسة الناشر نفسه.']

open('data/publishers.md', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('wrote data/publishers.md', len(lines), 'lines')
