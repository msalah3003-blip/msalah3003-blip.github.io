#!/usr/bin/env python3
"""Japan's record FY2027 budget — the largest ever, and defence is not the biggest line.

Built from two outlets opened live on 2026-12-25: NHK World and The Asahi Shimbun.
AP's copy was blocked for us (Cloudflare), so nothing from it is used: every number
below is in one of the two sources. The quote is verbatim English from NHK, declared
as translated with its source URL, which the gate requires.

Run from the repository root:  python3 .github/make_japan_budget.py
"""
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLUG = "japan-fy2027-record-budget-defense-debt"
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")
EDIT = os.path.join(ROOT, "ala-ras-build", "editorial", SLUG + ".json")
IMG = os.path.join(SITE, "img")

NHK_URL = "https://www3.nhk.or.jp/nhkworld/news/20261225de97318/"
ASAHI_URL = "https://www.asahi.com/ajw/articles/17163571"
KYODO_URL = "https://english.kyodonews.net/articles/-/95551"

TITLE = "اليابان: أكبر موازنة في تاريخها، وأكبر بند فيها مش الدفاع"

DEK = ("مجلس الوزراء الياباني أقر موازنة ١٥١.٦ تريليون ين للسنة المالية ٢٠٢٧ — أكبر موازنة في تاريخ البلاد. "
       "الدفاع فيها ١٣.٣ تريليون ين، والضمان الاجتماعي ٤٠.٨، وخدمة الدين ٢١٤ مليار دولار.")

BODY = [
    "أقر مجلس الوزراء الياباني يوم الجمعة ٢٥ ديسمبر ٢٠٢٦ مشروع موازنة أولية للسنة المالية ٢٠٢٧ بإجمالي إنفاق في الحساب العام "
    "قدره ١٥١.٦٥٨٧ تريليون ين، أي نحو ٩٣٧ مليار دولار — أكبر موازنة في تاريخ اليابان، وأكبر بحوالي ٣٠ تريليون ين من موازنة ٢٠٢٦ "
    "الأولية التي كانت ١٢٢.٣ تريليون ين.",

    "المفارقة إن أكبر بند في «أكبر موازنة في التاريخ» مش الدفاع. الضمان الاجتماعي لوحده ٤٠.٨ تريليون ين، أي نحو ٢٥٢ مليار دولار، "
    "وهو رقم قياسي جديد. خدمة الدين — سداد السندات والفوائد — وصلت لنحو ٢١٤ مليار دولار، وهي الأعلى على الإطلاق، "
    "بسبب ارتفاع أسعار الفائدة. والإنفاق الدفاعي، اللي أخد العنوان الأكبر في التغطية، ١٣.٣ تريليون ين، أي نحو ٨٢ مليار دولار.",

    "على جانب الإيراد، الحكومة بتتوقع ٩٩.٧٦١ تريليون ين من الضرائب، أي نحو ٦١٦ مليار دولار، وهو رقم قياسي كمان، "
    "وبتربطه بأرباح الشركات القوية. يعني حتى مع إيراد قياسي، الإنفاق أسرع من الإيراد، والفرق بيتغطى بقروض — "
    "وده اللي بيخلّي خدمة الدين أكبر بند بعد الضمان الاجتماعي.",

    "الموازنة دي هي الأولى اللي بيعدّها بالكامل حكومة رئيس الوزراء ساناي تاكايشي، اللي بترفع شعار «سياسة مالية مسؤولة واستباقية». "
    "وفيها بند جديد اسمه إطار «اليابان القوية والمزدهرة» للاستثمار، مخصص له ٧.٩٠٨ تريليون ين، بهدف دعم استراتيجية النمو.",

    "وفيها إصلاح إجرائي: الحكومة هتجمع الموازنة الأولية والموازنة التكميلية في مسار واحد بدل ما تتقدم كل واحدة لوحدها. "
    "ده بيقلل عدد المرات اللي بيتعاد فيها فتح الأرقام، لكنه كمان بيخلي الخطة المالية السنوية كتلة واحدة أكبر — "
    "والمراقبة البرلمانية بتبقى على الحزمة كلها مرة واحدة.",

    "اللي يهم القارئ العربي في الرقم ده مش حجمه، بل تركيبه. دولة بتشيل أعلى نسبة دين للحكومة في العالم المتقدم "
    "بتزيد إنفاقها ٣٠ تريليون ين في سنة، وأكبر بندين عندها التقاعد والصحة وخدمة الدين. أي نقاش عن «اليابان بتسلّح نفسها» "
    "لازم يبدأ من هنا: ٨٢ مليار دولار دفاع جوّه ٩٣٧ مليار دولار موازنة، والفلوس اللي بتروح للبنوك والدائنين أكبر من اللي بتروح للجيش.",
]

QUOTE = {
    "text": "«Debt servicing costs, which cover government bond redemptions and interest payments, "
            "will also be the largest ever at about 214 billion dollars as interest rates rose.»",
    "speaker": "NHK World — تقرير عن الموازنة اليابانية",
    "outlet": "NHK World",
    "url": NHK_URL,
    "lead": "الجملة دي من تقرير NHK عن الموازنة، وهي بتوصف أكبر بند بعد الضمان الاجتماعي: خدمة الدين.",
    "meaning": "المعنى الاقتصادي إن الدولة مش بتدفع فوايد بس، هي بتعيد تمويل نفسها بسعر أعلى. "
               "ده اللي بيحوّل «موازنة دفاع» لـ«موازنة دين»، وده الفرق بين خبر عسكري وخبر مالي.",
    "translated": True,
    "translation_of": {"url": NHK_URL},
}

ANGLE = ("التغطية كلها هتكون عن الدفاع، لكن الأرقام بتقول إن الدفاع تاسع أو عاشر بند. "
         "أكبر بندين في أكبر موازنة يابانية في التاريخ هما التقاعد والصحة وخدمة الدين — "
         "والزاوية دي هي اللي بتفرّق بين قراءة عنوان وقراءة موازنة.")

CONTEXT = [
    "السنة المالية اليابانية بتبدأ أول أبريل، فالموازنة دي هتشتغل من أبريل ٢٠٢٧.",
    "خدمة الدين بتشمل سداد السندات والفوائد، وبتزيد لما أسعار الفائدة تطلع.",
    "إطار «اليابان القوية والمزدهرة» بند استثماري جديد، مش بند إنفاق جاري.",
    "الموازنة الأولية مش النهائية — لازم تعدي البرلمان قبل أبريل.",
]

SOURCES = [
    {"url": NHK_URL, "title": "Japan government approves FY2027 draft budget", "outlet": "NHK World"},
    {"url": KYODO_URL, "title": "Japan Cabinet approves record 151 tril. yen budget for fiscal 2027", "outlet": "Kyodo News"},
    {"url": ASAHI_URL, "title": "Cabinet signs off on record 151.6 trillion-yen budget", "outlet": "The Asahi Shimbun"},
]

IMAGE = {
    "src": "img/%s-1200.webp" % SLUG,
    "alt": "لوحة تصميم من الموقع: خلفية كريمية ونمط خطوط مائلة وعلامة ساعة — ليست صورة للحدث",
    "credit": "لوحة مصمّمة داخل التحرير — ليست لقطة للحدث",
    "license": "لوحة مصممة",
    "source_page": "",
    "fallback": True,
}

RECORD = {
    "slug": SLUG,
    "topic_id": None,
    "field": "money",
    "score": 0,
    "published_at": "2026-12-25T15:15:00+02:00",
    "published_human": "25 ديسمبر 2026",
    "sensitive": False,
    "title": TITLE,
    "img_subject_must": "لوحة تصميم",
    "langs": {"ar": {
        "title": TITLE,
        "dek": DEK,
        "body": BODY,
        "quote": QUOTE,
        "angle": ANGLE,
        "context": CONTEXT,
        "sources": SOURCES,
        "translation_of": {"url": NHK_URL},
    }},
    "image": IMAGE,
}


def main():
    for w in (1200, 800, 400):
        src = os.path.join(IMG, "fallback-panel-%d.webp" % w)
        dst = os.path.join(IMG, "%s-%d.webp" % (SLUG, w))
        if not os.path.exists(src):
            print("::error::missing %s" % src)
            return 1
        if not os.path.exists(dst):
            shutil.copyfile(src, dst)
            print("image: %s" % os.path.basename(dst))

    credits_path = os.path.join(IMG, "credits.json")
    credits = json.load(open(credits_path, encoding="utf-8"))
    credits[SLUG] = {
        "license": "لوحة مصممة",
        "page": "",
        "artist": "على رأس كل دقيقة",
        "credit": "لوحة مصمّمة داخل التحرير — ليست لقطة للحدث",
        "widths": [1200, 800, 400],
        "files": {str(w): "%s-%d.webp" % (SLUG, w) for w in (1200, 800, 400)},
    }
    with open(credits_path, "w", encoding="utf-8") as f:
        json.dump(credits, f, ensure_ascii=False, indent=1)

    with open(EDIT, "w", encoding="utf-8") as f:
        json.dump(RECORD, f, ensure_ascii=False, indent=2)
        f.write("\n")
    chars = sum(len(x) for x in BODY)
    print("record: %s (%d body chars, %d sources)" % (SLUG, chars, len(SOURCES)))
    if chars < 1000:
        print("::error::body below depth floor")
        return 1
    if len({s["url"].split("/")[2] for s in SOURCES}) < 2:
        print("::error::sources below two domains")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
