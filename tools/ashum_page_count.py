#!/usr/bin/env python3
"""Keep the page count on دليل الأسهم honest, and make it derive from the sitemap.

The page said "٥٧ صفحة" in three places. That number came from the PDF's page count, not from
the site: the sitemap lists 33 URLs, nine of them English versions of Arabic pages, and three
are the site's own chrome (home, about, disclaimer). The Arabic content pages are the rest.

This counts them from ashum/sitemap.xml - the file that decides what the site actually
publishes - and writes the number into the page between markers, so it cannot drift again.
Run it after anything that adds or removes a page.

    python3 tools/ashum_page_count.py
    python3 tools/ashum_page_count.py --check
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITEMAP = ROOT / "ashum" / "sitemap.xml"
PAGE = ROOT / "ashum" / "index.html"
START = "<!--count:pages-->"
END = "<!--/count:pages-->"
# Every Arabic page counts, the site's own chrome included: it is a page a reader can open,
# and the number the page advertises is a page count, not a topic count.
CHROME = set()
AR = "٠١٢٣٤٥٦٧٨٩"


def arabic(n):
    return "".join(AR[int(d)] for d in str(n))


def count_pages():
    locs = re.findall(r"<loc>([^<]+)</loc>", SITEMAP.read_text(encoding="utf-8"))
    arabic_pages = []
    for url in locs:
        path = url.split("msalah3003-blip.github.io/ashum/", 1)[-1]
        path = path.split("?")[0]
        if path.rstrip("/").endswith("/en") or path.startswith("en/"):
            continue  # the English edition of an Arabic page
        if path.strip("/") in CHROME:
            continue
        if path.startswith("assets/") or path.endswith(".pdf"):
            continue
        arabic_pages.append(path)
    return len(arabic_pages), arabic_pages


def main():
    check = "--check" in sys.argv
    n, pages = count_pages()
    text = PAGE.read_text(encoding="utf-8")
    if START in text:
        out = re.sub(re.escape(START) + r".*?" + re.escape(END), START + arabic(n) + END, text, flags=re.S)
    else:
        # first run: mark the three places that carry the number
        out = text
        out, a = re.subn(r"(<p class=\"lede\">)٥٧( صفحة)", r"\1" + START + arabic(n) + END + r"\2", out, count=1)
        out, b = re.subn(r"(<span>)٥٧( صفحة</span>)", r"\1" + START + arabic(n) + END + r"\2", out, count=1)
        out, c = re.subn(r"(content=\"[^\"]{0,40})٥٧( صفحة)", r"\1" + START + arabic(n) + END + r"\2", out, count=1)
        if not (a and b and c):
            raise SystemExit("could not find all three places (lede %d, badge %d, meta %d)" % (a, b, c))
    if check:
        if out != text:
            print("ashum/index.html says %s; the sitemap says %d" % (
                (re.search(re.escape(START) + r"(.*?)" + re.escape(END), text) or [None, "?"])[1], n))
            return 1
        print("ashum/index.html says %s and the sitemap agrees (%d Arabic pages)" % (arabic(n), n))
        return 0
    PAGE.write_text(out, encoding="utf-8")
    print("ashum/index.html: %d Arabic content pages (%s)" % (n, arabic(n)))
    for p in pages:
        print("   ", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
