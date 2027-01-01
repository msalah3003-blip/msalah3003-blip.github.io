#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_content_zip.py — حزمة محتوى: السجلات الجديدة اللي مش على الريبو + صورها.

    python3 tools/make_content_zip.py --out /downloads/ala-ras-content
"""
import argparse, json, os, shutil, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = "https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io/main/ala-ras-kol-daqiqa/"

def listing(path):
    url = ("https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/contents/" + path)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            d = json.load(r)
        return {x["name"] for x in d}
    except Exception as e:  # noqa: BLE001
        print("listing failed:", e)
        return set()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/downloads/ala-ras-content")
    args = ap.parse_args()
    out = args.out
    shutil.rmtree(out, ignore_errors=True)
    for d in ("editorial", "img", "share", "img/og"):
        os.makedirs(os.path.join(out, d), exist_ok=True)

    remote = listing("ala-ras-build/editorial")
    rows = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "src", "editorial"))):
        if not fn.endswith(".json") or fn in remote:
            continue
        rec = json.load(open(os.path.join(ROOT, "src", "editorial", fn), encoding="utf-8"))
        slug = rec["slug"]
        shutil.copyfile(os.path.join(ROOT, "src", "editorial", fn), os.path.join(out, "editorial", fn))
        rows.append((f"editorial/{fn}", f"editorial/{fn}", "new story record"))
        for w in (400, 800, 1200):
            src = os.path.join(ROOT, "site", "img", f"{slug}-{w}.webp")
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(out, "img", f"{slug}-{w}.webp"))
                rows.append((f"img/{slug}-{w}.webp", f"img/{slug}-{w}.webp", "hero image"))
        for kind in ("card", "story"):
            src = os.path.join(ROOT, "site", "share", f"{slug}-{kind}.jpg")
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(out, "share", f"{slug}-{kind}.jpg"))
                rows.append((f"share/{slug}-{kind}.jpg", f"share/{slug}-{kind}.jpg", "share card"))
        og = os.path.join(ROOT, "site", "img", "og", f"{slug}.jpg")
        if os.path.exists(og):
            shutil.copyfile(og, os.path.join(out, "img", "og", f"{slug}.jpg"))
            rows.append((f"img/og/{slug}.jpg", f"img/og/{slug}.jpg", "og image"))

    lines = ["# APPLY — new stories only", "",
             "Copy each file to the path in the second column, relative to",
             "`ala-ras-kol-daqiqa/` in the repo. These are new editorial records plus their images;",
             "no engine, tool or workflow file is in this zip.", "",
             "After the commit, the next Action build renders the pages from `editorial/`:", "",
             "    python3 ala-ras-kol-daqiqa/gen.py --build", "",
             "| in this zip | goes to | what |", "| --- | --- | --- |"]
    for a, b, why in rows:
        lines.append(f"| `{a}` | `{b}` | {why} |")
    lines += ["", f"{len(rows)} files.", "",
              "Check after the build:", "",
              "    python3 ala-ras-kol-daqiqa/tools/verify_site.py --site ala-ras-kol-daqiqa --live", ""]
    open(os.path.join(out, "APPLY.md"), "w", encoding="utf-8").write("\n".join(lines))
    print(f"content zip: {len(rows)} files")

if __name__ == "__main__":
    main()
