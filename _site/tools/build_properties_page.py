#!/usr/bin/env python3
"""Generate the properties directory page from properties.json and the published trend feed.

Writes properties/index.generated.html, never properties/index.html: the live page is richer than this
generator reproduces (per-card topic lists, ad slots, the blocked-topic note), so a generated page is
compared against it before anything replaces it.

    python3 tools/build_properties_page.py <properties.json> <latest.json> <index.html template> <out>
"""
import hashlib
import html
import json
import re
import sys
from datetime import datetime, timezone

props_path, feed_path, tpl_path, out_path = sys.argv[1:5]
props = json.load(open(props_path, encoding="utf-8"))["properties"]
try:
    feed = json.load(open(feed_path, encoding="utf-8"))
except Exception:
    feed = {}

# topics the engine attributed to each property in the last published read
topics = {}
for it in (feed.get("items") or []):
    slug = it.get("route_to") or (it.get("fit") or {}).get("route_to")
    if slug and slug != "needs a new property":
        topics.setdefault(slug, []).append(it.get("title") or "")

tpl = open(tpl_path, encoding="utf-8").read()
head = tpl[:tpl.index("<main>") + len("<main>")]

# The template's <main> is not copied, so its ad slots would be lost with it. They carry real
# Adsterra units, and a page regenerated without them loses four live ad positions - which is
# exactly what happened on 22 Dec 2026. Pull them out of the template and put them back in the
# generated body, in the places the hand-built page had them.
def _slots(markup):
    out = {}
    for m in re.finditer(r'<div class="ad-slot ([^"]*)"[^>]*>.*?</div>', markup, re.S):
        cls = m.group(1).split()[0]
        out[cls] = m.group(0)
    return out

SLOTS = _slots(tpl)
for _need in ("ad-slot-a", "ad-slot-in-article", "ad-slot-b"):
    if _need not in SLOTS:
        raise SystemExit("template lost its %s slot; refusing to write a page without it" % _need)
tail = tpl[tpl.index("</main>"):]

SECTIONS = [("site", "مواقع"), ("blog", "مدونات"), ("video", "قنوات فيديو")]


def esc(t):
    return html.escape(t or "", quote=True)


def card(p):
    name, url = p.get("name") or p.get("slug"), p.get("url") or ""
    # The page is Arabic. A property whose subject was written in English gets its Arabic
    # subject from its own page's description (subject_ar); where the site has no Arabic
    # description of its own, the English line stands rather than an invented translation.
    subj = p.get("subject_ar") or p.get("subject") or ""
    lang = p.get("language") or "العربية"
    rows = topics.get(p.get("slug"), [])
    n = len(rows)
    # A row of zeros tells a reader the estate is idle. Show the count only when there is one.
    meta = lang if not n else "%s · %d موضوع اليوم" % (lang, n)
    details = ""
    if rows:
        details = ('<details><summary>%d موضوعًا في آخر قراءة</summary><ul>%s</ul></details>'
                   % (n, "".join("<li><bdi dir=\"ltr\">%s</bdi></li>" % esc(t) for t in rows[:6])))
    # TODO: ad container ids are placeholder — replace with the real unit ids before AdSense serves.
    # The live page's ids are not derivable from the property (not md5/sha1/sha256 of the url or the
    # slug): they are ad-unit ids from an outside source. A slot with an id no unit owns stays empty,
    # which is what it does today, so this is a placeholder and not a guess dressed as an answer.
    slot = ("<div dir=\"ltr\" style=\"text-align:center;margin:16px auto 18px;max-width:728px;\">"
            "<div id=\"container-%s\"></div></div>" % hashlib.md5((p.get("slug") or "").encode()).hexdigest())
    bdi = 'dir="ltr"' if not any("\u0600" <= c <= "\u06ff" for c in subj) else 'dir="rtl"'
    return ('<article class="pcard"><h3><a href="%s"><bdi dir="ltr">%s</bdi></a></h3>'
            '<p class="subj"><bdi %s>%s</bdi></p><p class="meta">%s</p>%s%s</article>'
            % (esc(url), esc(name), bdi, esc(subj), meta, details, slot))


body = []
sections_written = 0
for kind, label in SECTIONS:
    rows = [p for p in props if (p.get("kind") or "site") == kind]
    if not rows:
        continue
    body.append('<h2>%s <span class="count">%d</span></h2>' % (label, len(rows)))
    # Two columns from 1000px: a directory of this many entries exists to be scanned, and one
    # column of tall cards showed three per screen.
    body.append('<div class="pgrid">' + "".join(card(p) for p in rows) + '</div>')
    sections_written += 1
    # slot a sat between the sites and the blogs on the hand-built page
    if kind == "site":
        body.append(SLOTS["ad-slot-a"])
# in-article and b close the page, in that order, as they did before
body.append(SLOTS["ad-slot-in-article"])
body.append(SLOTS["ad-slot-b"])

stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
# The page needs a heading of its own: the template's <main> content is not copied, so without this
# the generated page shipped with no h1 at all. The counts are read off the rows that are about to be
# written, so the number on the page and the number of cards can never disagree.
counts = dict((kind, sum(1 for p in props if (p.get("kind") or "site") == kind)) for kind, _ in SECTIONS)
COMPACT = ('<style>'
           '.pcard{padding:12px 16px;margin:0 0 10px}@media(min-width:1000px){.pgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px;align-items:start}.pgrid .pcard{margin:0}}'
           '.pcard h3{margin:0 0 4px;font-size:1.02rem;line-height:1.4}'
           '.pcard .subj{margin:0 0 6px;font-size:.92rem;line-height:1.5;opacity:.9}'
           '.pcard .meta{margin:0;font-size:.8rem;opacity:.7}'
           '.pcard details{margin-top:6px;font-size:.85rem}'
           '</style>')
note = (COMPACT + '<h1 style="font-size:1.7rem;margin:0 0 10px">فهرس المواقع</h1>' 
        '<p class="meta">%s · إجمالي الفهرس: <b>%d</b> · آخر توليد: <bdi dir="ltr">%s</bdi></p>'
        % (" · ".join("%s: <b>%d</b>" % (label, counts.get(kind, 0)) for kind, label in SECTIONS),
           len(props), stamp))
# One language control, not two. The template carries a static <nav class="ow-lang"> and
# i18n.js injects its own bar; together they rendered as "English,وبالعربيةEnglish · العربية"
# on the live page. The static one goes; i18n.js keeps working the switcher.
head = re.sub(r'<nav class="ow-lang".*?</nav>', '', head, flags=re.S)
tail = re.sub(r'<nav class="ow-lang".*?</nav>', '', tail, flags=re.S)
page = head + note + "\n".join(body) + tail
open(out_path, "w", encoding="utf-8").write(page)
print("wrote %s: %d cards from %d properties (topics known for %d)"
      % (out_path, sum(1 for p in props if p.get("kind") in dict(SECTIONS)), len(props), len(topics)))
