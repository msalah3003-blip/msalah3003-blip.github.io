#!/usr/bin/env python3
"""Rebuild the المقالات section of each landing page from its blog's public Atom feed.

Run: python3 rebuild_articles.py [--out DIR]
Writes one file per changed page into DIR (default ./out) and prints a summary.
Nothing is uploaded: the files are the pages to commit.
"""
import re, sys, os, json, html, datetime, urllib.request

SITE = "https://msalah3003-blip.github.io"
FEED = "https://%s.blogspot.com/feeds/posts/default?max-results=12"

# page -> (blog, mode)  mode 'arts' = card list, 'list' = plain list (English page)
PAGES = {
    "future-world":            ("mostaqbal-alalam", "arts"),
    "mystery-puzzles":         ("ghumood-wa-alghaz", "arts"),
    "history-civilizations":   ("tarikh-hadarat", "arts"),
    "arabic-animal-world":     ("arabic-animal-world-ar", "arts"),
    "star-stories":            ("hekayat-alnojoom", "arts"),
    "english-bel-arabiyy":     ("english-bel-arabiyy", "arts"),
    "architecture-engineer":   ("architecture-engineer", "arts"),
    "little-hearts-world":     ("little-hearts-world-tv", "arts"),
    "simple-science":          ("simple-science-explained", "arts"),
    "oneworld-explained":      ("ulum-basita-science", "list"),
}

MONTHS = ["يناير","فبراير","مارس","أبريل","مايو","يونيو",
          "يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"]
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[ .'\-][A-Za-z0-9]+)*")

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (rebuild-articles)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def iso(s):
    return LATIN.sub(lambda m: '<bdi dir="ltr">%s</bdi>' % m.group(0), s)

def adate(d):
    y, m, dd = d.split("-")
    return "%d %s %s" % (int(dd), MONTHS[int(m) - 1], y)

def posts(blog):
    xml = get(FEED % blog)
    out = []
    for p in xml.split("<entry>")[1:]:
        t = re.search(r"<title[^>]*>([\s\S]*?)</title>", p)
        l = re.search(r"<link[^>]*rel=.alternate.[^>]*href=.([^\"']+).", p)
        d = re.search(r"<published>([^<]*)<", p)
        if t and l and d:
            out.append({"title": t.group(1).strip(), "link": l.group(1), "pub": d.group(1)[:10]})
    return out[:10]

def block_arts(blog, items):
    rows = []
    for i in items:
        t = iso(i["title"].replace("&", "&amp;").replace("<", "&lt;"))
        rows.append('<a href="%s" target="_blank" rel="noopener"><strong>%s</strong><span>%s</span></a>'
                    % (i["link"], t, adate(i["pub"])))
    rows.append('<a href="https://%s.blogspot.com/" target="_blank" rel="noopener">'
                '<strong>كل المقالات على المدونة</strong><span>%s</span></a>' % (blog, blog))
    return '<h2>المقالات</h2><div class="arts">' + "".join(rows) + "</div>"

def block_list(blog, items):
    lis = []
    for i in items:
        t = iso(i["title"].replace("&", "&amp;").replace("<", "&lt;"))
        lis.append('<li><a href="%s">%s</a> <span class="note">%s</span></li>' % (i["link"], t, adate(i["pub"])))
    return ('<h2>المقالات</h2>\n'
            '<p class="note">أحدث ما نُشر على المدونة العربية «عالم واحد»، بنفس الترتيب الزمني وبتواريخه.</p>\n'
            '<ul dir="rtl">\n' + "\n".join(lis) + "\n</ul>\n"
            '<p><a href="https://%s.blogspot.com/">كل المقالات على المدونة</a></p>' % blog)

def rebuild(page, blog, mode, outdir):
    src = get("%s/%s/?cb=%d" % (SITE, page, int(datetime.datetime.now().timestamp())))
    items = posts(blog)
    if not items:
        print("%-24s feed empty - section left as is" % page)
        return None
    if mode == "arts":
        pat = re.compile(r'<h2>المقالات</h2><div class="arts">.*?</div>', re.S)
        new = block_arts(blog, items)
    else:
        pat = re.compile(r'<h2>المقالات</h2>\n.*?<p><a href="https://[^"]+\.blogspot\.com/">كل المقالات على المدونة</a></p>', re.S)
        new = block_list(blog, items)
    if not pat.search(src):
        print("%-24s SECTION NOT FOUND - skipped" % page)
        return None
    out = pat.sub(lambda m: new, src, count=1)
    if out == src:
        print("%-24s unchanged (%d posts)" % (page, len(items)))
        return None
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, page + ".html")
    open(path, "w", encoding="utf-8").write(out)
    print("%-24s updated -> %s (%d posts)" % (page, path, len(items)))
    return path

def main():
    outdir = "./out"
    if "--out" in sys.argv:
        outdir = sys.argv[sys.argv.index("--out") + 1]
    changed = []
    for page, (blog, mode) in PAGES.items():
        try:
            p = rebuild(page, blog, mode, outdir)
            if p:
                changed.append(p)
        except Exception as e:
            print("%-24s FAILED: %s" % (page, e))
    print("\n%d page(s) changed. Commit the files in %s." % (len(changed), outdir))

if __name__ == "__main__":
    main()
