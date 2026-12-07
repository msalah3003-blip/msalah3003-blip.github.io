#!/usr/bin/env python3
"""يبني صفحة أخبار بخمسة أسطر من content/news.json."""
import html, json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
LRI, PDI = "\u2068", "\u2069"
ISO_RE = re.compile(r"([A-Za-z][A-Za-z0-9 .,:/\-']*[A-Za-z0-9]|[0-9]+(?:[.,:/%][0-9]+)*)")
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


def main():
    data = json.load(open(os.path.join(ROOT, "content", "news.json"), encoding="utf-8"))
    updated = ardate(data["updated"])
    checked = ardate(data.get("checked") or data["updated"])
    if data.get("checked") and data["checked"] != data["updated"]:
        stamp = "آخر تحديث: %s، ومفيش جديد النهارده (%s). الأخبار اللي تحت هي آخر ما قُرئ كامل، ومصادرها مذكورة سطرًا بسطر." % (updated, checked)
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
<title>أخبار بخمسة أسطر — الخبر في خمسة سطور ومصدره</title>
<meta name="description" content="أخبار اليوم في خمسة أسطر لكل خبر: اللي حصل، والأرقام، ومين قاله، والمصدر بتاريخه. ملخص مكتوب بكلماتنا وليس نقلًا.">
<meta property="og:title" content="أخبار بخمسة أسطر">
<meta property="og:description" content="كل خبر في خمسة أسطر، بمصدره وتاريخه. بلا تسجيل وبلا إعلانات.">
<meta property="og:type" content="website">
<meta name="theme-color" content="#12263a">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">أخبار بخمسة أسطر<span>.</span></a><nav><a href="#how">إزاي بنكتب</a></nav></div></header>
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
<footer><div class="wrap"><p>أخبار بخمسة أسطر — ملخصات قصيرة بمصادرها، بتاريخ %s. الصفحة لا تنشر المقال كامل، والحق في النص لأصحابه.</p></div></footer>
</body>
</html>""" % (esc(len(items)), esc(stamp), jump, "".join(item(n, checked) for n in items), esc(checked))
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    open(os.path.join(ROOT, "dist", "index.html"), "w", encoding="utf-8").write(body)
    open(os.path.join(ROOT, "dist", "style.css"), "w", encoding="utf-8").write(open(os.path.join(ROOT, "style.css"), encoding="utf-8").read())
    print("built:", len(body), "bytes,", len(items), "items")


if __name__ == "__main__":
    main()
