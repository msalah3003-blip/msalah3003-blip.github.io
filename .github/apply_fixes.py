#!/usr/bin/env python3
"""Apply two published-file fixes in one idempotent pass.

1. AdSense: the loader in every page head, and two display units in every
   article (one after the lede, one at the end) with the space reserved in CSS
   before the unit loads, so the page cannot shift.
2. Root sitemap: keep the unpublished source tree out of the generator and
   regenerate sitemap.xml.

Run from the repository root:  python3 .github/apply_fixes.py
Every step prints what it changed and re-running it changes nothing.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "ala-extra.css")
GEN = os.path.join(ROOT, ".github", "gen_sitemap.py")

CLIENT = "ca-pub-3196295792867801"
SLOT = "1182861638"

UNIT_FN = '''ADSENSE_CLIENT = "ca-pub-3196295792867801"
ADSENSE_SLOT = "1182861638"


def adsense_unit(lazy=False):
    """One display unit. The space is reserved in ala-extra.css before the unit
    loads, so a late ad cannot shift the page."""
    ins = ('<aside class="adslot" aria-label="\\u0625\\u0639\\u0644\\u0627\\u0646">'
           '<span class="adlab">\\u0625\\u0639\\u0644\\u0627\\u0646</span>'
           '<ins class="adsbygoogle" style="display:block" data-ad-client="%s" data-ad-slot="%s" '
           'data-ad-format="auto" data-full-width-responsive="true"></ins></aside>'
           % (ADSENSE_CLIENT, ADSENSE_SLOT))
    if not lazy:
        return ins + '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
    return (ins + '<script>(function(){var e=document.currentScript.previousElementSibling;'
            'function go(){(adsbygoogle=window.adsbygoogle||[]).push({});}'
            'if("IntersectionObserver" in window){var o=new IntersectionObserver(function(ns){'
            'for(var i=0;i<ns.length;i++){if(ns[i].isIntersecting){o.disconnect();go();break;}}},'
            '{rootMargin:"250px"});o.observe(e);}else{go();}})();</script>')


'''

CSS_BLOCK = """
/* adsense: the space is reserved before the unit loads, so a late ad cannot shift the page */
.adslot{display:block;margin:28px 0;min-height:300px;contain:layout}
.adslot .adlab{display:block;font-family:var(--ui);font-size:10px;color:var(--muted);
  margin-bottom:6px;text-align:center}
@media (max-width:760px){.adslot{min-height:280px}}
"""


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def patch_render():
    s = read(RD)
    before = s

    if "ADSENSE_SLOT" not in s:
        anchor = "def head(prefix, title, desc, ld=None, extra=''):"
        if anchor not in s:
            sys.exit("render_design: head() not found")
        s = s.replace(anchor, UNIT_FN + anchor, 1)

    loader = ("           '<script async crossorigin=\"anonymous\" '"
              "'src=\"https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client="
              + CLIENT + "\"></script>'\n")
    if "adsbygoogle.js?client" not in s:
        anchor = "    add = ('<meta content=\"#f8f5ee\" name=\"theme-color\"/>'\n"
        if anchor not in s:
            sys.exit("render_design: the head add line not found")
        s = s.replace(anchor, anchor + loader, 1)

    mid = "        if i == 1:\n"
    if s.count(mid) != 1:
        sys.exit("render_design: mid anchor count %d" % s.count(mid))
    if "prose.append(adsense_unit())" not in s:
        s = s.replace(mid, "        if i == 1 and not a.get('sensitive'):\n"
                           "            prose.append(adsense_unit())\n" + mid, 1)

    end = "    pull = ''\n"
    if s.count(end) != 1:
        sys.exit("render_design: end anchor count %d" % s.count(end))
    if "adsense_unit(lazy=True)" not in s:
        s = s.replace(end, "    if not a.get('sensitive'):\n"
                           "        prose.append(adsense_unit(lazy=True))\n" + end, 1)

    if s != before:
        write(RD, s)
        print("render_design.py: patched")
    else:
        print("render_design.py: already done")


def patch_css():
    s = read(CSS)
    if ".adslot{" in s:
        print("ala-extra.css: already done")
        return
    write(CSS, s + CSS_BLOCK)
    print("ala-extra.css: patched")


def patch_sitemap():
    s = read(GEN)
    m = re.search(r"SKIP_DIRS = \{[^}]*\}", s)
    if not m:
        sys.exit("gen_sitemap.py: SKIP_DIRS not found")
    cur = m.group(0)
    new = cur
    for d in ("ala-ras-build", ".github"):
        if '"%s"' % d not in new:
            new = new.replace("}", ', "%s"}' % d)
    if new != cur:
        s = s[:m.start()] + new + s[m.end():]
        write(GEN, s)
        print("gen_sitemap.py: patched", new)
    else:
        print("gen_sitemap.py: already done")
    subprocess.run([sys.executable, GEN], cwd=ROOT, check=True)
    locs = re.findall(r"<loc>([^<]+)</loc>", read(os.path.join(ROOT, "sitemap.xml")))
    bad = [u for u in locs if "ala-ras-build" in u or "/pages_src/" in u]
    print("sitemap.xml: %d links, %d tool urls" % (len(locs), len(bad)))
    if bad:
        sys.exit("sitemap still lists the source tree")


if __name__ == "__main__":
    patch_render()
    patch_css()
    patch_sitemap()
    print("all fixes applied")
