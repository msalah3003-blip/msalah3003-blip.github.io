#!/usr/bin/env python3
"""Delete the villa from the repository, once, on purpose, with no archive.

His order, 15 December 2026 16:52: the villa and its files go, with no archive and no copy. The list
of 233 paths came from the programme agent, read out of the live repository. This script executes
that list, and nothing else:

  * every file under empire-app/construction/artefacts/ except the 23 that belong to the programme
    (14 working files + 9 shared documents),
  * the villa's own pages, photos, data files and outputs,
  * the villa's feed entries in empire-app/data/construction/feed.json, then the feed's own integrity
    fields recomputed by the repository's own tool (never typed by hand).

Two things it refuses to do:
  * touch anything under portfolio/case-villa/ - he decided that page stays (a marketing front, not an
    engineering file). The agent's list had those 4 paths in it; this script takes them out and says so.
  * run when the counts do not match what it found, so a silent partial delete cannot look like success.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
ART = 'empire-app/construction/artefacts'

# The programme. These 23 stay exactly where they are.
KEEP = {
    # 14 working files
    'adjacency.json', 'code-eg.json', 'code-sa.json', 'code_engine.py', 'compliance.json',
    'design_basis.json', 'law028_check.py', 'match_source.py', 'regulatory-sources.json',
    'space-passive-rules.json', 'space-site-fields.json', 'space_system.js', 'space_system.py',
    'verify_adjacency.py',
    # 9 shared documents that are about the method, not about one building
    'CAPABILITY-MATRIX_2026-12-13.md', 'CASE-STUDIES_2026-12-13.md', 'CHANGELOG.md',
    'DISCIPLINE-COVERAGE_2026-12-13.md', 'ifc-view.html', 'space-guard.png',
    'space-v3-check.json', 'space-v3-live-check.json', 'space-v3-live-report.md',
}

# Named in his order on top of the artefacts sweep. index.html comes back as the section's index.
EXPLICIT = [
    'empire-app/construction/index.html',
    'empire-app/construction/project.html',
    'empire-app/construction/photos/elevation.png',
    'empire-app/construction/photos/gf-plan.png',
    'empire-app/construction/photos/section.png',
    'empire-app/villa/outputs.json',
    'empire-app/villa/refs.json',
    'empire-app/data/construction/villa-decisions.json',
    'empire-app/data/landscape/villa-garden.json',
]

# His own decision, in the same message: this stays.
NEVER = ('portfolio/case-villa/',)

EXPECT_ARTEFACTS = 221
EXPECT_EXPLICIT = 9

INDEX_HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<link rel="canonical" href="https://msalah3003-blip.github.io/empire-app/construction/">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>المنشآت — برنامج العمارة والمدني · عالم واحد</title>
<meta name="description" content="فهرس قسم المنشآت: أنظمة التقييم، الأسس والاستدامة، لوحة الرسم، وملفات البرنامج العاملة — العمارة والمدني والميكانيكا والكهرباء والاتصالات وBIM.">
<style>
  :root{
    --bg:#f6f7f4; --card:#fff; --ink:#151a17; --muted:#5d6660; --line:#dde2db;
    --accent:#1f4d3a; --warn:#8a5a00; --warn-bg:#fdf0d5;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font:16px/1.8 "Segoe UI","Noto Naskh Arabic",system-ui,-apple-system,sans-serif}
  a{color:var(--accent)}
  header.top{background:#fff;border-bottom:1px solid var(--line);padding:24px 18px 18px}
  .wrap{max-width:1000px;margin:0 auto}
  h1{margin:0 0 6px;font-size:26px;line-height:1.4}
  .sub{color:var(--muted);font-size:15px;margin:0}
  main{padding:22px 18px 60px}
  section{margin:0 0 30px}
  h2{font-size:19px;margin:0 0 10px}
  .grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}
  .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}
  .card h3{margin:0 0 6px;font-size:16px}
  .card p{margin:0;color:var(--muted);font-size:13.5px;line-height:1.8}
  ul.files{list-style:none;padding:0;margin:0;background:var(--card);
    border:1px solid var(--line);border-radius:14px;overflow:hidden}
  ul.files li{padding:10px 14px;border-top:1px solid var(--line);font-size:14px;
    display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
  ul.files li:first-child{border-top:0}
  ul.files .nm{flex:1;min-width:0;word-break:break-all}
  ul.files .kind{color:var(--muted);font-size:12px}
  .note{background:var(--warn-bg);border:1px solid #e6d3a8;border-radius:12px;padding:12px 14px;
    font-size:13.5px;color:var(--warn);line-height:1.9}
  footer{border-top:1px solid var(--line);padding:18px;color:var(--muted);font-size:13px;text-align:center}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <h1>المنشآت</h1>
  <p class="sub">برنامج العمارة والمدني والميكانيكا والكهرباء والاتصالات وBIM — مكتبة أنظمة، وثيقة أسس، ولوحة رسم، والملفات اللي بتشتغل عليها.</p>
</div></header>
<main class="wrap">

  <section>
    <h2>ابدأ من هنا</h2>
    <div class="grid">
      <a class="card" href="systems/"><h3>أنظمة التقييم والشهادات</h3>
        <p>الفئات والأوزان ومستويات التقييم لكل نظام، ومصدر كل بند.</p></a>
      <a class="card" href="foundations/"><h3>الأسس والاستدامة</h3>
        <p>وثيقة التأسيس: أقسام الاستدامة، الوحدات، موردو EPD، والقيم الرقمية بمصدرها.</p></a>
      <a class="card" href="canvas/"><h3>لوحة الرسم</h3>
        <p>رسم حدود الأرض وتصدير معطيات المشروع اللي بيدخل المحركات.</p></a>
    </div>
  </section>

  <section>
    <h2>ملفات البرنامج العاملة</h2>
    <ul class="files">
      <li><span class="nm"><a href="artefacts/space_system.py">space_system.py</a></span><span class="kind">محرك المساحات</span></li>
      <li><span class="nm"><a href="artefacts/space_system.js">space_system.js</a></span><span class="kind">نفس المحرك في المتصفح</span></li>
      <li><span class="nm"><a href="artefacts/verify_adjacency.py">verify_adjacency.py</a></span><span class="kind">فحص التجاور</span></li>
      <li><span class="nm"><a href="artefacts/adjacency.json">adjacency.json</a></span><span class="kind">قواعد التجاور</span></li>
      <li><span class="nm"><a href="artefacts/space-passive-rules.json">space-passive-rules.json</a></span><span class="kind">قواعد السلبية</span></li>
      <li><span class="nm"><a href="artefacts/space-site-fields.json">space-site-fields.json</a></span><span class="kind">حقول الموقع</span></li>
      <li><span class="nm"><a href="artefacts/code_engine.py">code_engine.py</a></span><span class="kind">محرك الأكواد</span></li>
      <li><span class="nm"><a href="artefacts/code-eg.json">code-eg.json</a></span><span class="kind">الكود المصري</span></li>
      <li><span class="nm"><a href="artefacts/code-sa.json">code-sa.json</a></span><span class="kind">الكود السعودي</span></li>
      <li><span class="nm"><a href="artefacts/design_basis.json">design_basis.json</a></span><span class="kind">أساس التصميم</span></li>
      <li><span class="nm"><a href="artefacts/compliance.json">compliance.json</a></span><span class="kind">المطابقة</span></li>
      <li><span class="nm"><a href="artefacts/regulatory-sources.json">regulatory-sources.json</a></span><span class="kind">المصادر التنظيمية</span></li>
      <li><span class="nm"><a href="artefacts/law028_check.py">law028_check.py</a></span><span class="kind">فاحص قانون ٠٢٨</span></li>
      <li><span class="nm"><a href="artefacts/match_source.py">match_source.py</a></span><span class="kind">مطابقة المصدر</span></li>
    </ul>
  </section>

  <section>
    <h2>مستندات المنهج</h2>
    <ul class="files">
      <li><span class="nm"><a href="artefacts/CAPABILITY-MATRIX_2026-12-13.md">CAPABILITY-MATRIX</a></span><span class="kind">ما يغطيه البرنامج وما لا يغطيه</span></li>
      <li><span class="nm"><a href="artefacts/DISCIPLINE-COVERAGE_2026-12-13.md">DISCIPLINE-COVERAGE</a></span><span class="kind">تغطية التخصصات</span></li>
      <li><span class="nm"><a href="artefacts/CASE-STUDIES_2026-12-13.md">CASE-STUDIES</a></span><span class="kind">حالات مرجعية</span></li>
      <li><span class="nm"><a href="artefacts/space-v3-live-report.md">space-v3-live-report</a></span><span class="kind">تقرير تشغيل المحرك</span></li>
      <li><span class="nm"><a href="artefacts/CHANGELOG.md">CHANGELOG</a></span><span class="kind">سجل التغيير</span></li>
    </ul>
  </section>

  <section>
    <p class="note">البرنامج بيشتغل على أي مشروع: بيدخل معطيات الأرض والمشروع، ويطلع مساحات وتجاور ومطابقة أكواد.
      الأرقام اللي في المكتبات منقولة بمصدرها، واللي مش متحقق منه مكتوب إنه مش متحقق.</p>
  </section>

</main>
<footer>عالم واحد · محمد صلاح إبراهيم عطية — معماري ومدني، الإسكندرية</footer>
</body>
</html>
"""


def main():
    dry = '--dry-run' in sys.argv
    deleted, kept, problems = [], [], []

    art_abs = os.path.join(ROOT, ART)
    for dirpath, _dirnames, filenames in os.walk(art_abs):
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace(os.sep, '/')
            if os.path.dirname(rel) == ART and fn in KEEP:
                kept.append(rel)
                continue
            deleted.append(rel)

    art_deleted = len(deleted)
    if art_deleted != EXPECT_ARTEFACTS:
        problems.append('artefacts sweep found %d files to delete, expected %d'
                        % (art_deleted, EXPECT_ARTEFACTS))

    explicit_found = []
    for rel in EXPLICIT:
        if os.path.exists(os.path.join(ROOT, rel)):
            explicit_found.append(rel)
        else:
            problems.append('named in the order but not in the tree: ' + rel)
    if len(explicit_found) != EXPECT_EXPLICIT:
        problems.append('explicit list has %d files, expected %d'
                        % (len(explicit_found), EXPECT_EXPLICIT))
    deleted += explicit_found

    for rel in deleted:
        if rel.startswith(NEVER):
            problems.append('refusing: the order says this stays, but it is in the delete set: ' + rel)
    for name in KEEP:
        if not os.path.exists(os.path.join(art_abs, name)):
            problems.append('programme file missing from the tree: ' + name)

    print('artefacts to delete: %d' % art_deleted)
    print('named files to delete: %d' % len(explicit_found))
    print('programme files kept: %d' % len(kept))
    print('total files to delete: %d' % len(deleted))

    if problems:
        for p in problems:
            print('PROBLEM: ' + p)
        print('VAULT_PURGE=FAIL nothing was deleted')
        return 2

    if dry:
        for rel in deleted:
            print('  would delete ' + rel)
        print('VAULT_PURGE=DRY ok (%d files)' % len(deleted))
        return 0

    for rel in deleted:
        os.remove(os.path.join(ROOT, rel))

    # Empty directories go too: a folder of nothing reads like something is missing.
    for dirpath, dirnames, filenames in os.walk(art_abs, topdown=False):
        if not os.listdir(dirpath):
            os.rmdir(dirpath)
    villa_dir = os.path.join(ROOT, 'empire-app', 'villa')
    if os.path.isdir(villa_dir) and not os.listdir(villa_dir):
        os.rmdir(villa_dir)
    photos_dir = os.path.join(ROOT, 'empire-app', 'construction', 'photos')
    if os.path.isdir(photos_dir) and not os.listdir(photos_dir):
        os.rmdir(photos_dir)

    # The section keeps an index, so systems/ and foundations/ are not orphaned.
    with open(os.path.join(ROOT, 'empire-app', 'construction', 'index.html'), 'w', encoding='utf-8') as f:
        f.write(INDEX_HTML)
    print('wrote empire-app/construction/index.html')

    # The feed keeps its programme entries; the villa's lines go, and the file's own tool recomputes
    # entry_count and entries_sha256 - the checksum is never typed by hand.
    feed_path = os.path.join(ROOT, 'empire-app', 'data', 'construction', 'feed.json')
    with open(feed_path, encoding='utf-8') as f:
        feed = json.load(f)
    entries = feed.get('entries') or []
    villa = re.compile(r'فيلا|villa', re.I)
    before = len(entries)
    kept_entries = [e for e in entries if not villa.search(json.dumps(e, ensure_ascii=False))]
    dropped = before - len(kept_entries)
    if dropped:
        feed['entries'] = kept_entries
        with open(feed_path, 'w', encoding='utf-8') as f:
            json.dump(feed, f, ensure_ascii=False, indent=1)
        print('feed: dropped %d entries that talk about the villa, %d stay' % (dropped, len(kept_entries)))
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'empire-app', 'tools',
                                                         'append_construction_feed.py'),
                            '--repair-integrity'], cwd=ROOT, capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr.strip())
            print('VAULT_PURGE=FAIL the feed integrity repair did not land')
            return 3
    else:
        print('feed: nothing to drop')

    print('VAULT_PURGE=OK deleted %d files' % len(deleted))
    return 0


if __name__ == '__main__':
    sys.exit(main())
