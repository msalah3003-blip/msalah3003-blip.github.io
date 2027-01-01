#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني sitemap_index.xml من خرائط الأقسام الموجودة فعلاً في الريبو.

القاعدة: الـindex مرآة للريبو، مش ليستة بتتكتب بالإيد.
- بيمشي على كل */sitemap.xml تحت الروت (ما عدا sitemap.xml وsitemap_index.xml في الروت).
- بيتخطى أي خريطة فاضية (صفر <loc>) — index بيشاور على خريطة فاضية أسوأ من مفيش سطر.
- بيحط lastmod من تاريخ تعديل الملف.

  python3 .github/gen_sitemap_index.py            # يكتب sitemap_index.xml
  python3 .github/gen_sitemap_index.py --dry-run  # يطبع الفرق بدون كتابة
"""
import os, re, sys, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://msalah3003-blip.github.io/"
OUT = os.path.join(ROOT, "sitemap_index.xml")
SKIP = {"sitemap.xml", "sitemap_index.xml"}
# خرائط مواقع شقيقة بتتقدم من ريبوهات تانية على نفس الدومين (مش موجودة في الريبو ده).
# molakhas عنده خرائطه التلاتة بنفسه؛ من غير السطور دي الـindex ما بيعرفوش خالص.
EXTERNAL = [
    "molakhas/sitemap-pages.xml",
    "molakhas/sitemap-hubs.xml",
    "molakhas/sitemap-lessons.xml",
    # 23 Dec: sites served from their own repositories, so the walk below cannot see them.
    # Each is declared only when its sitemap answers live (live_elsewhere).
    "brands/sitemap.xml",
    "lisan/sitemap.xml",
]

def children():
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules")]
        if "sitemap.xml" not in filenames:
            continue
        full = os.path.join(dirpath, "sitemap.xml")
        rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
        if rel in SKIP:
            continue
        body = open(full, encoding="utf-8", errors="ignore").read()
        if len(re.findall(r"<loc>", body)) == 0:
            continue
        mtime = datetime.date.fromtimestamp(os.path.getmtime(full)).isoformat()
        # A sitemap index may only list sitemaps, never another index. Google refuses a nested index
        # ("couldn't fetch" / unsupported format) while Bing tolerates it, which is why this stayed
        # invisible for weeks. Flatten it: list its children instead of the index itself.
        if "<sitemapindex" in body:
            for child in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
                crel = child.replace(BASE, "")
                cfull = os.path.join(ROOT, crel)
                if not os.path.exists(cfull):
                    continue
                cbody = open(cfull, encoding="utf-8", errors="ignore").read()
                if "<sitemapindex" in cbody or "<loc>" not in cbody:
                    continue
                cm = datetime.date.fromtimestamp(os.path.getmtime(cfull)).isoformat()
                found.append((BASE + crel, cm))
            continue
        found.append((BASE + rel, mtime))
    return sorted(found)

def live_elsewhere(loc):
    """خرائط المواقع الشقيقة مش في الريبو ده — بنتأكد إنها شغالة قبل ما نحتفظ بها."""
    try:
        with urllib.request.urlopen(loc, timeout=15) as r:
            body = r.read().decode("utf-8", "ignore")
        return len(re.findall(r"<loc>", body)) > 0
    except Exception:
        return False

def render(items):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod in items:
        out.append("<sitemap><loc>%s</loc><lastmod>%s</lastmod></sitemap>" % (loc, lastmod))
    out.append("</sitemapindex>")
    return "\n".join(out) + "\n"

def sections_without_a_map():
    """Top-level sections that publish pages but have no sitemap.xml.

    The index is built from section sitemaps, so a section without one is in the
    root sitemap but invisible here. On 22 Dec a generated section was about to
    land with a thousand pages and no entry; this makes that state loud instead
    of silent.
    """
    missing = []
    for name in sorted(os.listdir(ROOT)):
        d = os.path.join(ROOT, name)
        if not os.path.isdir(d) or name.startswith(".") or name in ("node_modules", "_site", "sitemaps"):
            continue
        if os.path.exists(os.path.join(d, "sitemap.xml")):
            continue
        # A section can keep its map under sitemaps/<name>/sitemap.xml instead of beside its pages;
        # that is a declared site, not a missing one, and the warning must not cry wolf about it.
        if os.path.exists(os.path.join(ROOT, "sitemaps", name, "sitemap.xml")):
            continue
        pages = sum(1 for _dp, _dn, fn in os.walk(d) for f in fn if f.endswith(".html"))
        if pages >= 10:  # a real section, not a utility directory with one page
            # A section can be covered by the root sitemap.xml instead of having its own map; the
            # root map is the site's default declaration, so that is coverage, not a gap.
            root_map = os.path.join(ROOT, "sitemap.xml")
            if os.path.exists(root_map) and ("/%s/" % name) in open(root_map, encoding="utf-8", errors="ignore").read():
                continue
            missing.append((name, pages))
    return missing


def main():
    for name, pages in sections_without_a_map():
        print("::warning::/%s/ publishes %d pages but has no sitemap.xml, so the index cannot list it" % (name, pages))
    items = children()
    for rel in EXTERNAL:
        loc = BASE + rel
        if loc not in {l for l, _ in items} and live_elsewhere(loc):
            items.append((loc, datetime.date.today().isoformat()))
    have = {loc for loc, _ in items}
    kept = []
    if os.path.exists(OUT):
        for loc in re.findall(r"<loc>([^<]+)</loc>", open(OUT, encoding="utf-8").read()):
            if loc in have:
                continue
            if live_elsewhere(loc):
                kept.append((loc, datetime.date.today().isoformat()))
    items = sorted(items + kept)
    # A loc can arrive twice: once from the walk, once flattened out of a nested index
    # (petro/ar and petro/en did exactly that - 6 maps listed twice, 117 lines for 111 maps).
    # One line per map, newest lastmod wins.
    dedup = {}
    for loc, m in items:
        if loc not in dedup or m > dedup[loc]:
            dedup[loc] = m
    items = sorted(dedup.items())
    # Final guard: whatever route a loc arrived by, a sitemap index may not list another index.
    def is_index(loc):
        rel = loc.replace(BASE, "")
        full = os.path.join(ROOT, rel)
        if os.path.exists(full):
            return "<sitemapindex" in open(full, encoding="utf-8", errors="ignore").read()
        try:
            with urllib.request.urlopen(loc, timeout=15) as r:
                return "<sitemapindex" in r.read().decode("utf-8", "ignore")
        except Exception:
            return False
    dropped = [loc for loc, _ in items if is_index(loc)]
    for loc in dropped:
        print("::warning::dropping nested sitemap index %s - Google does not follow an index inside an index" % loc)
    items = [(loc, m) for loc, m in items if loc not in set(dropped)]
    body = render(items)
    if "--dry-run" in sys.argv:
        old = set()
        if os.path.exists(OUT):
            old = set(re.findall(r"<loc>([^<]+)</loc>", open(OUT, encoding="utf-8").read()))
        new = {loc for loc, _ in items}
        print("generated %d children" % len(items))
        print("only in old index (%d):" % len(old - new))
        for u in sorted(old - new): print("  -", u)
        print("only in repo, missing from old index (%d):" % len(new - old))
        for u in sorted(new - old): print("  +", u)
        return
    open(OUT, "w", encoding="utf-8").write(body)
    print("sitemap_index.xml written: %d children" % len(items))

if __name__ == "__main__":
    main()
