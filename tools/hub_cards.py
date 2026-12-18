#!/usr/bin/env python3
"""Single source of truth for the hub cards, plus a renderer for both hubs.

The two hubs (index.html Arabic, en/index.html English) are hand-written files
with their own card order and markup. This module extracts every card into
tools/hub_cards.json once, and can then re-render each hub's card region from
that file so a card cannot be dropped by editing an older checkout.

Usage:
  python3 tools/hub_cards.py extract   # rebuild hub_cards.json from the two hubs
  python3 tools/hub_cards.py render    # rewrite both hubs from hub_cards.json
  python3 tools/hub_cards.py check     # render in memory and diff, change nothing
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CARDS = os.path.join(HERE, "hub_cards.json")
HUBS = {"ar": os.path.join(ROOT, "index.html"), "en": os.path.join(ROOT, "en", "index.html")}

CARD_RE = re.compile(r'<article class="ccard">(.*?)</article>', re.S)
SEC_RE = re.compile(r'<section id="([^"]+)"')
GRID_OPEN = '<div class="hubgrid">'
GRID_CLOSE = '</div>'


def split_sections(text):
    marks = [(m.start(), m.group(1)) for m in SEC_RE.finditer(text)]
    for i, (pos, sid) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        yield sid, pos, end


def parse_card(inner):
    inner = inner.strip()
    m = re.match(r'<div class="head">(.*?)</div></div>\s*<p(.*?)>(.*?)</p>\s*<div class="links">(.*?)</div>\s*$', inner, re.S)
    if not m:
        return None
    head, pattrs, body, links = m.groups()
    img = ""
    mi = re.match(r'(<img [^>]*>)', head)
    if mi:
        img = mi.group(1)
        head = head[mi.end():]
    mh = re.search(r'<h3><a href="([^"]*)">(.*?)</a></h3><div class="k">(.*?)</div>', head, re.S)
    if not mh:
        return None
    url, title, kicker = mh.groups()
    mlink = re.findall(r'<a class="p" href="([^"]*)">(.*?)</a>', links, re.S)
    extra = re.findall(r'<a href="([^"]*)" target="_blank" rel="noopener">(.*?)</a>', links, re.S)
    if not mlink:
        return None
    return {"url": url, "title": title, "kicker": kicker, "img": img, "p_attrs": pattrs,
            "blurb": body, "label": mlink[0][1],
            "extra": [{"href": h} for h, t in extra], "extra_text": [t for h, t in extra]}



FEED = os.path.join(ROOT, "empire-app", "data", "channel-stats.json")


def feed_channel_names():
    """id -> the channel's current title, from the file the YouTube refresh rewrites.

    18 Dec: the Arabic titles in hub_cards.json were typed once and went stale (a channel renamed
    and every card kept the old name). The card title is read here now, so a rename lands by itself.
    """
    try:
        data = json.load(open(FEED, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {c["id"]: c["name"] for c in data.get("channels", []) if c.get("id") and c.get("name")}


def card_channel_id(c):
    for href in [c.get("url", "")] + [e.get("href", "") for e in c.get("extra", [])]:
        m = re.search(r"youtube\.com/channel/(UC[\w-]+)", href or "")
        if m:
            return m.group(1)
    return None


def card_title(c, names=None):
    names = feed_channel_names() if names is None else names
    cid = card_channel_id(c)
    if cid and names.get(cid):
        return names[cid]
    if cid and not c.get("title"):
        return (c.get("url", "").rstrip("/").rsplit("/", 1)[-1] or "").replace("-", " ")
    return c.get("title", "")


def render_card(c, names=None):
    img = c["img"]
    title = card_title(c, names)
    texts = c.get("extra_text") or ["YouTube"] * len(c.get("extra", []))
    extra = "".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e["href"], t)
                    for e, t in zip(c.get("extra", []), texts))
    return ('<article class="ccard">\n'
            '  <div class="head">%s<div><h3><a href="%s">%s</a></h3><div class="k">%s</div></div></div>\n'
            '  <p%s>%s</p>\n'
            '  <div class="links"><a class="p" href="%s">%s</a>%s</div>\n'
            '</article>') % (img, c["url"], title, c["kicker"], c["p_attrs"], c["blurb"], c["url"], c["label"], extra)


def extract():
    data = {"schema": "hub-cards/1", "sections": []}
    parsed = {}
    for lang, path in HUBS.items():
        text = open(path, encoding="utf-8").read()
        parsed[lang] = []
        for sid, start, end in split_sections(text):
            for m in CARD_RE.finditer(text, start, end):
                c = parse_card(m.group(1))
                if c is None:
                    raise SystemExit("unparsed card in %s section %s: %r" % (lang, sid, m.group(0)[:120]))
                parsed[lang].append((sid, c))
    ar, en = parsed["ar"], parsed["en"]
    if len(ar) != len(en):
        raise SystemExit("hub card counts differ: ar=%d en=%d" % (len(ar), len(en)))
    for (sid_a, a), (sid_e, e) in zip(ar, en):
        if sid_a != sid_e:
            raise SystemExit("section order differs: %s vs %s" % (sid_a, sid_e))
        card = {
            "section": sid_a, "url": a["url"], "img": a["img"], "extra": a.get("extra", []),
            "ar": {k: a[k] for k in ("title", "kicker", "p_attrs", "blurb", "label", "extra_text")},
            "en": {k: e[k] for k in ("title", "kicker", "p_attrs", "blurb", "label", "extra_text")},
        }
        # a card may point each language at its own page (ai-sehha: /ai-sehha/ vs /ai-sehha/en/)
        if e["url"] != a["url"]:
            card["en_url"] = e["url"]
        data["sections"].append(card)
    open(CARDS, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print("wrote %s with %d cards" % (CARDS, len(data["sections"])))


def render_text(lang, text, data):
    out, pos = [], 0
    for sid, start, end in split_sections(text):
        if start < pos:
            continue
        out.append(text[pos:start])
        chunk = text[start:end]
        g = chunk.find(GRID_OPEN)
        if g < 0:
            out.append(chunk)
            pos = end
            continue
        gend = chunk.rfind(GRID_CLOSE, g)
        cards = [c for c in data["sections"] if c["section"] == sid]
        body = "\n".join(render_card({"url": c.get(lang + "_url") or c["url"], "img": c["img"], "extra": c.get("extra", []), **c[lang]}) for c in cards)
        out.append(chunk[:g + len(GRID_OPEN)] + body + chunk[gend:])
        pos = end
    out.append(text[pos:])
    return "".join(out)


def render(check_only):
    data = json.load(open(CARDS, encoding="utf-8"))
    for lang, path in HUBS.items():
        text = open(path, encoding="utf-8").read()
        new = render_text(lang, text, data)
        if check_only:
            norm = lambda t: re.sub(r">\s+<", "><", t).strip()
            same = new == text
            same_norm = norm(new) == norm(text)
            print("%s: %s" % (path, "identical" if same else ("whitespace-only difference" if same_norm else "CONTENT DIFFERS (%d vs %d bytes)" % (len(new), len(text)))))
            if not same_norm:
                import difflib
                d = list(difflib.unified_diff(text.splitlines(), new.splitlines(), "current", "rendered", lineterm="", n=1))
                print("\n".join(d[:40]))
        else:
            open(path, "w", encoding="utf-8").write(new)
            print("%s: rewritten" % path)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    {"extract": extract, "render": lambda: render(False), "check": lambda: render(True)}[cmd]()
