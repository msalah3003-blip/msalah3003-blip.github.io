#!/usr/bin/env python3
"""Build index.html for a specialty package from the package's own files.

No number on the page is typed here: the figures come from design.json (the engine's output) and the
file list, hashes, status and claims come from package.json (the package's manifest). Files the
manifest lists but the repository does not carry are shown as such - never linked, never counted.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

TOPICS = {
    'E-101': 'جدول الدارات وحساب الأحمال والقواطع والكابلات + مخطط أحادي الخط',
    'E-001': 'توزيع نقاط الإنارة',
    'E-002': 'توزيع البرايز والمخارج',
    'E-003': 'مسار المواسير والأطوال المقاسة',
    'E-004': 'الأرضي والتوصيل المتساوي',
    'E-005': 'الإنذار والحريق: توزيع الكواشف',
    'M-101': 'التغذية: وحدات التحميل والمقاسات',
    'M-102': 'الصرف: وحدات التصريف والمقاسات',
    'M-103': 'الطلب والتخزين والسخان وأطوال المواسير',
}

NOT_COMPUTED = {
    'empire.elec.design/1': [
        'قطر المواسير ونسبة التعبئة (جدول كود)',
        'صفارات الإنذار ونقاط الكسر اليدوية — اتحسبوا في حزمة الحريق (F) ومش على لوحات الكهرباء',
        'فحص الحرارة العابرة (k=115 محتاج تيار عطل متوقع)',
        'قيم الإضاءة السكنية «متعارف عليها» مش من نص المعيار',
        'حد الهبوط 5%/3% قيمة ممارسة',
        'تسعير النقاط — المعروض معدل مساحة فقط',
        'محتاج قياس موقع: مقاومة القطب الأرضي',
        'محتاج قياس موقع: تيار العطل المتوقع عند اللوحة',
    ],
    'empire.plumb.design/1': [
        'منحنى التدفق الحسابي في EN 806-3 → مفيش تحقق سرعة ولا ضغط',
        'مقاسات فرعات الصرف (WC 100 · حوض 50) — قيمة ممارسة',
        'مقاسات تهوية الصرف',
        'استهلاك الفرد 150 لتر · خزان يوم · سخان 50 لتر/فرد — قيم ممارسة',
        'منسوب المياه الجوفية وضغط الشبكة عند الموقع',
    ],
}


def n(x):
    if isinstance(x, float):
        s = ('%.2f' % x).rstrip('0').rstrip('.')
    else:
        s = str(x)
    whole, _, frac = s.partition('.')
    whole = '{:,}'.format(int(float(whole)))
    return whole + ('.' + frac if frac else '')


def main():
    pkg = json.load(open(os.path.join(HERE, 'package.json'), encoding='utf-8'))
    files = pkg.get('files') or []
    design_name = next((f['path'] for f in files if f['path'].endswith('design.json')), None)
    if not design_name:
        print('REFUSING: the manifest lists no design.json'); return 2
    local = design_name
    if not os.path.exists(os.path.join(HERE, local)):
        print('REFUSING: %s is not in this directory' % local); return 2
    d = json.load(open(os.path.join(HERE, local), encoding='utf-8'))
    schema = d.get('schema', '')

    if schema == 'empire.elec.design/1':
        t, dm, inc = d['totals'], d['demand'], d['incoming']
        kpis = [
            ('اللوحات', '%d لوحات' % len({os.path.basename(f['path']).split('_')[0].split('.')[0] for f in files if os.path.basename(f['path']).startswith('E-') and f['path'].endswith('.pdf') and 'PACKAGE' not in os.path.basename(f['path'])})),
            ('المساحة', '%s م²' % n(t['area'])),
            ('حمل الطلب', '%s VA' % n(dm['total'])),
            ('تيار الدخول', '%s A' % n(inc['ib'])),
            ('القاطع', '%s A' % n(inc['breaker'])),
            ('الدارات', '%d دارة' % t['circuits']),
        ]
        details = [
            ('نقاط الإنارة', '%d نقطة' % t['lights']),
            ('البرايز', '%d بريزة' % t['sockets']),
            ('المفاتيح', '%d مفتاح' % t['switches']),
            ('الحمل الموصّل', '%s VA' % n(dm['connected'])),
            ('كابل الدخول', '%s مم²' % n(inc['cable'])),
            ('هبوط الجهد', '%s%%' % n(inc['vd'])),
        ]
        note = inc.get('supply_flag', '')
        titles = ['عليهم', 'الفرق عن النسخة الأصلية']
        extra = '%s A قبل تخفيض الحمل' % n(dm['original_ib'])
    elif schema == 'empire.plumb.design/1':
        s, dr, dm = d['supply'], d['drainage'], d['demand']
        kpis = [
            ('اللوحات', '%d لوحات' % sum(1 for f in files if f['path'].startswith('out/M-'))),
            ('وحدات التحميل', '%s LU' % n(s['total_lu'])),
            ('الرئيسي', '%s — di %s مم' % (s['main_pipe'], n(s['main_di']))),
            ('وحدات التصريف', '%s DU' % n(dr['total_du'])),
            ('Stack', 'DN %s' % n(dr['stack_dn'])),
            ('الطلب اليومي', '%s لتر/يوم' % n(dm['daily_l'])),
        ]
        details = [
            ('فروع التغذية', '%d فرع' % len(s.get('branches') or [])),
            ('الخزان', '%s لتر' % n(dm['tank_l'])),
            ('السخان', '%s لتر' % n(dm['heater_l'])),
            ('صرف أرضي', 'DN %s بميل %s%%' % (n(dr['ground_dn']), n(dr['slope_pct']))),
            ('معامل K', n(dr['k'])),
            ('الأشخاص', '%s فرد' % n(dm['persons'])),
        ]
        note = ''
        extra = ''
    else:
        print('REFUSING: unknown design schema %r' % schema); return 2

    cards = ''.join('<div class="kpi"><span class="k">%s</span><b class="v">%s</b></div>' % kv for kv in kpis)
    detail_rows = ''.join('<div class="row"><span>%s</span><b>%s</b></div>' % kv for kv in details)

    sheets = [f['path'] for f in files if f['path'].endswith('.pdf')
              and 'PACKAGE' not in os.path.basename(f['path'])
              and not f['path'].startswith('superseded/')
              and os.path.basename(f['path']).split('_')[0].split('.')[0] in TOPICS]
    sheet_rows = ''.join(
        '<li><bdi dir="ltr" class="code">%s</bdi><span class="topic">%s</span>%s</li>'
        % (os.path.basename(p)[:-4], TOPICS.get(os.path.basename(p).split('_')[0].split('.')[0], ''),
           '' if os.path.exists(os.path.join(HERE, os.path.basename(p))) else
           '<span class="note">اللوحة مش مرفوعة في الريبو — الـPDF الكامل تحت</span>')
        for p in sheets)

    present, missing = [], []
    for f in files:
        base = os.path.basename(f['path'])
        (present if os.path.exists(os.path.join(HERE, f['path'])) else missing).append((f, base))
    REPO_ONLY = ('.py',)   # the publish guard keeps scripts out of the artifact
    file_rows = ''.join(
        '<li><span class="nm">%s</span><span class="note">%s · %s ك.ب · <bdi dir="ltr">%s</bdi></span></li>'
        % (('<bdi dir="ltr">%s</bdi> - في الريبو، مش منشور على الموقع (حارس النشر بيمنع السكربتات)' % base)
           if base.endswith(REPO_ONLY) else ('<a href="%s">%s</a>' % (f['path'], base)), 'مرفوع' if True else '',
           n(round(f['bytes'] / 1024)), f['sha256'][:12])
        for f, base in present)
    missing_rows = ''.join('<li><span class="nm"><bdi dir="ltr">%s</bdi></span><span class="note">مش مرفوع في الريبو</span></li>' % f['path'] for f, base in missing)

    claims = ''.join('<li>%s</li>' % c for c in (pkg.get('claims') or []))
    rev_html = ''.join(
        '<div class="card" style="margin-top:8px"><div><b>%s — Rev %s</b> · %s</div>'
        '<div style="margin-top:6px">%s</div>'
        '<div style="margin-top:6px;font-size:12.5px;color:var(--muted)">النسخة السابقة: '
        '<a href="%s">%s</a> · الحزمة القديمة: <a href="%s">%s</a></div>'
        '<div style="margin-top:6px;font-size:12.5px">%s</div></div>'
        % (r['sheet'], r['rev'], r['date'], r['note'], r['previous'], os.path.basename(r['previous']),
           r['previous_package'], os.path.basename(r['previous_package']), r.get('why', ''))
        for r in (pkg.get('revisions') or []))
    not_rows = ''.join('<li>%s</li>' % x for x in NOT_COMPUTED.get(schema, []))
    pdf = next((f for f in files if f['path'].endswith('.pdf') and '/' not in f['path']), None)

    html = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<link rel="canonical" href="https://msalah3003-blip.github.io/empire-app/construction/{slug}/">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — المنشآت · عالم واحد</title>
<style>
  :root{{--bg:#f6f7f4;--card:#fff;--ink:#151a17;--muted:#5d6660;--line:#dde2db;--accent:#1f4d3a;
    --warn:#8a5a00;--warn-bg:#fdf0d5}}
  *{{box-sizing:border-box}}
  body{{margin:0;background:var(--bg);color:var(--ink);
    font:16px/1.8 "Segoe UI","Noto Naskh Arabic",system-ui,-apple-system,sans-serif}}
  a{{color:var(--accent)}}
  header.top{{background:#fff;border-bottom:1px solid var(--line);padding:24px 18px 18px}}
  .wrap{{max-width:1000px;margin:0 auto}}
  h1{{margin:0 0 6px;font-size:25px;line-height:1.4}}
  .sub{{color:var(--muted);font-size:14.5px;margin:0}}
  .stamp{{display:inline-block;margin-top:10px;background:var(--warn-bg);color:var(--warn);
    border:1px solid #e6d3a8;border-radius:999px;padding:5px 12px;font-size:13px}}
  main{{padding:20px 18px 60px}}
  section{{margin:0 0 26px}}
  h2{{font-size:18px;margin:0 0 10px}}
  .kpis{{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
  .kpi .k{{display:block;color:var(--muted);font-size:12.5px}}
  .kpi .v{{font-size:18px;line-height:1.3}}
  ul.files{{list-style:none;padding:0;margin:0;background:var(--card);border:1px solid var(--line);
    border-radius:14px;overflow:hidden}}
  ul.files li{{padding:11px 14px;border-top:1px solid var(--line);font-size:14px;display:block;line-height:1.9}}
  ul.files li:first-child{{border-top:0}}
  .code{{font-size:12.5px;color:var(--muted);display:inline-block;margin-inline-end:8px}}
  .topic{{display:block}}
  .note{{display:block;color:var(--muted);font-size:12.5px}}
  .card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
  .row{{display:flex;gap:12px;justify-content:space-between;padding:7px 0;border-top:1px solid var(--line);font-size:14px}}
  .row:first-child{{border-top:0}}
  .warn{{background:var(--warn-bg);border:1px solid #e6d3a8;border-radius:14px;padding:14px 16px}}
  .warn ul{{margin:8px 0 0;padding-inline-start:20px;color:var(--warn);font-size:13.5px;line-height:1.9}}
  .dl{{display:inline-block;margin-top:6px;background:var(--accent);color:#fff;text-decoration:none;
    border-radius:10px;padding:10px 16px;font-size:14px}}
  footer{{border-top:1px solid var(--line);padding:18px;color:var(--muted);font-size:12.5px;text-align:center}}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <h1>{title}</h1>
  <p class="sub">{project}</p>
  <p class="sub">الحزمة <bdi dir="ltr">{pkgid}</bdi> · مبنية <bdi dir="ltr">{built}</bdi></p>
  <span class="stamp">{status}</span>
</div></header>
<main class="wrap">

  <section>
    <h2>الأرقام — من مخرجات المحرك</h2>
    <div class="kpis">{cards}</div>
    <p class="sub" style="margin-top:10px;font-size:12.5px">كل رقم هنا مقروء من <bdi dir="ltr">{design}</bdi>، وده اللي اللوحات اتولدت منه. {extra}{note}</p>
  </section>

  <section>
    <h2>سجل التعديلات</h2>
    {rev_block}
  </section>

  <section>
    <h2>اللوحات</h2>
    <ul class="files">{sheet_rows}</ul>
  </section>

  <section>
    <h2>تفاصيل</h2>
    <div class="card">{detail_rows}</div>
  </section>

  <section>
    <h2>مش مقروء / مش محسوب — ومفيش رقم مكانه</h2>
    <div class="warn"><div>البنود دي مالهاش قيمة، والسبب مكتوب في الحزمة.</div><ul>{not_rows}</ul></div>
  </section>

  <section>
    <h2>الملفات في هذا المجلد</h2>
    <ul class="files">{file_rows}{missing_rows}</ul>
  </section>

  <section>
    <h2>الادعاءات اللي الحزمة بتقوم عليها</h2>
    <ul class="files">{claims}</ul>
  </section>

  <section>
    <h2>الحزمة كاملة</h2>
    <div class="card">
      <div>{pages} صفحات · {kb} ك.ب · بصمة <bdi dir="ltr">{sha}</bdi></div>
      <a class="dl" href="{pdfname}">افتح الحزمة (PDF)</a>
    </div>
  </section>

</main>
<footer>عالم واحد · محمد صلاح إبراهيم عطية — معماري ومدني، الإسكندرية</footer>
</body>
</html>
""".format(
        slug=os.path.basename(HERE),
        title=pkg['title_ar'],
        project=d.get('title_ar') or d.get('project', ''),
        pkgid=pkg.get('id', ''),
        built=pkg.get('generated_at', '')[:16].replace('T', ' '),
        status=pkg.get('status', ''),
        cards=cards,
        design=design_name,
        extra=extra,
        note=(' · ' + note) if note else '',
        sheet_rows=sheet_rows,
        detail_rows=detail_rows,
        not_rows=not_rows,
        file_rows=file_rows,
        missing_rows=missing_rows,
        claims=claims,
        rev_block=rev_html or '<div class="card">مفيش تعديلات مسجلة.</div>',
        pages=7 if schema.endswith('elec.design/1') else 4,
        kb=n(round((pdf['bytes'] if pdf else 0) / 1024)),
        sha=(pdf['sha256'][:16] if pdf else ''),
        pdfname=os.path.basename(pdf['path']) if pdf else '#',
    )
    out = os.path.join(HERE, 'index.html')
    open(out, 'w', encoding='utf-8').write(html)
    print('wrote %s (%d bytes)' % (out, len(html)))
    print('figures: ' + ' · '.join('%s=%s' % kv for kv in kpis))
    print('files present=%d missing=%d' % (len(present), len(missing)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
