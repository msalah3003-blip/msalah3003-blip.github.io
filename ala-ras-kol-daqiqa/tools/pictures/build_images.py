#!/usr/bin/env python3
"""Build the picture desk images: download, crop to 3:2, export WebP at 1200/800/400,
write credits.json. Source licences were checked when the candidate was picked.

Usage: python3 build_images.py picks.json <site>/img
"""
import json, os, sys, urllib.request
from PIL import Image, ImageOps

UA = "AlaRasPictureDesk/1.0 (https://ala-ras-kol-daqiqa.com; contact@ala-ras-kol-daqiqa.com) python-urllib/3.10"
WIDTHS = (1200, 800, 400)
RATIO = 3 / 2


def fetch(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = urllib.request.urlopen(req, timeout=120).read()
    open(path, "wb").write(data)
    return path


def crop_3x2(im, focus=0.5):
    """Centre crop to 3:2. focus = vertical centre of interest (0 top, 1 bottom)."""
    w, h = im.size
    if w / h > RATIO:                      # too wide: trim sides
        nw = int(round(h * RATIO))
        left = (w - nw) // 2
        box = (left, 0, left + nw, h)
    else:                                  # too tall: trim top/bottom around focus
        nh = int(round(w / RATIO))
        top = int(round((h - nh) * focus))
        box = (0, top, w, top + nh)
    return im.crop(box)


def main():
    picks = json.load(open(sys.argv[1], encoding="utf-8"))
    imgdir = sys.argv[2]
    os.makedirs(imgdir, exist_ok=True)
    tmp = "/tmp/pd_src"
    os.makedirs(tmp, exist_ok=True)
    cpath = os.path.join(imgdir, "credits.json")
    credits = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else {}
    for slug, p in picks.items():
        url = p.get("full") or p.get("thumb")
        if not url:
            print(f"- {slug}: no url"); continue
        ext = os.path.splitext(url.split("?")[0])[1].lower() or ".jpg"
        raw = os.path.join(tmp, slug + ext)
        try:
            if not os.path.exists(raw):
                fetch(url, raw)
            im = Image.open(raw)
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            im = im.convert("RGB")
        except Exception as e:
            print(f"! {slug}: {e}"); continue
        cropped = crop_3x2(im, p.get("focus", 0.5))
        out = {"slug": slug, "file": p.get("file") or p.get("title"), "license": p.get("license"),
               "license_url": p.get("license_url") or "", "artist": p.get("artist") or "",
               "page": p.get("page"), "source_px": list(im.size), "crop_px": list(cropped.size),
               "widths": [], "files": {}}
        for w in WIDTHS:
            if w > cropped.size[0]:
                continue
            h = int(round(w / RATIO))
            r = cropped.resize((w, h), Image.LANCZOS)
            name = f"{slug}-{w}.webp"
            r.save(os.path.join(imgdir, name), "WEBP", quality=82, method=6)
            out["widths"].append(w)
            out["files"][w] = name
        credits[slug] = out
        print(f"+ {slug}: {out['widths']} from {im.size}")
    json.dump(credits, open(cpath, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
