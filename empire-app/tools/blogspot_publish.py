#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blogspot_publish.py — publish one editorial record to one blogspot property.

2026-12-30 17:30 (main): ست خصائص بتتخدم على blogspot ومفيش ليهم مسار نشر في الكود خالص،
فصفوف الفيد بتاعتهم بتفضل بلا page_url وبلا بوست. الملف ده هو المسار: record → بوست → URL.

قاعدتان:
  * مفيش نشر افتراضي. من غير --publish الملف بيبني الـpayload ويكتبه في out/blogspot/ ويقف.
  * عنوان البوست بيتاخد من رد Blogger نفسه (`res["url"]`)، مش من تخمين صيغة /YYYY/MM/<slug>.html.

    python3 empire-app/tools/blogspot_publish.py --record ala-ras-build/editorial/x.json \
        --host hekayat-alnojoom --dry-run
    python3 empire-app/tools/blogspot_publish.py --host hekayat-alnojoom --resolve
    python3 empire-app/tools/blogspot_publish.py --record ... --host ... --publish
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LEDGER = os.path.join(ROOT, "empire-app", "data", "blogger.json")
OUTDIR = os.path.join(ROOT, "empire-app", "out", "blogspot")
API = "https://www.googleapis.com/blogger/v3/blogs"
BYURL = API + "/byurl?url=https://%s.blogspot.com/"
POSTS = API + "/%s/posts"
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0)"
SITE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
ORIGIN = SITE + "%s/"


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _call(url, token, data=None, timeout=45):
    headers = {"Authorization": "Bearer " + token, "User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"),
                                     headers=headers, method="POST")
    else:
        req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def blog_id_for(host, token):
    """Blogger's own answer for the id of a blog given its address — never a stored guess."""
    return str(_call(BYURL % host, token).get("id") or "")


def payload_for(rec, host=None):
    """A post body from one editorial record. The Arabic copy is the record's; the page it came
    from is linked once at the end, so a reader on the blog can reach the indexed page."""
    ar = (rec.get("langs") or {}).get("ar") or {}
    slug = rec.get("slug") or ""
    img = rec.get("image") or {}
    parts = []
    if img.get("src"):
        _src = str(img["src"])
        if not _src.startswith(("http://", "https://")):
            _src = SITE + _src.lstrip("/")
        parts.append('<figure><img src="%s" alt="%s" style="max-width:100%%;height:auto">'
                     '<figcaption>%s</figcaption></figure>'
                     % (esc(_src), esc(img.get("alt") or ""), esc(img.get("credit") or "")))
    if ar.get("dek"):
        parts.append("<p><strong>%s</strong></p>" % esc(ar["dek"]))
    for p in (ar.get("body") or []):
        parts.append("<p>%s</p>" % esc(p))
    nums = ar.get("numbers") or []
    if nums:
        rows = "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(n.get("label")), esc(n.get("value")))
                       for n in nums)
        parts.append("<h2>الأرقام</h2><table>%s</table>" % rows)
    q = ar.get("quote") or {}
    if q.get("text"):
        parts.append('<blockquote>%s</blockquote><p>%s — <a href="%s">%s</a></p>'
                     % (esc(q["text"]), esc(q.get("speaker") or ""), esc(q.get("url") or ""),
                        esc(q.get("outlet") or "")))
    srcs = ar.get("sources") or []
    if srcs:
        parts.append("<h2>المصادر</h2><ol>%s</ol>"
                     % "".join('<li><a href="%s">%s</a></li>' % (esc(s.get("url")), esc(s.get("outlet") or s.get("url")))
                               for s in srcs))
    parts.append('<p>الصفحة الأصلية: <a href="%s">%s</a></p>' % (ORIGIN % slug, ORIGIN % slug))
    return {"kind": "blogger#post", "title": ar.get("title") or rec.get("slug"),
            "content": "".join(parts)}


def ledger_write(slug, host, info):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    doc = {}
    if os.path.exists(LEDGER):
        try:
            doc = json.load(open(LEDGER, encoding="utf-8"))
        except Exception:
            doc = {}
    doc[slug] = {"host": host, "post_id": info.get("id"), "url": info.get("url"),
                 "published": info.get("published"), "title": info.get("title")}
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")


RECORD_DIR = "empire-app/data/blogspot-records"


def record_path(property_name, slug):
    """Where a blogspot record lives: one folder per property. Records never go into
    ala-ras-build/editorial — that folder is ala-ras's own page source, and gen.py reads it as such."""
    return os.path.join(ROOT, RECORD_DIR, str(property_name), "%s.json" % slug)


def ledger_read():
    if not os.path.exists(LEDGER):
        return {}
    try:
        return json.load(open(LEDGER, encoding="utf-8"))
    except Exception:
        return {}


def record_published_url(rec):
    """الـURL لو السجل ده اتنشر قبل كده — من السجل نفسه أو من الledger. None = لسه ما اتنشرش."""
    u = (rec.get("blogger_url") or rec.get("page_url") or "").strip()
    if u:
        return u
    row = ledger_read().get(rec.get("slug") or "") or {}
    return (row.get("url") or "").strip() or None


def record_mark_published(path, rec, res):
    """بيكتب الـURL اللي رجع من Blogger في السجل نفسه، عشان التشغيل اللي بعده يعرفه published."""
    rec = dict(rec)
    rec["blogger_url"] = res.get("url")
    rec["blogger_post_id"] = res.get("post_id")
    rec["blogger_published_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return rec


def iter_records(only=None):
    """كل السجلات على القرص، خاصية واحدة أو الكل.

    2026-12-30 18:30 (main): الفيد بيدور كل ٢٤ ساعة والسجل بيفضل. ستة سجلات جاهزة مالهاش
    صف في الفيد دلوقتي، فمسار بيقرا الفيد بس مش هينشرهم أبدًا. الوحدة اللي تستحق النشر
    هي السجل، مش الصف اللي صادف إنه في الفيد النهاردة.
    """
    base = os.path.join(ROOT, RECORD_DIR)
    if not os.path.isdir(base):
        return
    for prop in sorted(os.listdir(base)):
        if only and prop not in only:
            continue
        d = os.path.join(base, prop)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".json"):
                continue
            p = os.path.join(d, fn)
            try:
                rec = json.load(open(p, encoding="utf-8"))
            except Exception:
                continue
            yield prop, p, rec


def publish_pending(only=None, token=None, publish=False, limit=None):
    """ينشر السجلات اللي لسه مالها URL — واحد واحد، وبيرجع نتيجة كل واحد.

    أي فشل بيوقف الدفعة: main طلب ما نكتشفش سبع فشل في الآخر. والخاصية لازم تكون
    مسمّاة في `only` — من غير تسمية مفيش نشر، عشان «واحد واحد» تبقى هي الافتراضي.
    """
    out = []
    if not only:
        return [{"status": "refused", "reason": "محتاج --only <خاصية> — مفيش نشر لكل السجلات مرة واحدة"}]
    published = 0
    for prop, path, rec in iter_records(only):
        url = record_published_url(rec)
        if url:
            out.append({"property": prop, "slug": rec.get("slug"), "status": "already", "url": url})
            continue
        res = publish_one(rec, prop, token, publish=publish)
        res.update({"property": prop, "slug": rec.get("slug"), "record": path})
        if res.get("status") == "published" and res.get("url"):
            record_mark_published(path, rec, res)
        out.append(res)
        if res.get("status") in ("error", "refused"):
            break
        if res.get("status") == "published":
            published += 1
            if limit and published >= limit:
                break
    return out


def publish_one(rec, host, token, publish=False):
    """Returns {status, url, post_id, reason}. status: published | dry_run | refused | error."""
    host = host or rec.get("property") or ""
    slug = rec.get("slug") or ""
    body = payload_for(rec, host)
    os.makedirs(OUTDIR, exist_ok=True)
    path = os.path.join(OUTDIR, "%s.%s.json" % (slug, host))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False, indent=1)
        f.write("\n")
    if not publish:
        return {"status": "dry_run", "url": None, "post_id": None, "payload": path}
    if not token:
        return {"status": "refused", "url": None, "post_id": None,
                "reason": "مفيش BLOGGER_ACCESS_TOKEN"}
    try:
        bid = blog_id_for(host, token)
        if not bid:
            return {"status": "refused", "url": None, "post_id": None,
                    "reason": "blogger byurl مرجّعش id لـ%s" % host}
        res = _call(POSTS % bid + "?isDraft=false", token, data=body)
        ledger_write(slug, host, res)
        return {"status": "published", "url": res.get("url"), "post_id": res.get("id"),
                "payload": path}
    except urllib.error.HTTPError as e:
        return {"status": "error", "url": None, "post_id": None,
                "reason": "HTTP %s %s" % (e.code, e.read()[:160])}
    except Exception as e:
        return {"status": "error", "url": None, "post_id": None, "reason": str(e)[:160]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record")
    ap.add_argument("--host")
    ap.add_argument("--resolve", action="store_true", help="only resolve the blog id, no post")
    ap.add_argument("--publish", action="store_true", help="actually post; default is dry run")
    ap.add_argument("--dry-run", action="store_true", help="explicit dry run (the default)")
    ap.add_argument("--pending", action="store_true",
                    help="كل السجلات اللي لسه مالها URL للخاصية اللي في --only")
    ap.add_argument("--only", default="",
                    help="اسم خاصية واحدة (إلزامي مع --pending)")
    ap.add_argument("--limit", type=int, default=0, help="أقصى عدد بوستات في الدفعة")
    a = ap.parse_args()
    token = os.environ.get("BLOGGER_ACCESS_TOKEN")
    if a.resolve:
        if not a.host:
            print("محتاج --host", file=sys.stderr); return 2
        if not token:
            print("مفيش BLOGGER_ACCESS_TOKEN — مش هقدر أستعلم", file=sys.stderr); return 3
        print(json.dumps({"host": a.host, "blog_id": blog_id_for(a.host, token)}, ensure_ascii=False))
        return 0
    if a.pending:
        only = [x.strip() for x in (a.only or "").split(",") if x.strip()]
        if not only:
            print("--pending محتاج --only <خاصية>", file=sys.stderr)
            return 2
        res = publish_pending(only, token, publish=a.publish, limit=(a.limit or None))
        for r in res:
            print(json.dumps(r, ensure_ascii=False))
        return 0 if all(r.get("status") in ("dry_run", "published", "already") for r in res) else 1
    if not (a.record and a.host):
        print("محتاج --record و--host (أو --resolve --host)", file=sys.stderr); return 2
    rec = json.load(open(a.record, encoding="utf-8"))
    out = publish_one(rec, a.host, token, publish=a.publish)
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["status"] in ("dry_run", "published") else 1


if __name__ == "__main__":
    sys.exit(main())
