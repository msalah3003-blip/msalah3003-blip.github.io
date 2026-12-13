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


def main():
    sections = []
    for name in sorted(os.listdir(ROOT)):
        full = os.path.join(ROOT, name)
        if not os.path.isdir(full) or name in SKIP or name.startswith("."):
            continue
        index = os.path.join(full, "index.html")
        if not os.path.exists(index):
            continue
        pages = sorted(f for f in os.listdir(full) if f.endswith(".html"))
        sections.append({
            "section": name,
            "url": f"{BASE}/{name}/",
            "title": title_of(index),
            "pages": len(pages),
            "page_urls": [f"{BASE}/{name}/" if p == "index.html" else f"{BASE}/{name}/{p}" for p in pages],
            "sitemap": f"{BASE}/{name}/sitemap.xml" if os.path.exists(os.path.join(full, "sitemap.xml")) else None,
            "robots_declared": None,  # filled below
            "last_commit": last_commit_date(name),
        })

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
