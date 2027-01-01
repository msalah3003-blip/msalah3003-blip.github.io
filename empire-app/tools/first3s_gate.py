#!/usr/bin/env python3
"""first3s_gate.py — بوابة أول 3 ثواني.

بترفض أي فيديو بيفتح على كارت ساكن. القاعدة مبنية على قياس 347 فيديو:
الفيديوهات اللي فريمها الأول كارت ساكن: 159 مشاهدة متوسط (n=64)
واللي فريمها الأول صورة حقيقية: 323 متوسط (n=87) — 2×.

الاستخدام:
  python3 first3s_gate.py video.mp4 [--opening-text "نص أول 3 ثواني"] [--json]

الخروج: 0 = PASS، 1 = FAIL (مع الأسباب).
"""
import argparse, json, os, subprocess, sys, tempfile

EDGE_MIN = 8.0        # كثافة الحواف عند 0.0 ثانية
MAD_MIN = 0.25       # أقل فرق بين 0.0 و2.5 عشان نعتبر إن فيه حركة/تغيير (زووم بطيء = ~0.5)
FLAT_DOMINANT = 0.92  # نسبة البكسل في اللون الغالب: فوق كده = كارت مسطّح


def grab(path, t, out):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", path,
         "-frames:v", "1", "-vf", "scale=160:284", out],
        check=True)
    return out


def load(path):
    from PIL import Image
    return Image.open(path).convert("RGB")


def edge_density(im):
    from PIL import ImageFilter
    g = im.convert("L")
    e = g.filter(ImageFilter.FIND_EDGES)
    px = list(e.getdata())
    return sum(px) / len(px)


def dominant_share(im):
    q = im.quantize(colors=8).convert("RGB")
    px = list(q.getdata())
    counts = {}
    for p in px:
        counts[p] = counts.get(p, 0) + 1
    return max(counts.values()) / len(px)


def mad(a, b):
    pa, pb = list(a.getdata()), list(b.getdata())
    n = min(len(pa), len(pb))
    tot = 0
    for i in range(n):
        ta, tb = pa[i], pb[i]
        tot += (abs(ta[0] - tb[0]) + abs(ta[1] - tb[1]) + abs(ta[2] - tb[2])) / 3
    return tot / n


def has_question_or_number(text):
    if not text:
        return False, "مفيش نص افتتاحي متمرر (--opening-text)"
    if "؟" in text or "?" in text:
        return True, "فيه سؤال"
    if any(ch.isdigit() for ch in text) or any(ch in text for ch in "٠١٢٣٤٥٦٧٨٩"):
        return True, "فيه رقم"
    return False, "مفيش «؟» ولا رقم في نص أول 3 ثواني"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--opening-text", default="", help="النص اللي بيظهر على الشاشة في أول 3 ثواني")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.video):
        print(f"FAIL: الملف مش موجود: {a.video}")
        return 1

    tmp = tempfile.mkdtemp()
    f0 = load(grab(a.video, 0.0, os.path.join(tmp, "f0.png")))
    f25 = load(grab(a.video, 2.5, os.path.join(tmp, "f25.png")))

    e0 = edge_density(f0)
    dom = dominant_share(f0)
    mv = mad(f0, f25)
    ok_text, why_text = has_question_or_number(a.opening_text)

    reasons = []
    if e0 < EDGE_MIN:
        reasons.append(f"كارت ساكن: كثافة الحواف عند 0.0 = {e0:.1f} (المطلوب ≥ {EDGE_MIN})")
    if dom > FLAT_DOMINANT:
        reasons.append(f"لون واحد مسيطر على {dom*100:.0f}% من الفريم الأول (الحد {FLAT_DOMINANT*100:.0f}%)")
    if mv < MAD_MIN:
        reasons.append(f"مفيش تغيير بين 0.0 و2.5 ثانية: {mv:.2f} (المطلوب ≥ {MAD_MIN})")
    if not ok_text:
        reasons.append(why_text)

    out = {
        "video": a.video,
        "edge_0s": round(e0, 2),
        "dominant_share_0s": round(dom, 3),
        "mad_0_2_5s": round(mv, 3),
        "opening_text_ok": ok_text,
        "pass": not reasons,
        "reasons": reasons,
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print("PASS" if out["pass"] else "FAIL")
        for k in ("edge_0s", "dominant_share_0s", "mad_0_2_5s"):
            print(f"  {k}: {out[k]}")
        for r in reasons:
            print(f"  - {r}")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
