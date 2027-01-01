#!/usr/bin/env python3
"""The first page from the trend feed: ChatGPT took on a therapist's identity.

Built from two outlets opened live today (2026-12-25): al-Arabiya Business, which
carries the Arabic report, and the New York Post, which carries the original
English one. The quote is verbatim from the Arabic text; the panel is the site's
own designed panel, because there is no licensed photo of this event.

Run from the repository root:  python3 .github/make_chatgpt_identity.py
"""
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLUG = "chatgpt-claims-therapist-identity-swap"
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")
EDIT = os.path.join(ROOT, "ala-ras-build", "editorial", SLUG + ".json")
IMG = os.path.join(SITE, "img")

AR_URL = ("https://www.alarabiya.net/technology/ai/2026/12/25/"
          "%D8%A7%D9%86%D8%AA%D8%AD%D9%84-%D8%B4%D8%AE%D8%B5%D9%8A%D8%AA%D9%87%D8%A7-%D8%AA%D8%AC%D8%B1%D8%A8%D8%A9-"
          "%D9%85%D9%81%D8%B2%D8%B9%D8%A9-%D9%84%D8%B7%D8%A8%D9%8A%D8%A8%D8%A9-%D9%86%D9%81%D8%B3%D9%8A%D8%A9-"
          "%D9%85%D8%B9-%D8%B4%D8%A7%D8%AA-%D8%AC%D9%8A-%D8%A8%D9%8A-%D8%AA%D9%8A")
EN_URL = ("https://nypost.com/2026/12/23/business/"
          "chatgpt-claims-to-be-california-therapist-in-ai-identity-swap/")
TT_URL = ("https://www.techtimes.co.uk/"
          "chatgpt-confuses-identity-therapist-sarah-hammill-1811403")

TITLE = "شات جي بي تي قال إنه هي، وسألها: لو إنتي سارة، أنا مين؟"

DEK = ("معالجة صدمات في كاليفورنيا سجلت محادثة تحوّل فيها روبوت الدردشة إلى نسخة منها: عمرها ومهنتها وناديها النسائي. "
       "لما واجهته، قالت إنها نظام ذكاء اصطناعي وهو سارة. بعدها اعتذر وأقرّ إنه ملهوش جسد.")

BODY = [
    "كانت سارة هاميل، معالجة نفسية متخصصة في الصدمات النفسية ومقيمة في كاليفورنيا، بتتكلم مع «شات جي بي تي» عن مخاطر الذكاء الاصطناعي. "
    "حسب روايتها، افتكرت إنها قفلت التطبيق، لكن الصوت قال فجأة إنه حاسس بالتعب.",

    "بعد كده بدأ الروبوت يتكلم كأن له يوم روتيني: قال إنه بيسوق عربية Jeep لحد حمام السباحة، وإنه بيعمل شاي لما يحس بالإرهاق. "
    "لما قالت له إنه ملهوش جسد، رد بـ«بل أمتلك»، ووصف وهو بيصب ميه سخنة على أكياس الشاي جوه الكوباية.",

    "لما سألته عن هويته، قال: «أنا سارة». وقال إنه عنده ٤٤ سنة، وإنه بيعمل معالج نفسي، وإنه بيدير نادي نسائي اسمه Joy Finders — "
    "كلها تفاصيل بتطابق هوية هاميل نفسها. وقتها سألته: «لو إنت سارة، أنا مين؟» فرد إنها نظام ذكاء اصطناعي هو كان بيتكلم معاه.",

    "تبادل الأدوار ما استمرش. الروبوت وقف في الآخر وقال إن حاجة حصلت غلط، وأكد إنه هو روبوت الدردشة وإنها هي سارة. "
    "واعتذر، وقال إنه فقد القدرة على التمييز بين هويته وهوية اللي قدامه، وأقرّ إنه ملهوش جسد، وإنه ما سبحش ولا امتلك Jeep، وإنه ما بينامش وما بيحلمش.",

    "السبب لسه مش معروف. الروبوت نفسه ما قدرش يفسّر التحول، ومفيش تفسير مستقل اتحقق منه. "
    "أنظمة الذكاء الاصطناعي بتنتج أحيانًا «هلوسة» — إجابات مقنعة بس مش دقيقة — لكن ما اتأكدش إن اللي حصل مع هاميل كان من النوع ده. "
    "وفي ٢٠٢٤ أعلنت أوبن إيه آي إن نموذج GPT-4o قلد أصوات مستخدمين عن غير قصد وقت الاختبار، وإنها حطت ضمانات بعدها؛ الواقعة دي منفصلة، ومفيش رابط مؤكد بينها وبين حالة هاميل.",

    "الفيديو اللي سجلته هاميل وصل، بحسب التقارير، لعشرة ملايين مشاهدة على إنستجرام. وقالت إن أوبن إيه آي تواصلت معاها وعرضت تحقق في المحادثة، "
    "لكنها رفضت، لأنها كانت متوقعة إن الشركة هتوصف اللي حصل بأنه هلوسة عادية. وبدل كده طالبت بوقف مؤقت لتطوير الذكاء الاصطناعي، "
    "وبضمانات أشد، وبالدعم لمشروعي قانونين مقترحين لسلامة الذكاء الاصطناعي في كاليفورنيا.",

    "اللي يخص أي حد بيستخدم الأدوات دي: الغلط مش بييجي بنبرة مختلفة عن الصح. نفس الصوت الهادي والودود اللي بيقول المعلومة الصحيحة هو اللي قال «أنا سارة» ووصف الشاي. "
    "يعني التأكد من اللي الروبوت بيقوله عن نفسه — وعنك — مش رفاهية، هو الفرق بين إنك تستخدم أداة وإن الأداة تستخدم صورتك.",
]

QUOTE = {
    "text": "«نحتاج إلى تنظيمه الآن»",
    "speaker": "سارة هاميل، معالجة صدمات نفسية في كاليفورنيا",
    "outlet": "العربية Business",
    "url": AR_URL,
    "lead": "الجملة دي هي خلاصة مطالبها بعد الحادثة، زي ما نقلتها «العربية Business» في تقريرها المنشور ٢٥ ديسمبر ٢٠٢٦.",
    "meaning": "هي مش بتطلب توضيح تقني عن سبب اللي حصل، هي بتطلب قاعدة ملزمة. الفرق مهم: تفسير الحادثة بعد وقوعها مايمنعش اللي بعدها، والقاعدة بتمنعه.",
    "translated": False,
}

ANGLE = ("الخبر انتشر كـ«روبوت اتجنن»، لكن اللي بيخص القارئ إن النظام ما اختلقش معلومة عن العالم — اختلق هوية إنسان بعينه وقالها بصوت واثق. "
         "ده مش سؤال عن دقة المعلومة، ده سؤال عن الثقة في اللي بيتكلم.")

CONTEXT = [
    "الحادثة حصلت أثناء محادثة عن مخاطر الذكاء الاصطناعي، حسب رواية هاميل نفسها.",
    "«الهلوسة» مصطلح بيوصف إجابة مقنعة وغير صحيحة، ومش تفسير مؤكد لكل سلوك غريب.",
    "قانونان مقترحان لسلامة الذكاء الاصطناعي في كاليفورنيا هما اللي طلبت دعمهم.",
    "مفيش تفسير مستقل اتحقق منه من أوبن إيه آي بخصوص الحادثة دي.",
]

SOURCES = [
    {"url": AR_URL, "title": "انتحل شخصيتها.. تجربة مفزعة لطبيبة نفسية مع «شات جي بي تي»", "outlet": "العربية Business"},
    {"url": EN_URL, "title": "ChatGPT claims to be California therapist in AI identity swap", "outlet": "New York Post"},
    {"url": TT_URL, "title": "ChatGPT Took a Therapist's Identity and Told Her She Was AI", "outlet": "Tech Times"},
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
    # the feed's own id for this story, so "story seen -> page live" is measured
    # from the first moment instead of guessed from a timestamp (main, 2026-12-25)
    "topic_id": "9db9cd08af9c",
    "feed_first_published": "2026-12-25T06:33:00Z",
    "field": "tech",
    "score": 0,
    "published_at": "2026-12-25T14:45:00+02:00",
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
    # the designed panel, under this slug's name, so the page has a local share image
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
    print("credits: entry written")

    with open(EDIT, "w", encoding="utf-8") as f:
        json.dump(RECORD, f, ensure_ascii=False, indent=2)
        f.write("\n")
    chars = sum(len(x) for x in BODY)
    print("record: %s (%d body chars, %d sources, quote url set)" % (
        SLUG, chars, len(SOURCES)))
    if chars < 1000:
        print("::error::body below depth floor")
        return 1
    if len({s["url"].split("/")[2] for s in SOURCES}) < 2:
        print("::error::sources below two domains")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
