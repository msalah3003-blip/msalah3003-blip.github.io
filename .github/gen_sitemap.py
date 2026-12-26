#!/usr/bin/env python3
"""Generate sitemap.xml from the HTML pages actually in this repo.

Rules (26 Dec, main: ONE flat map — urlset واحد، كل صفحة مرة واحدة، بلا index).
Order: main, message agentmsg-01MARDWHSEJPFJDMP9J7ETTH9B (2026-12-26 07:41Z) for the single
map, and agentmsg-01MARJE4YE1THY637EQFX1QZZF (2026-12-26 09:00Z) for fixing the generator
instead of placing the file by hand. A message signed "main" without a full message id is
not an order.
- every *.html file is a candidate
- a page that carries <meta name="robots" content="noindex"> is skipped
- index.html maps to its directory URL (trailing slash)
- lastmod comes from the file's last git commit date, falling back to mtime
- deterministic output: sorted by URL, so an unchanged site produces an identical file

Run from the repository root:  python3 .github/gen_sitemap.py
"""
import os
import re
import subprocess
import sys

BASE = "https://msalah3003-blip.github.io"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP_DIRS = {".git", "node_modules", "_site", "_src", "assets", "data", "go", "ala-ras-build", ".github"}
REFRESH = re.compile(r"<meta[^>]+http-equiv=[\"\']refresh[\"\']", re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)
# A page whose canonical points at a different URL is a duplicate of that page.
# Listing both spends crawl budget on a URL the site itself says is not the one.
CANON = re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', re.I)


def canon_url(u):
    """Compare canonicals the way a crawler does: /x/ and /x/index.html are one URL."""
    u = u.split("#")[0].split("?")[0].rstrip("/")
    if u.endswith("/index.html"):
        u = u[: -len("/index.html")]
    return u



def ensure_full_history():
    """A shallow clone answers every `git log -1 -- <file>` with the head commit,
    which would stamp every page with today's date. Deepen it once, quietly."""
    try:
        shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"],
                                 cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        if shallow == "true":
            subprocess.run(["git", "fetch", "--unshallow", "--quiet"],
                           cwd=ROOT, capture_output=True, timeout=600)
    except Exception as e:
        print("could not deepen history: %s" % e, file=sys.stderr)


def git_date(rel):
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", rel],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        d = out.stdout.strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            return d
    except Exception:
        pass
    return None


def covered_elsewhere():
    """URLs already listed in a section sitemap (any */sitemap.xml below the root).

    The root sitemap must not repeat what a section sitemap already lists: a
    duplicate line spends crawl budget on a URL Google already has, and a file
    that is a quarter duplicates reads as neglect. Declared in robots.txt
    separately, so the union still covers every page.
    """
    covered = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")]
        if "sitemap.xml" not in filenames:
            continue
        full = os.path.join(dirpath, "sitemap.xml")
        if os.path.abspath(full) == os.path.abspath(os.path.join(ROOT, "sitemap.xml")):
            continue
        try:
            body = open(full, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        covered.update(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body))
    return covered


def main():
    ensure_full_history()
    entries = []
    skipped_noindex = 0
    skipped_dup = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")]
        for name in filenames:
            if not name.lower().endswith(".html"):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            try:
                head = open(full, encoding="utf-8", errors="ignore").read(4000)
            except OSError:
                continue
            if NOINDEX.search(head) or REFRESH.search(head):
                skipped_noindex += 1
                continue
            if name == "index.html":
                url_path = os.path.dirname(rel)
                url = f"{BASE}/{url_path}/" if url_path else f"{BASE}/"
            else:
                url = f"{BASE}/{rel}"
            cm = CANON.search(head)
            if cm:
                target = cm.group(1).strip()
                if target.startswith("/"):
                    target = BASE + target
                if target.startswith(BASE) and canon_url(target) != canon_url(url):
                    skipped_dup.append(url)
                    continue
            lastmod = git_date(rel)
            if not lastmod:
                import datetime
                lastmod = datetime.date.fromtimestamp(os.path.getmtime(full)).isoformat()
            entries.append((url, lastmod))

    # 26 Dec (main): القرار القديم («التكرار مابيكلفش») اتلغى. القياس: ١٬٣٠٠ لينك كان
    # مدرج في أكتر من خريطة، ٣٬٠٦٧ سطر زيادة. اللينك في تلات خرائط = تلات إشارات لنفس
    # الصفحة. القاعدة الجديدة: **كل URL في خريطة واحدة** — القسم صاحب الصفحة بيكسب،
    # والجذر بيمسك اللي مفيش قسم بيغطيه بس.
    # 26 Dec 09:05 (A-14) — orders agentmsg-01MARDWHSEJPFJDMP9J7ETTH9B (07:41Z) and
    # agentmsg-01MARJE4YE1THY637EQFX1QZZF (09:00Z): the root map is flat and complete. The old rule made it yield to every
    # section map, which is how it fell to 224 URLs while the site had 1,020 pages, and it made the
    # number depend on which section maps happened to exist that day. Now every indexable page is
    # listed exactly once here; the section maps stay on disk but nothing subtracts them any more.
    before = len(entries)
    entries = sorted(set(entries))
    print(f"root sitemap: {before} indexable pages, {len(entries)} unique URLs kept")
    if len(entries) > 50000:
        print("root sitemap: over the 50,000-URL protocol limit", file=sys.stderr)
        return 1
    entries.sort()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, lastmod in entries:
        lines.append(f"  <url><loc>{url}</loc><lastmod>{lastmod}</lastmod></url>")
    lines.append("</urlset>")
    out = os.path.join(ROOT, "sitemap.xml")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"sitemap.xml written: {len(entries)} URLs ({skipped_noindex} noindex pages skipped, {len(skipped_dup)} duplicate-canonical pages skipped)")
    for u in skipped_dup[:40]:
        print("  dup-canonical:", u)


if __name__ == "__main__":
    sys.exit(main())
