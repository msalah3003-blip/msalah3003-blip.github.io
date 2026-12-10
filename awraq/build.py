#!/usr/bin/env python3
"""يبني صفحة دليل الأوراق الرسمية من content/docs.json. لا نصوص ولا أنماط داخل الملف الناتج."""
import html, json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
LRI, PDI = "\u2068", "\u2069"
ISO_RE = re.compile(r"([A-Za-z][A-Za-z0-9 .,:/\-']*[A-Za-z0-9]|[0-9]+(?:[.,:/][0-9]+)*)")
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
<meta name="description" content="عن {name}: ما يقدمه، الخصوصية، والتواصل.">
<meta name="theme-color" content="{theme}">
<link rel="stylesheet" href="style.css">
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


MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def iso(t):
    return ISO_RE.sub(lambda m: LRI + m.group(0) + PDI, str(t))


def esc(t):
    return html.escape(iso(t), quote=False)


def ardate(d):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", d or "")
    return "%d %s %s" % (int(m.group(3)), MONTHS[int(m.group(2)) - 1], m.group(1)) if m else ""


def doc(d, checked):
    out = ['<article class="doc" id="%s">' % html.escape(d["id"], quote=True)]
    out.append('<h2>%s<span class="tag">%s</span></h2>' % (esc(d["title"]), esc(d["tag"])))
    out.append('<p class="who">%s</p>' % esc(d["who"]))
    out.append("<h3>الأوراق المطلوبة</h3><ul>%s</ul>" % "".join("<li>%s</li>" % esc(p) for p in d["papers"]))
    facts = []
    facts.append('<div><b>المكان</b>%s</div>' % esc(d["where"]))
    facts.append('<div><b>المدة</b>%s</div>' % esc(d["time"]))
    out.append('<div class="facts">%s</div>' % "".join(facts))
    if d["fees"]:
        rows = "".join('<li><span>%s</span><span class="amount">%s</span></li>' % (esc(f["label"]), esc(f["amount"])) for f in d["fees"])
        out.append("<h3>الرسم</h3><ul class=\"fees\">%s</ul>" % rows)
    else:
        out.append('<div class="nofee">%s</div>' % esc(d.get("fee_note") or "الرسم غير منشور على صفحة رسمية."))
    if d.get("notes"):
        out.append('<ul class="notes">%s</ul>' % "".join("<li>%s</li>" % esc(n) for n in d["notes"]))
    srcs = [(d["source"], d.get("source_label") or d["source"])]
    if d.get("source2"):
        srcs.append((d["source2"], d.get("source2_label") or d["source2"]))
    links = " · ".join('<a href="%s" rel="noopener">%s</a>' % (html.escape(u, quote=True), esc(lbl)) for u, lbl in srcs)
    out.append('<p class="src">المصدر: %s <span class="checked">فُحص في %s</span></p>' % (links, esc(checked)))
    out.append("</article>")
    return "".join(out)


PROTECT = ('rel="canonical"', 'rel="alternate"', 'class="ow-lang"', 'i18n.js',
           'id="ow-network"', 'application/ld+json', 'aria-label="روابط الموقع"',
           'disclaimer.html', 'class="docs"', 'class="nums"',
           'assets/brand/favicon.svg')


def guard(new_html, live_path):
    """يرفض البناء لو الناتج الجديد هيمسح حاجة موجودة في الصفحة المنشورة.

    المولّد ده متأخر عن الصفحة اللي بتتخدم: الصفحة فيها شبكة عالم واحد وطبقة لغة
    وقائمة أوراق بروابط لكل ورقة وأرقام رسمية، ومفيش حاجة منها في القالب.
    فبدل ما البناء يمسحها بلا ما يقول، بيفشل وبيسمّي اللي هيمسحه.
    """
    if not os.path.exists(live_path):
        return
    old = open(live_path, encoding="utf-8").read()
    lost = [t for t in PROTECT if old.count(t) > new_html.count(t)]
    if lost:
        raise SystemExit("البناء هيمسح من %s: %s — وقف بدل ما يمسح. لازم المولّد ينتج العلامات دي بنفسه." % (
            os.path.basename(live_path), ", ".join(lost)))


def main():
    with open(os.path.join(ROOT, "content", "docs.json"), encoding="utf-8") as f:
        data = json.load(f)
    checked = ardate(data["checked"])
    docs = data["docs"]
    jump = "".join('<a href="#%s">%s</a>' % (html.escape(d["id"], quote=True), esc(d["title"])) for d in docs)
    body = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>دليل الأوراق الرسمية — إيه المطلوب، وفين، وبكام · عالم واحد</title>
<meta name="description" content="دليل عربي للأوراق الرسمية في مصر: المستندات المطلوبة، المكان، المدة، والرسم إذا كان منشورًا على صفحة رسمية، مع رابط المصدر وتاريخ الفحص.">
<meta property="og:title" content="دليل الأوراق الرسمية">
<meta property="og:description" content="جواز السفر، الفيش، بطاقة الرقم القومي، شهادات الميلاد والوفاة، والتوكيل: الأوراق والمكان والرسم، بمصدر رسمي وتاريخ فحص.">
<meta property="og:type" content="website">
<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-180.png"><meta property="og:image" content="https://msalah3003-blip.github.io/oneworld-explained/brand/8-og-1200x630-032cd484.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#14342b">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">دليل الأوراق<span>.</span></a><nav><a href="#numbers">أرقام رسمية</a></nav></div></header>
<main class="wrap">
<h1>الأوراق الرسمية: إيه المطلوب، وفين، وبكام</h1>
<p class="lead">%s ورقة رسمية، كل واحدة بالأوراق المطلوبة والمكان والمدة. الرسم مكتوب فقط إذا قرأناه في صفحة رسمية؛ وإلا الصفحة تقول إنه غير منشور وتضع الرابط.</p>
<p class="stamp">كل الأرقام والرسوم هنا فُحصت في %s. الرسوم تتغير، فافتح المصدر قبل ما تدفع.</p>
<div class="jump">%s</div>
%s
<div class="box" id="numbers">
<h2>أرقام رسمية</h2>
<ul class="nums">%s</ul>
<p class="src">المصدر: <a href="https://cso.moi.gov.eg/questions" rel="noopener">cso.moi.gov.eg/questions</a> · فُحص في %s</p>
</div>
<div class="box">
<h2>قبل ما تروح</h2>
<ul>
<li>خُد أصول المستندات وصور منها؛ الموظف يطابق الأصل.</li>
<li>اسأل عن الرسم الحالي عند الشباك أو من الرابط الرسمي قبل الدفع؛ الدليل ده مش بديل عن السؤال.</li>
<li>لو الورقة لجهة عمل أو سفارة، اسألهم عن مدة الصلاحية المطلوبة قبل ما تستخرجها.</li>
<li>البطاقة سارية شرط في أغلب الخدمات؛ جدّدها قبل ما تبدأ إجراءً طويل.</li>
</ul>
</div>
</main>
@@FOOTER@@
</body>
</html>""" % (
        esc(len(docs)), esc(checked), jump, "".join(doc(d, checked) for d in docs),
        "".join('<li><span>%s</span><span>%s</span></li>' % (esc(n["label"]), esc(n["value"])) for n in data["numbers"]),
        esc(checked))
    foot = footer("دليل الأوراق الرسمية", "أوراق رسمية بمصادرها", checked)
    body = body.replace("@@FOOTER@@", foot)
    about = ABOUT.format(name="دليل الأوراق الرسمية", theme="#14342b",
        desc="أوراق رسمية في مصر: المستندات المطلوبة، والمكان، والمدة، والرسم إذا نُشر رسميًا.",
        about="الصفحة تجمع الأوراق الرسمية الأكثر طلبًا، وكل ورقة فيها الأوراق المطلوبة والمكان والمدة. الرسم لا يُكتب إلا إذا قُرئ في صفحة رسمية، ومع كل ورقة تاريخ فحصها ومصدرها. الصفحة لا تقدم استشارة قانونية ولا تحل محل الجهة الرسمية.",
        updated=checked, footer=foot)
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    guard(body, os.path.join(ROOT, "index.html"))
    open(os.path.join(ROOT, "dist", "index.html"), "w", encoding="utf-8").write(body)
    open(os.path.join(ROOT, "dist", "style.css"), "w", encoding="utf-8").write(
        open(os.path.join(ROOT, "style.css"), encoding="utf-8").read())
    guard(about, os.path.join(ROOT, "about.html"))
    open(os.path.join(ROOT, "dist", "about.html"), "w", encoding="utf-8").write(about)
    print("built dist/index.html:", len(body), "bytes,", len(docs), "docs")


if __name__ == "__main__":
    main()
