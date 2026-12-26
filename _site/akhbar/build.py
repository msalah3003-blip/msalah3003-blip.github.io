#!/usr/bin/env python3
"""يبني صفحة أخبار بخمسة أسطر من content/news.json."""
import html, json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
LRI, PDI = "\u2068", "\u2069"
ISO_RE = re.compile(r"([A-Za-z][A-Za-z0-9 .,:/\-']*[A-Za-z0-9]|[0-9]+(?:[.,:/%][0-9]+)*)")
FOOTER_CSS = """
footer.site{border-top:1px solid var(--line);margin-top:30px;padding:18px 0 40px;color:var(--muted);font-size:14px}
footer.site .wrap.wide{max-width:760px;margin:0 auto;padding:0 18px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
footer.site a{color:var(--accent-2);text-decoration:none}
footer.site .spacer{margin-inline-start:auto}
"""
ABOUT = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>عن الموقع · {name} · عالم واحد</title>
<meta name="description" content="عن {name}: ما يقدمه، الخصوصية، والتواصل. · عالم واحد">
<meta name="theme-color" content="{theme}">
<link rel="stylesheet" href="style.css">
<link rel="icon" type="image/svg+xml" href="assets/brand/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="assets/brand/favicon-32.png">
<link rel="apple-touch-icon" sizes="192x192" href="assets/brand/favicon-192.png">
</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">{name}<span>.</span></a><nav><a href="./">الرئيسية</a></nav></div></header>
<main class="wrap">
<h1>عن {name}</h1>
<p class="lead">{desc}</p>
<h2 id="about">ما هذا الموقع</h2>
<p>{about}</p>
<h2 id="privacy">الخصوصية</h2>
<ul>
<li>لا يجمع الموقع أي بيانات عن الزوار: لا أسماء ولا بريد ولا عناوين.</li>
<li>لا ملفات تعريف (كوكيز) ولا تتبّع ولا إحصاءات ولا إعلانات.</li>
<li>لا مشاركة لأي بيانات مع أي طرف ثالث، لأنه لا توجد بيانات تُشارك.</li>
<li>الروابط الخارجية تفتح عند أصحابها، وسياستهم هي التي تسري هناك.</li>
</ul>
<h2 id="contact">تواصل</h2>
<p>لأي سؤال أو تصحيح: <a href="https://t.me/Oneworldbyai"><bdi>t.me/Oneworldbyai</bdi></a>.</p>
<p class="src">آخر تحديث: {updated}</p>
</main>
{footer}
</body>
</html>"""


def footer(name, short, updated):
    return ('<footer class="site"><div class="wrap wide">\n'
            '  <span>%s · %s</span>\n'
            '  <a href="about.html">عن الموقع</a>\n'
            '  <a href="about.html#privacy">الخصوصية</a>\n'
            '  <a href="about.html#contact">تواصل</a>\n'
            '  <span class="spacer">آخر تحديث: %s</span>\n'
            '</div></footer>' % (name, short, updated))



I18N_SRC = "https://msalah3003-blip.github.io/i18n.js?v=7443d7a2"
ESTATE = '<nav aria-label="روابط الموقع" style="max-width:1120px;margin:40px auto 24px;padding:18px 20px;border-top:1px solid rgba(255,255,255,.14);display:flex;flex-wrap:wrap;gap:10px 18px;font-family:\'Cairo\',system-ui,sans-serif;font-size:14px;line-height:1.9">\n<a href="/book/all-channels.html">الرئيسية</a><a href="/akhbar/">أخبار</a><a href="/awraq/">أوراق</a><a href="/videos.html">فيديو</a><a href="/portfolio/">أعمال</a><a href="/about/">من نحن</a><a href="/privacy.html">الخصوصية</a><a href="/terms.html">الشروط</a>\n</nav>'
OW = '<div id="ow-network" style="max-width:1000px;margin:36px auto 18px;padding:20px 18px 0;border-top:1px solid rgba(128,128,128,.32);text-align:center;font-size:15px;line-height:1.9;direction:rtl">\n<div style="font-weight:700;font-size:17px">عالم واحد</div>\n<div style="font-size:12px;letter-spacing:.14em;opacity:.65;margin-top:2px">ONE WORLD</div>\n<div style="margin-top:10px;opacity:.85"><a href="/book/all-channels.html">كل المواقع</a> · <a href="https://msalah3003-blip.github.io/about/">من نحن</a> · <a href="https://msalah3003-blip.github.io/#channels">القنوات</a> · <a href="https://msalah3003-blip.github.io/#blogs">المدونات</a></div>\n<div style="margin-top:8px;font-size:13px;opacity:.6">مواقع وقنوات تشرح العلوم والتاريخ والقصص واللغة والتقنية ببساطة، وكل رقم فيه مصدره.</div>\n</div>'
LD_ABOUT = '{"@context": "https://schema.org", "@type": "WebPage", "@id": "https://msalah3003-blip.github.io/akhbar/about.html#webpage", "url": "https://msalah3003-blip.github.io/akhbar/about.html", "name": "عن الموقع · أخبار بخمسة أسطر · عالم واحد", "inLanguage": "ar", "isPartOf": {"@id": "https://msalah3003-blip.github.io/#website"}, "publisher": {"@id": "https://msalah3003-blip.github.io/#org"}, "description": "عن أخبار بخمسة أسطر: ما يقدمه، الخصوصية، والتواصل."}'
AR = "https://msalah3003-blip.github.io/akhbar/"
EN_BASE = "https://msalah3003-blip.github.io/en/akhbar/"
EN = EN_BASE + "index.html"


def alts(page="index.html"):
    """hreflang للنسخة الإنجليزية، بشرط إنها موجودة فعلاً في المستودع، لنفس الصفحة."""
    if not os.path.exists(os.path.join(ROOT, "..", "en", "akhbar", page)):
        return ""
    return ('<link rel="alternate" hreflang="ar" href="' + AR + page + '">\n'
            '<link rel="alternate" hreflang="en" href="' + EN_BASE + page + '">\n'
            '<link rel="alternate" hreflang="x-default" href="' + AR + page + '">\n')


def bar(page="index.html"):
    if not alts(page):
        return ""
    return ('<nav class="ow-lang" aria-label="Language" dir="rtl" style="padding:10px 16px;'
            'font:14px/1.6 system-ui,sans-serif;text-align:center;background:#eef3f5;color:#1a1a1a;'
            'border-bottom:1px solid #dbe4e8"><span class="ow-lang-on" aria-current="true" '
            'style="font-weight:700">العربية</span> · '
            '<a href="' + EN_BASE + page + '?lang=en" hreflang="en" lang="en">English</a></nav>\n')


def ld_index(title, desc):
    return json.dumps({"@context": "https://schema.org", "@type": "WebPage",
                       "@id": AR + "#webpage", "url": AR, "name": title, "inLanguage": "ar",
                       "isPartOf": {"@id": "https://msalah3003-blip.github.io/#website"},
                       "publisher": {"@id": "https://msalah3003-blip.github.io/#org"},
                       "description": desc}, ensure_ascii=False)


def decorate(html, ld, layer, canon, page="index.html"):
    """شبكة عالم واحد وطبقة اللغة جوه المولّد، مش خطوة تانية على الصفحة المبنية."""
    html = html.replace('<a href="about.html#privacy">الخصوصية</a>',
                        '<a href="about.html#privacy">الخصوصية</a><a href="disclaimer.html">تنبيه</a>', 1)
    head = '<script type="application/ld+json">' + ld + '</script>\n'
    if layer:
        head = head + alts(page)
    html = html.replace('</head>', head + '</head>', 1)
    html = html.replace('<head>\n', '<head>\n<link rel="canonical" href="' + canon + '">\n\n', 1)
    if layer:
        html = html.replace('<body>\n', '<body>\n' + bar(page), 1)
    html = html.replace('</body>', '\n' + ESTATE + '\n\n' + OW + '\n</body>', 1)
    if layer:
        html = html.replace('</body>', '<script src="' + I18N_SRC + '" defer></script>\n</body>', 1)
    return html if html.endswith("\n") else html + "\n"


MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def iso(t):
    return ISO_RE.sub(lambda m: LRI + m.group(0) + PDI, str(t))


def esc(t):
    return html.escape(iso(t), quote=False)


def ardate(d):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", d or "")
    return "%d %s %s" % (int(m.group(3)), MONTHS[int(m.group(2)) - 1], m.group(1)) if m else ""


def item(n, checked):
    out = ['<article class="item" id="%s">' % html.escape(n["id"], quote=True)]
    out.append('<h2>%s<span class="cat">%s</span></h2>' % (esc(n["title"]), esc(n["cat"])))
    out.append("<ol>%s</ol>" % "".join("<li>%s</li>" % esc(l) for l in n["lines"]))
    out.append('<p class="src">المصدر: <a href="%s" rel="noopener nofollow">%s</a> <span class="checked">قُرئ ونُشر %s · %s</span></p>' % (
        html.escape(n["url"], quote=True), esc(n["source"]), esc(checked), esc(n.get("time") or "")))
    out.append("</article>")
    return "".join(out)


PROTECT = ('rel="canonical"', 'rel="alternate"', 'class="ow-lang"', 'i18n.js',
           'id="ow-network"', 'application/ld+json', 'aria-label="روابط الموقع"',
           'disclaimer.html')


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


def main():
    data = json.load(open(os.path.join(ROOT, "content", "news.json"), encoding="utf-8"))
    updated = ardate(data["updated"])
    checked = ardate(data.get("checked") or data["updated"])
    if data.get("checked") and data["checked"] != data["updated"]:
        stamp = "آخر تحديث: %s، ومفيش جديد النهارده %s. الأخبار اللي تحت هي آخر ما قُرئ كامل، ومصادرها مذكورة سطرًا بسطر." % (updated, checked)
    else:
        stamp = "آخر تحديث: %s. الأخبار اللي هنا من هذا اليوم، ومصادرها مذكورة سطرًا بسطر." % updated
    items = data["items"]
    seen = {}
    for n in items:
        seen.setdefault(n["cat"], n["id"])
    jump = "".join('<a href="#%s">%s</a>' % (html.escape(i, quote=True), esc(c)) for c, i in seen.items())
    body = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>أخبار بخمسة أسطر — الخبر في خمسة سطور ومصدره · عالم واحد</title>
<meta name="description" content="أخبار اليوم في خمسة أسطر لكل خبر: اللي حصل، والأرقام، ومين قاله، والمصدر بتاريخه. ملخص مكتوب بكلماتنا وليس نقلًا. · عالم واحد">
<meta property="og:title" content="أخبار بخمسة أسطر">
<meta property="og:description" content="كل خبر في خمسة أسطر، بمصدره وتاريخه. بلا تسجيل وبلا إعلانات.">
<meta property="og:type" content="website">
<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-180.png"><meta property="og:image" content="https://msalah3003-blip.github.io/oneworld-explained/brand/8-og-1200x630-032cd484.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#12263a">
<link rel="stylesheet" href="style.css">
<link rel="icon" type="image/svg+xml" href="assets/brand/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="assets/brand/favicon-32.png">
<link rel="apple-touch-icon" sizes="192x192" href="assets/brand/favicon-192.png">
</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">أخبار بخمسة أسطر<span>.</span></a><nav><a href="./#how">إزاي بنكتب</a></nav></div></header>
<main class="wrap">
<h1>أخبار بخمسة أسطر</h1>
<p class="lead">%s أخبار، كل خبر في خمسة أسطر: اللي حصل، والأرقام، ومين قاله. مكتوبة بكلماتنا من المقال الأصلي، ورابط المصدر مع كل خبر.</p>
<p class="stamp">%s</p>
<div class="jump">%s</div>
%s
<div class="box" id="how">
<h2>إزاي بنكتب</h2>
<ul>
<li>بنقرا المقال الأصلي كامل، وبعدين بنكتب خمسة أسطر بكلماتنا: مش نقل ومش قص ولصق.</li>
<li>كل رقم أو تصريح في السطور منسوب لصاحبه كما ورد في المصدر.</li>
<li>لو المصدر نقل عن وكالة، بنقول ذلك في السطر.</li>
<li>الرابط في آخر كل خبر يوديك للمقال كامل عند صاحبه.</li>
<li>القسم بيظهر بس لو فيه خبر قُرئ كامل في يومه. مفيش ملء من العناوين.</li>
<li>لو اليوم مفيش جديد، الصفحة بتسيب آخر أخبار مقروءة ظاهرة، وتكتب فوقها تاريخها وإن مفيش جديد النهارده.</li>
</ul>
</div>
</main>
@@FOOTER@@
</body>
</html>""" % (esc(len(items)), esc(stamp), jump, "".join(item(n, checked) for n in items))
    foot = footer("أخبار بخمسة أسطر", "ملخصات قصيرة بمصادرها", checked)
    body = body.replace("@@FOOTER@@", foot)
    body = decorate(body, ld_index("أخبار بخمسة أسطر — الخبر في خمسة سطور ومصدره · عالم واحد", "أخبار اليوم في خمسة أسطر لكل خبر: اللي حصل، والأرقام، ومين قاله، والمصدر بتاريخه. ملخص مكتوب بكلماتنا وليس نقلًا."), True, AR)
    about = ABOUT.format(name="أخبار بخمسة أسطر", theme="#12263a",
        desc="أخبار اليوم في خمسة أسطر لكل خبر، بمصدره وتاريخه.",
        about="الصفحة تختار أخبار اليوم من تغذيات عامة، وتقرأ كل مقال كامل قبل أن تكتب خمسة أسطر بكلماتها. لا نقل ولا قص ولصق، والحق في النص لأصحابه، ورابط المصدر مع كل خبر.",
        updated=checked, footer=foot)
    about = decorate(about, LD_ABOUT, True, AR + "about.html", "about.html")
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    guard(body, os.path.join(ROOT, "index.html"))
    open(os.path.join(ROOT, "dist", "index.html"), "w", encoding="utf-8").write(body)
    open(os.path.join(ROOT, "dist", "style.css"), "w", encoding="utf-8").write(open(os.path.join(ROOT, "style.css"), encoding="utf-8").read())
    guard(about, os.path.join(ROOT, "about.html"))
    open(os.path.join(ROOT, "dist", "about.html"), "w", encoding="utf-8").write(about)
    print("built:", len(body), "bytes,", len(items), "items")


if __name__ == "__main__":
    main()
