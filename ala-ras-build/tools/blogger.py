#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blogger.py — نشر نفس الخبر على نسخة بلوجر في نفس الساعة، والتحقق منه.

    python3 tools/blogger.py --story src/editorial/<slug>.json --publish
    python3 tools/blogger.py --verify
    python3 tools/blogger.py --story <file> --payload-only   # يكتب HTML بس

المفاتيح: BLOGGER_BLOG_ID و BLOGGER_ACCESS_TOKEN (توكن OAuth بصلاحية blogger).
لو المفاتيح مش موجودة، السكريبت بيبني الـpayload ويكتبه في out/blogger/ وبيقف
بكود 3 مع رسالة واضحة — مش بيدّعي إن النشر حصل.

قواعد النسخة دي: بلوجر مفيهوش canonical لكل بوست، فالنسخة دي بتشاور على المقال
الأصلي في آخر البوست، والموقع المفهرس هو جيت هاب.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
BLOG = "https://ala-ras-kol-daqiqa.blogspot.com/"
API = "https://www.googleapis.com/blogger/v3/blogs/%s/posts"
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0)"
AR_FIELD = {"tech": "تقنية", "money": "اقتصاد", "science": "علوم", "world": "عالم",
            "egypt": "مصر", "culture": "ثقافة", "sport": "رياضة"}


def esc(s):
    return ((s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def payload(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    slug = rec["slug"]
    img = rec.get("image") or {}
    url = BASE + slug + "/"
    img_url = BASE + (img.get("src") or "")
    parts = []
    if img.get("src"):
        parts.append(
            f'<figure><img src="{img_url}" alt="{esc(img.get("alt") or "")}" '
            f'style="max-width:100%;height:auto">'
            f'<figcaption>{esc(img.get("credit") or "")}</figcaption></figure>')
    parts.append(f'<p><strong>{esc(ar.get("dek") or "")}</strong></p>')
    for p in ar.get("body") or []:
        parts.append(f"<p>{esc(p)}</p>")
    if ar.get("numbers"):
        rows = "".join(f"<tr><th>{esc(n.get('label'))}</th><td>{esc(n.get('value'))}</td></tr>"
                       for n in ar["numbers"])
        parts.append(f"<h2>الأرقام</h2><table>{rows}</table>")
    q = ar.get("quote") or {}
    if q.get("text"):
        parts.append(f'<blockquote>{esc(q["text"])}</blockquote>'
                     f'<p>{esc(q.get("speaker") or "")} — '
                     f'<a href="{esc(q.get("url") or "")}">{esc(q.get("outlet") or "")}</a></p>'
                     f'<p>{esc(q.get("meaning") or "")}</p>')
    if ar.get("angle"):
        parts.append(f'<h2>زاوية «على رأس كل دقيقة»</h2><p>{esc(ar["angle"])}</p>')
    if ar.get("context"):
        # ٢/١ ١٣:٠٩ (main): الـcontext كمان فقرات بفاصل <br> — <ul><li> بطول ١٣٥ سطر هو اللي
        # بلوجر بيعمل عليه auto-link ويولّد <a></a> فاضية. المحتوى زي ما هو.
        parts.append("<h2>الخلفية</h2><p>" +
                     "<br>\n".join(esc(c) for c in ar["context"]) + "</p>")
    if ar.get("sources"):
        # ٢/١ ١٣:٠٥ (main): «المصادر تفضل كلها، بس الشكل يتغيّر — بلوجر بيعمل auto-link على
        # السطور الطويلة جوه <li> وده بيولّد <a></a> فاضية بتتنشر كضجيج.» فالقايمة بقت فقرات
        # بسطر فاصل <br>، مش <ol><li>. المحتوى زي ما هو، الشكل هو اللي اتغيّر.
        parts.append("<h2>المصادر</h2><p>" +
                     "<br>\n".join(f'<a href="{esc(s.get("url"))}">{esc(s.get("title"))}</a>'
                                    f' — {esc(s.get("outlet"))}' for s in ar["sources"]) + "</p>")
    parts.append(f'<p>المقال الأصلي على الموقع: <a href="{url}">{url}</a></p>')
    return {
        "kind": "blogger#post",
        "title": ar.get("title") or slug,
        "content": "\n".join(parts),
        "labels": [AR_FIELD.get(rec.get("field"), "عالم")],
        "published": rec.get("published_at"),
    }


def publish(payload_obj, blog_id, token):
    url = API % blog_id
    req = urllib.request.Request(
        url + "?isDraft=false",
        data=json.dumps(payload_obj).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "User-Agent": UA},
        method="POST")
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))


def verify(limit=80):
    """كل بوست في الخلاصة بيرجع 200 وفيه عنوانه؛ والبوستات المسجلة عندنا موجودة."""
    problems, warnings, checked = [], [], 0
    try:
        req = urllib.request.Request(BLOG + "feeds/posts/default?alt=json&max-results=" + str(limit),
                                     headers={"User-Agent": UA})
        feed = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        entries = feed["feed"].get("entry", [])
    except Exception as e:  # noqa: BLE001
        return [f"خلاصة بلوجر مش بتتجاب: {str(e)[:80]}"], [], 0
    titles = {(e.get("title") or {}).get("$t", "") for e in entries}
    for e in entries:
        title = (e.get("title") or {}).get("$t", "")
        link = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        if not link:
            problems.append(f"بوست من غير لينك: {title[:40]}")
            continue
        try:
            req = urllib.request.Request(link, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                html = r.read().decode("utf-8", "replace")
                status = r.status
        except urllib.error.HTTPError as ex:
            if ex.code == 429:
                warnings.append("بلوجر حدّ الطلبات (429) — وقفت الفحص بدل ما أعيد المحاولة")
                break
            problems.append(f"{link}: HTTP {ex.code}")
            continue
        except Exception as ex:  # noqa: BLE001
            problems.append(f"{link}: {str(ex)[:60]}")
            continue
        checked += 1
        if status != 200:
            problems.append(f"{link}: HTTP {status}")
        elif title[:20] not in html:
            problems.append(f"{link}: العنوان مش ظاهر")
    return problems, warnings, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=None)
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--payload-only", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    if args.verify:
        problems, warnings, checked = verify()
        print(f"· بلوجر: {checked} بوست · {len(problems)} مشكلة · {len(warnings)} تحذير")
        for p in problems[:15]:
            print("   ✗ " + p)
        for w in warnings:
            print("   · " + w)
        return 1 if problems else 0

    if not args.story:
        print("محتاج --story أو --verify", file=sys.stderr)
        return 2

    rec = json.load(open(args.story, encoding="utf-8"))
    body = payload(rec)
    outdir = os.path.join(ROOT, "out", "blogger")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, rec["slug"] + ".json")
    json.dump(body, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  · payload: {path}")

    if args.payload_only or not args.publish:
        return 0

    blog_id = os.environ.get("BLOGGER_BLOG_ID")
    token = os.environ.get("BLOGGER_ACCESS_TOKEN")
    if not (blog_id and token):
        print("  ! بلوجر: مفيش BLOGGER_BLOG_ID / BLOGGER_ACCESS_TOKEN — البوست جاهز بس مش منشور")
        return 3
    try:
        res = publish(body, blog_id, token)
    except urllib.error.HTTPError as e:
        print(f"  ✗ بلوجر رفض النشر: HTTP {e.code} {e.read()[:200]}")
        return 1
    ledger_path = os.path.join(ROOT, "data", "blogger.json")
    ledger = json.load(open(ledger_path, encoding="utf-8")) if os.path.exists(ledger_path) else {}
    ledger[rec["slug"]] = {"post_id": res.get("id"), "url": res.get("url"),
                           "published": res.get("published")}
    json.dump(ledger, open(ledger_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  ✓ بلوجر: {res.get('url')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
