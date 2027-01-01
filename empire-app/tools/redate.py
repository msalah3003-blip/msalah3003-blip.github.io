# -*- coding: utf-8 -*-
"""redate.py — the page's own dateline as the judge of when a story was published.

main, 1 Jan 2027: a source that republishes an old article under a new date makes the whole feed lie.
The declared date is not evidence by itself, and neither is an image path: measured on 59 direct feeds,
12 of the 14 sources flagged by an old image path were carrying a stock photo on a new story (a 2017
Reuters file uploaded in 2024, a 2024 file in a 26 Dec article). So the rule has three parts:

  1. A text date counts only where it is the story's own publication or event date: the dateline line at
     the top of the article, or a date inside the first two paragraphs. A date in the third paragraph or
     deeper is background and is never a signal.
  2. If the oldest such date is 72 hours or more older than the declared date, the item takes the older
     date and the source is recorded as redating, with the evidence line.
  3. An image path date is supporting, never a gate on its own: the same image URL seen on more than one
     article of the same source is stock and its date is ignored entirely; a URL unique to the article
     whose path is more than 14 days older is a blocker; anything else is a report line.

Nothing here raises: a page it cannot read returns None and leaves the item exactly as it was.
"""
import datetime as dt
import re
import urllib.parse

AR_MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "أبريل": 4, "إبريل": 4,
    "مايو": 5, "يونيو": 6, "يونيه": 6, "يوليو": 7, "يوليه": 7, "أغسطس": 8, "اغسطس": 8,
    "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}
EN_MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}
EN_MONTHS.update({m[:3]: i + 1 for m, i in zip(
    "january february march april may june july august september october november december".split(),
    range(1, 13))})

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
REDATE_MIN_DAYS = 3          # main: 72 hours or more older than the declared date
IMAGE_UNIQUE_MIN_DAYS = 14   # main: a unique image path older than this is a blocker


def norm_digits(s):
    return (s or "").translate(_AR_DIGITS)


def _blocks(html):
    """The article's visible blocks, in order: the dateline line first, then the paragraphs."""
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html or "")
    m = re.search(r"(?is)<article[^>]*>(.*?)</article>", h)
    if m:
        h = m.group(1)
    out = []
    for b in re.split(r"(?i)</p>|<br\s*/?>|</div>|</h[1-6]>", h):
        t = re.sub(r"<[^>]+>", " ", b)
        t = re.sub(r"&nbsp;?", " ", t)
        t = " ".join(t.split())
        if t:
            out.append(t)
        if len(out) >= 6:
            break
    return out


_DATE_PATTERNS = [
    (re.compile(r"(?<!\d)(\d{1,2})\s+(%s)\s*,?\s*(20\d{2})" % "|".join(AR_MONTHS)), "ar"),
    (re.compile(r"(?<!\d)(\d{1,2})\s+(%s)\.?\s*,?\s*(20\d{2})" % "|".join(EN_MONTHS), re.I), "en"),
    (re.compile(r"(?<!\d)(20\d{2})-(\d{1,2})-(\d{1,2})(?!\d)"), "iso"),
    (re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(20\d{2})(?!\d)"), "dmy"),
]


def _date_in(text):
    t = norm_digits(text)
    for pat, kind in _DATE_PATTERNS:
        m = pat.search(t)
        if not m:
            continue
        try:
            if kind == "ar":
                return dt.date(int(m.group(3)), AR_MONTHS[m.group(2)], int(m.group(1)))
            if kind == "en":
                return dt.date(int(m.group(3)), EN_MONTHS[m.group(2).lower()], int(m.group(1)))
            if kind == "iso":
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except Exception:
            continue
    return None


def text_date(html):
    """(date, where, snippet) for a date that is the story's own date, or (None, None, "").

    where is "dateline" for a short leading line that carries the date, or "lead" for a date inside the
    first two paragraphs. Nothing deeper than the second paragraph is read.
    """
    blocks = _blocks(html)
    if not blocks:
        return None, None, ""
    first = blocks[0]
    d = _date_in(first)
    # a dateline is a short line that carries the place and the date, not a full lead sentence
    if d and len(first) <= 140 and len(first.split()) <= 12:
        return d, "dateline", first[:90]
    for i, b in enumerate(blocks[:2]):
        d = _date_in(b)
        if d:
            head = " ".join(b.split()[:25])
            if _date_in(head) or i == 0:
                return d, "lead", b[:90]
    return None, None, ""


def registrable(host):
    """The last two labels of a host, so images.<source>.com counts as the source's own domain."""
    h = (host or "").split(":")[0].lower().strip(".")
    parts = [p for p in h.split(".") if p]
    return ".".join(parts[-2:]) if len(parts) >= 2 else h


def same_site(url, page_url):
    """True when an image is hosted on the article's own domain, not on a CDN or a third party."""
    try:
        a = urllib.parse.urlsplit(url if "://" in (url or "") else "https:" + (url or ""))
        b = urllib.parse.urlsplit(page_url or "")
        return bool(a.hostname and b.hostname and registrable(a.hostname) == registrable(b.hostname))
    except Exception:
        return False


def image_signal(html, seen=None, page_url=None):
    """(oldest image date, url) for images in the article, skipping ones this source repeats.

    seen is a dict {url: count} accumulated across the source's articles in this run. A URL that already
    appeared on another article of the same source is stock: its date is ignored. A URL on another domain
    than the article is a stock or archival file whatever its date says, so it never becomes the signal.
    """
    seen = seen if seen is not None else {}
    hits = []
    m = re.search(r'(?is)<article[^>]*>(.*?)</article>', html or "")
    body = m.group(1) if m else (html or "")
    for mm in re.finditer(r'(?i)(?:src|data-src|content)=["\']([^"\']{8,400})["\']', body):
        u = mm.group(1)
        if not re.search(r"\.(?:jpe?g|png|webp|avif)", u, re.I):
            continue
        seen[u] = seen.get(u, 0) + 1
        if seen[u] > 1:
            continue
        if page_url and not same_site(u, page_url):
            continue
        # 2027-01-01 (main): a full date that is a DIRECTORY, not the start of a file name. Measured on the
        # 59 feeds: "/wp-content/uploads/2021/12/3-84.jpg" is a year/month folder with a file that begins
        # with a number, and reading that as 3 Dec 2021 put six healthy sources on the list. A dated asset
        # folder is the source saying the picture was uploaded that day.
        for d in re.finditer(r"(?<!\d)(20\d{2})[-/](\d{2})[-/](\d{2})(?=/)", u):
            try:
                hits.append((dt.date(int(d.group(1)), int(d.group(2)), int(d.group(3))), u))
            except Exception:
                pass
    if not hits:
        return None, ""
    hits.sort()
    # 2027-01-01: one old file among new ones is an archive photo, not a redated article - measured on the
    # 59 feeds, a 2013 file sat in a 2026 article on three sources. A dated asset folder carries the whole
    # article, so the signal counts only when at least two images share the oldest date, or when it is the
    # article's only dated image.
    oldest = hits[0][0]
    if sum(1 for d, _ in hits if d == oldest) >= 2 or len({d for d, _ in hits}) == 1:
        return hits[0]
    return None, ""


def _as_date(v):
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v)) if v else None
    except Exception:
        return None


def judge_signals(declared, text_date_iso, where, snippet, image_date_iso, image_url):
    """The same decision as judge(), from signals already read off the page.

    The publisher reads the page once and keeps these fields, so the judgement has to work without the
    HTML in hand. Every argument may be None; a missing signal never changes the declared date.
    """
    out = {"date": None, "reason": "no_signal", "redated": False, "evidence": ""}
    declared = _as_date(declared)
    td = _as_date(text_date_iso)
    img_date = _as_date(image_date_iso)
    where = where or "lead"
    snippet = snippet or ""
    if td and declared:
        gap = (declared - td).days
        if gap >= REDATE_MIN_DAYS:
            out.update({"date": td, "reason": "text_" + where, "redated": True,
                        "evidence": "declared %s · text %s (%s) · %d days · %s"
                                    % (declared, td, where, gap, snippet[:60])})
            return out
        out["reason"] = "text_confirms"
    if img_date and declared:
        gap = (declared - img_date).days
        if gap >= IMAGE_UNIQUE_MIN_DAYS:
            out.update({"date": img_date, "reason": "image_unique", "redated": True,
                        "evidence": "declared %s · image %s (%d days) · %s"
                                    % (declared, img_date, gap, (image_url or "")[:70])})
            return out
        if gap >= REDATE_MIN_DAYS:
            out["evidence"] = "image older by %d days (report only)" % gap
    return out


def judge(declared, html, image_seen=None, page_url=None):
    """Decide the item's date from the page.

    Returns a dict: {date, reason, redated, evidence}. `date` is a date or None when the page says
    nothing usable; the caller keeps the declared date in that case.
    """
    out = {"date": None, "reason": "no_signal", "redated": False, "evidence": ""}
    td, where, snippet = text_date(html)
    img_date, img_url = image_signal(html, image_seen, page_url)
    if td and declared:
        gap = (declared - td).days
        if gap >= REDATE_MIN_DAYS:
            out.update({"date": td, "reason": "text_" + where, "redated": True,
                        "evidence": "declared %s · text %s (%s) · %d days · %s"
                                    % (declared, td, where, gap, snippet[:60])})
            return out
        out["reason"] = "text_confirms"
    if img_date and declared:
        gap = (declared - img_date).days
        if gap >= IMAGE_UNIQUE_MIN_DAYS:
            out.update({"date": img_date, "reason": "image_unique", "redated": True,
                        "evidence": "declared %s · image %s (%d days) · %s"
                                    % (declared, img_date, gap, img_url[:70])})
            return out
        if gap >= REDATE_MIN_DAYS:
            out["evidence"] = "image older by %d days (report only)" % gap
    return out
