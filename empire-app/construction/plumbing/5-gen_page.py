#!/usr/bin/env python3
"""Build plumbing/index.html from package.json.

No number on the page is typed in HTML: every one of them is read out of package.json, which is the
package's own index (the same figures the sheets and the cover carry). Run this after the package
changes; the page it writes is committed beside it.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, 'package.json')
OUT = os.path.join(HERE, 'index.html')


def n(x):
    """A number the way the sheets write it: thousands separated, no trailing zeros."""
    if isinstance(x, float):
        s = ('%.2f' % x).rstrip('0').rstrip('.')
    else:
        s = str(x)
    whole, _, frac = s.partition('.')
    whole = '{:,}'.format(int(whole))
    return whole + ('.' + frac if frac else '')


def main():
    d = json.load(open(PKG, encoding='utf-8'))
    k = d['key']
    sheets = d['sheets']
    pdf = d['pdf']

    head_figures = [
        ('اللوحات', '%d لوحات' % len(sheets)),
        ('وحدات التحميل', '%d LU' % k['loading_units']),
        ('الرئيسي', '%s — di %s مم' % (k['main_nominal'], n(k['main_di_mm']))),
        ('وحدات التصريف', '%s DU' % n(k['discharge_units'])),
        ('Stack', 'DN %d' % k['stack_dn']),
        ('الطلب اليومي', '%s لتر/يوم' % n(k['demand_lpd'])),
    ]
    cards = ''.join(
        '<div class="kpi"><span class="k">%s</span><b class="v">%s</b></div>' % (lbl, val)
        for lbl, val in head_figures)

    detail = [
        ('فروع التغذية', '%d فرع' % k['branches']),
        ('الخزان', '%s لتر' % n(k['tank_l'])),
        ('السخان', '%s لتر' % n(k['heater_l'])),
        ('صرف أرضي', 'DN %d بميل %s%%' % (k['ground_dn'], n(k['slope_pct']))),
        ('معامل K', n(k['k_factor'])),
        ('المساحة', '%s م²' % n(k['area_m2'])),
    ]
    detail_rows = ''.join('<div class="row"><span>%s</span><b>%s</b></div>' % (a, b) for a, b in detail)

    sheet_rows = ''.join(
        '<li><bdi dir="ltr" class="code">%s</bdi><span class="topic">%s</span>%s</li>'
        % (s['code'], s['topic_ar'],
           ('<span class="note">%s</span>' % s['note_ar']) if s.get('note_ar') else '')
        for s in sheets)

    not_rows = ''.join('<li>%s</li>' % x for x in d['not_computed'])
    src_rows = ''.join(
        '<li><bdi dir="ltr" class="code">%s</bdi><span class="topic">%s</span>'
        '<span class="note">%s · %s</span></li>' % (s['id'], s['what_ar'], s['read_at'], s['state'])
        for s in d['sources'])

    html = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<link rel="canonical" href="https://msalah3003-blip.github.io/empire-app/construction/electrical/">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — المنشآت · عالم واحد</title>
<meta name="description" content="{title}: {n_sheets} لوحات، {area} م²، {demand} VA، {current} A، قاطع {breaker} A، {circuits} دارة — {status}.">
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
  section{{margin:0 0 28px}}
  h2{{font-size:18px;margin:0 0 10px}}
  .kpis{{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
  .kpi .k{{display:block;color:var(--muted);font-size:12.5px}}
  .kpi .v{{font-size:19px;line-height:1.3}}
  ul.files{{list-style:none;padding:0;margin:0;background:var(--card);border:1px solid var(--line);
    border-radius:14px;overflow:hidden}}
  ul.files li{{padding:11px 14px;border-top:1px solid var(--line);font-size:14px;
    display:block;line-height:1.9}}
  ul.files li:first-child{{border-top:0}}
  .code{{font-size:12.5px;color:var(--muted);display:inline-block;margin-inline-end:8px}}
  .topic{{display:block}}
  .note{{display:block;color:var(--muted);font-size:12.5px}}
  .card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
  .row{{display:flex;gap:12px;justify-content:space-between;padding:7px 0;border-top:1px solid var(--line);
    font-size:14px}}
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
  <p class="sub">{engine}</p>
  <span class="stamp">{status}</span>
</div></header>
<main class="wrap">

  <section>
    <h2>الأرقام</h2>
    <div class="kpis">{cards}</div>
    <p class="sub" style="margin-top:10px;font-size:12.5px">بصمة المخرجات <bdi dir="ltr">{fp}</bdi> · كل رقم هنا مقروء من <bdi dir="ltr">package.json</bdi> اللي في نفس المجلد، وكل رقم على اللوحات موّلد من <bdi dir="ltr">out/design.json</bdi>.</p>
  </section>

  <section>
    <h2>اللوحات ({n_sheets})</h2>
    <ul class="files">{sheet_rows}</ul>
  </section>

  <section>
    <h2>تفاصيل</h2>
    <div class="card">{detail_rows}</div>
  </section>

  <section>
    <h2>مش مقروء / مش محسوب — ومفيش رقم مكانه</h2>
    <div class="warn">
      <div>البنود دي مالهاش قيمة على اللوحات، والسبب مكتوب في الحزمة.</div>
      <ul>{not_rows}</ul>
    </div>
  </section>

  <section>
    <h2>المصادر وتواريخ القراءة</h2>
    <ul class="files">{src_rows}</ul>
  </section>

  <section>
    <h2>الحزمة كاملة</h2>
    <div class="card">
      <div>{n_pages} صفحات — غلاف + {n_sheets} لوحات · {pdf_kb} ك.ب</div>
      <div class="note" style="margin-top:4px">بصمة الملف <bdi dir="ltr">{pdf_sha}</bdi></div>
      <a class="dl" href="{pdf_file}">افتح الحزمة (PDF)</a>
    </div>
  </section>

</main>
<footer>عالم واحد · محمد صلاح إبراهيم عطية — معماري ومدني، الإسكندرية</footer>
</body>
</html>
""".format(
        title=d['title_ar'],
        project=d['project_ar'],
        engine=d['engine_ar'],
        status=d['status_ar'],
        cards=cards,
        fp=d['outputs_fingerprint'],
        n_sheets=len(sheets),
        sheet_rows=sheet_rows,
        detail_rows=detail_rows,
        not_rows=not_rows,
        src_rows=src_rows,
        n_pages=pdf['pages'],
        pdf_kb=n(round(pdf['bytes'] / 1024)),
        pdf_sha=pdf['sha256'][:16],
        pdf_file=pdf['file'],
        area=n(k['area_m2']),
        demand='%s LU' % n(k['loading_units']),
        current=n(k['discharge_units']),
        breaker=n(k['tank_l']),
        circuits=k['stack_dn'],
    )

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
    print('wrote %s (%d bytes)' % (OUT, len(html)))
    print('figures: sheets=%d area=%s LU=%d DU=%s stack=DN%d tank=%s heater=%s'
          % (len(sheets), n(k['area_m2']), k['loading_units'], n(k['discharge_units']),
             k['stack_dn'], n(k['tank_l']), n(k['heater_l'])))


if __name__ == '__main__':
    main()
