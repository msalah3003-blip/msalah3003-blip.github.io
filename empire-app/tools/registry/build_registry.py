#!/usr/bin/env python3
"""Build the production registry: every published section on the site, with its
location, title and sitemap, read from the files themselves.

Why: a new section used to exist only in whoever created it. This file is the
single list the production line reads, and it is regenerated on every push, so a
section that exists in the repo cannot be missing from the registry.

Run from the repository root:  python3 empire-app/tools/registry/build_registry.py
"""
import json
import os
import re
import subprocess
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BASE = "https://msalah3003-blip.github.io"
SKIP = {".git", "_site", ".github", "node_modules", "empire-app", "assets", "data", "_i18n", "_src"}


def title_of(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            head = fh.read(4000)
    except OSError:
        return ""
    m = re.search(r"<title>(.*?)</title>", head, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def last_commit_date(rel):
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", rel],
            capture_output=True, text=True, cwd=ROOT, timeout=10,
        ).stdout.strip()
        return out or ""
    except Exception:
        return ""


def is_redirect(path):
    """A folder whose index.html is a meta-refresh stub is not a section.

    2027-01-02: /qisas-al-anbiya/index.html is a redirect to /qasas-al-anbiya/, and
    the registry listed it as a section of its own. A redirect belongs in the
    canonical page's link, not in a second section. Same test as internal_links.py.
    """
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            head = fh.read(2000)
    except OSError:
        return False
    return bool(re.search(r"http-equiv=[\"\']?refresh", head, re.I))


def section_entry(rel):
    """One section, given its path relative to the repository root.

    rel is 'name' for a top-level section and 'name/child' for a section that
    sits one level inside a container (en/maharat-ar). Both are published
    sections, so both belong in the registry: a language version that is not
    counted is a section nobody remembers in a week.
    """
    full = os.path.join(ROOT, rel)
    index = os.path.join(full, "index.html")
    if not os.path.exists(index) or is_redirect(index):
        return None
    pages = sorted(f for f in os.listdir(full) if f.endswith(".html"))
    return {
        "section": rel,
        "url": f"{BASE}/{rel}/",
        "title": title_of(index),
        "pages": len(pages),
        "page_urls": [f"{BASE}/{rel}/" if p == "index.html" else f"{BASE}/{rel}/{p}" for p in pages],
        "sitemap": f"{BASE}/{rel}/sitemap.xml" if os.path.exists(os.path.join(full, "sitemap.xml")) else None,
        "robots_declared": None,  # filled below
        "last_commit": last_commit_date(rel),
    }


def main():
    sections = []
    for name in sorted(os.listdir(ROOT)):
        full = os.path.join(ROOT, name)
        if not os.path.isdir(full) or name in SKIP or name.startswith("."):
            continue
        entry = section_entry(name)
        if entry:
            sections.append(entry)
        # one level deeper: language versions and grouped sections live in a
        # container folder (en/maharat-ar, portfolio/services) and each of them
        # is a published section in its own right.
        for child in sorted(os.listdir(full)):
            child_full = os.path.join(full, child)
            if not os.path.isdir(child_full) or child.startswith(".") or child in SKIP:
                continue
            sub = section_entry(f"{name}/{child}")
            if sub:
                sections.append(sub)

    robots = ""
    rp = os.path.join(ROOT, "robots.txt")
    if os.path.exists(rp):
        robots = open(rp, encoding="utf-8").read()
    for s in sections:
        s["robots_declared"] = bool(s["sitemap"] and s["sitemap"] in robots)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rule": "one declaration per page: a section with its own sitemap keeps its pages out of the root sitemap",
        "section_count": len(sections),
        "page_count": sum(s["pages"] for s in sections),
        "sections": sections,
    }
    dest_dir = os.path.join(ROOT, "empire-app", "data")
    os.makedirs(dest_dir, exist_ok=True)
    with open(os.path.join(dest_dir, "site-registry.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(f"sections: {out['section_count']}  pages: {out['page_count']}")
    for s in sections:
        flag = "" if s["sitemap"] else "  (no section sitemap)"
        print(f"  {s['section']:<28} {s['pages']:>3} pages  {s['url']}{flag}")


if __name__ == "__main__":
    main()
