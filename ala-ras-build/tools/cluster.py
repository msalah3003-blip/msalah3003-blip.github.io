#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cluster.py — بيجمّع الخبر الواحد من مصادر مختلفة، ويرتّبه بحسب حركته.

    python3 tools/cluster.py                  # طابور عادي (آخر ساعتين)
    python3 tools/cluster.py --window 120     # نافذة أوسع
    python3 tools/cluster.py --json           # المخرجات كـ JSON

المدخل:  data/items.json (من fetch.py) + src/content.json (المنشور، لمنع التكرار)
المخرج: data/queue.json — كلسترز مرتّبة، ولكل واحد: نطاقات مستقلة، حركة آخر ساعة،
        وهل هو «ترند عالي» (بيتجاوز البوابة الساعية).

قاعدة الترند العالي (مكتوبة كرقم مش إحساس):
  - 4 نطاقات مستقلة على الأقل، و3 عناصر على الأقل في آخر 60 دقيقة  → ترند عالي
  - أو 6 نطاقات على الأقل، وعنصرين على الأقل في آخر 60 دقيقة      → ترند عالي
كل مرة القاعدة دي بتشتغل بتتسجل في data/breakouts.jsonl للمراجعة.
"""
import argparse
import collections
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CAIRO = timezone(timedelta(hours=2))

BREAKOUT_DOMAINS = 4
BREAKOUT_LAST_HOUR = 3
BREAKOUT_DOMAINS_ALT = 6
BREAKOUT_LAST_HOUR_ALT = 2

STOP = set("""من في على إلى عن مع بعد قبل خلال بين حتى عند لدى منذ حول ضد نحو دون سوى
الذي التي الذين اللذين التي هذا هذه هؤلاء ذلك تلك هناك هنا كما لكن بل ثم قد لقد كان كانت يكون
تكون وقال قال قالت وقالت يقول تقول إن أن إنه أنه أنها انه انها لا لم لن ما ماذا هل كيف لماذا متى أين
هو هي هم هن أنا نحن أنت يوم أمس اليوم غدا الآن الان جديدة جديد عاجل بالفيديو فيديو صور بالصور
تفاصيل تعرف ماذا كل بعض غير أيضا ايضا فقط جدا حول عدة عدد ضمن إثر اثر بسبب وفق حسب
أول آخر اخير أخير أهم اهم أبرز ابرز خاص عامة بشكل خلال منها منه فيها فيه عليها عليه إليها اليه
""".split())

# كلمات عامة جدا في العناوين الإخبارية، مش مميزة لخبر بعينه
WEAK = set("""مصر مصرية المصري المصريين العربية العربي السعودية الإمارات إسرائيل غزة لبنان سوريا العراق
أمريكا الولايات واشنطن روسيا تركيا قطر الكويت الأردن اليمن السودان ليبيا تونس المغرب الجزائر
حكومة وزارة رئيس الوزراء مجلس النواب الشعب الجيش قوات الشرطة الأمن القضية محكمة
""".split())


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", s)          # تشكيل وتطويل
    s = re.sub(r"[إأآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"[٠-٩]", lambda m: str(ord(m.group(0)) - 0x0660), s)
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def stem(w):
    """تجذيع خفيف: بيشيل «ال» واللواحق الشائعة عشان «يعلن/تعليق/أعلن» يتقابلوا."""
    if w.startswith("ال") and len(w) > 4:
        w = w[2:]
    if len(w) > 4 and w[0] in "وتبفلمن" and w[1:3] not in ("ال",):
        pass
    for suf in ("ات", "ون", "ين", "ان", "ها", "هم", "هن", "ية", "يه", "ه"):
        if len(w) - len(suf) >= 3 and w.endswith(suf):
            w = w[:-len(suf)]
            break
    return w


def tokens(title):
    out = []
    for w in norm(title).split():
        if len(w) < 3 or w in STOP:
            continue
        out.append(stem(w))
    return out


def trigrams(toks):
    g = set()
    for w in toks:
        w = f"_{w}_"
        g |= {w[i:i+3] for i in range(len(w) - 2)}
    return g


def overlap(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / min(len(a), len(b))


def sim(t1, t2):
    """تشابه عنوانين: تغطية الكلمات + تقاطع الثلاثيات، بشرط كلمة مميزة مشتركة."""
    common = t1 & t2
    strong = {w for w in common if w not in WEAK and len(w) > 3}
    if not strong:
        return 0.0
    ov = overlap(t1, t2)
    g1, g2 = trigrams(t1), trigrams(t2)
    tg = len(g1 & g2) / max(1, min(len(g1), len(g2)))
    return 0.6 * ov + 0.4 * tg


def load_published(path):
    if not os.path.exists(path):
        return {"slugs": set(), "titles": [], "links": set()}
    data = json.load(open(path, encoding="utf-8"))
    slugs = {a["slug"] for a in data}
    titles = [set(tokens(a["title"])) for a in data]
    links = set()
    for a in data:
        for s in a.get("sources") or []:
            links.add((s.get("url") or "").split("?")[0])
    return {"slugs": slugs, "titles": titles, "links": links}


# الأقسام الجديدة بتتوجّه بالكلمات، لأن أغلب الخلاصات بتحط كل حاجة تحت «عالم».
# أديان: المؤسسة والطقس والنص. تقنية البناء: العالم المشيّد — مش أسعار عقارات ولا تقنية عامة.
SECTION_RULES = [
    ("أديان", ["كنيسة", "بطريرك", "البابا", "قداس", "مطران", "رهبان", "دير", "أديرة", "الأزهر",
               "شيخ الأزهر", "مفتي", "فتوى", "مسجد", "جامع", "صلاة", "خطبة", "حج", "عمرة",
               "عيد الميلاد", "المهد", "مسيحي", "مسيحيو", "إسلامي", "إسلام", "يهود", "يهودي",
               "ديانة", "ديانات", "مذهب", "طائفة", "القرآن", "الكتاب المقدس", "إنجيل", "تلمود",
               "واعظ", "كنسي", "حاخام", "الفاتيكان", "كنيسة القيامة"]),
    ("تقنية البناء", ["إنشاءات", "أعمال البناء", "تشييد", "مشروع قومي", "مشروعات قومية", "جسر",
                      "كوبري", "أنفاق", "مترو", "السد العالي", "سد ", "محطة كهرباء", "محطة تحلية",
                      "شبكة الكهرباء", "خط نقل", "توسعة مطار", "ميناء", "أرصفة", "أبراج", "مواد بناء",
                      "أسمنت", "حديد التسليح", "خرسانة", "رافعة", "هندسة مدنية", "بنية تحتية",
                      "البنية التحتية", "ميجا", "مدينة جديدة", "إسكان", "ترميم", "صيانة الطرق",
                      "كبارى", "الطرق والكباري", "مشروع إسكان", "تطوير عشوائيات"]),
]


def route_section(title):
    t = (title or "")
    for name, words in SECTION_RULES:
        for w in words:
            if w in t:
                return name
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", default=os.path.join(ROOT, "data", "items.json"))
    ap.add_argument("--content", default=os.path.join(ROOT, "src", "content.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "queue.json"))
    ap.add_argument("--window", type=int, default=720,
                    help="نافذة العناصر بالدقايق (٧٢٠ = ١٢ ساعة، أمر main ٢٦/١٢)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    now = datetime.now(CAIRO)
    items = json.load(open(args.items, encoding="utf-8"))
    pub = load_published(args.content)

    # 1) فلترة زمنية + استبعاد المنشور
    cand = []
    for it in items:
        ts = it.get("published")
        if not ts:
            continue
        try:
            d = datetime.fromisoformat(ts)
        except ValueError:
            continue
        age = (now - d).total_seconds() / 60
        if age > args.window or age < -120:
            continue
        link = (it.get("link") or "").split("?")[0]
        if link in pub["links"]:
            continue
        t = tokens(it["title"])
        if len(t) < 2:
            continue
        if any(sim(set(t), pt) >= 0.6 for pt in pub["titles"]):
            continue
        it["_age"] = age
        it["_tok"] = set(t)
        cand.append(it)

    cand.sort(key=lambda x: x.get("published") or "", reverse=True)

    # 2026-12-26 (main): مصدر واحد بيملى نص النافذة (rtarabic ١٩ من ٤٣ = ٤٤٪) بيشوّه التغطية —
    # حدث بيغطّيه لوحده بيبان كأنه مش مغطّى، وحدث مغطّى من نطاقين بيغرق وسط الفيد الغزير.
    DOMAIN_CAP = 8
    _before = collections.Counter(x["domain"] for x in cand)
    _kept, _per = [], collections.Counter()
    for _it in cand:
        if _per[_it["domain"]] >= DOMAIN_CAP:
            continue
        _per[_it["domain"]] += 1
        _kept.append(_it)
    _dropped = len(cand) - len(_kept)
    print("توزيع النطاقات: %d عنصر · %d نطاق · أعلى حصة: %s"
          % (len(cand), len(_before),
             ", ".join("%s %d%%" % (d, round(100 * c / max(len(cand), 1)))
                       for d, c in _before.most_common(4))))
    if _dropped:
        print("سقف %d لكل نطاق: اتشال %d عنصر · النافذة بقت %d"
              % (DOMAIN_CAP, _dropped, len(_kept)))
    cand = _kept

    # 2) كلسترينج جشع
    clusters = []
    for it in cand:
        best, best_sim = None, 0.0
        for c in clusters:
            s = sim(it["_tok"], c["_tok"])
            if s > best_sim:
                best, best_sim = c, s
        if best and best_sim >= 0.42:
            best["items"].append(it)
            best["_tok"] |= it["_tok"]
        else:
            clusters.append({"items": [it], "_tok": set(it["_tok"])})

    # 3) حساب الحركة
    out = []
    for i, c in enumerate(clusters):
        its = sorted(c["items"], key=lambda x: x.get("published") or "", reverse=True)
        domains = sorted({x["domain"] for x in its})
        last60 = [x for x in its if x["_age"] <= 60]
        last15 = [x for x in its if x["_age"] <= 15]
        newest = its[0]
        sections = {}
        routed = route_section(c.get("title") or "")
        for x in its:
            sections[x.get("section", "")] = sections.get(x.get("section", ""), 0) + 1
        section = routed or (max(sections, key=sections.get) if sections else "")
        score = 4 * len(domains) + 2 * len(last60) + 1 * len(last15) + max(0, 3 - newest["_age"] / 60)
        breakout = ((len(domains) >= BREAKOUT_DOMAINS and len(last60) >= BREAKOUT_LAST_HOUR) or
                    (len(domains) >= BREAKOUT_DOMAINS_ALT and len(last60) >= BREAKOUT_LAST_HOUR_ALT))
        out.append({
            "id": f"c{i:03d}",
            "score": round(score, 1),
            "breakout": breakout,
            "domains": domains,
            "n_domains": len(domains),
            "n_items": len(its),
            "last_hour": len(last60),
            "last_15min": len(last15),
            "newest": newest.get("published"),
            "age_min": round(newest["_age"]),
            "section": section,
            "title": newest["title"],
            "items": [{k: v for k, v in x.items() if not k.startswith("_")} for x in its[:12]],
        })

    out.sort(key=lambda x: (x["breakout"], x["score"]), reverse=True)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({"generated_at": now.isoformat(timespec="seconds"), "window_min": args.window,
               "candidates": len(cand), "clusters": out}, open(args.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # 4) تسجيل الترندات العالية
    blog = os.path.join(os.path.dirname(args.out), "breakouts.jsonl")
    for c in out:
        if c["breakout"]:
            with open(blog, "a", encoding="utf-8") as f:
                f.write(json.dumps({"at": now.isoformat(timespec="seconds"), "id": c["id"],
                                    "title": c["title"], "domains": c["domains"],
                                    "last_hour": c["last_hour"], "score": c["score"]},
                                   ensure_ascii=False) + "\n")

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    print(f"عناصر في النافذة: {len(cand)} · كلسترز: {len(out)}\n")
    for c in out[:15]:
        flag = "⚡ ترند عالي" if c["breakout"] else "  "
        print(f"{flag} [{c['id']}] نتيجة {c['score']:>5} · {c['n_domains']} نطاق · "
              f"{c['last_hour']} في آخر ساعة · عمر {c['age_min']}د · {c['section']}")
        print(f"      {c['title'][:90]}")
        print(f"      {', '.join(c['domains'][:6])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
