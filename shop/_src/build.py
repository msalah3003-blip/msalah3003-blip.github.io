#!/usr/bin/env python3
"""Open Shelf builder. One config per site (config/<id>.json), one products file
(data/products.json or data/<id>.products.json). Output goes to the repo root.
A product is a plain review until it carries an `affiliate` block:
  {"network","url","price":{"amount","currency","read_at","source"}}
Only then does the card show a seller link and a price with its date."""
import html, json, os, sys, datetime
ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_ID = sys.argv[1] if len(sys.argv) > 1 else "global"
cfg = json.load(open(os.path.join(ROOT, "config", SITE_ID + ".json"), encoding="utf-8"))
pf = os.path.join(ROOT, "data", SITE_ID + ".products.json")
if not os.path.exists(pf): pf = os.path.join(ROOT, "data", "products.json")
products = json.load(open(pf, encoding="utf-8"))["products"]
S = cfg["s"]; BASE = cfg["base"]; TODAY = datetime.date.today().isoformat()
PARENT = os.path.dirname(ROOT) if os.path.basename(ROOT) == "_src" else ROOT
OUT = PARENT if SITE_ID == "global" else os.path.join(PARENT, SITE_ID)
os.makedirs(OUT, exist_ok=True)
e = lambda t: html.escape(str(t), quote=True)
def linked(p): return bool(p.get("affiliate") and p["affiliate"].get("url"))

def shell(title, desc, body, path):
    nav = "".join('<a href="%s">%s</a>' % (h, e(t)) for h, t in [("index.html#shelf", S["browse"]), ("how-we-pick.html", S["how"]), ("disclosure.html", S["disclosure"])])
    return """<!DOCTYPE html>
<html lang="%s" dir="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:type" content="website">
<meta name="theme-color" content="#0F172A">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css?v=1">
</head>
<body>
<header class="top"><div class="wrap bar">
<a class="brand" href="index.html"><span class="mark"></span>%s</a>
<nav class="nav">%s</nav>
</div></header>
<main>
%s
</main>
<footer class="foot"><div class="wrap">
<p class="foot-line">%s</p>
<p class="foot-links"><a href="about.html">%s</a> · <a href="how-we-pick.html">%s</a> · <a href="disclosure.html">%s</a> · <a href="privacy.html">%s</a></p>
</div></footer>
<div class="ow-network">
<div class="ow-name">ONE WORLD</div>
<div class="ow-links"><a href="https://msalah3003-blip.github.io/">%s</a> · <a href="https://msalah3003-blip.github.io/about/">%s</a></div>
</div>
</body>
</html>
""" % (cfg["lang"], cfg["dir"], e(title), e(desc), BASE, path, e(title), e(desc), e(cfg["name"]), nav, body,
       e(cfg["tagline"]), e(S["about"]), e(S["how"]), e(S["disclosure"]), e(S["privacy"]), e(S["all_sites"]), e(S["about"]))

def status(p):
    if linked(p):
        a = p["affiliate"]; pr = a.get("price")
        price = ""
        if pr: price = '<p class="price">%s %s <span>%s %s</span></p>' % (e(pr["amount"]), e(pr["currency"]), e(S["price_read"]), e(pr["read_at"]))
        return '<div class="buy linked">%s<a class="btn" rel="sponsored noopener" href="%s">%s</a></div>' % (price, e(a["url"]), e(S["status_linked"]))
    return '<div class="buy review"><p class="tag">%s</p></div>' % e(S["status_review"])

def card(p):
    return ('<article class="card"><div class="glyph" aria-hidden="true">%s</div><div class="card-body"><p class="eyebrow">%s · %s</p>'
            '<h3><a href="%s.html">%s</a></h3><p>%s</p>%s</div></article>') % (
        e(p["maker"][0]), e(p["maker"]), e(cfg["categories"][p["category"]]), p["slug"], e(p["name"]), e(p["summary"]), status(p))

pages = {}
cats = "".join('<a class="chip" href="#c-%s">%s</a>' % (k, e(v)) for k, v in cfg["categories"].items() if any(p["category"] == k for p in products))
shelf = ""
for k, v in cfg["categories"].items():
    ps = [p for p in products if p["category"] == k]
    if ps: shelf += '<section id="c-%s" class="cat"><h2>%s</h2><div class="grid">%s</div></section>' % (k, e(v), "".join(card(p) for p in ps))
pages["index.html"] = shell(cfg["name"] + ": " + cfg["tagline"], cfg["intro"],
    '<section class="hero"><div class="wrap"><h1>%s</h1><p class="lead">%s</p><div class="chips">%s</div></div></section><div class="wrap" id="shelf">%s</div>' % (e(cfg["tagline"]), e(cfg["intro"]), cats, shelf), "")

for p in products:
    rows = "".join("<li>%s</li>" % e(s) for s in p["specs"])
    body = ('<div class="wrap prod"><p class="crumb"><a href="index.html">%s</a> / %s</p><h1>%s</h1><p class="eyebrow">%s</p><p class="lead">%s</p>%s%s'
            '<h2>%s</h2><ul class="specs">%s</ul><p class="note">%s</p>'
            '<h2>%s</h2><ul>%s</ul>'
            '<p class="source">%s: <a rel="noopener" href="%s">%s</a>, %s %s.</p></div>') % (
        e(cfg["name"]), e(p["name"]), e(p["name"]), e(p["maker"]), e(p["summary"]), status(p),
        "" if linked(p) else '<p class="note">%s</p>' % e(S["status_review_note"]),
        e(S["specs"]), rows, e(p["caveat"]), e(S["not_say"]), "".join("<li>%s</li>" % e(x) for x in S["not_say_items"]),
        e(S["source"]), e(p["source"]), e(p["source"]), e(S["read_on"]), e(p["read"]))
    if not linked(p):
        body = body.replace('</p></div>', '</p><p class="source"><a class="btn ghost" rel="noopener" href="%s">%s</a></p></div>' % (e(p["source"]), e(S["maker_page"])), 1) if False else body
    pages[p["slug"] + ".html"] = shell(p["name"] + " specification | " + cfg["name"], p["summary"], body, p["slug"] + ".html")

def text_page(key, title, paras):
    b = '<div class="wrap prose"><h1>%s</h1>%s</div>' % (e(title), "".join("<h2>%s</h2><p>%s</p>" % (e(h), e(t)) if h else "<p>%s</p>" % e(t) for h, t in paras))
    pages[key + ".html"] = shell(title + " | " + cfg["name"], paras[0][1][:150], b, key + ".html")
text_page("how-we-pick", S["how"], [
 ("", "Each product here is taken from the maker's own product page. We read the page in full and copy the specification as it is printed. The page address and the date we read it sit at the bottom of every product page."),
 ("What we leave out", "We do not print a price unless we read it from a seller's page on the day and can show the date. We do not give star ratings or scores, because we have not measured anything ourselves. We do not repeat a maker's speed claims as if they were test results."),
 ("What we choose to list", "We choose products with a published specification, from makers who document them in public. If a page does not state a fact, our page says it is not stated."),
 ("Corrections", "Makers change their pages. The read date tells you how old our copy is. If a page here is out of date, trust the maker's page over ours.")])
text_page("disclosure", S["disclosure"], [
 ("", "Some product pages may carry a link to a seller. If you buy through one of those links the seller may pay us a commission. It costs you nothing extra."),
 ("Right now", "No seller link on this site is live. Every product is a review only, with no Buy button. When a seller programme approves this site, the products it covers will gain a link marked as a seller link and a price with the date we read it."),
 ("What a commission does not change", "A product is listed because it has a published specification, not because it pays. A product with no link stays on the shelf.")])
text_page("privacy", S["privacy"], [
 ("", "This site does not use cookies, analytics, advertising scripts, fonts or other resources from outside its own address. Nothing you do on it is sent anywhere by the site."),
 ("Hosting", "The site is hosted on GitHub Pages. GitHub logs visitor IP addresses for security and operation under its own privacy statement. We do not see or use those logs."),
 ("Links out", "When you follow a link to a maker or a seller, that site has its own privacy practice.")])
text_page("about", S["about"], [
 ("", "Open Shelf is one site in the One World network. It is built from a template that makes one storefront per country, each in its own language, each listing only products that country's buyers can read about from the maker."),
 ("Who writes", "The pages are written and checked inside the One World network from the maker's own pages. They are not copied from a store, a review site or a marketplace.")])

for name, content in pages.items():
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(content)
urls = list(pages)
open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod></url>" % (BASE, "" if u == "index.html" else u, TODAY) for u in urls) + "</urlset>\n")
open(os.path.join(OUT, "robots.txt"), "w").write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
print("built", len(pages), "pages for", SITE_ID)
