#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds plan2.json - the seven stages of خطة 2 (the freelance line).

The rule this file follows: a stage shows a number only when a public page was
actually read at run time. Everything else is written as unavailable with the
reason it is unavailable, never as a zero and never as a guess.

Run: python3 tools/build_plan2.py <out.json>
"""
import json, sys, datetime

NOW = datetime.datetime.now(datetime.timezone.utc)

# No public profile or gig URL is registered for any platform yet. When one is
# registered here, that stage gets a reader and starts reporting a real number.
# Until then the stage stays unavailable rather than reporting a comfortable 0.
PROFILES = {
    # "fiverr": "https://www.fiverr.com/<handle>",
    # "mostaql": "https://mostaql.com/u/<handle>",
}

STAGES = [
    {
        "id": 1,
        "title_ar": "الحساب جاهز",
        "done_rule_ar": "حساب موجود على المنصة، والدخول شغال، والحساب معتمد مش موقوف ولا محدود.",
        "state": "unavailable",
        "reason_ar": "لا مصدر يقرأ حالة الحساب: هل الدخول شغال، وهل الحساب معتمد أم موقوف. "
                     "الخزنة تعرف أن الحساب موجود، لكنها لا تعرف حالته على المنصة.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 2,
        "title_ar": "الملف الشخصي كامل",
        "done_rule_ar": "صورة، ونبذة مكتوبة، ومهارات، ولغة، وروابط الأعمال — كلها ظاهرة على الصفحة العامة.",
        "state": "unavailable",
        "reason_ar": "لا رابط بروفايل عام مسجل لأي منصة، فالصفحة التي تُقرأ غير معروفة بعد.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 3,
        "title_ar": "الخدمات معروضة بسعر تقديمي",
        "done_rule_ar": "خدمة منشورة وظاهرة للعامة، بسعر تقديمي لأول عميل، وبوصف يقول ما سيحصل عليه المشتري.",
        "state": "unavailable",
        "reason_ar": "لا رابط خدمة منشورة مسجل، فلا شيء يُقرأ. الخدمات تُكتب في هذه المرحلة ولم تُنشر بعد.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 4,
        "title_ar": "التواصل مع العميل",
        "done_rule_ar": "رسالة أولى تشرح ما بنيناه فعلا، وسؤال واحد واضح عن المطلوب. الخصم يقال عنه إنه سعر تقديمي لأول عميل، ولا يُربط بالتقييم أبدا.",
        "state": "unavailable",
        "reason_ar": "رسائل المنصات لا تُقرأ إلا من حساب مفتوح، ولا مسار قراءة عندنا. "
                     "القاعدة محفوظة هنا حتى لا تُخالف: لا يُقال للعميل إن الخصم مقابل تقييم، ولا يُخرج أي اتفاق خارج المنصة.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 5,
        "title_ar": "تنفيذ الشغل",
        "done_rule_ar": "أوردر مفتوح على المنصة، والشغل تحت التنفيذ، والموعد المتفق عليه محترم.",
        "state": "unavailable",
        "reason_ar": "لا أوردر مفتوح مسجل بعد، فلا شيء يُقاس. هذا ليس صفرا، هذا لا شيء بعد.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 6,
        "title_ar": "التسليم والتقييم",
        "done_rule_ar": "تسليم مقبول من العميل، وبعده طلب تقييم مؤدب كخدمة، من غير أي ربط بالسعر.",
        "state": "unavailable",
        "reason_ar": "لا تسليم مسجل بعد، فلا تقييم يُقرأ.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
    {
        "id": 7,
        "title_ar": "تحصيل الفلوس",
        "done_rule_ar": "مبلغ متاح للسحب على المنصة، ومسار الدفع جاهز، ووصل المبلغ للحساب البنكي.",
        "state": "unavailable",
        "reason_ar": "حساب Payoneer تحت مراجعة، وبعثوا طلبين معلومات زيادة، والرد عند صاحبه على تليفونه. "
                     "المبلغ غير متاح، ومش صفر.",
        "source": "لا مصدر",
        "fields": {},
        "done": None,
    },
]


def build():
    stages = []
    for st in STAGES:
        row = dict(st)
        if row["state"] == "unavailable":
            row["value_ar"] = "غير متاح: " + row["reason_ar"].split(".")[0].strip() + "."
        stages.append(row)
    return {
        "schema": "empire.plan2/1",
        "plan": "خطة 2",
        "generated_at": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "refresh_seconds": 3600,
        "profiles_registered": len(PROFILES),
        "stages": stages,
    }


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "plan2.json"
    data = build()
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("wrote", out, "stages", len(data["stages"]))
    for st in data["stages"]:
        print(" stage %d: %s | %s" % (st["id"], st["state"], st["title_ar"]))
