#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""inventory_measure.py — قياس جرد القنوات والمدونات والأقسام بأمر واحد.

بيطلع TSV على stdout: نوع · معرّف · قياس · مصدر · وقت القراءة.
كل صف معاه وقت القراءة بتاعه، والفشل بيتكتب ERR مع كود الرد — مش صفر.

الاستخدام:
  python3 inventory_measure.py channels handles.txt
  python3 inventory_measure.py blogs blogs.txt        # سطر: BLOG-01<TAB>https://x.blogspot.com/
  python3 inventory_measure.py sites sites.txt        # سطر: SITE-01<TAB>https://.../path/

المالك: agent-01MAQKM1J2M9MM7CTJQXPRMXZ7 (مسار ٧+١١)
"""
import sys, re, json, subprocess, datetime, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120"}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, timeout=25):
    """بيرجع (نص, كود). الكود 0 = فشل شبكة."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace"), r.status
    except urllib.error.HTTPError as e:
        return "", e.code
    except Exception:
        return "", 0


def out(kind, ident, measure, source, ts=None):
    print("\t".join([kind, ident, measure, source, ts or now()]))


def channels(path):
    for handle in [l.strip() for l in open(path, encoding="utf-8") if l.strip()]:
        html, code = get("https://www.youtube.com/@" + handle)
        if code != 200 or not html:
            out("channel", handle, "ERR %s" % code, "youtube/@handle")
            continue
        cid = re.search(r'"externalId":"(UC[^"]+)"', html)
        lab = re.search(r'"accessibilityLabel":"((?:[\d.,KM]+ subscribers, )?[\d.,KM]+ videos)"', html)
        out("channel", handle, "%s | %s" % (cid.group(1) if cid else "ERR cid", lab.group(1) if lab else "ERR label"), "youtube/@handle")


def blogs(path):
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        bid, url = (line.rstrip("\n").split("\t") + [""])[:2]
        feed = url.rstrip("/") + "/feeds/posts/default?alt=json&max-results=500"
        txt, code = get(feed)
        if code != 200:
            out("blog", bid, "ERR %s" % code, "feeds/posts/default")
            continue
        try:
            d = json.loads(txt)
            n = d["feed"]["openSearch$totalResults"]["$t"]
            ents = d["feed"].get("entry", [])
            last = ents[0]["published"]["$t"][:10] if ents else "-"
            out("blog", bid, "%s posts | last %s" % (n, last), "feeds/posts/default")
        except Exception as e:
            out("blog", bid, "ERR parse %s" % str(e)[:40], "feeds/posts/default")


def sites(path):
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        sid, url = (line.rstrip("\n").split("\t") + [""])[:2]
        _, code = get(url)
        out("site", sid, "http %s" % code, url)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    {"channels": channels, "blogs": blogs, "sites": sites}[sys.argv[1]](sys.argv[2])
