#!/usr/bin/env python3
"""The regulator's robo-advisory competition: the prize is small, the fast track is the story.

Built from three outlets opened live on 2026-12-25 (al-Mal, Mubasher, Vetogate).
Nothing here is taken from a brief: every number and name is in one of the three.
The claim that FRA issued robo-advisor rules in 2024 is NOT in these sources, so it
is not in the page.

Run from the repository root:  python3 .github/make_robo_advisory.py
"""
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLUG = "fra-robo-advisory-competition-stockastic"
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")
EDIT = os.path.join(ROOT, "ala-ras-build", "editorial", SLUG + ".json")
IMG = os.path.join(SITE, "img")

MAL_URL = "https://almalnews.com/2156096/"
MUB_URL = "https://www.mubasher.info/news/21594822/"
VETO_URL = "https://www.vetogate.com/5798170"

TITLE = "الرقابة المالية اختبرت ٥ شركات تدير فلوسك من غير بني آدم — والفايز أخد ٣٠٠ ألف"

DEK = ("مسابقة المستشار المالي الآلي بمختبر الرقابة المالية والبورصة: ١٥ فريق، ٥ وصلوا النهائي، "
       "وStockastic الأولى. لكن الجايزة مش المهم — المهم المسار السريع للجنة الاختبار.")

BODY = [
    "الهيئة العامة للرقابة المالية، برئاسة الدكتور إسلام عزام، نظمت مسابقة الابتكارات والاستشارات الاستثمارية "
    "المعتمدة على الذكاء الاصطناعي في سوق المال (Robo-Advisory)، بالتعاون مع البورصة المصرية ممثلة في مركز "
    "التطوير والابتكار التابع لها (CORBEH)، والمختبر التنظيمي للهيئة (FRA-Sandbox)، ومختبر الجامعة الأمريكية "
    "بالقاهرة للمشاريع الناشئة (AUC Venture Lab).",

    "المسابقة شهدت مشاركة ١٥ فريقًا قدموا حلولًا في مجال المستشار المالي الآلي، وتأهلت ٥ شركات ناشئة للمرحلة "
    "النهائية. الفايزة كانت شركة «Stockastic» بالمركز الأول وجايزة مالية ٣٠٠ ألف جنيه.",

    "الرقم اللي يستاهل وقفة مش الـ٣٠٠ ألف، هو اللي جاي بعده: الشركات الأربع التانية المتأهلة — Mindlytx وMAFFinTech "
    "وEGXLytics وWorkBook — بتاخد مسار سريع للتأهل إلى لجنة الاختبار بمختبر الجامعة الأمريكية، مع الدعم والتوجيه "
    "من الهيئة. يعني اللي كسبان في الحقيقة هو اللي دخل قناة الاختبار التنظيمي، مش اللي خد الشيك.",

    "الفكرة إن «المستشار المالي الآلي» مش تطبيق بيقولك تشتري إيه. هو نظام بياخد بياناتك وقدرتك على تحمل المخاطرة "
    "ويوزّع فلوسك على أدوات استثمارية من غير ما يكون فيه بني آدم بيقرر في كل خطوة. والسؤال التنظيمي المهم مش هل "
    "بيشتغل، لكن مين المسؤول لما يغلط — والشركة اللي بتدخل لجنة الاختبار هي اللي بتبدأ تجاوب على السؤال ده.",

    "المسابقة اتصاحبت بأسماء رسمية: عمر رضوان رئيس مجلس إدارة البورصة المصرية، والدكتور إيهاب عبد الرحمن وكيل "
    "الجامعة الأمريكية بالقاهرة للشئون الأكاديمية وعضو مجلس إدارة الهيئة. وجود البورصة والمختبر التنظيمي والجامعة "
    "في مسابقة واحدة معناه إن المسار بقى: فريق ناشئ → مختبر → اختبار → ترخيص، بدل ما كل شركة تدور على طريق لوحدها.",

    "اللي يخص القارئ المصري: أول ما شركة تاخد ترخيص مستشار مالي آلي، الفلوس هتتحرك بقرار خوارزمية على حسابه. "
    "اللي اتعمل النهاردة إن الهيئة بدأت تختبر الشركات دي جوه بيتها بدل ما تكتشفها بعد ما تبقى بتدير فلوس ناس. "
    "ده مش خبر تقني، ده خبر عن مين مسموح له يدير فلوسك.",
]

QUOTE = {
    "text": "«وفازت شركة «Stockastic» بالمركز الأول وجائزة مالية قدرها 300 ألف جنيه»",
    "speaker": "جريدة المال — تقرير عن المسابقة",
    "outlet": "جريدة المال",
    "url": MAL_URL,
    "lead": "الجملة دي من تقرير جريدة المال عن نتيجة المسابقة، وهي بتحدد الفايز والجايزة بالنص.",
    "meaning": "الجايزة ٣٠٠ ألف جنيه — أقل من تكلفة تشغيل فريق تقني لسنة. اللي بيفرق فعلًا هو المسار "
               "التنظيمي اللي بيفتح للفايزين، وده اللي بيتقال في السطور اللي بعدها.",
    "translated": False,
}

ANGLE = ("كل التغطية هتكتب «مسابقة ومين كسب». الزاوية اللي تفرق إن المسابقة هي أول مرة الهيئة تختبر "
         "شركات مستشار مالي آلي جوه مختبرها، والجايزة ٣٠٠ ألف مش المكسب — المكسب إن أربع شركات كمان "
         "دخلت لجنة الاختبار. السؤال بقى تنظيمي مش تقني: مين بيجاوب لما الخوارزمية تغلط.")

CONTEXT = [
    "FRA-Sandbox هو المختبر التنظيمي للهيئة العامة للرقابة المالية.",
    "CORBEH هو مركز التطوير والابتكار التابع للبورصة المصرية.",
    "AUC Venture Lab هو مختبر الجامعة الأمريكية بالقاهرة للمشاريع الناشئة.",
    "المستشار المالي الآلي (Robo-Advisory) بيوزّع الاستثمار حسب بيانات المستخدم ومخاطرته، من غير قرار بشري لكل خطوة.",
]

SOURCES = [
    {"url": MAL_URL, "title": "الرقابة المالية تدعم 4 شركات ناشئة لتطوير حلول الاستشارات الاستثمارية المعتمدة على الذكاء الاصطناعي", "outlet": "جريدة المال"},
    {"url": MUB_URL, "title": "الرقابة المالية والبورصة تنظمان مسابقة للابتكارات الاستثمارية بالذكاء الاصطناعي", "outlet": "مباشر"},
    {"url": VETO_URL, "title": "الرقابة المالية تشارك في تنظيم فعاليات مسابقة الاستشارات المالية المعتمدة على الذكاء الاصطناعي", "outlet": "فيتو"},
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
    "topic_id": "3fb9748d18",
    "field": "money",
    "score": 0,
    "published_at": "2026-12-25T15:25:00+02:00",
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
