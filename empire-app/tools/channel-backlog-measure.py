#!/usr/bin/env python3
# ⚠️ معطّل ٢٧/١٢/٢٠٢٦ — متشغّلوش من غير ما تقرا ده:
# المصدر اللي بيقيس منه (YouTube RSS: /feeds/videos.xml) بيرجّع HTTP 503 لكل قناة، حتى
# قنوات مش بتاعتنا، من ١٤/١٢/٢٠٢٦. مش خطأ في السكربت. آخر قياس ناجح: ١٤/١٢.
# الفحص اللي يثبت إن المصدر رجع:
#   curl -s -o /dev/null -w '%{http_code}' 'https://www.youtube.com/feeds/videos.xml?channel_id=UC_x5XG1OV2P6uZZ5FSM9Ttw'
# لو رجّع 200، شيل التعطيل من .github/workflows/trends.yml ورجّع الخطوة.
# -*- coding: utf-8 -*-
"""channel-backlog-measure.py — يقيس نشاط القنوات ويسجّل القياس في channel_backlog.json.

ليه: بوابة البناء في trends-build.sh بترفض أي backlog عمره أكتر من 48 ساعة، والـbacklog
مكانش فيه أي حاجة بتحدّث تاريخه، فالساعة كانت بتقدم لوحدها والببناء بيقف. السكربت ده
بيقيس النشاط الحقيقي من YouTube (RSS عام، مفيش توكن) ويكتب القياس مع generated_at،
والتشغيل اليومي بيخليه يتجدد لوحده بدل ما حد يفتكره.

اللي بيتقاس لكل قناة: آخر رفع · متوسط الفاصل بين الرفعات في آخر 15 رفع · عدد الرفعات
في النافذة. اللي مش بيتقاس: إجمالي عدد فيديوهات القناة (ده محتاج YouTube API بمفتاح).

الاستخدام:
    python3 channel-backlog-measure.py <backlog.json> [--report]

الخروج: 0 = اتكتب قياس · 1 = مفيش ولا قناة اتقاست (مفيش كتابة) · 2 = الملف مش مقروء
"""
import datetime
import json
import os
import re
import sys
import time
import urllib.request

RSS = "https://www.youtube.com/feeds/videos.xml?channel_id=%s"

# خرائط slug في الـbacklog → قناة YouTube. الاسم العربي مصدر المطابقة (سجل القنوات
# empire.channels/2 وتوكنات القنوات المحلية)، مش تخمين من الاسم الإنجليزي.
CHANNELS = {
    "alqahira":                {"id": "UCLhKW7lh5FMIum6b0m42J3g", "name": "القاهرة على الخط"},
    "al-amak":                 {"id": "UC9N-Y8PuoMHx-WWiqXTM_OQ", "name": "الأعماق"},
    "mostaqbal-alalam":        {"id": "UC9tRFSF5RYQRNxKRxhn0xTQ", "name": "مستقبل العالم"},
    "atlas-almaa":             {"id": "UCDGHOxXXxwI5JV9GCOWjd4Q", "name": "أطلس الماء العربي"},
    "tarikh-hadarat":          {"id": "UCcz4HpFQbDJs8GY3yHzL-xw", "name": "تاريخ وحضارات"},
    "animal-world":            {"id": "UCU4RDytMW1I-sW8hX7B9zNg", "name": "عالم الحيوان بالعربي"},
    "why-we-forget":           {"id": "UCAyeLRExaX0own-DoW4llLw", "name": "لماذا ننسى"},
    "architecture-engineer":   {"id": "UCUljN7NrnkK9OjHUHhxjj5Q", "name": "هندسة وعمارة"},
    "hekayat-alnojoom":        {"id": "UCXpSGa-aMtJcBcqUthHWm2w", "name": "حكايات النجوم"},
    "ulum-basita-science":     {"id": "UCGavIILx-JwoBVChQlQ4MtA", "name": "علوم بسيطة"},
    "ghumood-wa-alghaz":       {"id": "UCu8KZUiwuY6AJrmKolysF7w", "name": "غموض وألغاز"},
    "english-bel-arabiyy":     {"id": "UCR31my52W1u6EO8yaQu4o6g", "name": "إنجليزي بالعربي"},
    "little-hearts-world-tv":  {"id": "UC2NlKF0lTfjAIiQt0AsDnPQ", "name": "عالم القلوب الصغيرة"},
}


try:  # بره GitHub Actions (تشغيل محلي) كل شبكة عبر netgate. جو الـrunner netgate مش موجود.
    import netgate  # type: ignore
except Exception:
    netgate = None


def fetch(url, tries=3, timeout=30):
    if netgate is not None:
        return netgate.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0 (compatible; backlog-measure)"})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; backlog-measure)"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace"), None
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, str(e)[:120])
            if i + 1 < tries:
                time.sleep(2 * (i + 1))
    return None, last


def parse_feed(xml):
    pubs = re.findall(r"<published>([^<]+)</published>", xml)
    stamps = []
    for p in pubs:
        try:
            stamps.append(datetime.datetime.fromisoformat(p.replace("Z", "+00:00")))
        except Exception:
            pass
    stamps.sort(reverse=True)
    return stamps


def measure(cid):
    xml, err = fetch(RSS % cid)
    if err:
        return None, err
    stamps = parse_feed(xml)
    if not stamps:
        return None, "feed فيه صفر رفع"
    now = datetime.datetime.now(datetime.timezone.utc)
    gaps = [(stamps[i] - stamps[i + 1]).total_seconds() / 86400.0 for i in range(len(stamps) - 1)]
    return {
        "last_upload_at": stamps[0].astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uploads_in_window": len(stamps),
        "gap_days_avg": round(sum(gaps) / len(gaps), 2) if gaps else None,
        "days_since_last_upload": round((now - stamps[0]).total_seconds() / 86400.0, 2),
    }, None


def main():
    if len(sys.argv) < 2:
        print("usage: channel-backlog-measure.py <backlog.json> [--report]")
        return 2
    path = sys.argv[1]
    report_only = "--report" in sys.argv
    try:
        b = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("ERROR: مش قادر أقرا %s (%s)" % (path, e))
        return 2
    chans = b.get("channels") or {}
    now = datetime.datetime.now(datetime.timezone.utc)
    measured, failed, skipped = {}, {}, []
    for slug in sorted(chans):
        info = CHANNELS.get(slug)
        if not info:
            skipped.append(slug)
            print("SKIP  %-24s مفيش mapping لقناة YouTube" % slug)
            continue
        m, err = measure(info["id"])
        if err:
            failed[slug] = err
            print("FAIL  %-24s %s" % (slug, err))
            continue
        m["channel_id"] = info["id"]
        m["channel_name"] = info["name"]
        m["measured_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        m["source"] = "youtube-rss"
        measured[slug] = m
        print("OK    %-24s آخر رفع %s (من %s يوم) · فاصل %.2f يوم · %d رفع في النافذة"
              % (slug, m["last_upload_at"], m["days_since_last_upload"],
                 m["gap_days_avg"] if m["gap_days_avg"] is not None else -1, m["uploads_in_window"]))
    if not measured:
        print("ERROR: مفيش ولا قناة اتقاست — مفيش كتابة (الملف سايبه زي ما هو)")
        return 1
    if report_only:
        return 0
    oldest = max((m["days_since_last_upload"] for m in measured.values()), default=None)
    b["generated_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    b["measured_from"] = "youtube-rss"
    b["measured_channels"] = len(measured)
    b["measurement"] = {
        "measured_at": b["generated_at"],
        "measured_from": "youtube-rss",
        "measured_channels": len(measured),
        "unmapped_channels": skipped,
        "failed_channels": failed,
        "oldest_days_since_last_upload": oldest,
        "note": ("generated_at هو وقت القياس الفعلي لنشاط القنوات (آخر رفع · متوسط الفاصل · عدد الرفعات "
                 "في آخر 15). مش تاريخ تحرير الملف."),
    }
    for slug, m in measured.items():
        chans[slug]["activity"] = m
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(b, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)
    print("WROTE %s · قنوات مقاسة %d · مش mapped %d · فشلت %d · أقدم رفع من %s يوم"
          % (path, len(measured), len(skipped), len(failed), oldest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
