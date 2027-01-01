#!/usr/bin/env python3
"""Add an HTML index page: /all/ lists every page on the site.

Why: Google cannot fetch any sitemap from this host (47 sitemaps, all "couldn't
fetch"), while crawling on the same host works (22 pages indexed). Discovery has
to come from links, not from the sitemap, so every page needs to be reachable
from a plain HTML list that is itself linked from the homepage and from every
article.

What this does:
  1. render_design.all_page()  — the page itself, grouped by section, one link
     per slug, in the canonical directory form (slug/), the same form the
     sitemap and the canonical tag use.
  2. render_design.nav()       — a visible link in the header.
  3. render_design.footer()    — a link in the footer, which every page carries.
  4. render_new.write_pages()  — writes all/index.html on every build, from the
     same story list the article pages and the sitemap are built from, so it
     never goes stale.
  5. ala-extra.css             — styles for the list.

Idempotent: anchors are asserted, and a second run changes nothing.
Run from the repository root:  python3 .github/all_pages.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
RN = os.path.join(ROOT, "ala-ras-build", "tools", "render_new.py")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "ala-extra.css")

ALL_PAGE = '''def all_page(site, stories):
    """\u0635\u0641\u062d\u0629 \u0641\u0647\u0631\u0633 HTML: \u0643\u0644 \u0635\u0641\u062d\u0629 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0641\u064a \u0645\u0643\u0627\u0646 \u0648\u0627\u062d\u062f\u060c \u0645\u0631\u062a\u0628\u0629 \u0628\u0627\u0644\u0623\u0642\u0633\u0627\u0645.
    \u0627\u0644\u0633\u0628\u0628: \u062c\u0648\u062c\u0644 \u0645\u0628\u062a\u062c\u064a\u0628\u0634 \u0627\u0644\u062e\u0631\u064a\u0637\u0629 \u0645\u0646 \u0627\u0644\u0647\u0648\u0633\u062a \u062f\u0647\u060c \u0641\u0627\u0644\u0627\u0643\u062a\u0634\u0627\u0641 \u0644\u0627\u0632\u0645 \u064a\u0628\u0642\u0649 \u0628\u0627\u0644\u0644\u064a\u0646\u0643\u0627\u062a.
    \u0644\u064a\u0646\u0643 \u0648\u0627\u062d\u062f \u0644\u0643\u0644 slug (\u0635\u064a\u063a\u0629 \u0627\u0644\u0645\u062c\u0644\u062f \u0628\u0633: slug/)\u060c \u0648\u0645\u0641\u064a\u0634 \u062a\u0643\u0631\u0627\u0631."""
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = False
    prefix = \'../\'
    present = {a[\'section\'] for a in stories}
    order = [n for n, k in SECTIONS]
    seen, groups = set(), {}
    for a in stories:
        if a[\'slug\'] in seen:
            continue
        seen.add(a[\'slug\'])
        groups.setdefault(a.get(\'section\') or \'\u0639\u0627\u0644\u0645\', []).append(a)
    secs = [n for n in order if n in groups] + [n for n in groups if n not in order]
    blocks = []
    for name in secs:
        key = SECKEY.get(name, \'world\')
        items = \'\'.join(
            f\'<li><a href="{prefix}{a["slug"]}/">{esc(a["title"])}</a>\'
            f\'<span class="d">{date_ar(dt(a))}</span></li>\'
            for a in groups[name])
        blocks.append(f\'<section class="allsec"><h2>{esc(name)} <span class="n">{len(groups[name])}</span>\'
                      f\'<a class="more" href="{prefix}qism/{key}/">\u0635\u0641\u062d\u0629 \u0627\u0644\u0642\u0633\u0645</a></h2>\'
                      f\'<ol class="alllist">{items}</ol></section>\')
    total = len(seen)
    now = datetime.now(CAIRO)
    body = (f\'<main id="main"><div class="wrap">\'
            f\'<p class="crumbs"><a href="{prefix}index.html">\u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629</a>\'
            f\'<span class="sl">\u203a</span><span>\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a</span></p>\'
            f\'<header class="ahead"><span class="kick">\u0641\u0647\u0631\u0633</span>\'
            f\'<h1>\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a \u0639\u0644\u0649 \u00ab{SITE_NAME}\u00bb</h1>\'
            f\'<div class="stand"><p class="dek">{total} \u0635\u0641\u062d\u0629\u060c \u0645\u0631\u062a\u0628\u0629 \u0628\u0627\u0644\u0642\u0633\u0645 \u0648\u0627\u0644\u0623\u062d\u062f\u062b \u0623\u0648\u0644\u064b\u0627. \u0643\u0644 \u0633\u0637\u0631 \u0644\u064a\u0646\u0643 \u0648\u0627\u062d\u062f \u0644\u0635\u0641\u062d\u0629 \u0648\u0627\u062d\u062f\u0629\u060c \u0648\u0627\u0644\u0645\u062c\u0645\u0648\u0639 \u0628\u064a\u062a\u062c\u062f\u062f \u0645\u0639 \u0643\u0644 \u0628\u0646\u0627\u0621.</p></div>\'
            f\'</header>\'
            f\'<div class="allwrap">{"".join(blocks)}\'
            f\'<section class="allsec"><h2>\u0635\u0641\u062d\u0627\u062a \u0627\u0644\u0645\u0648\u0642\u0639</h2><ol class="alllist">\'
            f\'<li><a href="{prefix}about.html">\u0639\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0642\u0648\u0627\u0639\u062f \u0627\u0644\u0646\u0634\u0631</a></li>\'
            f\'<li><a href="{prefix}editorial-method.html">\u0637\u0631\u064a\u0642\u0629 \u0627\u0644\u062a\u062d\u0631\u064a\u0631 \u0648\u0627\u0644\u0645\u0635\u0627\u062f\u0631</a></li>\'
            f\'<li><a href="{prefix}data.html">\u0623\u0631\u0642\u0627\u0645 \u0627\u0644\u062a\u062d\u0631\u064a\u0631</a></li>\'
            f\'<li><a href="{prefix}search.html">\u0628\u062d\u062b \u0641\u064a \u0627\u0644\u0635\u0641\u062d\u0627\u062a</a></li>\'
            f\'<li><a href="{prefix}credits.html">\u0645\u0635\u0627\u062f\u0631 \u0627\u0644\u0635\u0648\u0631 \u0648\u062d\u0642\u0648\u0642\u0647\u0627</a></li>\'
            f\'<li><a href="{prefix}privacy.html">\u0627\u0644\u062e\u0635\u0648\u0635\u064a\u0629 \u0648\u0627\u0644\u0643\u0648\u0643\u064a\u0632</a></li>\'
            f\'<li><a href="{prefix}terms.html">\u0634\u0631\u0648\u0637 \u0627\u0644\u0627\u0633\u062a\u062e\u062f\u0627\u0645</a></li>\'
            f\'<li><a href="{prefix}disclaimer.html">\u0625\u062e\u0644\u0627\u0621 \u0627\u0644\u0645\u0633\u0624\u0648\u0644\u064a\u0629</a></li>\'
            f\'<li><a href="{prefix}contact.html">\u0627\u0644\u062a\u0648\u0627\u0635\u0644</a></li></ol></section>\'
            f\'</div></div></main>\')
    return (head(prefix, f\'\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a \u00b7 {SITE_NAME}\',
                 f\'{total} \u0635\u0641\u062d\u0629 \u0645\u0646 \u00ab{SITE_NAME}\u00bb\u060c \u0645\u0631\u062a\u0628\u0629 \u0628\u0627\u0644\u0642\u0633\u0645 \u0648\u0627\u0644\u062a\u0627\u0631\u064a\u062e.\')
            + \'</head>\\n<body>\'
            + f\'<a class="skip" href="#main">\u062a\u062e\u0637\u0649 \u0625\u0644\u0649 \u0627\u0644\u0645\u062d\u062a\u0648\u0649</a>\'
            + top(prefix, now) + mast(prefix, now, live_pages(site) or total, small=True)
            + nav(prefix, \'\', present) + body + footer(prefix, present))


'''

NAV_OLD = """    return (f'<nav aria-label="\u0627\u0644\u0623\u0642\u0633\u0627\u0645" class="nav"><div class="wrap">' + ''.join(links)
            + f'<span class="grow">{THEME_BTN}{SEARCH_ICON.format(p=prefix)}</span></div></nav>')"""

NAV_NEW = """    # 2026-12-25: \u0644\u064a\u0646\u0643 \u0627\u0644\u0641\u0647\u0631\u0633 \u0641\u064a \u0627\u0644\u0647\u064a\u062f\u0631 \u0639\u0644\u0649 \u0643\u0644 \u0635\u0641\u062d\u0629: \u062c\u0648\u062c\u0644 \u0645\u0628\u062a\u062c\u064a\u0628\u0634 \u0627\u0644\u062e\u0631\u064a\u0637\u0629 \u0645\u0646 \u0627\u0644\u0647\u0648\u0633\u062a\u060c
    # \u0641\u0627\u0644\u0627\u0643\u062a\u0634\u0627\u0641 \u0628\u064a\u0628\u0642\u0649 \u0628\u0627\u0644\u0644\u064a\u0646\u0643\u0627\u062a \u0648\u0627\u0644\u0644\u064a\u0646\u0643 \u062f\u0647 \u0647\u0648 \u0627\u0644\u0628\u0627\u0628.
    links.append(f'<a class="s idx" href="{prefix}all/">\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a</a>')
    return (f'<nav aria-label="\u0627\u0644\u0623\u0642\u0633\u0627\u0645" class="nav"><div class="wrap">' + ''.join(links)
            + f'<span class="grow">{THEME_BTN}{SEARCH_ICON.format(p=prefix)}</span></div></nav>')"""

FOOT_OLD = """            f'<li><a href="{prefix}sitemap.xml">\u062e\u0631\u064a\u0637\u0629 \u0627\u0644\u0645\u0648\u0642\u0639</a></li>'"""

FOOT_NEW = """            f'<li><a href="{prefix}all/">\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a \u0641\u064a \u0635\u0641\u062d\u0629 \u0648\u0627\u062d\u062f\u0629</a></li>'
            f'<li><a href="{prefix}sitemap.xml">\u062e\u0631\u064a\u0637\u0629 \u0627\u0644\u0645\u0648\u0642\u0639</a></li>'"""

RN_OLD = """    write("search.html", RD.search_page(stories, None, site_dir))"""

RN_NEW = """    write("search.html", RD.search_page(stories, None, site_dir))
    # \u0641\u0647\u0631\u0633 HTML \u0644\u0643\u0644 \u0627\u0644\u0635\u0641\u062d\u0627\u062a: \u0628\u064a\u062a\u0648\u0644\u0651\u062f \u0645\u0646 \u0646\u0641\u0633 \u0642\u0627\u064a\u0645\u0629 \u0627\u0644\u0633\u062a\u0648\u0631\u064a\u0632 \u0628\u062a\u0627\u0639\u0629 \u0627\u0644\u0645\u0642\u0627\u0644\u0627\u062a
    # \u0648\u0627\u0644\u062e\u0631\u064a\u0637\u0629\u060c \u0641\u0645\u0627 \u0628\u064a\u0642\u062f\u0645\u0634 \u0639\u0646 \u0627\u0644\u0628\u0646\u0627\u0621\u060c \u0648\u0645\u0641\u064a\u0634 \u0646\u0633\u062e\u0629 \u064a\u062f\u0648\u064a\u0629 \u062a\u062a\u0642\u062f\u0645.
    write("all/index.html", RD.all_page(site_dir, stories))"""

CSS_BLOCK = """
/* صفحة الفهرس /all/ — قايمة لينكات، مش كروت: أسرع في التحميل وأوضح للزائر وللزاحف. */
.allwrap{max-width:860px;margin:clamp(24px,3vw,40px) auto 60px}
.allsec{margin:0 0 clamp(22px,2.6vw,34px)}
.allsec h2{font-family:var(--display);font-size:clamp(19px,2vw,24px);margin:0 0 10px;
  padding-bottom:8px;border-bottom:1px solid var(--rule-2, #e6e1d6);display:flex;align-items:baseline;gap:10px}
.allsec h2 .n{font-family:var(--ui);font-size:12px;font-weight:400;color:var(--muted)}
.allsec h2 .more{margin-inline-start:auto;font-family:var(--ui);font-size:11.5px;font-weight:700;
  color:var(--accent);text-decoration:none}
.allsec h2 .more:hover{text-decoration:underline}
.alllist{list-style:none;margin:0;padding:0}
.alllist li{display:flex;align-items:baseline;gap:14px;padding:9px 0;
  border-bottom:1px solid var(--rule-1, #f0ece2)}
.alllist li:last-child{border-bottom:0}
.alllist a{font-family:var(--body);font-size:16.5px;line-height:1.6;color:var(--ink);text-decoration:none}
.alllist a:hover{color:var(--accent);text-decoration:underline;text-decoration-color:var(--rule-2, #e6e1d6)}
.alllist .d{margin-inline-start:auto;font-family:var(--ui);font-size:11.5px;color:var(--muted);white-space:nowrap}
@media(max-width:560px){.alllist li{flex-direction:column;gap:2px}.alllist .d{margin-inline-start:0}}
"""


def patch(path, old, new, marker):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker in src:
        print(os.path.basename(path) + ": already patched")
        return
    if old not in src:
        sys.exit("::error::anchor not found in %s — the code changed" % os.path.basename(path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new, 1))
    print(os.path.basename(path) + ": patched")


def main():
    patch(RD, "def qism_page(", ALL_PAGE + "def qism_page(", "def all_page(")
    patch(RD, NAV_OLD, NAV_NEW, "links.append(f'<a class=\"s idx\"")
    patch(RD, FOOT_OLD, FOOT_NEW, 'href="{prefix}all/"')
    patch(RN, RN_OLD, RN_NEW, 'write("all/index.html"')
    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    if ".allwrap" in css:
        print("ala-extra.css: styles already present")
    else:
        with open(CSS, "a", encoding="utf-8") as f:
            f.write(CSS_BLOCK)
        print("ala-extra.css: styles appended")


if __name__ == "__main__":
    main()
