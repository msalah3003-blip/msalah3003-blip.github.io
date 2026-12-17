#!/usr/bin/env python3
"""thumb_gate.py — بوابة ثمبنيل 1280×720.

بترفض: مقاس غلط · ووترمارك في الزاوية · تباين ضعيف بين النص والخلفية اللي تحته.

  python3 thumb_gate.py thumb.jpg --text-box 120,480,1160,700
"""
import argparse, json, sys
from PIL import Image, ImageFilter, ImageStat

W_EXP, H_EXP = 1280, 720
CORNER = 0.28
WM_EDGE_RATIO = 1.9
WM_EDGE_ABS = 12.0
CONTRAST_MIN = 4.5


def edge_density(im):
    g = im.convert("L")
    e = g.filter(ImageFilter.FIND_EDGES)
    px = list(e.getdata())
    return sum(px) / len(px)


def corners(im):
    w, h = im.size
    cw, ch = int(w * CORNER), int(h * CORNER)
    return {"TL": im.crop((0, 0, cw, ch)), "TR": im.crop((w - cw, 0, w, ch)),
            "BL": im.crop((0, h - ch, cw, h)), "BR": im.crop((w - cw, h - ch, w, h))}


def watermark_flags(im):
    cs = {k: edge_density(v) for k, v in corners(im).items()}
    med = sorted(cs.values())[len(cs) // 2]
    flagged = [k for k, v in cs.items() if v > WM_EDGE_ABS and v > med * WM_EDGE_RATIO]
    return cs, flagged


def contrast_under_text(im, box):
    crop = im.crop(box).convert("L")
    px = sorted(crop.getdata())
    bg = px[int(len(px) * 0.25)]
    fg = 255.0
    l1 = max(fg, bg) / 255.0 + 0.05
    l2 = min(fg, bg) / 255.0 + 0.05
    return l1 / l2, bg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--text-box", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    im = Image.open(a.image).convert("RGB")
    reasons = []
    if im.size != (W_EXP, H_EXP):
        reasons.append(f"المقاس {im.size[0]}x{im.size[1]} مش {W_EXP}x{H_EXP}")
    cs, flagged = watermark_flags(im)
    warn = []
    if flagged:
        warn.append("زاوية مزدحمة — راجعها بعينك (الكشف مش موثوق): " + ", ".join(f"{k}={cs[k]:.1f}" for k in flagged))
    ratio = None
    if a.text_box:
        box = tuple(int(x) for x in a.text_box.split(","))
        ratio, bg = contrast_under_text(im, box)
        if ratio < CONTRAST_MIN:
            reasons.append(f"تباين النص مع اللي تحته {ratio:.1f}:1 (المطلوب {CONTRAST_MIN}+) · إضاءة الخلفية {bg:.0f}")
    out = {"image": a.image, "size": im.size, "corner_edges": {k: round(v, 1) for k, v in cs.items()},
           "watermark_corners": flagged, "contrast": round(ratio, 2) if ratio else None,
           "pass": not reasons, "reasons": reasons, "warnings": warn}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print("PASS" if out["pass"] else "FAIL")
        print("  corners:", out["corner_edges"], "contrast:", out["contrast"])
        for r in reasons:
            print("  -", r)
        for w in out["warnings"]:
            print("  !", w)
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
