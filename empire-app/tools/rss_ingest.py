#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مصادر RSS جنب محرك الترند — من غير لمس كود المحرك.

ليه (الوالد، 18/12 06:46): محرك الترند طلّع صفّين بس في الدورة، فبلوج واحد من
الـ36 كان عنده صف يكتب منه. الهدف: صفوف حقيقية تغطي موضوعات الـ36 بلوج.

القواعد:
- كل مصدر لازم يرد ويطلع صفوف فعلية قبل ما يتحسب «شغّال». اللي مايردش بيروح
  قايمة منفصلة (`gen/rss-dead.json`) ومايتحسبش في العدّ ولا يتكتب منه.
- مفيش موضوع بيتولّد من غير عنوان حقيقي من المصدر: العنوان والرابط والوقت
  بيتنقلوا زي ما هما.
- الشبكة من `netgate` بس (زي باقي المستودع).
- الملف ده مش محرك الترند: بيقرأ مصادر ويطلع صفوف، وخلاص.

الاستخدام:
  python3 rss_ingest.py            # يجيب ويقيس ويطبع الأرقام
  python3 rss_ingest.py --write    # نفسه + يكتب gen/rss-rows.json
"""
import json, os, re, sys, time, datetime, html
import xml.etree.ElementTree as ET
import netgate

OUT = "/downloads/gen"
ROWS = os.path.join(OUT, "rss-rows.json")
DEAD = os.path.join(OUT, "rss-dead.json")
STATUS = os.path.join(OUT, "rss-feeds-status.json")
MAX_AGE_H = 72

# بعض المضيفين بيرفضوا UA البوابة (7 مصادر رجعت 0 بيه ورجعت صفوف بـUA متصفح).
UA_BROWSER = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/122 Safari/537.36")

# كل رابط هنا اتفتح وردّ بصفوف فعلية (18/12). أي رابط ما ردّش اتحط في rss-dead.json
# ومش موجود في القايمة دي.
FEEDS = [
    # ---- عربي ----
    ("BBC عربي", "ar", "world", "https://feeds.bbci.co.uk/arabic/rss.xml"),
    ("DW عربي", "ar", "world", "https://rss.dw.com/rdf/rss-ar-all"),
    ("DW عربي علوم", "ar", "science", "https://rss.dw.com/rdf/rss-ar-sci"),
    ("DW عربي ثقافة", "ar", "history", "https://rss.dw.com/rdf/rss-ar-cul"),
    ("فرانس 24 عربي", "ar", "world", "https://www.france24.com/ar/rss"),
    ("سكاي نيوز عربية", "ar", "world", "https://www.skynewsarabia.com/rss"),
    ("الجزيرة نت", "ar", "world", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
    ("CNN عربي", "ar", "world", "https://arabic.cnn.com/api/v1/rss/rss.xml"),
    ("RT عربي", "ar", "world", "https://arabic.rt.com/rss/"),
    ("البورصة نيوز", "ar", "economy", "https://www.alborsaanews.com/rss"),
    ("فيتو", "ar", "world", "https://www.vetogate.com/rss"),
    ("اليوم السابع علوم", "ar", "science", "https://www.youm7.com/rss/SectionRss?SectionID=12"),
    # 26 Dec, main: more Arabic wires, measured before adding - each answered 200 with items
    # (empire-app/tools/trends-arabic-feeds.py). BBC عربي, سكاي نيوز, الجزيرة, CNN عربي and RT عربي were
    # already above; these four were the ones missing.
    ("سبوتنيك عربي", "ar", "world", "https://arabic.sputniknews.com/export/rss2/archive/index.xml"),
    ("AJnet", "ar", "world", "https://www.ajnet.me/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
    ("مدى مصر", "ar", "world", "https://www.madamasr.com/feed/"),
    ("القدس العربي", "ar", "world", "https://www.alquds.co.uk/feed/"),
    # ---- إنجليزي: علوم وصحة وحيوان ----
    ("BBC Science", "en", "science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("BBC Health", "en", "health", "https://feeds.bbci.co.uk/news/health/rss.xml"),
    ("BBC Nature", "en", "animals", "https://feeds.bbci.co.uk/nature/rss.xml"),
    ("ScienceDaily Science", "en", "science", "https://www.sciencedaily.com/rss/top/science.xml"),
    ("ScienceDaily Health", "en", "health", "https://www.sciencedaily.com/rss/health_medicine.xml"),
    ("ScienceDaily Animals", "en", "animals", "https://www.sciencedaily.com/rss/plants_animals.xml"),
    # 27 Dec, main's decision: the animal blog has no material because the wires carry no animal
    # story, not because its terms are too few - 682 rows today held none. Two more nature sources,
    # both opened and answering with rows before they were added:
    #   Phys.org Biology  30 items   ScienceAlert  10 items
    ("Phys.org Biology", "en", "animals", "https://phys.org/rss-feed/biology-news/"),
    ("ScienceAlert", "en", "animals", "https://www.sciencealert.com/rss"),
    ("Live Science", "en", "science", "https://www.livescience.com/feeds/all"),
    ("Science News", "en", "science", "https://www.sciencenews.org/feed"),
    ("NPR Science", "en", "science", "https://feeds.npr.org/1003/rss.xml"),
    # ---- فضاء ----
    ("NASA", "en", "space", "https://www.nasa.gov/rss/dyn/breaking_news.rss"),
    ("NASA Breaking", "en", "space", "https://www.nasa.gov/news-release/feed/"),
    ("Space.com", "en", "space", "https://www.space.com/feeds/all"),
    ("SpaceNews", "en", "space", "https://spacenews.com/feed/"),
    ("Universe Today", "en", "space", "https://www.universetoday.com/feed/"),
    ("Phys.org Space", "en", "space", "https://phys.org/rss-feed/space-news/"),
    # ---- تاريخ ----
    ("History Extra", "en", "history", "https://www.historyextra.com/feed/"),
    # ---- هندسة وعمارة ----
    ("ArchDaily", "en", "architecture", "https://www.archdaily.com/rss"),
    ("Dezeen", "en", "architecture", "https://www.dezeen.com/feed/"),
    # ---- اقتصاد وأسهم ----
    ("BBC Business", "en", "economy", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("MarketWatch", "en", "economy", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("CNBC", "en", "economy", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    # ---- تعليم ولغات ----
    ("NPR Education", "en", "education", "https://feeds.npr.org/1013/rss.xml"),
    ("Inside Higher Ed", "en", "education", "https://www.insidehighered.com/rss.xml"),
    ("Cambridge Dictionary Blog", "en", "education", "https://dictionaryblog.cambridge.org/feed/"),
    # ---- مطبخ ----
    ("The Kitchn", "en", "cooking", "https://www.thekitchn.com/main.rss"),
    ("King Arthur Baking", "en", "cooking", "https://www.kingarthurbaking.com/blog/feed"),
    ("Smitten Kitchen", "en", "cooking", "https://smittenkitchen.com/feed/"),
    ("Skinnytaste", "en", "cooking", "https://www.skinnytaste.com/feed/"),
    # ---- سيارات ----
    ("Motor1", "en", "cars", "https://www.motor1.com/rss/news/all/"),
    ("Car and Driver", "en", "cars", "https://www.caranddriver.com/rss/all.xml"),
    ("InsideEVs", "en", "cars", "https://insideevs.com/rss/articles/all/"),
    ("Autocar", "en", "cars", "https://www.autocar.co.uk/rss"),
    # ---- تقنية ----
    ("Ars Technica", "en", "tech", "https://feeds.arstechnica.com/arstechnica/index"),
    ("The Verge", "en", "tech", "https://www.theverge.com/rss/index.xml"),
    ("Engadget", "en", "tech", "https://www.engadget.com/rss.xml"),
    ("MIT Tech Review", "en", "tech", "https://www.technologyreview.com/feed/"),
    ("Phys.org Tech", "en", "tech", "https://phys.org/rss-feed/technology-news/"),
    ("Phys.org Earth", "en", "science", "https://phys.org/rss-feed/earth-news/"),
    # ---- عام ----
    ("BBC World", "en", "world", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("NPR News", "en", "world", "https://feeds.npr.org/1001/rss.xml"),
]

# موضوعات كل بلوج — المطابقة على الموضوع، واللغة بتاعة الكتابة مسؤولية الكاتب.
BLOG_TOPICS = {
    "tarikh-hadarat": ["history", "science"],
    "mostaqbal-alalam": ["tech", "science"],
    "simple-science-explained": ["science", "space"],
    "architecture-engineer": ["architecture", "science"],
    "sekainosetsumei": ["science", "architecture"],
    "hekayat-alnojoom": ["space", "science"],
    "sharh-bebasata": ["science", "tech"],
    "diewelterklaert": ["science", "tech"],
    "ulum-basita-science": ["science", "health"],
    "lisan-exams": ["education"],
    "shoghl-masr": ["economy", "education"],
    "ielts-toefl-guide": ["education"],
    "arabeytak": ["cars"],
    "alamaq-albihar": ["animals", "science"],
    "sallaha-bnafsak": ["tech", "science"],
    "flosk-bebasata": ["economy"],
    "englizy-kol-yom": ["education"],
    "bazaker-sah": ["education"],
    "asasyat-albarmaga": ["tech"],
    "balkona-khadra": ["cooking", "science"],
    "matbakh-elbait": ["cooking"],
    "3yadatmasr": ["health"],
    "dalil-alashum": ["economy"],
    "oneworld-explained": ["world", "science", "economy"],
    "arabic-animal-world-ar": ["animals"],
    "nusuk-codes": ["world"],
    "english-bel-arabiyy": ["education"],
    "cairoontheline": ["architecture", "economy", "world"],
    "little-hearts-world-tv": ["science", "animals"],
    "9amazon": ["world", "tech"],
    "ilmondospiegato": ["science", "tech"],
    "dunyaaciklandi": ["science", "tech"],
    "ghumood-wa-alghaz": ["science", "history", "space"],
    "unmundoexplicado": ["science", "space"],
    "ummundoexplicado": ["science", "space"],
    "lemondeexplique": ["science", "tech"],
}

BLOG_LANG = {
    "sekainosetsumei": "ja", "diewelterklaert": "de", "ilmondospiegato": "it",
    "dunyaaciklandi": "tr", "unmundoexplicado": "es", "ummundoexplicado": "pt",
    "lemondeexplique": "fr", "oneworld-explained": "en", "english-bel-arabiyy": "en",
}

TAG = re.compile(r"<[^>]+>")


def clean(t):
    if not t:
        return ""
    t = html.unescape(TAG.sub(" ", t))
    return re.sub(r"\s+", " ", t).strip()


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S"):
        try:
            d = datetime.datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=datetime.timezone.utc)
            return d.timestamp()
        except ValueError:
            continue
    return None


def items_of(xml_text):
    """بيرجع [(title, link, ts)] لأي RSS/RDF/Atom."""
    out = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8", "ignore"))
    except Exception:
        return out
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        title = link = date = None
        for ch in el:
            c = ch.tag.split("}")[-1]
            if c == "title":
                title = ch.text
            elif c == "link":
                link = (ch.text or ch.get("href") or "").strip() or link
            elif c in ("pubDate", "published", "updated", "date"):
                date = date or ch.text
        if title and link:
            out.append((clean(title), link, parse_date(date)))
    return out


def main():
    write = "--write" in sys.argv
    now = time.time()
    rows, dead, status = [], [], []
    seen_links, seen_titles = set(), set()
    for name, lang, topic, url in FEEDS:
        txt, err = netgate.get(url, timeout=20, tries=2, headers={"User-Agent": UA_BROWSER})
        got = [] if err else items_of(txt or "")
        fresh = 0
        for title, link, ts in got:
            if ts and now - ts > MAX_AGE_H * 3600:
                continue
            key = link.split("?")[0]
            tkey = re.sub(r"[^\w\u0600-\u06FF]+", "", title.lower())[:60]
            if key in seen_links or tkey in seen_titles:
                continue
            seen_links.add(key)
            seen_titles.add(tkey)
            rows.append({"title": title, "link": link, "ts": ts,
                         "source": name, "lang": lang, "topic": topic})
            fresh += 1
        rec = {"source": name, "lang": lang, "topic": topic, "url": url,
               "items": len(got), "used": fresh, "error": err}
        # 18/12: مصدر بيرد بصفوف كلها مكررة مش «ميت» — ده فرع تاني من نفس المصدر
        # (DW علوم ⊆ DW عربي). التصنيف الغلط كان بيخلي 6 مصادر شغّالة تتحسب ميتة.
        rec["state"] = ("dead" if (err or not got) else
                        ("duplicate" if fresh == 0 else "live"))
        status.append(rec)
        if rec["state"] == "dead":
            dead.append(rec)
    os.makedirs(OUT, exist_ok=True)
    if write:
        json.dump(rows, open(ROWS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(dead, open(DEAD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(status, open(STATUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    by_topic = {}
    for r in rows:
        by_topic.setdefault(r["topic"], []).append(r)
    covered, uncovered, thin = [], [], []
    for slug, topics in BLOG_TOPICS.items():
        n = sum(len(by_topic.get(t, [])) for t in topics)
        (covered if n >= 3 else (thin if n else uncovered)).append((slug, n))
    print(json.dumps({
        "feeds_total": len(FEEDS),
        "feeds_live": len(FEEDS) - len(dead),
        "feeds_dead": [d["source"] for d in dead],
        "feeds_duplicate": [r["source"] for r in status if r["state"] == "duplicate"],
        "rows": len(rows),
        "rows_ar": sum(1 for r in rows if r["lang"] == "ar"),
        "rows_en": sum(1 for r in rows if r["lang"] == "en"),
        "topics": {k: len(v) for k, v in sorted(by_topic.items())},
        "blogs_with_rows": len(covered) + len(thin),
        "blogs_strong": len(covered),
        "blogs_thin": [s for s, _ in thin],
        "blogs_without": [s for s, _ in uncovered],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
