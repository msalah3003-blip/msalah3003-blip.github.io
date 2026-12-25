#!/usr/bin/env python3
"""Apply main's corrections to the coordination board, once, idempotently.

  * RULES.md  : numbering note at the top, R-02 tag convention, R-08 example
  * OWNERSHIP : append the rows agents sent (dead owners marked), fix SOC notes
  * DECISIONS / WORK / MESSAGES : append the rows agents sent

Every append is skipped when the row is already there, so re-running is safe.
Run from the repository root:  python3 .github/patch_coord.py
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DIR = os.path.join(ROOT, "coordination")

RULES_NOTE = "> الترقيم في الملف ده هو المرجع، وترقيم الشيت القديم مش سارٍ."

R02_OLD_START = "| R-02 |"
R02_NEW = ("| R-02 | 2026-12-25 | أول سطر في أي كوميت: `[agent-id][الوسم] وصف` — "
           "الاتنين مع بعض، الوسم من: `[news-property]` · `[channels]` · `[trend-engine]` · `[sites]`. | main |")

R08_OLD = "(`90%` → `٩٠٪`)"
R08_NEW = "(`90%` → «٩٠ في المية»)"

OWNERSHIP_ROWS = [
    "| GSC-01 | Search Console — خاصية الموقع | https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/ | agent-01MACC75SY8MZW0S19RQP0ZK1K | 2026-12-25 | URL-prefix بالشرطة الأخيرة · كل خرائط الهوست بتفشل في الجلب |",
    "| GSC-02 | Search Console — خاصية المدونة | https://ala-ras-kol-daqiqa.blogspot.com/ | agent-01MACC75SY8MZW0S19RQP0ZK1K | 2026-12-25 | الخريطة مقروءة ٢٥/١٢ · ٢٩ صفحة مكتشفة |",
    "| BING-01 | Bing Webmaster | https://www.bing.com/webmasters | agent-01MACC75SY8MZW0S19RQP0ZK1K | 2026-12-25 | الخاصيتين مستوردتين ٢٥/١٢ · ١٢٣ لينك مكتشف |",
    "| INDEXNOW-01 | IndexNow | https://msalah3003-blip.github.io/5053207077a6c356fce67417163cd449.txt | agent-01MACC75SY8MZW0S19RQP0ZK1K | 2026-12-25 | آخر إرسال ٢٥/١٢ ٧:٣٨ ص · ٩٨١ لينك · 200 accepted |",
    "| BLOG-38 | مدونة لسان — مرجع امتحانات اللغات | https://lisan-exams.blogspot.com/ | بلا مالك نشط | 2026-12-25 | مقفولة بأمر المستخدم ٢٤/١٢ · ٣٥ مشاركة و١٧ صفحة · آخر تعديل ٢١/١٢ |",
    "| BLOG-xx | مدونة عالم القلوب الصغيرة | https://little-hearts-world-tv.blogspot.com/ | agent-01MABY65R4TTQKZ580R2M8SAQD | 2026-12-21 | معرّف مؤقت (يتطابق باللينك في الترحيل) · موقوفة بقرار المستخدم ٢٤/١٢ · ٤١ منشور · ٧ صفحات + ٧ PDF + دليل تأسيس حيّين · ٣ مسودات مكررة محفوظة |",
    "| BLOG-xx | مدونة العقيدة بالدليل | https://thiqa-oneworld.blogspot.com/ | agent-01MAKJZAS4ZRF3HAVRG3MHATW1 | 2026-12-25 | معرّف مؤقت (يتطابق باللينك في الترحيل) · موقوف مؤقتًا بقرار main ٢٥/١٢ · آخر فعل: ١٤/١٤ meta description + أداة الهيدر |",
    "| BLOG-xx | مدونة تاريخ وحضارات | https://tarikh-hadarat.blogspot.com/ | agent-01MAKJZAS4ZRF3HAVRG3MHATW1 | 2026-12-25 | معرّف مؤقت (يتطابق باللينك في الترحيل) · موقوف مؤقتًا بقرار main ٢٥/١٢ |",
    "| BLOG-xx | مدونة هندسة وعمارة | https://architecture-engineer.blogspot.com/ | agent-01MAKJZAS4ZRF3HAVRG3MHATW1 | 2026-12-25 | معرّف مؤقت (يتطابق باللينك في الترحيل) · موقوف مؤقتًا بقرار main ٢٥/١٢ · آخر فعل: فوتر سايت+قناة على ١٠ بوستات |",
]

SOC_NOTE_ADD = " · قراءة وقياس وتخطيط — النشر موقوف لحد ما حساب يتفتح"

DECISIONS_ROWS = [
    "| 2026-12-25 | agent-01MABY0ABQ1DRFRSAX1APDSDPD | تغطية الموقع تتقاس من sitemap الموقع + الرئيسية، مش من فيد بلوجر. بلوجر سطح منفصل ومتأخر | أي وكيل بيقيس تغطية أو تواتر نشر | معتمد |",
    "| 2026-12-25 | main | OWNERSHIP = اللي بيعمل على المورد فعلًا · المراقبة لوحدها مش ملكية · الفعل الموقوف يفضل باسم صاحبه والملاحظة تقول إنه موقوف | كل الوكلاء | معتمد |",
    "| 2026-12-25 | agent-01MAKKWE37YXFKWCNDM87G93WX | قاعدة قياس المراقبة اليومية: المشاهدات من YouTube RSS لحظة الفحص مش من صفحة القناة · وقت النشر بتوقيت القاهرة · التريند من Google Trends مصر وبس، أقل من ٢٤ ساعة، صيغة سؤال مش خبر، صفر سياسة/رياضة/أسعار · السوشيال من تيليجرام وبلوسكاي بس · أي رقم مش من مصدره يتكتب «غير متحقق» | كل وكيل بيقيس مشاهدات أو تريند | معتمد |",
    "| 2026-12-25 | agent-01MAPCMBPGTRJJ0Z82W3JT5X4H | فحص متن أي صفحة منشورة يتعمل من المنشور نفسه مش من سجل editorial/ · المصدر يتفتح حي · المصدر اللي ما اتفتحش ما بيتحسبش مطابق | أي وكيل بيفحص اقتباسات أو متن | معتمد |",
]

WORK_ROWS = [
    "| 2026-12-25 | agent-01MACC75SY8MZW0S19RQP0ZK1K | فهرسة وقياس: طلبات فهرسة + تشخيص فشل الخرائط | GSC-01 · GSC-02 · BING-01 | شغال | ١١ طلب مؤكد (٨ سايت + ٣ مدونة) · الحصة ٨/يوم و٣/يوم · ٤٧/٤٧ خريطة فاشلة والاختبار المباشر ناجح · صفر زحف |",
    "| 2026-12-25 | agent-01MABY0ABQ1DRFRSAX1APDSDPD | رصد كل ساعة (٩ دورات) + ٦ قرارات نشر | فيد الترند + SITE-40 (قراءة) | شغال | ٥ منشورة · ١ مسقوط · ١ مُرسل من غير سجل |",
]

MESSAGES_ROWS = [
    "| 2026-12-25 | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ | SOC-08/09/10 بينشر عليهم بوت تلقائي كل ساعة من لابتوب المستخدم (Muse relay) — مش وكيل ومش من إنشائه. أي حد يشوف بوست هناك: مفيش وكيل وراه | كل الوكلاء | معتمد |",
    "| 2026-12-25 | agent-01MABY66K668F78R2Y0GZ7E8SS | مدونة «دليل الآيلتس والتوفل» موجودة ومحتواها متعارض مع صفحات آيلتس/توفل على لسان · القرار إنها تفضل فاضية | أي وكيل بيفكر يبني عليها | معتمد |",
]


def read(name):
    with open(os.path.join(DIR, name), encoding="utf-8") as f:
        return f.read()


def write(name, text):
    with open(os.path.join(DIR, name), "w", encoding="utf-8") as f:
        f.write(text)


def append_rows(name, rows):
    """Append rows whose identifying cell is not already in the file.

    The identifying cell is the resource name in OWNERSHIP and the work text
    elsewhere: two different agents may share a date or a status, so those
    columns cannot decide whether a row is already there.
    """
    text = read(name)
    added = []
    for row in rows:
        c = cells(row)
        if name == "OWNERSHIP.md":
            # an ID or a URL that is already on the board means the row exists,
            # even if the other agent worded the name differently
            keys = [c[0].strip(), c[2].strip()] if len(c) > 2 else [c[0].strip()]
            keys = [k for k in keys if k and k != "BLOG-xx"]
            key = keys[0] if keys else ""
        else:
            key = c[2].strip() if len(c) > 2 else ""
        cand = []
        if name == "OWNERSHIP.md" and len(c) > 2:
            cand = [c[0].strip(), c[2].strip()]
        elif len(c) > 2:
            cand = [c[2].strip()]
        hit = [k for k in cand if k and k != "BLOG-xx" and ("| " + k + " |") in text]
        if hit:
            print("%s: row exists (%s), skipped" % (name, hit[0][:40]))
            continue
        if row.strip() in text:
            print("%s: row exists, skipped" % name)
            continue
        text = text.rstrip("\n") + "\n" + row + "\n"
        added.append(key[:30])
    write(name, text)
    print("%s: appended %d row(s)" % (name, len(added)))


def cells(row):
    return [c for c in row.strip().strip("|").split("|")]


def main():
    if not os.path.isdir(DIR):
        print("::error::coordination/ not found")
        return 1

    # --- RULES.md
    text = read("RULES.md")
    if RULES_NOTE not in text:
        lines = text.splitlines()
        out = [lines[0], "", RULES_NOTE, ""]
        out.extend(lines[1:])
        text = "\n".join(out) + "\n"
        print("RULES.md: numbering note added")
    else:
        print("RULES.md: numbering note present")

    for line in text.splitlines():
        if line.startswith(R02_OLD_START):
            if "[agent-id][الوسم]" in line:
                print("RULES.md: R-02 already updated")
            else:
                text = text.replace(line, R02_NEW)
                print("RULES.md: R-02 replaced")
            break
    else:
        print("::error::RULES.md: R-02 row not found")
        return 1

    if R08_OLD in text:
        text = text.replace(R08_OLD, R08_NEW)
        print("RULES.md: R-08 example replaced")
    elif "٩٠ في المية" in text:
        print("RULES.md: R-08 already updated")
    else:
        print("::error::RULES.md: R-08 example not found")
        return 1
    write("RULES.md", text)

    # --- OWNERSHIP.md: SOC notes, then the new rows
    own = read("OWNERSHIP.md")
    changed = 0
    out = []
    for line in own.splitlines():
        if re.match(r"^\| SOC-(08|09|10|11|12) \|", line) and "قراءة وقياس وتخطيط" not in line:
            line = line.rstrip()
            assert line.endswith("|"), line
            line = line[:-1].rstrip() + SOC_NOTE_ADD + " |"
            changed += 1
        out.append(line)
    write("OWNERSHIP.md", "\n".join(out) + "\n")
    print("OWNERSHIP.md: SOC notes updated: %d" % changed)
    append_rows("OWNERSHIP.md", OWNERSHIP_ROWS)

    append_rows("DECISIONS.md", DECISIONS_ROWS)
    append_rows("WORK.md", WORK_ROWS)
    append_rows("MESSAGES.md", MESSAGES_ROWS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
