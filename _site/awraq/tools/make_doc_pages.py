#!/usr/bin/env python3
"""يبني صفحات الأوراق المفردة من content/docs.json + هيكل index.html.

السبب: الصفحات دي كانت نسخ من index.html بأرتيكل مقطوع ووسم إغلاق main مكرر.
السكربت بياخد الهيدر والفوتر من index.html (عشان الهوية وشريط اللغة وروابط
الموقع وبلوك ONE WORLD تفضل زي ما هي)، ويحط مقال ورقة واحدة جواه.

    python3 tools/make_doc_pages.py

تاريخ «فُحص في» بييجي من content/docs.json، مش من تاريخ النهارده.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build as B  # noqa: E402  (iso/esc/ardate/doc)

FILES = {
    "passport": "passport.html",
    "criminal": "criminal-record.html",
    "nid": "national-id-renewal.html",
    "birth": "birth-certificate.html",
    "vital": "civil-records.html",
    "firstid": "national-id-first.html",
    "poa": "power-of-attorney.html",
    "centers": "service-centres.html",
}
BASE = "https://msalah3003-blip.github.io/awraq/"

LD = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebPage",'
      '"url":"%s","name":"%s","inLanguage":"ar",'
      '"isPartOf":{"@id":"https://msalah3003-blip.github.io/#website"},'
      '"publisher":{"@id":"https://msalah3003-blip.github.io/#org"},'
      '"description":"%s"}</script>')


def main():
    data = json.load(open(os.path.join(ROOT, "content", "docs.json"), encoding="utf-8"))
    docs = data["docs"]
    checked = B.ardate(data["checked"])
    hub = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    head0 = hub[:hub.index('<main class="wrap">')]
    # قسم الأرقام على الرئيسية بس، فلازم رابط الشريط العلوي يشاور عليها
    head0 = head0.replace('href="#numbers"', 'href="./#numbers"')
    tail = hub[hub.index('<footer class="site">'):]

    for d in docs:
        fn = FILES[d["id"]]
        url = BASE + fn
        title = "%s · أوراق · عالم واحد" % d["title"]
        desc = d["who"]
        head = head0
        head = re.sub(r'<link rel="canonical" href="[^"]*">',
                      '<link rel="canonical" href="%s">' % url, head, count=1)
        head = re.sub(r"<title>.*?</title>", "<title>%s</title>" % title, head, flags=re.S)
        head = re.sub(r'<meta name="description" content="[^"]*">',
                      '<meta name="description" content="%s">' % desc, head, count=1)
        head = re.sub(r'<meta property="og:title" content="[^"]*">',
                      '<meta property="og:title" content="%s">' % title, head, count=1)
        head = re.sub(r'<meta property="og:description" content="[^"]*">',
                      '<meta property="og:description" content="%s">' % desc, head, count=1)
        head = re.sub(r'<script type="application/ld\+json">.*?</script>',
                      LD % (url, title, desc), head, flags=re.S)

        art = re.sub(r"<h2>.*?</h2>", "", B.doc(d, checked), count=1, flags=re.S)
        art = art.replace('<article class="doc" id="%s">' % d["id"], '<article class="doc">', 1)
        sibs = [x for x in docs if x["id"] != d["id"]][:4]
        links = " · ".join('<a href="%s">%s</a>' % (FILES[x["id"]], B.esc(x["title"])) for x in sibs)
        body = ('<main class="wrap">\n'
                '<p class="crumb"><a href="./">دليل الأوراق الرسمية</a></p>\n'
                '<h1>%s <span class="tag">%s</span></h1>\n' % (B.esc(d["title"]), B.esc(d["tag"]))
                + art
                + '\n<p class="related">ذو صلة: %s · <a href="paying.html">الدفع الإلكتروني</a>'
                  ' · <a href="./">كل الأوراق</a></p>\n</main>\n' % links)
        open(os.path.join(ROOT, fn), "w", encoding="utf-8").write(head + body + tail)
        print("wrote", fn)


if __name__ == "__main__":
    main()
