#!/usr/bin/env python3
"""English pages: /<slug>/en/ for any record that carries `langs.en`.

Three coordinated pieces, because a translated page is not just translated text:

1. `render_design.en_page()` — the article page in LTR English, reusing the same
   classes so the design does not fork. Head, nav and footer are English; the
   mast keeps the site's own name.
2. `render_new.write_pages()` — writes `slug/en/index.html` for every record with
   `langs.en`, from the same record list the Arabic pages come from.
3. `build_seo.py` — its hreflang block currently writes `ar` and `x-default` only
   and strips anything else, so an English page would ship without a language
   pairing. This adds `en` when the sibling page exists on disk, on both pages.

Run from the repository root:  python3 .github/en_pages.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
RN = os.path.join(ROOT, "ala-ras-build", "tools", "render_new.py")
SEO = os.path.join(ROOT, "ala-ras-build", "tools", "build_seo.py")

EN_FUNC = '''EN_CHROME = {
    'home': 'Home', 'all': 'All pages', 'sources': 'Sources', 'numbers': 'Key numbers',
    'context': 'Background', 'angle': "Our angle", 'related': 'Related pages',
    'read': 'min read', 'published': 'Published', 'meaning': 'What it means',
    'menu': 'Sections', 'ar': '\\u0627\\u0642\\u0631\\u0623 \\u0628\\u0627\\u0644\\u0639\\u0631\\u0628\\u064a',
}


def en_page(site, a, stories, prefix='../'):
    """\u0635\u0641\u062d\u0629 \u0627\u0644\u0645\u0642\u0627\u0644 \u0628\u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629: LTR\u060c \u0646\u0641\u0633 \u0627\u0644\u0643\u0644\u0627\u0633\u0627\u062a\u060c chrome \u0625\u0646\u062c\u0644\u064a\u0632\u064a \u0642\u0635\u064a\u0631."""
    global SENSITIVE_PAGE
    SENSITIVE_PAGE = True   # \u0645\u0641\u064a\u0634 \u0625\u0639\u0644\u0627\u0646\u0627\u062a \u0648\u0644\u0627 \u0648\u062d\u062f\u0627\u062a \u0639\u0644\u0649 \u0627\u0644\u0635\u0641\u062d\u0627\u062a \u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629 \u0644\u062d\u062f \u0645\u0627 \u062a\u062a\u0631\u0627\u062c\u0639
    d = dt(a)
    paras = ''.join(('<p class="lede">%s</p>' % esc(p)) if i == 0 else ('<p>%s</p>' % esc(p))
                    for i, p in enumerate(a.get('paras') or []))
    nums = ''
    if a.get('numbers'):
        nums = ('<div class="figures">' + ''.join(
            '<div class="row"><span class="k">%s</span><span class="v">%s</span></div>'
            % (esc(k), esc(v)) for k, v in a['numbers']) + '</div>')
    q = a.get('quote') or {}
    quote = ''
    if q.get('text'):
        quote = ('<div class="pull"><span class="qmark">\u201d</span><blockquote>%s</blockquote>'
                 '<cite>%s%s</cite>%s</div>') % (
            esc(q['text']), esc(q.get('speaker') or ''),
            (f' \u00b7 <a href="{attr(q["url"])}" rel="noopener nofollow" target="_blank">{esc(q.get("outlet") or "")}</a>'
             if q.get('url') else ''),
            (f'<p class="mean"><b>{EN_CHROME["meaning"]}</b>{esc(q.get("meaning"))}</p>'
             if q.get('meaning') else ''))
    srcs = ''.join(
        '<li><div><div class="t"><a href="%s" rel="noopener nofollow" target="_blank">%s</a></div>'
        '<div class="o">%s</div></div></li>' % (attr(s['url']), esc(s['title']), esc(s.get('outlet') or ''))
        for s in (a.get('sources') or []))
    sources = (f'<div class="srcs"><h4>{EN_CHROME["sources"]}</h4><ol>{srcs}</ol></div>') if srcs else ''
    angle = (f'<div class="ang"><span class="lab">{EN_CHROME["angle"]}</span><p>{esc(a["angle"])}</p></div>'
             if a.get('angle') else '')
    ctx = ''
    if a.get('context'):
        ctx = ('<div class="context"><h4>%s</h4><ul>%s</ul></div>' % (
            EN_CHROME['context'], ''.join('<li>%s</li>' % esc(c) for c in a['context'])))
    hero = ('<div class="hero"><figure><div class="shot r219"><div class="genplate">'
            '<span class="gmark">\u0639</span></div></div><figcaption>'
            '<span class="credit">Design panel by the site \u2014 not a picture of the event</span>'
            '</figcaption></figure></div>')
    ar_href = (prefix + a["ar_slug"] + "/") if a.get('ar_slug') else prefix
    body = (head(prefix, f'{a["title"]} \u00b7 {SITE_NAME}', a.get('dek') or a['title'])
            + '</head>\\n<body class="sensitive">'
            + f'<a class="skip" href="#main">Skip to content</a>'
            + f'<div class="top"><div class="wrap"><div class="nav-mini">'
              f'<a href="{prefix}">{EN_CHROME["home"]}</a>'
              f'<a href="{prefix}all/">{EN_CHROME["all"]}</a>'
              f'<a href="{ar_href}" hreflang="ar" lang="ar">{EN_CHROME["ar"]}</a></div></div></div>'
            + mast(prefix, datetime.now(CAIRO), live_pages(site) or len(stories), small=True)
            + f'<main id="main"><div class="wrap"><p class="crumbs">'
              f'<a href="{prefix}">{EN_CHROME["home"]}</a><span class="sl">\u203a</span>'
              f'<span>{esc(a.get("section_en") or a.get("section") or "")}</span></p>'
              f'<header class="ahead"><span class="kick">{esc(a.get("section_en") or "")}</span>'
              f'<h1>{esc(a["title"])}</h1>'
              f'<div class="stand"><p class="dek">{esc(a.get("dek") or "")}</p></div>'
              f'<div class="meta"><time datetime="{attr(a["published"])}">{d.strftime("%d %B %Y")}</time>'
              f'<span class="sep">\u00b7</span><span>{max(1, round(len(" ".join(a.get("paras") or [])) / 900))} {EN_CHROME["read"]}</span>'
              f'</div></header></div>'
            + hero
            + f'<div class="wrap"><div class="abody"><div><div class="prose">{paras}</div>'
              f'{quote}{ctx}{nums}{sources}{angle}</div></div></div>'
            + f'<footer><div class="wrap"><div class="fbottom">'
              f'<span>\u00a9 {datetime.now(CAIRO).year} {SITE_NAME}</span>'
              f'<span><a href="{ar_href}" hreflang="ar" lang="ar">{EN_CHROME["ar"]}</a></span>'
              f'</div></div></footer></main></body></html>')
    # head() \u0628\u064a\u0643\u062a\u0628 <html dir="rtl" lang="ar"> \u0648\u0627\u062d\u062f \u0644\u0644\u0645\u0648\u0642\u0639 \u0643\u0644\u0647\u061b \u0627\u0644\u0635\u0641\u062d\u0629 \u062f\u064a LTR.
    body = body.replace('<html dir="rtl" lang="ar">', '<html dir="ltr" lang="en">', 1)
    return body


'''

RN_OLD = """    for rec in recs:
        ar = (rec.get("langs") or {}).get("ar")
        if not ar:
            continue
        write(rec["slug"] + "/index.html", RD.article_page(site_dir, to_story(rec), stories))"""

RN_NEW = """    for rec in recs:
        ar = (rec.get("langs") or {}).get("ar")
        if not ar:
            continue
        write(rec["slug"] + "/index.html", RD.article_page(site_dir, to_story(rec), stories))
        # \u0627\u0644\u0646\u0633\u062e\u0629 \u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629: /<slug>/en/ \u2014 \u0645\u0646 \u0646\u0641\u0633 \u0627\u0644\u0633\u062c\u0644\u060c \u0648\u0628\u062a\u062a\u0643\u062a\u0628 \u0628\u0633 \u0644\u0648 \u0641\u064a\u0647 langs.en
        # المحتوى الإنجليزي بره عن langs: أي مفتاح جوه langs بيشغّل القالب القديم في gen.py،
        # وده مش التصميم اللي الموقع عليه دلوقتي.
        en = rec.get("en_content") or (rec.get("langs") or {}).get("en")
        if en:
            a_en = to_story(rec)
            a_en.update({"title": en.get("title", ""), "dek": en.get("dek", ""),
                         "paras": en.get("body") or [], "numbers": [[n[0], n[1]] for n in (en.get("numbers") or [])],
                         "quote": en.get("quote") or None, "angle": en.get("angle", ""),
                         "context": en.get("context") or [], "sources": en.get("sources") or [],
                         "ar_slug": rec["slug"], "published": rec.get("published_at")})
            write("en/" + rec["slug"] + "/index.html", RD.en_page(site_dir, a_en, stories, "../../"))"""

SEO_OLD = """        f'<link rel="alternate" hreflang="ar" href="{page.url}">',
        f'<link rel="alternate" hreflang="x-default" href="{page.url}">',"""

SEO_NEW = """        f'<link rel="alternate" hreflang="ar" href="{_ar_url}">',
        *([f'<link rel="alternate" hreflang="en" href="{_en_url}">'] if _en_url else []),
        f'<link rel="alternate" hreflang="x-default" href="{_ar_url}">',"""


SEO_INIT_OLD = """        self.slug = rel.split("/")[0] if self.depth else None"""
SEO_INIT_NEW = """        self.slug = rel.split("/")[0] if self.depth else None
        # هل فيه نسخة إنجليزية للصفحة دي على الشجرة؟ (en/<slug>/index.html)
        self.has_en = (rel.endswith("/index.html")
                       and os.path.exists(os.path.join(site, "en", rel)))"""


SEO_CALC_OLD = """    lines = [
        f"<title>{title}</title>","""
SEO_CALC_NEW = """    # العربي في الجذر والإنجليزي تحت /en/، والربط متبادل من النسختين.
    _self = page.url
    if page.rel.startswith("en/"):
        _ar_url = base + page.rel[3:].replace("index.html", "")
        _en_url = _self
    else:
        _ar_url = _self
        _en_url = (base + "en/" + page.rel.replace("index.html", "")) if getattr(page, "has_en", False) else None

    lines = [
        f"<title>{title}</title>","""


def patch(path, old, new, marker):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker in src:
        print(os.path.basename(path) + ": already patched")
        return
    if old not in src:
        sys.exit("::error::anchor not found in " + os.path.basename(path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new, 1))
    print(os.path.basename(path) + ": patched")


def main():
    patch(RD, "def bulletin_block(", EN_FUNC + "def bulletin_block(", "def en_page(")
    patch(RN, RN_OLD, RN_NEW, '"ar_slug": rec["slug"]')
    patch(SEO, SEO_INIT_OLD, SEO_INIT_NEW, "self.has_en")
    patch(SEO, SEO_CALC_OLD, SEO_CALC_NEW, "_ar_url = base + page.rel[3:]")
    patch(SEO, SEO_OLD, SEO_NEW, "hreflang=\"en\" href=\"{_en_url}\"")


if __name__ == "__main__":
    main()
