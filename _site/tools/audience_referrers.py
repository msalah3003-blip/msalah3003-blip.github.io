#!/usr/bin/env python3
"""يقرا عدّاد abacus (oneworld-evo): زيارات لكل صفحة ولكل مصدر.
الاستخدام: python3 referrers.py YYYY-MM-DD [--slugs a,b] [--refs x,y]
null = المفتاح مش موجود (الصفحة مش محسوبة) — مش صفر.
"""
import json, sys, time, datetime, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
BASE = "https://abacus.jasoncameron.dev/get/oneworld-evo/"
SLUGS = ["home","ala-ras-kol-daqiqa","shop","akhbar","awraq","namazij","en","molakhas",
         "adawatik","mozakra","thikaa","laab","simple-explainers","oneworld-explained",
         "discover-the-world","simple-science","deep-depths","why-we-forget","cairo-on-line",
         "water-atlas","efham-elkora","mukhtabar-alsuluk","load-logic","al-riyadh-tamshi",
         "qisas-al-anbiya","al-aqeedah","al-fiqh","architecture-engineer","gelecegin-dunyasi",
         "le-monde-du-futur","die-welt-der-zukunft","el-mundo-del-futuro"]
# أسماء المصادر اللي /i18n.js بيكتبها فعلاً: بياخد hostname الـreferrer ويحوّل
# كل حاجة مش حرف/رقم لشرطة — يعني google.com → google-com، bing.com → bing-com.
# ٢٦/١٢: القايمة القديمة كانت بتقرا "google" و"bing" و"facebook" من غير -com،
# والمفاتيح دي مش موجودة أبدًا (404 دايمًا) — فكانت قراءة «مفيش مصادر» وهي غلط.
# المقاس: pv-bing-com موجود بقيَم (shop 14 · mozakra 16 · adawatik 19).
REFS = ["direct","google-com","bing-com","youtube-com","m-youtube-com",
        "facebook-com","t-co","instagram-com","x-com","duckduckgo-com"]
BREAKER = {"strikes": 0, "open": False}


def get(key, tries=3):
    """int = value · None = key missing (404) · 'unread' = not read (429/network)."""
    if BREAKER["open"]:
        return 'unread'
    for i in range(tries):
        try:
            with urllib.request.urlopen(BASE+key, timeout=15) as r:
                v = json.loads(r.read().decode())
            BREAKER["strikes"] = 0
            return v.get("value") if "value" in v else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 500, 502, 503, 504):
                BREAKER["strikes"] += 1
                if BREAKER["strikes"] >= 6:
                    BREAKER["open"] = True
                    return 'unread'
                if i < tries-1:
                    time.sleep(2 * (i+1)); continue
            return 'unread'
        except Exception:
            if i < tries-1:
                time.sleep(2 * (i+1)); continue
            return 'unread'
    return 'unread'

def main():
    day = sys.argv[1] if len(sys.argv)>1 else datetime.date.today().isoformat()
    slugs, refs = SLUGS, REFS
    for a in sys.argv[2:]:
        if a.startswith("--slugs="): slugs=[x for x in a.split("=",1)[1].split(",") if x]
        if a.startswith("--refs="): refs=[x for x in a.split("=",1)[1].split(",") if x]
    keys=[("pv-"+s, s, None) for s in slugs]+[("pv-%s--ref-%s"%(s,r), s, r) for s in slugs for r in refs]
    # abacus بيرمي 429 بسرعة على الطلبات المتزامنة، و429 معناه «مقروش» مش «صفر».
    # عامل واحد + فاصل صغير = قراءة كاملة من غير unread.
    vals=[]
    for k in keys:
        vals.append(get(k[0]))
        time.sleep(1.2)
    # retry_unread: إعادة المحاولة على اللي رجع unread بس، بعد استراحة
    time.sleep(5)
    for i, v in enumerate(vals):
        if v == 'unread':
            vals[i] = get(keys[i][0], tries=2)
            time.sleep(1.2)
    pages={s:{"pageviews":None,"by_referrer":{}} for s in slugs}
    unread=0  # لازم قبل اللوب: unread += 1 جواه
    for (k,s,r),v in zip(keys,vals):
        if r is None: pages[s]["pageviews"]=v
        elif v == "unread": unread += 1
        elif v is not None: pages[s]["by_referrer"][r]=v
    counted=uncounted=0; yt=0; yt_seen=False
    for s,p in pages.items():
        if p["pageviews"] is None and not p["by_referrer"]:
            p["status"]="not_counted"; uncounted+=1
        else:
            p["status"]="counted"; counted+=1
        for r,v in p["by_referrer"].items():
            if r in ("youtube-com","m-youtube-com","youtube"): yt+=v; yt_seen=True
    out={"schema":"audience/referrers/1","date":day,
         "source":"abacus.jasoncameron.dev/get/oneworld-evo (عدّاد /i18n.js)",
         "note":"null = المفتاح مش موجود: الصفحة مش محسوبة أو مفيش زيارات مسجّلة — مش صفر مؤكد",
         "partial":unread>0,
         "totals":{"counted_pages":counted,"uncounted_pages":uncounted,"unread_keys":unread,"from_youtube":yt if yt_seen else None},
         "pages":pages}
    print(json.dumps(out, ensure_ascii=False, indent=1))
if __name__=="__main__": main()
