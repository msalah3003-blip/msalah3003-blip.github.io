#!/usr/bin/env python3
"""title_demand.py — هل العبارة دي حد بيكتبها في بحث يوتيوب؟

بيستخدم اقتراحات البحث بتاعة يوتيوب نفسها (autocomplete).
مش بيقيس حجم البحث — بيقول بس: العبارة موجودة كاقتراح (ناس بتكتبها) ولا لأ.

الاستخدام:
  python3 title_demand.py "مترو القاهرة الخط الثالث"
  python3 title_demand.py --title "مترو الأنفاق تحت نهر النيل: إزاي عدّى؟"

الخروج: 0 = موجودة، 1 = مش موجودة، 2 = خطأ شبكة.
"""
import argparse, json, sys, unicodedata, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        s = s.replace(a, b)
    s = "".join(ch for ch in s if ch.isalnum() or ch.isspace() or ch in "؟?")
    return " ".join(s.lower().split())


def suggest(q):
    u = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(
        {"client": "firefox", "hl": "ar", "ds": "yt", "q": q})
    d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read().decode("utf-8", "ignore"))
    return d[1]


def strip_title(t):
    """العنوان كامل مش بيتبحث بيه؛ بنشيل الجزء بعد النقطتين أو الشرطة."""
    for sep in (":", "|", "—", "-"):
        if sep in t:
            t = t.split(sep)[0]
    return t.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phrase", nargs="?")
    ap.add_argument("--title", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    phrase = a.phrase or strip_title(a.title)
    if not phrase:
        print("محتاج عبارة أو عنوان")
        return 1
    words = norm(phrase).split()
    probes = []
    for n in range(min(len(words), 5), 1, -1):
        probes.append(" ".join(words[:n]))
    if len(words) == 1:
        probes.append(words[0])

    head_words = len(norm(phrase).split())
    found, evidence, matched_words = False, [], 0
    try:
        for p in probes:
            for s in suggest(p):
                evidence.append(s)
                ns = norm(s)
                if ns == norm(phrase) or ns.startswith(norm(phrase)):
                    found = True
                    matched_words = max(matched_words, len(p.split()))
            if found:
                break
    except Exception as e:
        print(f"خطأ شبكة: {e}")
        return 2

    strong = found and matched_words >= head_words
    out = {"phrase": phrase, "probes": probes, "found": found, "strong": strong,
           "head_words": head_words, "matched_words": matched_words,
           "suggestions_seen": sorted(set(evidence))[:12]}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(("موجودة في اقتراحات يوتيوب" if found else "مش موجودة في اقتراحات يوتيوب") + f": {phrase}")
        if evidence:
            print("  الاقتراحات اللي رجعت: " + " · ".join(sorted(set(evidence))[:8]))
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
