#!/usr/bin/env python3
"""Rewrite the rebuilt pages so every article uses a locally hosted, properly
licensed image with a visible credit, and carries a machine-readable sensitivity
flag so the publishing engine can keep ads off sensitive stories.

Usage: python3 rewrite_pages.py <site-dir>
"""
import json, os, re, sys, glob

SITE = sys.argv[1]
CRED = json.load(open(os.path.join(SITE, "img", "credits.json"), encoding="utf-8"))
CAP = json.load(open("captions.json", encoding="utf-8"))

CC = {
    "cc by-sa 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "cc by-sa 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "cc by-sa 2.0": "https://creativecommons.org/licenses/by-sa/2.0/",
    "cc by 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "cc by 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "cc by 2.0": "https://creativecommons.org/licenses/by/2.0/",
    "cc0": "https://creativecommons.org/publicdomain/zero/1.0/",
}


def lic_url(label):
    return CC.get((label or "").lower().strip(), "")


def lic_label(label):
    l = (label or "").lower()
    if l.startswith("cc0"):
        return "CC0 (ملك عام)"
    if l.startswith("public domain"):
        return "ملك عام"
    if l.startswith("attribution") or l == "cc by":
        return "رخصة حرة بنسبة العمل لصاحبه (Commons: Attribution)"
    if l.startswith("copyrighted free use"):
        return "استخدام حر بنسبة العمل لصاحبه"
    return label


def figure_html(slug, prefix="../"):
    c = CRED.get(slug)
    cap = CAP.get(slug, {})
    if not c or not c["widths"]:
        return ('<div class="hero-ph ph-fallback" role="img" aria-label="لا توجد صورة متاحة بترخيص يسمح بالنشر">'
                '<span class="ph-mark">ع</span>'
                '<span class="ph-text">لا توجد صورة متاحة بترخيص يسمح بإعادة النشر لهذا الخبر</span></div>')
    ws = sorted(c["widths"], reverse=True)
    big = ws[0]
    srcset = ", ".join(f"{prefix}img/{c['files'][str(w) if str(w) in c['files'] else w]} {w}w" for w in ws)
    u = lic_url(c["license"])
    lic = f'<a href="{u}" rel="license noopener" target="_blank">{lic_label(c["license"])}</a>' if u else lic_label(c["license"])
    return (
        f'<figure class="hero"><img src="{prefix}img/{c["files"][str(big)]}" srcset="{srcset}" '
        f'sizes="(max-width:760px) 100vw, 720px" alt="{cap.get("alt","")}" '
        f'width="{big}" height="{int(round(big/1.5))}" class="" loading="eager">\n'
        f'        <figcaption>{cap.get("cap","")} — {cap.get("by","")} · {lic} · '
        f'<a href="{c["page"]}" rel="noopener nofollow" target="_blank">صفحة الصورة الأصلية</a></figcaption></figure>'
    )


def img_html(slug, prefix, old):
    c = CRED.get(slug)
    cap = CAP.get(slug, {})
    if not c or not c["widths"]:
        return None
    ws = sorted(c["widths"], reverse=True)
    srcset = ", ".join(f"{prefix}img/{c['files'][str(w) if str(w) in c['files'] else w]} {w}w" for w in ws)
    sizes = re.search(r'sizes="([^"]*)"', old)
    sizes = sizes.group(1) if sizes else "(max-width:720px) 100vw, 380px"
    lazy = ' loading="lazy"' if 'loading="lazy"' in old else ""
    return (f'<img src="{prefix}img/{c["files"][str(ws[0])]}" srcset="{srcset}" sizes="{sizes}" '
            f'alt="{cap.get("alt","")}" width="{ws[0]}" height="{int(round(ws[0]/1.5))}"{lazy} class="">')


def rewrite_html(path, prefix):
    s = open(path, encoding="utf-8").read()
    orig = s
    # article hero figure -> licensed image or designed fallback (slug = page folder)
    slug = os.path.basename(os.path.dirname(path)) if path.endswith("index.html") else None
    if slug and re.search(r'<figure class="hero">.*?</figure>', s, re.S):
        s = re.sub(r'<figure class="hero">.*?</figure>', figure_html(slug, prefix), s, count=1, flags=re.S)
    # any other img tag that points at a story image
    def fix(m):
        tag = m.group(0)
        mm = re.search(r'img/([a-z0-9-]+?)-\d+\.webp', tag)
        if not mm:
            return tag
        new = img_html(mm.group(1), prefix, tag)
        return new if new else tag
    s = re.sub(r'<img[^>]*>', fix, s)
    return s, orig != s


def apply_sensitivity(slug, path):
    s = open(path, encoding="utf-8").read()
    cap = CAP.get(slug, {})
    if not cap.get("sensitive"):
        return
    if 'name="article-sensitivity"' not in s:
        s = s.replace("</head>", '<meta name="article-sensitivity" content="sensitive">\n<meta name="page-ads" content="off">\n</head>', 1)
    s = s.replace("<body>", '<body data-sensitive="true" class="sensitive">', 1)
    # no ad slot on sensitive pages
    s = re.sub(r'<aside class="ad".*?</aside>', '<!-- إعلانات موقوفة: صفحة حساسة (article-sensitivity) -->', s, flags=re.S)
    open(path, "w", encoding="utf-8").write(s)


def main():
    changed = 0
    for path in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        depth = os.path.relpath(path, SITE).count(os.sep)
        prefix = "../" * depth if depth else ""
        s, ch = rewrite_html(path, prefix)
        if ch:
            open(path, "w", encoding="utf-8").write(s)
            changed += 1
    for slug, cap in CAP.items():
        p = os.path.join(SITE, slug, "index.html")
        if os.path.exists(p):
            apply_sensitivity(slug, p)
    print("rewrote", changed, "html files")


if __name__ == "__main__":
    main()
