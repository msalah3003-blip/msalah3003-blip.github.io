#!/usr/bin/env python3
"""Write the trend list into trends/index.html, so it is there without JavaScript.

The page builds its stamp, its top three and its list in the browser from
data/trends/latest.json, so the served HTML carried about 330 words. This writes
the same markup into the page between markers, and the page's own script still
rebuilds it on load, so nothing about the live view changes.

What is deliberately left out of the static copy: the "how old is this" phrase and
the stale banner. Both are statements about the moment of reading, and a baked-in
age would be wrong minutes after the build. The timestamp itself stays, because a
timestamp does not decay.

    python3 empire-app/tools/prerender_trends.py            # rewrite trends/index.html
    python3 empire-app/tools/prerender_trends.py --check    # exit 1 if it is out of date
"""
import datetime
import html
import json
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
FEED = ROOT / "data" / "trends" / "latest.json"
PAGE = ROOT / "trends" / "index.html"
START = "<!-- prerender:start -->"
END = "<!-- prerender:end -->"
EDITORIAL = ROOT / "ala-ras-build" / "editorial"


def live_offers(today=None):
    """عروض خدمية حيّة (kind=service_offer) — بتتحط ككارت واحد في آخر القائمة.

    السجل مش خبر ومش داخل الفيد، فمكانه الطبيعي هنا: كارت في آخر قسم الترند بيوصّل
    لصفحة العرض. العرض اللي عدّى تاريخ انتهائه مش بيتعرض — كارت لعرض منتهي أسوأ من
    مفيش كارت. (main، ١/١: صفحة مالهاش لينك = صفحة مش موجودة.)
    """
    import datetime as _dt
    today = today or _dt.date.today()
    out = []
    try:
        files = sorted(EDITORIAL.glob("*.json"))
    except OSError:
        return out
    for f in files:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or rec.get("kind") != "service_offer":
            continue
        exp = str(rec.get("expires") or "")
        try:
            if _dt.date.fromisoformat(exp) < today:
                continue
        except ValueError:
            pass  # بلا تاريخ انتهاء مفهوم: بنعرضه، والعرض نفسه بيقول تاريخه
        ar = (rec.get("langs") or {}).get("ar") or {}
        slug = rec.get("slug") or ""
        if not slug or not (ar.get("title") or rec.get("title")):
            continue
        # الكارت يطلع بس لو الصفحة نفسها موجودة. سجل موجود ومرفوض من البوابة = صفحة
        # مش موجودة، وكارت بيوصّل لـ٤٠٤ أسوأ من مفيش كارت. (اتقاس ١/١: السجل نزل،
        # البناء ما نشرش، والكارت كان هيطلع على ٤٠٤.)
        if not (ROOT / "ala-ras-kol-daqiqa" / slug / "index.html").is_file():
            continue
        out.append({"slug": slug, "title": ar.get("title") or rec.get("title"),
                    "expires": exp})
    return out


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def plural(n, one, two, few, many):
    if n == 1:
        return one
    if n == 2:
        return two
    if 3 <= n <= 10:
        return few
    return many


def item_words(n):
    return plural(n, "موضوع واحد", "موضوعان", "%d مواضيع" % n, "%d موضوعًا" % n)


def cairo_stamp(iso):
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return t.astimezone(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(iso)


def render(d):
    items = d.get("items") or []
    stamp = ('آخر توليد: <b><bdi dir="ltr">%s</bdi></b> UTC · <bdi dir="ltr">%s</bdi> القاهرة · %s · نافذة %s ساعة'
             % (esc(d.get("generated_at")), esc(cairo_stamp(d.get("generated_at"))),
                esc(item_words(len(items))), esc(d.get("window_hours") or 24)))

    top3 = ['<h2>أعلى ثلاث</h2><ol class="items">']
    for n, i in enumerate(items[:3], 1):
        top3.append('<li><span class="rk">%d</span><span><span class="ti">%s</span><div class="meta">%s · %s</div></span><span class="score">%s</span></li>'
                    % (n, esc(i.get("title")), esc(i.get("field") or ""),
                       esc(i.get("route_to") or i.get("target_blog") or "—"), esc(i.get("score"))))
    top3.append("</ol>")

    rows = []
    for i in items:
        tags = '<span class="tag">%s</span>' % esc(i.get("field") or "عام")
        if i.get("target_blog"):
            tags += '<span class="tag">%s</span>' % esc(i.get("target_blog"))
        if i.get("needs_new_site"):
            tags += '<span class="tag flag">يحتاج بيتًا جديدًا</span>'
        if i.get("foreign_language_source"):
            tags += '<span class="tag flag">مصدر أجنبي%s</span>' % (
                " · " + esc(i.get("title_language")) if i.get("title_language") else "")
        if (i.get("story_sources") or 0) > 1:
            tags += '<span class="tag">%s نسخ من الخبر</span>' % esc(i.get("story_sources"))
        rows.append('<li><span class="rk">%s</span><span><span class="ti">%s</span><div class="meta">%s</div></span><span class="score">%s</span></li>'
                    % (esc(i.get("rank")), esc(i.get("title")), tags, esc(i.get("score"))))
    for _o in live_offers():
        _exp = _o.get("expires") or ""
        rows.append('<li><span class="rk">◆</span><span><span class="ti">'
                    '<a href="../ala-ras-kol-daqiqa/%s/index.html">%s</a></span><div class="meta">'
                    '<span class="tag">عرض</span>%s</div></span><span class="score"></span></li>'
                    % (esc(_o["slug"]), esc(_o["title"]),
                       (' · لحد ' + esc(_exp)) if _exp else ''))
    items_html = "".join(rows) or '<li><span></span><span class="meta">لا موضوعات في هذه القراءة</span><span></span></li>'

    np = (d.get("handoff") or {}).get("new_sites_line") or []
    if np:
        newprop = "".join(
            '<li><span class="rk">%d</span><span><span class="ti">%s</span><div class="meta">%s · %s</div></span><span class="score">%s</span></li>'
            % (n, esc(x.get("title")), esc(x.get("new_site") or ""), esc(x.get("route_to") or ""),
               esc("" if x.get("score") is None else x.get("score")))
            for n, x in enumerate(np[:12], 1))
    else:
        newprop = '<li><span></span><span class="meta">لا شيء الآن</span><span></span></li>'

    return {"stamp": stamp, "top3": "".join(top3), "items": items_html, "newprop": newprop}


def fill(text, el_id, block):
    """Replace the content of the element with this id, keeping its own opening tag.

    The rendered block contains closing tags of its own, so the boundary is taken from the
    markers once they exist, and from the container's own close tag on the first run.
    """
    m = re.search(r'<[^>]*id="%s"[^>]*>' % re.escape(el_id), text)
    if not m:
        return text, False
    at = m.end()
    if text.startswith(START, at):
        end = text.index(END, at) + len(END)
    else:
        end = text.index("</", at)
    return text[:at] + START + block + END + text[end:], True


KEYS = ("stamp", "top3", "items", "newprop")


def main():
    check = "--check" in sys.argv
    d = json.loads(FEED.read_text(encoding="utf-8"))
    parts = render(d)
    text = PAGE.read_text(encoding="utf-8")
    out = text
    for el in KEYS:
        out, ok = fill(out, el, parts[el])
        if not ok:
            raise SystemExit("element #%s not found in trends/index.html" % el)
    if check:
        if out != text:
            print("trends/index.html is out of date with data/trends/latest.json")
            return 1
        print("trends/index.html matches the feed")
        return 0
    PAGE.write_text(out, encoding="utf-8")
    print("trends/index.html: %d items rendered from %s" % (len(d.get("items") or []), d.get("generated_at")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
