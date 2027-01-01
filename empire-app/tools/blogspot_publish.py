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
import math
import os
import sys
import struct
import tempfile
import time
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LEDGER = os.path.join(ROOT, "empire-app", "data", "blogger.json")
OUTDIR = os.path.join(ROOT, "empire-app", "out", "blogspot")
API = "https://www.googleapis.com/blogger/v3/blogs"
BYURL = API + "/byurl?url=https://%s.blogspot.com/"
POSTS = API + "/%s/posts"
BSKY_QUEUE_PATH = os.path.join(ROOT, "data", "social", "bsky-queue.json")
BSKY_QUEUE_CUTOVER = "2026-12-31T08:32:16+02:00"
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0)"
SITE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
ORIGIN = SITE + "%s/"


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """A redirect is not a verified 200 at the requested origin URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def origin_page_is_live(url):
    """Return true only for a direct HTTP 200; failures fail closed."""
    try:
        opener = urllib.request.build_opener(_NoRedirectHandler())
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="GET")
        with opener.open(req, timeout=5) as response:
            return response.getcode() == 200
    except Exception:
        return False


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _image_dimensions_from_bytes(data):
    """Read pixel dimensions from common original image headers without extra packages."""
    if data.startswith(bytes((137, 80, 78, 71, 13, 10, 26, 10))) and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:3] == b"GIF" and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        offset = 12
        while offset + 8 <= len(data):
            kind = data[offset:offset + 4]
            size = int.from_bytes(data[offset + 4:offset + 8], "little")
            start = offset + 8
            chunk = data[start:start + size]
            if kind == b"VP8X" and len(chunk) >= 10:
                width = 1 + int.from_bytes(chunk[4:7], "little")
                height = 1 + int.from_bytes(chunk[7:10], "little")
                return width, height
            if kind == b"VP8L" and len(chunk) >= 5 and chunk[0] == 0x2f:
                b1, b2, b3, b4 = chunk[1:5]
                width = 1 + b1 + ((b2 & 0x3f) << 8)
                height = 1 + (b2 >> 6) + (b3 << 2) + ((b4 & 0x0f) << 10)
                return width, height
            if kind == b"VP8 " and len(chunk) >= 10 and chunk[3:6] == bytes((0x9d, 0x01, 0x2a)):
                width = int.from_bytes(chunk[6:8], "little") & 0x3fff
                height = int.from_bytes(chunk[8:10], "little") & 0x3fff
                return width, height
            offset = start + size + (size & 1)
    if data[:2] == bytes((0xff, 0xd8)):
        offset = 2
        sof = {0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7,
               0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}
        while offset + 4 <= len(data):
            if data[offset] != 0xff:
                offset += 1
                continue
            while offset < len(data) and data[offset] == 0xff:
                offset += 1
            if offset >= len(data):
                break
            marker = data[offset]
            offset += 1
            if marker in (0xd8, 0xd9, 0x01) or 0xd0 <= marker <= 0xd7:
                continue
            if offset + 2 > len(data):
                break
            length = int.from_bytes(data[offset:offset + 2], "big")
            if length < 2 or offset + length > len(data):
                break
            if marker in sof and length >= 7:
                height = int.from_bytes(data[offset + 3:offset + 5], "big")
                width = int.from_bytes(data[offset + 5:offset + 7], "big")
                return width, height
            if marker == 0xda:
                break
            offset += length
    return None


def _image_dimensions(rec, img):
    """Use explicit original dimensions, or read them from the original local asset."""
    for width_key, height_key in (("original_width", "original_height"),
                                  ("data-original-width", "data-original-height"),
                                  ("width", "height")):
        try:
            width, height = int(img.get(width_key)), int(img.get(height_key))
        except (TypeError, ValueError):
            continue
        if width > 0 and height > 0:
            return width, height

    src = str(img.get("src") or "")
    if src and not src.startswith(("http://", "https://")):
        relative = os.path.normpath(src.lstrip("/"))
        if relative != ".." and not relative.startswith(".." + os.sep):
            path = os.path.join(ROOT, "ala-ras-kol-daqiqa", relative)
            try:
                with open(path, "rb") as f:
                    dimensions = _image_dimensions_from_bytes(f.read(1024 * 1024))
            except OSError:
                dimensions = None
            if dimensions and dimensions[0] > 0 and dimensions[1] > 0:
                return dimensions
    raise ValueError("original image dimensions are unavailable for %s" % (rec.get("slug") or "record"))


def _blogger_image_src(src):
    """Upgrade a Blogger thumbnail URL to s1200; preserve original and local URLs."""
    src = str(src or "")
    if not src.startswith(("http://", "https://")):
        return SITE + src.lstrip("/")
    if re.search(r"(?:blogspot\.com|googleusercontent\.com)", src, re.I):
        src = re.sub(r"/s\d+(?=/)", "/s1200", src, count=1, flags=re.I)
    return src


def _standard_image_tag(rec, localized, img):
    title = localized.get("title") or rec.get("slug")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("missing article title for image alt text")
    original_src = img.get("original_src") or img.get("original_url") or img.get("src")
    if not original_src:
        raise ValueError("article image source is required")
    src = _blogger_image_src(original_src)
    width, height = _image_dimensions(rec, img)
    return ('<figure><img src="%s" border="0" alt="%s" '
            'data-original-width="%d" data-original-height="%d" '
            'width="%d" height="%d" style="max-width:100%%;height:auto">'
            '<figcaption>%s</figcaption></figure>'
            % (esc(src), esc(title.strip()), width, height, width, height,
               esc(img.get("credit") or "")))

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


def _property_language(rec, host=None):
    """Return the content language selected by the destination property."""
    prop = str(rec.get("property") or host or "").strip().lower()
    if prop.endswith(".blogspot.com"):
        prop = prop[:-len(".blogspot.com")]
    # Arabic remains the compatibility default for existing Blogger properties.
    return {"sekainosetsumei": "ja", "thiqa-oneworld": "ar"}.get(prop, "ar")


class _ArticleHTMLValidator(HTMLParser):
    """Reject malformed or active markup before handing a fragment to Blogger."""
    VOID = {"area", "br", "col", "hr", "img", "wbr"}
    ALLOWED_TAGS = {
        "a", "b", "blockquote", "br", "cite", "code", "dd", "div", "dl",
        "dt", "em", "figcaption", "figure", "h1", "h2", "h3", "h4", "hr",
        "i", "img", "li", "ol", "p", "pre", "small", "span", "strong",
        "sub", "sup", "table", "tbody", "td", "th", "thead", "tr", "u", "ul",
    }
    ALLOWED_ATTRS = {
        "a": {"href", "title", "rel"},
        "img": {"src", "alt", "title", "width", "height", "loading", "decoding"},
        "*": {"class", "id", "lang", "dir"},
    }

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.ALLOWED_TAGS:
            raise ValueError("article HTML contains disallowed tag: " + tag)
        allowed = self.ALLOWED_ATTRS.get(tag, set()) | self.ALLOWED_ATTRS["*"]
        values = dict(attrs)
        for name, value in attrs:
            if name.lower().startswith("on") or name not in allowed:
                raise ValueError("article HTML contains disallowed attribute: " + name)
            if name in ("href", "src"):
                url = (value or "").strip().lower()
                schemes = ("https://", "mailto:", "#") if name == "href" else ("https://",)
                if not url.startswith(schemes):
                    raise ValueError("article HTML contains unsafe URL")
        if tag == "img" and not (values.get("src") or "").strip().lower().startswith("https://"):
            raise ValueError("article image must have an HTTPS source")
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag not in self.ALLOWED_TAGS:
            raise ValueError("article HTML contains disallowed tag: " + tag)
        allowed = self.ALLOWED_ATTRS.get(tag, set()) | self.ALLOWED_ATTRS["*"]
        for name, value in attrs:
            if name.lower().startswith("on") or name not in allowed:
                raise ValueError("article HTML contains disallowed attribute: " + name)
            if name in ("href", "src"):
                url = (value or "").strip().lower()
                schemes = ("https://", "mailto:", "#") if name == "href" else ("https://",)
                if not url.startswith(schemes):
                    raise ValueError("article HTML contains unsafe URL")
        if tag == "img" and not any(name == "src" and (value or "").strip().lower().startswith("https://")
                                     for name, value in attrs):
            raise ValueError("article image must have an HTTPS source")

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            raise ValueError("article HTML has mismatched closing tag: " + tag)
        self.stack.pop()


def validate_article_html(fragment):
    if not isinstance(fragment, str) or not fragment.strip():
        raise ValueError("article HTML body is required")
    parser = _ArticleHTMLValidator()
    parser.feed(fragment)
    parser.close()
    if parser.stack:
        raise ValueError("article HTML has unclosed tag: " + parser.stack[-1])
    return fragment


def payload_for(rec, host=None):
    """Build a Blogger payload for either legacy paragraph records or HTML articles.

    Legacy `body` lists retain the original renderer byte-for-byte. Authored HTML strings
    are validated and kept intact, with the indexed page linked once at the end.
    """
    language = _property_language(rec, host)
    localized = (rec.get("langs") or {}).get(language) or {}
    slug = rec.get("slug") or ""
    img = rec.get("image") or {}
    body = localized.get("body")

    if isinstance(body, list):
        # Keep the pre-existing payload construction unchanged for current records.
        parts = []
        if img.get("src"):
            parts.append(_standard_image_tag(rec, localized, img))
        if localized.get("dek"):
            parts.append("<p><strong>%s</strong></p>" % esc(localized["dek"]))
        for paragraph in (body or []):
            parts.append("<p>%s</p>" % esc(paragraph))
        nums = localized.get("numbers") or []
        if nums:
            rows = "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(n.get("label")), esc(n.get("value")))
                           for n in nums)
            parts.append("<h2>الأرقام</h2><table>%s</table>" % rows)
        quote = localized.get("quote") or {}
        if quote.get("text"):
            parts.append('<blockquote>%s</blockquote><p>%s — <a href="%s">%s</a></p>'
                         % (esc(quote["text"]), esc(quote.get("speaker") or ""), esc(quote.get("url") or ""),
                            esc(quote.get("outlet") or "")))
        sources = localized.get("sources") or []
        if sources:
            parts.append("<h2>المصادر</h2><ol>%s</ol>"
                         % "".join('<li><a href="%s">%s</a></li>' % (esc(item.get("url")), esc(item.get("outlet") or item.get("url")))
                                   for item in sources))
        original_url = ORIGIN % slug
        if origin_page_is_live(original_url):
            parts.append('<p>الصفحة الأصلية: <a href="%s">%s</a></p>'
                         % (original_url, original_url))
        return {"kind": "blogger#post", "title": localized.get("title") or rec.get("slug"),
                "content": "".join(parts)}

    if isinstance(body, str):
        title = localized.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("missing %s title for property %s" % (language, rec.get("property") or host or ""))
        content = validate_article_html(body)
        original_url = ORIGIN % slug
        if original_url not in content and origin_page_is_live(original_url):
            content += '<p>الصفحة الأصلية: <a href="%s">%s</a></p>' % (original_url, original_url)
        content = validate_article_html(content)
        return {"kind": "blogger#post", "title": title, "content": content}

    raise ValueError("%s body must be a legacy paragraph list or validated HTML string" % language)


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


def _parse_bsky_datetime(value):
    """Parse an aware ISO8601 timestamp. Naive timestamps are not safe cursors."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def bsky_queue_write_enabled():
    """Queue writing stays off unless the workflow explicitly opens its flag."""
    return os.environ.get("BSKY_QUEUE_WRITE", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }


def plan_bsky_queue_posts(posts, queue, cutover=BSKY_QUEUE_CUTOVER):
    """Plan exact-URL additions without changing the queue.

    Existing URLs are classified as duplicates first. Remaining posts at or before
    max(queue.generated_at, cutover) are old and are not backfilled.
    """
    if not isinstance(queue, dict) or not isinstance(queue.get("items"), list):
        raise ValueError("Bluesky queue must contain an items list")
    queue_time = _parse_bsky_datetime(queue.get("generated_at"))
    cutover_time = _parse_bsky_datetime(cutover)
    if queue_time is None or cutover_time is None:
        raise ValueError("Bluesky generated_at and cutover must be aware ISO8601 timestamps")
    cursor = max(queue_time, cutover_time)

    seen_urls = {
        item.get("blog_url") for item in queue["items"]
        if isinstance(item, dict) and isinstance(item.get("blog_url"), str)
    }
    used_ids = {
        item.get("id") for item in queue["items"]
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    numeric_ids = []
    for value in used_ids:
        if value.startswith("bsky-") and value[5:].isdigit():
            numeric_ids.append(int(value[5:]))
    next_id = max(numeric_ids, default=0) + 1

    counts = {
        "added": 0,
        "skipped_before_cutover": 0,
        "skipped_duplicate": 0,
        "skipped_invalid": 0,
    }
    additions = []
    for post in posts:
        if not isinstance(post, dict):
            counts["skipped_invalid"] += 1
            continue
        url = post.get("blog_url") or post.get("url")
        if not isinstance(url, str) or not url.strip():
            counts["skipped_invalid"] += 1
            continue
        url = url.strip()
        parsed_url = urllib.parse.urlparse(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            counts["skipped_invalid"] += 1
            continue
        if url in seen_urls:
            counts["skipped_duplicate"] += 1
            continue

        published = post.get("blog_published") or post.get("published")
        published_time = _parse_bsky_datetime(published)
        if published_time is None:
            counts["skipped_invalid"] += 1
            continue
        if published_time <= cursor:
            counts["skipped_before_cutover"] += 1
            continue

        title = post.get("title")
        if not isinstance(title, str) or not title.strip():
            counts["skipped_invalid"] += 1
            continue
        title = title.strip()
        caption = title + "\n\n" + url
        while "bsky-%03d" % next_id in used_ids:
            next_id += 1
        item_id = "bsky-%03d" % next_id
        next_id += 1
        used_ids.add(item_id)
        seen_urls.add(url)
        additions.append({
            "id": item_id,
            "title": title,
            "blog_url": url,
            "blog_published": published,
            "caption": caption,
            "caption_chars": len(caption),
            "state": "queued",
        })

    counts["added"] = len(additions)
    return {"cursor": cursor.isoformat(), "counts": counts, "items": additions}


def write_bsky_queue_posts(posts, queue_path=BSKY_QUEUE_PATH, dry_run=False):
    """Write newly published Blogger posts only when BSKY_QUEUE_WRITE is true."""
    enabled = bsky_queue_write_enabled()
    if not enabled and not dry_run:
        return {"status": "disabled", "added": 0}
    try:
        with open(queue_path, encoding="utf-8") as f:
            queue = json.load(f)
        plan = plan_bsky_queue_posts(posts, queue)
        summary = {"cursor": plan["cursor"], **plan["counts"]}
        if dry_run:
            return {"status": "dry_run", **summary}
        if not enabled:
            return {"status": "disabled", **summary}
        if not plan["items"]:
            return {"status": "skipped", **summary}

        queue["items"].extend(plan["items"])
        generated = datetime.now(timezone.utc)
        published_times = [
            _parse_bsky_datetime(item.get("blog_published"))
            for item in plan["items"]
        ]
        published_times = [value for value in published_times if value is not None]
        if published_times:
            generated = max([generated] + published_times)
        queue["generated_at"] = generated.isoformat(timespec="seconds")

        counters = queue.setdefault("counters", {})
        if isinstance(counters, dict):
            queued = sum(1 for item in queue["items"] if item.get("state") == "queued")
            counters["queued"] = queued
            gap = counters.get("min_gap_seconds", 60)
            if isinstance(gap, (int, float)) and gap >= 0:
                counters["expected_drain_minutes"] = math.ceil(queued * gap / 60)

        directory = os.path.dirname(os.path.abspath(queue_path))
        os.makedirs(directory, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(prefix=".bsky-queue-", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(queue, f, ensure_ascii=False, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, queue_path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        return {"status": "written", **summary}
    except Exception as e:
        return {"status": "error", "added": 0, "reason": str(e)[:160]}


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


# 2027-01-01 04:10 (main): وقف على البلوج لحد ٦ يناير ٢٠٢٧ — قرار محمد. الحارس هنا **في نقطة
# الكتابة نفسها**، مش في النداء: `.github/workflows/blogspot-publish.yml` بينادي السكربت ده
# مباشرةً بـ`--only`، فحص في `trends-publish.py` وحده كان هيسيب الباب ده مفتوح. والفحص قبل أي
# طلب شبكة وقبل بناء الـpayload.
BLOGSPOT_HOLD = {"mostaqbal-alalam"}
BLOGSPOT_HOLD_UNTIL = "2027-01-06"


def publish_one(rec, host, token, publish=False):
    """Returns {status, url, post_id, reason}. status: published | dry_run | refused | error."""
    host = host or rec.get("property") or ""
    slug = rec.get("slug") or ""
    if str(host).strip().lower() in BLOGSPOT_HOLD:
        return {"status": "refused", "url": None, "post_id": None,
                "reason": "موقوف بقرار main لحد %s — مفيش نشر على %s" % (BLOGSPOT_HOLD_UNTIL, host)}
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
        queue_result = write_bsky_queue_posts([{"title": res.get("title") or body.get("title"),
                                                 "blog_url": res.get("url"),
                                                 "blog_published": res.get("published")}])
        return {"status": "published", "url": res.get("url"), "post_id": res.get("id"),
                "payload": path, "bsky_queue": queue_result}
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
