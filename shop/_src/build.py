#!/usr/bin/env python3
"""Open Shelf template builder. python3 build.py <id>. Config config/<id>.json,
products data/<id>.products.json (or data/products.json). A products file may carry
"inherit": true so entries only add translated text to products with the same slug in data/products.json.
A product is a plain review until it has an `affiliate` block {"network","url","price":{"amount","currency","read_at","source"}}."""
import html, json, os, sys, shutil, datetime, re
ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_ID = sys.argv[1] if len(sys.argv) > 1 else "global"
J = lambda *a: json.load(open(os.path.join(ROOT, *a), encoding="utf-8"))
cfg = J("config", SITE_ID + ".json"); S = cfg["s"]; BASE = cfg["base"]; CATS = cfg["categories"]
base_products = {p["slug"]: p for p in J("data", "products.json")["products"]}
pf = os.path.join(ROOT, "data", SITE_ID + ".products.json")
if os.path.exists(pf):
    raw = J("data", SITE_ID + ".products.json")["products"]
    products = []
    for r in raw:
        b = dict(base_products[r["slug"]]) if r.get("inherit") else {}
        b.update({k: v for k, v in r.items() if k != "inherit"}); b["_inherit"] = bool(r.get("inherit")); products.append(b)
else:
    products = [dict(p, _inherit=False) for p in base_products.values()]
IMG = J("data", "images.json")
TODAY = datetime.date.today().isoformat()
UPDATED = max(p["read"] for p in products)
# الأرقام في الصفحة كلها محسوبة من الداتا، مش مكتوبة بإيد
def dmy(s):
    import datetime as _d
    y, m, d = [int(x) for x in s.split("-")]
    return _d.date(y, m, d).strftime("%-d %b %Y")
AR_MONTHS = ["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"]
def dmy_ar(s):
    y, m, d = [int(x) for x in s.split("-")]
    return "%d %s %d" % (d, AR_MONTHS[m-1], y)
def tok(s):
    if not isinstance(s, str): return s
    return (s.replace("{date_ar}", dmy_ar(UPDATED)).replace("{n}", str(len(products)))
             .replace("{links}", str(len([p for p in products if p.get("affiliate") and p["affiliate"].get("url")])))
             .replace("{buy_pages}", str(len([p for p in products if p.get("affiliate") and p["affiliate"].get("product_link")])))
             .replace("{search_links}", str(len([p for p in products if p.get("affiliate") and p["affiliate"].get("url") and not p["affiliate"].get("product_link")])))
             .replace("{date}", dmy(UPDATED)))
S = {k: (tok(v) if isinstance(v, str) else ([tok(x) for x in v] if isinstance(v, list) else v)) for k, v in S.items()}
PARENT = os.environ.get("OUTROOT") or (os.path.dirname(ROOT) if os.path.basename(ROOT) == "_src" else ROOT)
OUT = PARENT if SITE_ID == "global" else os.path.join(PARENT, SITE_ID)
os.makedirs(OUT, exist_ok=True); os.makedirs(os.path.join(OUT, "img"), exist_ok=True)
e = lambda t: html.escape(str(t), quote=True)
bdi = lambda t: "<bdi>%s</bdi>" % e(t)
def linked(p): return bool(p.get("affiliate") and p["affiliate"].get("url"))
def ver():
    """The stylesheet's own hash, so a returning visitor gets the new file the moment it changes.
    A fixed number is forgotten (29 Dec: style.css changed twice while every page still said v=6)."""
    import hashlib
    with open(os.path.join(ROOT, "assets", "style.css"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]
def pcat(p): return CATS[p["category"]]
def imgfile(p):
    m = IMG.get(p["slug"])
    return m
def picture(p, big=False):
    m = imgfile(p)
    if m:
        fn = os.path.basename(m["file"])
        return '<img class="pic" src="img/%s" alt="%s" width="720" height="540" loading="lazy" decoding="async">' % (e(fn), e(p["name"]))
    return '<div class="pic tile" role="img" aria-label="%s"><span>%s</span></div>' % (e(S["art"]), e(S["no_photo_tile"]))
def credit_line(p):
    m = imgfile(p)
    if not m: return '<p class="credit">%s</p>' % e(S["art"])
    return '<p class="credit">%s %s %s, %s <a rel="noopener" href="%s">%s</a></p>' % (e(S["photo"]), e(S["credit_by"]), bdi(m["author"]), bdi(m["license"]), e(m["page"]), e(S["credit_lic"]))

def verjs():
    """Same for the script: its own hash, so a change to app.js reaches a returning visitor."""
    import hashlib
    with open(os.path.join(ROOT, "assets", "app.js"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]

PROTECT = ('rel="canonical"', 'rel="alternate"', 'class="ow-lang"', 'i18n.js',
           'id="ow-network"')
# ملاحظة 15 ديسمبر: JSON-LD بقى المولّد هو اللي بيكتبه بالكامل (Product/Offer/Breadcrumb)،
# فعدّ بلوكاته مش علامة على مسح شغل حد تاني.


def guard(new_html, live_path):
    """يرفض البناء لو الناتج الجديد هيمسح علامة موجودة في الصفحة المنشورة.

    المولّد مش صاحب كل حاجة في الصفحة: شبكة عالم واحد، وسوم canonical/hreflang،
    وسكربت i18n.js بتتضاف بأدوات تانية. البناء اللي بيمسحها بلا ما يقول بيدمّر شغل،
    فبيفشل هنا بصوت عالي وبيسرد اللي هيمسحه.
    """
    if not os.path.exists(live_path):
        return
    old = open(live_path, encoding="utf-8").read()
    lost = [t for t in PROTECT if old.count(t) > new_html.count(t)]
    if lost:
        raise SystemExit("البناء هيمسح من %s: %s — وقف بدل ما يمسح. لازم المولّد ينتج العلامات دي بنفسه." % (
            os.path.basename(live_path), ", ".join(lost)))


def alts(path):
    """hreflang: كل صفحة بتشاور على نفسها (en + x-default)، والعربية بتتضاف لو النسخة العربية موجودة."""
    en = BASE + ("" if path in ("", "index.html") else path)
    out = []
    ar_rel = "ar/index.html" if path in ("", "index.html") else "ar/" + path
    if os.path.exists(os.path.join(OUT, ar_rel)):
        out.append('<link rel="alternate" hreflang="ar" href="%s">' % (BASE + ("ar/" if path in ("", "index.html") else "ar/" + path)))
    out.append('<link rel="alternate" hreflang="en" href="%s">' % en)
    out.append('<link rel="alternate" hreflang="x-default" href="%s">' % en)
    return "\n".join(out) + "\n"


PAGES = {}
def shell(title, desc, body, path, bodyclass="", ld=None, crumbs=None, head_extra=""):
    ldj = ""
    allld = list(ld or [])
    cr = [(cfg["name"], BASE)] + [(n, BASE + u) for n, u in (crumbs or [])]
    allld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(cr)]})
    ldj = "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(x, ensure_ascii=False).replace("</", "<\\/") for x in allld)
    nav = "".join('<a href="%s">%s</a>' % (h, e(t)) for h, t in [("index.html#shelf", S["browse"]), ("compare.html", S["compare"]), ("how-we-pick.html", S["how"]), ("disclosure.html", S["disclosure"])])
    html = """<!DOCTYPE html>
<html lang="%s" dir="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
%s<link rel="canonical" href="%s%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:type" content="website">
<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-180.png"><meta property="og:image" content="https://msalah3003-blip.github.io/oneworld-explained/brand/8-og-1200x630-032cd484.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0F172A">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.%s.css">
<script src="app.%s.js" defer></script>
%s</head>
<body class="%s">
<header class="top"><div class="wrap bar">
<a class="brand" href="index.html"><span class="mark"></span>%s</a>
<nav class="nav">%s</nav>
</div></header>
<main>
%s
</main>
<footer class="foot"><div class="wrap">
<p class="foot-line">%s</p>
<p class="foot-line">%s %s</p>
<p class="foot-links"><a href="about.html">%s</a> · <a href="how-we-pick.html">%s</a> · <a href="disclosure.html">%s</a> · <a href="privacy.html">%s</a> · <a href="credits.html">%s</a></p>
</div></footer>
<div class="ow-network">
<div class="ow-name">ONE WORLD</div>
<div class="ow-links"><a href="/book/all-channels.html">%s</a> · <a href="https://msalah3003-blip.github.io/about/">%s</a></div>
</div>
<p class="ow-property" style="margin:14px 0;text-align:center"><a href="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/">على رأس كل دقيقة — آخر الأخبار مشروحة بالعربي</a></p>
</body>
</html>
""" % (cfg["lang"], cfg["dir"], e(title), e(desc), head_extra, BASE, path, e(title), e(desc), ver(), verjs(), ldj, bodyclass, e(cfg["name"]), nav, body,
       e(cfg["tagline"]), e(S["updated"]), e(UPDATED), e(S["about"]), e(S["how"]), e(S["disclosure"]), e(S["privacy"]), e(S["credits"]), e(S["all_sites"]), e(S["about"]))

    # رابط النسخة العربية في شريط التنقّل، زي الصفحة المنشورة
    if path in ("", "index.html") and os.path.exists(os.path.join(OUT, "ar", "index.html")):
        html = html.replace("</nav>", '<a href="ar/" hreflang="ar" lang="ar">العربية</a></nav>', 1)
    return html.replace('<meta property="og:title"', alts(path) + '<meta property="og:title"', 1)

def _fresh_hours():
    try:
        return float(J("data", "prices.json")["rule"]["fresh_hours"])
    except Exception:
        return 0.0


def price_is_fresh(pr):
    try:
        import datetime as _dt
        read = _dt.date.fromisoformat(str(pr.get("read_at", ""))[:10])
        return (_dt.date.today() - read).days * 24.0 <= _fresh_hours()
    except Exception:
        return False


def status(p):
    if linked(p):
        a = p["affiliate"]; pr = a.get("price"); price = ""
        if pr and price_is_fresh(pr):
            price = '<p class="price" dir="auto">%s %s%s <span dir="auto">%s %s</span></p>' % (e(pr["amount"]), e(pr["currency"]), (" " + e(pr["per"])) if pr.get("per") else "", e(S["price_read"]), e(pr["read_at"]))
        elif pr:
            price = '<p class="price stale" dir="auto">%s</p>' % e("السعر بيتأكد وقت الشراء")
        if a.get("out_of_stock"):
            # حالة تالتة: الصانع نفسه بيقول مش متوفر — الزرار بيقول الحقيقة ومش بيوعد بشراء
            return '<div class="buy linked">%s<a class="btn buybtn oos" rel="sponsored nofollow noopener" href="%s">%s</a></div>' % (price, e(a["url"]), e(S["status_out_of_stock"]))
        label = S["status_linked"] if a.get("product_link") else S["status_search_buy"]
        return '<div class="buy linked">%s<a class="btn buybtn" rel="sponsored nofollow noopener" href="%s">%s</a></div>' % (price, e(a["url"]), e(label))
    return '<div class="buy review"><p class="tag">%s</p></div>' % e(S["status_review"])

def card(p, new=False):
    cat = p["category"]
    hay = " ".join([p["name"], p["maker"], pcat(p)["name"]] + [x for x in p["facts"] if x]).lower()
    badge = '<span class="badge">%s</span>' % e(S["new"]) if new else ""
    facts = [x for x in p["facts"] if x]
    spec = facts[0] if facts else ""
    spec2 = facts[1] if len(facts) > 1 else ""
    return ('<article class="card c-%s" data-cat="%s" data-maker="%s" data-q="%s"><a class="pic-wrap" href="%s.html" tabindex="-1" aria-hidden="true">%s</a>%s<div class="card-body">'
            '<p class="eyebrow">%s · %s</p><h3><a href="%s.html">%s</a></h3>'
            '<p class="spec">%s</p><p class="spec sub">%s</p>%s</div></article>') % (
        cat, cat, e(p["maker"]), e(hay), p["slug"], picture(p), badge, bdi(p["maker"]), e(pcat(p)["name"]), p["slug"], bdi(p["name"]), bdi(spec), bdi(spec2), status(p))

DISC = '<p class="disc wrap">%s <a href="disclosure.html">%s</a></p>' % (e(S["disc_line"]), e(S["disclosure"]))
def bycat(k):
    ps = [p for p in products if p["category"] == k]
    # خلط الصانعين: كل صانع ياخد دوره، عشان أول صف ما يبقاش نفس الماركة
    buckets = {}
    for p in ps: buckets.setdefault(p["maker"], []).append(p)
    order = list(buckets.values()); out = []
    i = 0
    while any(order):
        for b in order:
            if b: out.append(b.pop(0))
        i += 1
    return out
live_cats = [k for k in CATS if bycat(k)]
makers = sorted({p["maker"] for p in products})


AUTHOR = {"@type": "Organization", "name": S["author_name"], "description": S["author_bio"], "url": BASE}
def itemlist(k):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": CATS[k]["name"], "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": BASE + p["slug"] + ".html", "name": p["name"]} for i, p in enumerate(bycat(k))]}
def product_ld(p):
    art = {"@context": "https://schema.org", "@type": "Article", "headline": p["name"] + ": " + S["glance"], "inLanguage": cfg["lang"], "datePublished": p["read"], "dateModified": p["read"], "author": AUTHOR, "publisher": AUTHOR, "mainEntityOfPage": BASE + p["slug"] + ".html", "citation": p["source"]}
    if not linked(p):
        # صفحة مراجعة بمواصفات بس: مفيش منتج للبيع، فمفيش Product schema خالص.
        art["about"] = {"@type": "Thing", "name": p["name"]}
        return [art]
    a = p["affiliate"]; pr = a.get("price")
    art["about"] = {"@type": "Product", "name": p["name"]}
    prod = {"@context": "https://schema.org", "@type": "Product", "name": p["name"], "brand": {"@type": "Brand", "name": p["maker"]}, "category": CATS[p["category"]]["name"], "url": BASE + p["slug"] + ".html", "description": p["summary"]}
    if a.get("image"):
        prod["image"] = [a["image"]]
    if pr:
        # السعر بيتكتب بس لما يكون مقروء من صفحة البائع — ومفيش offers من غير سعر.
        _offer = {"@type": "Offer", "priceCurrency": pr["currency"], "availability": ("https://schema.org/OutOfStock" if a.get("out_of_stock") else "https://schema.org/InStock"), "url": a["url"]}
        if price_is_fresh(pr):
            _offer["price"] = str(pr["amount"])
        prod["offers"] = _offer
    return [prod, art]

# -- index
chips = "".join('<a class="chip k-%s" href="cat-%s.html">%s <span>%d</span></a>' % (k, k, e(CATS[k]["name"]), len(bycat(k))) for k in live_cats)
ticker_items = "".join("<span>%s</span>" % e(t) for t in S["ticker"])
ticker = '<div class="ticker" aria-label="%s"><div class="ticker-in"><div class="tk">%s</div><div class="tk" aria-hidden="true">%s</div></div></div>' % (e(S["new"]), ticker_items, ticker_items)
spot = next((p for p in products if p["slug"] == S["b3_slug"]), products[0])
cmpcat = next((k for k in live_cats if len(bycat(k)) >= 2), live_cats[0])
banners = ('<div class="banners wrap">'
  '<a class="banner b-new" href="#shelf"><span class="bk">%s</span><strong>%s</strong><span>%s</span></a>'
  '<a class="banner b-cmp" href="compare.html"><span class="bk">%s</span><strong>%s</strong><span>%s</span></a>'
  '<a class="banner b-spot" href="%s.html"><span class="bk">%s</span><strong>%s</strong><span>%s</span></a></div>') % (
  e(S["b1_k"]), e(S["b1_h"]), e(S["b1_t"]), e(S["b2_k"]), e(S["b2_h"]), e(S["b2_t"]), spot["slug"], e(S["b3_k"]), e(S["b3_h"]), e(S["b3_t"]))
mk_opts = '<option value="">%s</option>' % e(S["all_makers"]) + "".join('<option value="%s">%s</option>' % (e(m), e(m)) for m in makers)
cat_btns = '<button type="button" class="fbtn on" data-cat="">%s</button>' % e(S["all"]) + "".join('<button type="button" class="fbtn k-%s" data-cat="%s">%s</button>' % (k, k, e(CATS[k]["name"])) for k in live_cats)
filters = ('<form class="filters wrap" role="search" onsubmit="return false"><label class="srch"><span>%s</span><input id="q" type="search" placeholder="%s" autocomplete="off"></label>'
           '<label class="mk"><span>%s</span><select id="mk">%s</select></label><div class="fbtns">%s</div><p class="count" id="count" aria-live="polite"></p></form>') % (
           e(S["search"]), e(S["search_ph"]), e(S["maker"]), mk_opts, cat_btns)
shelf = "".join('<section id="c-%s" class="cat k-%s" data-sec="%s"><div class="wrap"><h2><a href="cat-%s.html">%s</a></h2><p class="blurb">%s</p><div class="grid">%s</div></div></section>' % (
    k, k, k, k, e(CATS[k]["name"]), e(CATS[k]["blurb"]), "".join(card(p) for p in bycat(k))) for k in live_cats)
hero = ('<section class="hero"><span class="sh s1"></span><span class="sh s2"></span><span class="sh s3"></span><span class="sh s4"></span><div class="wrap hero-in"><p class="kick">%s</p><h1>%s</h1><p class="lead">%s</p><div class="chips">%s</div></div></section>') % (
    e(S["hero_k"]), e(cfg["tagline"]), e(cfg["intro"]), chips)
PAGES["index.html"] = shell(cfg["name"] + ": " + cfg["tagline"], cfg["intro"],
    hero + ticker + banners + '<div id="shelf">' + DISC + filters + '<p class="none wrap" id="none" hidden>%s</p>' % e(S["none"]) + shelf + "</div>", "", "home")

# -- category hubs + compare
def compare_table(ps, k):
    labels = CATS[k]["facts"]
    head = "".join('<th scope="col" data-col="%d"><a href="%s.html">%s</a></th>' % (i, p["slug"], bdi(p["name"])) for i, p in enumerate(ps))
    rows = ""
    for j, lab in enumerate(labels):
        cells = "".join('<td data-col="%d" class="v">%s</td>' % (i, bdi(p["facts"][j]) if p["facts"][j] else '<span class="ns">%s</span>' % e(S["not_stated"])) for i, p in enumerate(ps))
        rows += '<tr><th scope="row">%s</th>%s</tr>' % (e(lab), cells)
    src = "".join('<td data-col="%d"><a rel="noopener" href="%s">%s</a><br><span class="ns">%s %s</span></td>' % (i, e(p["source"]), e(S["maker_page"]), e(S["read_on"]), e(p["read"])) for i, p in enumerate(ps))
    rows += '<tr><th scope="row">%s</th>%s</tr>' % (e(S["source"]), src)
    toggles = "".join('<label class="tg"><input type="checkbox" class="coltog" data-col="%d" checked> %s</label>' % (i, bdi(p["name"])) for i, p in enumerate(ps))
    return '<div class="toggles"><span>%s</span>%s</div><div class="tablewrap"><table class="cmp"><thead><tr><th scope="col"></th>%s</tr></thead><tbody>%s</tbody></table></div>' % (e(S["pick_cols"]), toggles, head, rows)

for k in live_cats:
    ps = bycat(k); c = CATS[k]
    cl = ('<p><a class="btn ghost" href="compare-%s.html">%s: %s</a></p>' % (k, e(S["compare"]), e(c["name"]))) if len(ps) >= 2 else ""
    body = ('<section class="cathead k-%s"><span class="sh s2"></span><span class="sh s3"></span><div class="wrap"><p class="crumb"><a href="index.html">%s</a></p><h1>%s</h1><p class="lead">%s</p>%s</div></section>' + DISC + '<div class="wrap"><div class="grid">%s</div></div>') % (
        k, e(cfg["name"]), e(c["name"]), e(c["blurb"]), cl, "".join(card(p) for p in ps))
    PAGES["cat-%s.html" % k] = shell(c["name"] + " | " + cfg["name"], c["blurb"], body, "cat-%s.html" % k, "hub", ld=[itemlist(k)], crumbs=[(c["name"], "cat-%s.html" % k)])
    if len(ps) >= 2:
        body = ('<section class="cathead k-%s"><span class="sh s2"></span><div class="wrap"><p class="crumb"><a href="index.html">%s</a> / <a href="cat-%s.html">%s</a></p><h1>%s: %s</h1><p class="lead">%s</p></div></section><div class="wrap">%s<p class="note">%s</p></div>') % (
            k, e(cfg["name"]), k, e(c["name"]), e(S["compare_h"]), e(c["name"]), e(S["compare_lead"]), compare_table(ps, k), e(S["compare_note"]))
        PAGES["compare-%s.html" % k] = shell(S["compare_h"] + ": " + c["name"] + " | " + cfg["name"], S["compare_lead"], body, "compare-%s.html" % k, "cmpage", crumbs=[(c["name"], "cat-%s.html" % k), (S["compare_h"], "compare-%s.html" % k)])
body = '<section class="cathead k-all"><span class="sh s2"></span><div class="wrap"><h1>%s</h1><p class="lead">%s</p></div></section><div class="wrap"><ul class="cmplist">%s</ul></div>' % (
    e(S["compare_h"]), e(S["compare_lead"]), "".join('<li class="k-%s"><a href="compare-%s.html"><strong>%s</strong><span>%d</span></a></li>' % (k, k, e(CATS[k]["name"]), len(bycat(k))) for k in live_cats if len(bycat(k)) >= 2))
PAGES["compare.html"] = shell(S["compare_h"] + " | " + cfg["name"], S["compare_lead"], body, "compare.html", "hub", crumbs=[(S["compare_h"], "compare.html")])

# -- product pages
for p in products:
    c = CATS[p["category"]]
    glance = "".join('<div class="gl"><dt>%s</dt><dd>%s</dd></div>' % (e(lab), bdi(v) if v else '<span class="ns">%s</span>' % e(S["not_stated"])) for lab, v in zip(c["facts"], p["facts"]))
    full = ""
    if not p["_inherit"]:
        full = '<h2>%s</h2><ul class="specs">%s</ul>' % (e(S["specs"]), "".join("<li>%s</li>" % e(s) for s in p["specs"]))
    else:
        full = '<p class="note">%s</p>' % e(S["full_on_maker"])
    others = [q for q in bycat(p["category"]) if q["slug"] != p["slug"]]
    cmpl = '<p><a class="btn ghost" href="compare-%s.html">%s</a></p>' % (p["category"], e(S["compare"] + ": " + c["name"])) if len(bycat(p["category"])) >= 2 else ""
    body = ('<section class="cathead k-%s"><span class="sh s2"></span><div class="wrap"><p class="crumb"><a href="index.html">%s</a> / <a href="cat-%s.html">%s</a></p><h1>%s</h1><p class="eyebrow">%s</p></div></section>'
            '<div class="wrap prod"><div class="prod-top"><div class="prod-pic">%s%s</div><div><p class="lead">%s</p>%s%s</div></div>'
            '<h2>%s</h2><dl class="glance">%s</dl>%s<p class="note">%s</p>%s'
            '<h2>%s</h2><ul>%s</ul>'
            '<p class="source">%s: <a rel="noopener" href="%s">%s</a>, %s %s.</p><p><a class="btn ghost" rel="noopener" href="%s">%s</a></p></div>') % (
        p["category"], e(cfg["name"]), p["category"], e(c["name"]), bdi(p["name"]), bdi(p["maker"]),
        picture(p, True), credit_line(p), e(p["summary"]), status(p), "" if linked(p) else '<p class="note">%s</p>' % e(S["status_review_note"]),
        e(S["glance"]), glance, full, e(p["caveat"]), cmpl,
        e(S["not_say"]), "".join("<li>%s</li>" % e(x) for x in S["not_say_items"]),
        e(S["source"]), e(p["source"]), e(p["source"]), e(S["read_on"]), e(p["read"]), e(p["source"]), e(S["maker_page"]))
    if linked(p): body = body.replace('<h1>', '<h1>', 1).replace('</section><div class="wrap prod">', '</section>' + DISC + '<div class="wrap prod">', 1)
    body = body.replace('<div class="wrap prod">', '<div class="wrap prod"><p class="byline">%s %s. %s · %s <time datetime="%s">%s</time></p>' % (e(S["by"]), bdi(S["author_name"]), e(S["author_bio"]), e(S["updated"]), e(p["read"]), e(p["read"])), 1)
    PAGES[p["slug"] + ".html"] = shell(p["name"] + " | " + cfg["name"], p["summary"], body, p["slug"] + ".html", "product", ld=product_ld(p), crumbs=[(c["name"], "cat-%s.html" % p["category"]), (p["name"], p["slug"] + ".html")])

# -- text pages
def text_page(key):
    t = cfg["pages"][key]; paras = t["paras"]
    b = '<section class="cathead k-all"><span class="sh s2"></span><div class="wrap"><h1>%s</h1></div></section><div class="wrap prose">%s</div>' % (e(t["title"]), "".join("<h2>%s</h2><p>%s</p>" % (e(h), e(x)) if h else "<p>%s</p>" % e(x) for h, x in paras))
    PAGES[key + ".html"] = shell(t["title"] + " | " + cfg["name"], paras[0][1][:150], b, key + ".html", "text", crumbs=[(t["title"], key + ".html")])
for key in cfg["pages"]: text_page(key)
cr = "".join('<li><a href="%s.html">%s</a>: %s %s, %s, <a rel="noopener" href="%s">%s</a></li>' % (p["slug"], bdi(p["name"]), e(S["credit_by"]), bdi(IMG[p["slug"]]["author"]), bdi(IMG[p["slug"]]["license"]), e(IMG[p["slug"]]["page"]), e(S["credit_lic"])) for p in products if p["slug"] in IMG)
PAGES["credits.html"] = shell(S["credits"] + " | " + cfg["name"], S["credit_intro"], '<section class="cathead k-all"><span class="sh s2"></span><div class="wrap"><h1>%s</h1></div></section><div class="wrap prose"><p>%s</p><ul>%s</ul></div>' % (e(S["credits"]), e(S["credit_intro"]), cr), "credits.html", "text", crumbs=[(S["credits"], "credits.html")])

OWLANG = ('<nav class="ow-lang" aria-label="Language" dir="ltr" style="padding:10px 16px;font:14px/1.6 system-ui,sans-serif;'
           'text-align:center;background:#eef3f5;color:#1a1a1a;border-bottom:1px solid #dbe4e8">'
           '<a href="%s" hreflang="ar" lang="ar">العربية</a> · '
           '<span class="ow-lang-on" aria-current="true" style="font-weight:700">English</span></nav>')
I18N = ('<!-- page counter: /i18n.js counts one page open per load, key from the path -->\n'
        '<script src="https://msalah3003-blip.github.io/i18n.js" defer></script>\n')

# -- ads: these blocks are injected into the built pages by the ads line, not by this generator.
# The build carries them over from the page already on disk, and a gate afterwards fails the
# build if any page comes out with fewer blocks than it had.
AD_PATTERNS = [
    re.compile(r"<script>\(function\(s\)\{s\.dataset\.zone=.*?</script>", re.S),
    re.compile(r'<section data-ow-sub="(?:intro|end)".*?</section>', re.S),
    re.compile(r'(?:<!--[^\n]*-->\s*)?<div class="ad-slot ad-slot-[a-z-]+".*?</div>', re.S),
]


# -- blocks this generator does not own but must not lose -----------------------
# "اقرأ كمان على الموقع" navs and the AD SLOT placeholders are added to the published
# pages by another tool, after this build. The build used to rewrite the page without
# them and call itself a success: 146 shop pages lost them on 28 Dec 2026
# (coordination#1553). They are carried over from the page on disk, and the build fails
# if any page comes out with fewer of them than it had.
EXTRA_PATTERNS = [
    re.compile(r'<nav class="ow-more".*?</nav>', re.S),
    re.compile(r'<!--[^\n]*AD SLOT[^\n]*-->', re.S),
]


def extra_spans(html_text):
    spans = []
    for pat in EXTRA_PATTERNS:
        for m in pat.finditer(html_text):
            spans.append((m.start(), m.end()))
    spans.sort()
    merged = []
    for s, e in spans:
        if merged and s < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
        else:
            merged.append((s, e))
    return merged


def extra_count(html_text):
    return len(extra_spans(html_text))


def extract_extras(html_text):
    out = []
    for s, e in extra_spans(html_text):
        anchor = html_text[max(0, s - 90):s].strip()
        out.append((anchor[-70:], html_text[s:e]))
    return out


def ad_spans(html_text):
    spans = []
    for pat in AD_PATTERNS:
        for m in pat.finditer(html_text):
            spans.append((m.start(), m.end()))
    spans.sort()
    merged = []
    for s, e in spans:
        if merged and s < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
        else:
            merged.append((s, e))
    return merged


def ad_count(html_text):
    return len(ad_spans(html_text))


def extract_ads(html_text):
    out = []
    for s, e in ad_spans(html_text):
        anchor = html_text[max(0, s - 90):s].strip()
        out.append((anchor[-70:], html_text[s:e]))
    return out


def restore_ads(content, blocks, where=""):
    """Put each ad block back where it was, in document order. If the text before a block
    changed, it goes before </main> rather than being dropped."""
    cursor = 0
    placed = {}
    for anchor, block in blocks:
        placed[block] = placed.get(block, 0) + 1
        if content.count(block) >= placed[block]:
            cursor = max(cursor, content.rindex(block) + len(block))
            continue
        pos = content.find(anchor, cursor) if anchor else -1
        if pos < 0 and anchor:
            pos = content.find(anchor)
            if 0 <= pos < cursor:
                pos = -1
        if pos >= 0:
            cut = pos + len(anchor)
        else:
            target = "</body>" if "ad-slot-footer" in block else "</main>"
            cut = content.rfind(target)
            if cut < 0:
                cut = len(content)
            print("  ad block re-anchored in %s" % where)
        content = content[:cut] + block + content[cut:]
        cursor = cut + len(block)
    return content



def keep_external(content, old, name):
    """يحافظ على الحاجات اللي بتتضاف بأدوات تانية: شريط اللغة (ow-lang) وعدّاد i18n.js."""
    if "ow-lang" in old and "ow-lang" not in content:
        ar_rel = "ar/index.html" if name == "index.html" else "ar/" + name
        if os.path.exists(os.path.join(OUT, ar_rel)):
            i = content.index("<body")
            j = content.index(">", i) + 1
            content = content[:j] + "\n" + OWLANG % (BASE + ar_rel + "?lang=ar") + content[j:]
    if "i18n.js" in old and "i18n.js" not in content:
        content = content.replace("</body>", I18N + "</body>", 1)
    return content



# -- price comparison pages (data/prices.json) ---------------------------------
PRC = J("data", "prices.json")
FRESH_H = PRC["rule"]["fresh_hours"]


def pdate(s):
    y, m, d = [int(x) for x in s.split("-")]
    return datetime.date(y, m, d)


def money(r):
    return '<bdi dir="auto">%s %s</bdi>' % (r["price"], r["currency"])


def price_page(prod):
    rows = prod.get("rows") or []
    today = datetime.date.today()
    fresh = [r for r in rows if (today - pdate(r["verified_at"])).total_seconds() / 3600.0 <= FRESH_H]
    cheapest = min(fresh, key=lambda r: float(r["price"])) if fresh else None
    trs = []
    for r in rows:
        is_fresh = r in fresh
        if not is_fresh:
            diff = '<span class="ns">%s</span>' % e(S["price_not_current"])
        elif len(fresh) < 2:
            diff = '<span class="ns">%s</span>' % e(S["price_no_compare"])
        elif r is cheapest:
            diff = "<b>%s</b>" % e(S["price_cheapest"])
        else:
            extra = float(r["price"]) - float(cheapest["price"])
            diff = "+%.2f %s" % (extra, r["currency"])
        links = '<a rel="noopener" href="%s">%s</a>' % (e(r["url"]), e(S["price_source"]))
        if r.get("buy_url"):
            links += ' · <a rel="sponsored nofollow noopener" href="%s">%s</a>' % (e(r["buy_url"]), e(S["price_buy"]))
        trs.append('<tr><th scope="row">%s</th><td>%s%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                       bdi(r["store"]), money(r), (" " + e(r["per"])) if r.get("per") else "",
                       '<time datetime="%s">%s</time>%s' % (r["verified_at"], r["verified_at"], "" if is_fresh else ' <span class="ns">(%s)</span>' % e(S["price_stale_tag"])),
                       diff, links))
    shop_slug = p_slug = prod["slug"]
    in_shop = any(x["slug"] == p_slug for x in products)
    back = ('<a class="btn ghost" href="%s.html">%s</a>' % (p_slug, e(S["price_back"]))) if in_shop else ""
    indexable = len(fresh) >= 2
    if len(fresh) >= 2:
        verdict = S["price_verdict"].replace("{store}", cheapest["store"]).replace("{price}", money(cheapest)).replace("{date}", cheapest["verified_at"])
    elif len(fresh) == 1:
        verdict = S["price_one_store"]
    else:
        verdict = S["price_none_fresh"]
    body = ('<section class="cathead k-all"><span class="sh s2"></span><div class="wrap"><p class="crumb"><a href="index.html">%s</a> / <a href="%s.html">%s</a></p>'
            '<h1>%s</h1><p class="lead">%s</p></div></section><div class="wrap prose">'
            '<p class="note">%s</p><div class="tablewrap"><table class="cmp"><thead><tr><th scope="col">%s</th><th scope="col">%s</th><th scope="col">%s</th><th scope="col">%s</th><th scope="col"></th></tr></thead><tbody>%s</tbody></table></div>'
            '<p class="note">%s</p><p>%s</p><p class="source">%s</p></div>') % (
        e(cfg["name"]), p_slug, e(prod["name"]), bdi(prod["name"]), e(S["price_lead"]), e(PRC["rule"]["note"]),
        e(S["price_store"]), e(S["price_price"]), e(S["price_checked"]), e(S["price_diff"]), "".join(trs),
        e(verdict), back, e(PRC["note"]))
    path = "price-%s.html" % p_slug
    return path, shell("%s: %s | %s" % (prod["name"], S["price_h"], cfg["name"]), S["price_lead"], body, path, "cmpage",
                       crumbs=[(S["price_h"], path)],
                       head_extra=("" if indexable else '<meta name="robots" content="noindex,follow">\n'))


for match in PRC["products"]:
    path, content = price_page(match)
    PAGES[path] = content

AD_BASELINE = {}
_bl = os.path.join(ROOT, "data", "ad-baseline.json")
if os.path.exists(_bl):
    AD_BASELINE = (json.load(open(_bl, encoding="utf-8")) or {}).get(SITE_ID, {})
AD_FAIL = []
AD_NEW = []
EXTRA_FAIL = []


def ad_family(name):
    if name == "index.html":
        return "index"
    for pref in ("cat-", "compare-", "price-"):
        if name.startswith(pref):
            return pref
    if name in ("about.html", "privacy.html", "disclosure.html", "how-we-pick.html", "credits.html"):
        return "text"
    return "product"


AD_DONORS = {}
for _n in PAGES:
    _p = os.path.join(OUT, _n)
    if os.path.exists(_p):
        _old = open(_p, encoding="utf-8").read()
        if ad_count(_old):
            AD_DONORS.setdefault(ad_family(_n), extract_ads(_old))
# لو مفيش صفحة على القرص تاخد منها (بناء من نضيف)، البلوكات بتيجي من اللقطة المحفوظة
_ab = os.path.join(ROOT, "data", "ad-blocks.json")
if os.path.exists(_ab):
    _snap = (json.load(open(_ab, encoding="utf-8")) or {}).get(SITE_ID, {})
    for _k, _v in _snap.items():
        AD_DONORS.setdefault(_k, [(a, b) for a, b in _v])
for name, content in PAGES.items():
    live = os.path.join(OUT, name)
    old = open(live, encoding="utf-8").read() if os.path.exists(live) else ""
    before = ad_count(old)
    if old:
        content = keep_external(content, old, name)
        if extra_count(old):
            content = restore_ads(content, extract_extras(old), name)
        if ad_count(old):
            content = restore_ads(content, extract_ads(old), name)
        elif ad_family(name) in AD_DONORS:
            content = restore_ads(content, AD_DONORS[ad_family(name)], name)
    elif ad_family(name) in AD_DONORS:
        # صفحة جديدة: بتاخد بلوكات الإعلان من صفحة من نفس النوع موجودة على القرص
        content = restore_ads(content, AD_DONORS[ad_family(name)], name)
    ex_before = extra_count(old)
    ex_after = extra_count(content)
    if ex_before and ex_after < ex_before:
        # الصفحة اللي على القرص فيها بلوك مش من المولّد والناتج الجديد ناقصه:
        # منكتبهاش خالص بدل ما نمسحه، والبناء يفشل ويقول أي صفحة وأي عدد.
        EXTRA_FAIL.append((name, ex_before, ex_after))
        continue
    after = ad_count(content)
    expected = max(before, AD_BASELINE.get(name, 0))
    if after < expected:
        AD_FAIL.append((name, expected, after))
    guard(content, live)
    open(live, "w", encoding="utf-8").write(content)
    if after == 0:
        AD_NEW.append(name)

if EXTRA_FAIL:
    print("BUILD FAILED: blocks this generator does not own would be lost", file=sys.stderr)
    for name, had, now in EXTRA_FAIL:
        print("  %s: had %d ow-more/AD SLOT blocks, built %d — page not written" % (name, had, now), file=sys.stderr)
    print("the ow-more navs and AD SLOT comments are written after this build by another tool;"
          " the build must carry them over, not drop them (coordination#1553)", file=sys.stderr)
    sys.exit(2)
if AD_FAIL:
    print("BUILD FAILED: ad blocks missing (nothing is published)", file=sys.stderr)
    for name, expected, after in AD_FAIL:
        print("  %s: expected %d, built %d" % (name, expected, after), file=sys.stderr)
    print("fix the page or, if the drop is intended, update data/ad-baseline.json", file=sys.stderr)
    sys.exit(1)
if AD_NEW:
    print("note: %d pages built with no ad blocks (nothing on disk to carry them from): %s"
          % (len(AD_NEW), ", ".join(sorted(AD_NEW)[:6])))
for f in ["style.css", "app.js", "favicon.svg"] + ["art-%s.svg" % k for k in CATS]:
    shutil.copy(os.path.join(ROOT, "assets", f), os.path.join(OUT, f))
# 2026-12-29: the stylesheet and the script also ship under their own hash in the name, because a
# query string is not a cache key here - GitHub Pages ignores it, so style.css?v=hash served the
# previous file under the new name. A new path cannot be served from an old cache entry.
for src, dst in (("style.css", "style.%s.css" % ver()), ("app.js", "app.%s.js" % verjs())):
    shutil.copy(os.path.join(ROOT, "assets", src), os.path.join(OUT, dst))
for p in products:
    m = IMG.get(p["slug"])
    if m: shutil.copy(os.path.join(ROOT, m["file"]), os.path.join(OUT, "img", os.path.basename(m["file"])))
# sitemap.xml و robots.txt: الـsitemap بيتولّد بـ make_sitemap.py بعد البناء (بيقرأ الشجرة
# الفعلية ويستثني الصفحات اللي لسه من غير سعر ومصدر)، عشان البناء ما يمسحش صفحات مش من عنده.
open(os.path.join(OUT, "robots.txt"), "w").write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
print("built", len(PAGES), "pages for", SITE_ID)
