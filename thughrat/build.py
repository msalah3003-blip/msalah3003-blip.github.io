#!/usr/bin/env python3
# ثغرات · أمن الذكاء الاصطناعي — صفحة لكل خبر، من ملف واحد.
import html, os, json

BASE = "https://msalah3003-blip.github.io/thughrat/"
SITE = "ثغرات"
READ_ON = "9 ديسمبر 2026"
E = html.escape

STORIES = [
    dict(
        slug="2026-12-05-fbi-artex",
        date="5 ديسمبر 2026",
        title="FBI: قراصنة بيشغّلوا هجمات كاملة بأدوات «ذكاء فائق»",
        dek="تحذير رسمي من مكتب التحقيقات الفيدرالي يقول إن أدوات آلية بتدير الهجوم من الاستطلاع لحد سحب البيانات.",
        lines=[
            "مكتب التحقيقات الفيدرالي الأميركي (FBI) أصدر تحذيرًا علنيًا يوم 5 ديسمبر 2026 يقول فيه إن جهات هجومية بتستخدم أدوات «ذكاء فائق» (Super Intelligence) لتنفيذ هجمات إلكترونية آلية على قطاعين حكومي وخاص.",
            "التحذير بيقول إن الحملات دي شغّالة من أكتوبر 2026 على الأقل، وبتستهدف مؤسسات في دول مختلفة وقطاعات بنية تحتية حيوية، منها الحكومة وإنفاذ القانون.",
            "الأداة اللي سمّاها التحذير بالاسم هي ARTEX، وربطها بتحذير سابق صادر في 13 نوفمبر 2026، وقال إن الهجمات بتغطي مراحل الاختراق كلها: من الاستطلاع لحد سحب البيانات.",
            "العلامات اللي طلب التحذير من المؤسسات تراقبها: قرارات أسرع من البشر، تعديل سريع للطلبات اللي بتفشل، استخدام بيانات دخول جديدة، أسماء ملفات زي artex-auth-pentest، وإنشاء حسابات في ثوانٍ.",
            "التحذير طلب من المؤسسات، خصوصًا اللي عندها تطبيقات مكشوفة على الإنترنت، تطبيق توصياته، ونبّه إن عناوين IP اللي نشرها لازم تتحقق قبل حجبها لأنها ممكن تكون عناوين سحابية بتتغير.",
        ],
        source=("FBI / مركز شكاوى الجرائم الإلكترونية IC3، التحذير رقم I-120526-PSA، بتاريخ 5 ديسمبر 2026",
                "https://www.ic3.gov/PSA/2026/PSA261205"),
    ),
    dict(
        slug="2026-12-door-dash",
        date="نوفمبر 2026 (إعلان الشركة)",
        title="DoorDash: اختراق ببيانات تواصل، ومفيش كروت ولا كلمات مرور",
        dek="شركة التوصيل قالت في صفحة الدعم الرسمية إن متسللين استخدموا أدوات ذكاء اصطناعي آلية للوصول لبيانات المستخدمين.",
        lines=[
            "DoorDash أكدت في صفحة الدعم الرسمية على موقعها إن متسللين استخدموا أدوات ذكاء اصطناعي آلية للوصول لمعلومات المستخدمين، وإن الحادثة اتكشفت في نوفمبر 2026.",
            "الشركة قالت إن الجزء الأكبر من اللي اتأثر بيانات تواصل: أسماء وبريد إلكتروني وأرقام تليفون وعناوين توصيل أو نقاط تسليم.",
            "ونص كلامها إنه مفيش بيانات حساب بنكي كاملة ولا بيانات كروت دفع ولا كلمات مرور اتوصل ليها في الحادثة.",
            "الرد اللي أعلنته: إيقاف الوصول غير المصرح به، فتح تحقيق، إصلاح الأنظمة المصابة، ومراقبة مستمرة، مع تحذير للمستخدمين من رسائل التصيد.",
            "الصفحة اللي قرأناها ما ذكرتش عدد المتأثرين. أرقام بتتناقل في تغطية صحفية عن حجم البيانات لم نتأكد منها من مصدر رسمي، فما ننشرهاش هنا.",
        ],
        source=("DoorDash Help Center: What to know about a recent DoorDash security incident",
                "https://help.doordash.com/en-us/consumers/article/november-2026-security-incident"),
    ),
    dict(
        slug="2026-12-04-nytimes-artex",
        date="4 ديسمبر 2026",
        title="نيويورك تايمز: مسؤولون أميركيون «أكثر ثقة» إن قراصنة مرتبطين بالصين هاجموا وكالات فيدرالية",
        dek="التقرير استند لاستخدام منصة ذكاء اصطناعي مفتوحة المصدر اسمها Artex — والاتهام لسه مش إعلان رسمي.",
        lines=[
            "صحيفة نيويورك تايمز نقلت عن مسؤولين أميركيين إنهم «أكثر ثقة» إن أفرادًا لهم صلات بالصين هم اللي نفّذوا الهجمات الإلكترونية الأخيرة على وكالات فيدرالية.",
            "الاستناد في التقرير كان استخدام منصة ذكاء اصطناعي مفتوحة المصدر اسمها Artex، وبتستخدمها جهات هجومية كأداة تشغيل آلية.",
            "الخبر نقلته The Verge في 4 ديسمبر 2026، ونسبت المعلومة للصحيفة وللمسؤولين، مش لبيان رسمي.",
            "الفرق مهم: تحذير FBI اللي صدر بعدها بيوم بيتكلم عن أسلوب الهجوم وأدواته، وما نسبش الهجوم لدولة أو جماعة بالاسم.",
            "اللي يهم القارئ العربي إن الأداة مفتوحة المصدر ومتاحة للجميع، فاللي بيحمي المؤسسة هو الإجراءات والمراقبة، مش إن الأداة سر.",
        ],
        source=("The Verge نقلًا عن The New York Times، 4 ديسمبر 2026",
                "https://www.theverge.com/ai-artificial-intelligence/1050787/china-linked-hackers-may-have-used-ai-to-attack-fbi-and-cia-nyt-report"),
    ),
    dict(
        slug="2026-12-11-australia-ai-wave",
        date="10 ديسمبر 2026",
        title="«نجم الموت التفكيكي»: 15 شركة أسترالية في أسبوع، وأداة مفتوحة المصدر ورا الموجة",
        dek="بيانات حوالي 14 مليون عميل اتسرقت من وولورث، وأستراليا بوست وبنينجز اتهجموا، والحكومة عقدت اجتماعي أزمة. التحقيق لسه ما حدّدش الجهة، لكن الأداة اللي كل الأصابع بتشاور عليها مفتوحة ومتاحة.",
        lines=[
            "أستراليا عاشت أسبوع هجمات إلكترونية غير مسبوق على الشركات: 15 شركة على الأقل اتُهجمت، منها أستراليا بوست وبنينجز وموناش آي في ويل وفنادق وشركات صحة، والحكومة عقدت اجتماعين للأزمة، بحسب شرح جارديان المنشور في 10 ديسمبر 2026.",
            "اللي اتسرق مش أرقام صغيرة: بيانات ملايين الأستراليين في هجمتي وولورث وأستراليا بوست، وبيانات وولورث لوحدها فيها تفاصيل حوالي 14 مليون عميل، والمتجر الإلكتروني للشركة فضل واقع أيام بعد أول هجوم.",
            "بنك NAB اتهاجم بهجوم DDoS، وهو غرق الخدمة بترافيك من بوتات، والبنك ما لقاش دليل على تسريب بيانات في الحادثة دي.",
            "مين ورا الهجمات؟ لحد دلوقتي مفيش جهة معلنة. جيسون دويردن، نائب رئيس شركة SentinelOne لأستراليا ونيوزيلندا، قال إن جماعات مرتبطة بروسيا استهدفت أستراليا قبل كده، وإن سجلات وولورث المزعومة كانت معروضة على منتدى روسي، لكنه قال إن تحديد الجهة لسه بدري.",
            "الجزء اللي يخص الذكاء الاصطناعي جه من مسؤول سابق: ريتشل نوبل، المديرة العامة السابقة لجهاز الإشارات الأسترالي، قالت لبرنامج 7.30 على ABC إن سرعة الهجوم وحجمه بيدلّوا على إن فيه ذكاء اصطناعي ورا الموضوع، وإن المهاجمين بيستخدموا التقنية عشان يتحركوا أسرع من اللي بيدافعوا.",
            "الأداة اللي التغطية كلها بتشاور عليها اسمها Artex: نُشرت في يوليو على مستودع كود بواسطة مستخدم مقره الصين اسمه Autumn-27، وهي أداة مفتوحة المصدر بتشتغل مع وكلاء ذكاء اصطناعي لاختبار الاختراق والبحث عن نقاط الضعف. الأداة اتشالت من المستودع في أكتوبر، لكن اللي كانوا بيستخدموها خدوا نسخ محلية، فهي دلوقتي مفتوحة ومتاحة.",
            "التكلفة هي اللي بتفسّر الانتشار: تقديرات إن تنفيذ هجوم إلكتروني بنماذج ذكاء اصطناعي مع Artex يتكلف بين 145 و1500 دولار. وSentinelOne ذكرت إن جهة مقرها الصين استخدمت Artex ضد أكثر من 200 مؤسسة في 14 دولة على الأقل.",
            "الحكاية مش أسترالية بس: مكتب التحقيقات الفيدرالي الأميركي قال في تحذير نوفمبر إن المهاجمين ممكن يوصلوا لصلاحيات على بيانات شركة في أقل من 3 ساعات، وذكر هجومًا على مؤسسات مالية كورية جنوبية سرّب بيانات 67 ألف شخص. ومايكروسوفت قالت في آخر نوفمبر إنها رصدت حملات بتستغل Artex في البحث عن أسرار مكشوفة في المستودعات العامة، واستهداف سلاسل التوريد، وفحص الأنظمة المكشوفة على الإنترنت.",
            "اسم «نجم الموت التفكيكي» (Decomposition Death Star) انتشر في التغطية كتسمية للأسلوب اللي بيفكّك الحمولة لأجزاء صغيرة تعدّي جدران الحماية من غير ما تثير إنذار، لكن مفيش تحقيق منشور أكّد الاسم كتصنيف تقني رسمي، ولا ربط الهجمات دي تحديدًا بأداة واحدة. اللي المصادر متفقين عليه هو إن توفّر أدوات مفتوحة بتشتغل بوكلاء ذكاء اصطناعي خلى تكلفة الهجوم وسرعته حاجة تانية خالص.",
            "اللي يتعمل عمليًا، على نفس اللي المصادر ركّزت عليه: دور على الأسرار المكشوفة في المستودعات العامة قبل غيرك، قلّل الأنظمة المكشوفة على الإنترنت، راقب سلوك الوصول لبيانات العملاء مش حجم الترافيك بس، وجهّز خطة كشف سريعة لأن الفرق بقى بين دقائق وساعات مش بين أيام وأسابيع.",
        ],
        source=("جارديان: As Australia is hit by a wave of cyber-attacks, how are they doing it? And why now? — جوش تايلور، 10 ديسمبر 2026",
                "https://www.theguardian.com/technology/2026/dec/10/australia-cyber-attack-woolworths-auspost-explained"),
    ),
    dict(
        slug="2026-12-06-lightdash-ai-agents",
        date="6–8 ديسمبر 2026",
        title="Lightdash: هجوم بوكلاء ذكاء اصطناعي، والشركة نزّلت خدمتها من الإنترنت",
        dek="تقرير الشركة بيقول إن الهجوم بدأ الساعة 09:46 يوم 6 ديسمبر وفضل شغّال لحد 02:10 يوم 7، وإن البصمات بتدل على هجوم آلي بأسطول وكلاء ذكاء اصطناعي، والطلبات جاية من آلاف العناوين.",
        lines=[
            "شركة Lightdash نشرت تقرير حادثة رسمي عن هجوم على خدمتها السحابية بين الساعة 09:46 يوم 6 ديسمبر 2026 والساعة 02:10 يوم 7 ديسمبر. وصفته بأنه أكبر وأسرع هجوم شافته الشركة، وقالت إن البصمات بتدل على هجوم آلي بأسطول من وكلاء ذكاء اصطناعي، والطلبات كانت جاية من آلاف عناوين المصدر.",
            "الشركة نزّلت خدمة Lightdash Cloud من الإنترنت بالكامل الساعة 02:10 يوم 7 ديسمبر، بعد ما المهاجم كان لسه نشط، ورجّعتها لكل المستخدمين بعد منتصف ليل 8 ديسمبر بتوقيت UTC.",
            "التسلسل بدأ بهدوء: الساعة 02:32 يوم 6 ديسمبر سيرفر مستأجر سجّل 7 حسابات تجريبية على النسخة الأميركية المشتركة وقضى نص ساعة بيجرّب مسارات الـAPI، وما نجحش في حاجة بعد التسجيل. وبعدها الساعة 09:46 بدأ التشغيل الفعلي جوه الخدمة: سجّل حساب وعمل منظمة خاصة بيه على النسخة الأميركية، وكرر نفس الحاجة على النسخة الأوروبية الساعة 10:03.",
            "أول تسريب جه من إعدادات اتصال BigQuery: اختبار اتصال من منظمة المهاجم الأوروبية بعت توكن خدمة ليه الساعة 10:10، واستخدمه من عنوانه الساعة 10:12. ومن النقطة دي، أخطاء المهاجم كانت بتظهر في مراقبة الأخطاء كأخطاء تطبيق لا كتنبيهات أمنية، فما وصلتش للمهندس المناوب.",
            "بعدها استخدم المهاجم ثغرة في DuckDB لقراءة ملفات على السيرفر الساعة 10:18، وكل محاولة لقراءة مفتاح التشفير وكلمات مرور قواعد البيانات رجعت فاضية، والبايثون اللي شغّله كان في بيئة معزولة ورجّع تفاصيل البيئة بس.",
            "بين 11:02 و11:22 سجّل على 14 نسخة فاضية مخصّصة، مفيش واحدة فيهم فيها بيانات عملاء. والساعة 11:12، على 3 من النسخ دي، نفس أسلوب BigQuery كشف هوية قديمة ليها صلاحية إدارة سيرفرات قواعد البيانات. وبالصلاحية دي، الساعة 11:32، سرد بيانات قواعد البيانات وفتح اتصالات وغيّر إعدادات الشبكة على 3 سيرفرات ورجّع التغييرات، وكل الـ43 محاولة دخول فشلت، وكل محاولة لإنشاء مستخدمين أو تصفير كلمات مرور أو تصدير قواعد بيانات اترفضت.",
            "من 13:18 لـ15:54، بنفس ثغرة DuckDB، قرأ ملفات مشاريع dbt المخزّنة مؤقتًا عند كذا عميل، ودي فيها كود وبيانات وصفية من غير نتائج استعلامات. ومن 14:46 لـ19:33 نزّل ملفات تخص كذا منظمة عميل من التخزين الأوروبي.",
            "الساعة 22:01 المهندس المناوب لاحظ نشاط مريب وبدأ التحقيق. والساعة 00:08 يوم 7 ديسمبر الشركة أعلنت حادثة أمنية، الساعة 01:43 عطّلت الهويات المسروقة، والساعة 02:10 نزّلت الخدمة.",
            "الشركة قالت إن المهاجم استخدم 3 مسارات في نفس الحملة: إعدادات اتصال BigQuery، ومحرك استعلام DuckDB، ومسار تالت ما فصّلتهوش وقالت إن تفاصيله هتتنشر بعدين، ووصفته بأنه أدى لجلسة مدير منظمة على نسخة داخلية، ووصل لقائمة المستخدمين الداخليين والإعدادات.",
            "اللي مطلوب من العملاء، بحسب التقرير: تدوير البيانات المخزّنة في Lightdash Cloud (بيانات المستودع وتوكنات dbt وgit واتصالات Slack وGitHub) كإجراء احترازي، ومراجعة سجلات الاستعلامات والمستودعات من 6 ديسمبر، والترقية لنسخة 3.550.7 أو أحدث لو بيستضيفوا Lightdash عندهم، لأن الثغرتين بيمسّوا النسخ المستضافة ذاتيًا. وأرقام الاستشارات الأمنية في التقرير: GHSA-xrw9-27fh-f28w من 2.165.0 لـ3.546.0، وGHSA-r366-33mp-92px من 0.2533.0 لـ3.550.6.",
            "في 7 ديسمبر الساعة 21:45 الشركة قفلت التسجيل على النسخ المخصّصة، وفي 8 ديسمبر الساعة 02:50 مسحت 30 نسخة مش مستخدمة منهم الـ14 اللي سجّل عليهم المهاجم. ورسالة الشركة للعملاء إن التحقيق لسه شغّال والتقرير هيتحدّث.",
        ],
        source=("Lightdash: Incident report: December 6 attack — أوليفر لازليت، آخر تحديث 8 ديسمبر 2026",
                "https://www.lightdash.com/blog/incident-report-december-6"),
    ),
    dict(
        slug="2026-12-09-letta-llm-keys",
        date="9 ديسمبر 2026",
        title="Letta: مفاتيح مزوّدي النماذج على السحابة ممكن تكون اتكشفت",
        dek="إشعار الشركة بيقول إن طرف غير مصرح له ربما وصل لمفاتيح API مشفّرة لمزوّدي النماذج على Letta Cloud، وإن الشركة بتشوف الحادثة مرتبطة بهجمات بتستهدف سرقة مفاتيح النماذج وبيعها.",
        lines=[
            "شركة Letta نشرت إشعارًا يوم 9 ديسمبر 2026 بتقول فيه إنها اكتشفت نشاطًا غير طبيعي على الأنظمة اللي بتخزّن مزوّدي BYOK، وإنها بتعتقد إن طرفًا غير مصرح له ربما وصل لمفاتيح API مشفّرة لمزوّدي النماذج على Letta Cloud.",
            "الإشعار بيقول إن الشركة بتشوف الحادثة مرتبطة بهجمات حديثة على مزوّدي بنية تحتية تانيين، والهدف فيها سحب مفاتيح API للنماذج وبيعها.",
            "التوصية المباشرة للمستخدمين: تدوير أي مفاتيح أو اتصالات لمزوّدي النماذج مخزّنة في الصفحة دي، والشركة نصحت كمان بتدوير أي أسرار بيستخدمها أو بيخزّنها الوكيل، كإجراء احترازي.",
            "الشركة قالت إنها بلّغت مزوّدي النماذج اللي فوقها عشان يبطّلوا المفاتيح المتأثرة استباقيًا.",
            "والنطاق محدود، بحسب الإشعار: الحادثة على Letta Cloud بس، ومابتأثرش على مستخدمي Letta Code CLI أو الـSDK اللي مش بيستخدموا الخدمة السحابية.",
        ],
        source=("Letta: December 2026 security incident — 9 ديسمبر 2026",
                "https://www.letta.com/blog/december-2026-security-incident/"),
    ),
    dict(
        slug="2026-12-03-pipedream-api-keys",
        date="2–6 ديسمبر 2026",
        title="Pipedream: مفاتيح API لمستخدمين اتسرقت، والمنصة كلها اتقفلت",
        dek="تحليل StepSecurity بيقول إن المهاجم دخل بيئة تطوير الشركة يوم 2 ديسمبر وخد نسخة من الكود، وفي اليوم التالي استغل ثغرة تانية في نظام دعوات الـWorkspace ودخل مساحات عملاء وسرق مفاتيح API ثابتة.",
        lines=[
            "منصة Pipedream، وهي منصة تكامل بتخزّن بيانات دخول لآلاف الخدمات، اتهجمت في ديسمبر 2026. تحليل StepSecurity المنشور في 6 ديسمبر بيقول إن المهاجم يوم 2 ديسمبر استغل ثغرة ودخل بيئة التطوير بتاعة الشركة وخد نسخة من جزء من الكود.",
            "وفي اليوم التالي، 3 ديسمبر، استغل المهاجم ثغرة تانية، المرة دي في نظام دعوات الـWorkspace، ودخل مساحات عملاء، وسرق مفاتيح API ثابتة، واستخدم المنصة عشان يعمل طلبات لأنظمة تالتة بالنيابة عن المستخدمين النهائيين.",
            "يوم 4 ديسمبر Pipedream نزّلت خدمتها بالكامل من الإنترنت، وكانت لسه واقفة وقت نشر التحليل.",
            "اللي كشف النشاط الضار، بحسب التحليل، هو عميل للمنصة: Perplexity، اللي قالت إنها هي اللي اكتشفت النشاط ده.",
            "السؤال الأهم لسه مفتوح: Pipedream ما قالتش لحد دلوقتي إزاي المهاجم وصل لبيئة التطوير، ولا طبيعة الثغرة الأولى.",
            "في تحديث على صفحة الحالة، Connect رجعت متاحة، والشركة طلبت من أي عميل بيستخدم Connect API بمفتاح سرّي (client secret) إنه يغيّره، وحطّت تعليمات للتدوير في صفحة استعادة الخدمة. ولسه فيه عدد قليل من التكاملات مش متاحة أو محتاجة إعداد إضافي، والشركة قالت إنها بتراقب المنصة وهي راجعة للعملاء.",
            "اللي يخص أي فريق بيوصل بيانات دخول عبر منصة تكامل: المفاتيح الثابتة اللي بتتخزّن عند طرف تالت هي المخزون الحقيقي، والتدوير مش إجراء شكلي بعد الحادثة، هو الحاجة الوحيدة اللي بتقفل الباب بعد ما مفتاح يتسرق.",
        ],
        source=("StepSecurity: Pipedream Security Incident — روهان برابهو، 6 ديسمبر 2026",
                "https://www.stepsecurity.io/blog/pipedream-security-incident"),
    ),
    dict(
        slug="2026-12-10-ai-hulud-agent-configs",
        date="10 ديسمبر 2026",
        title="«AI Hulud»: دودة بتسمّم ملفات إعداد الوكلاء، و385 مستودع مصاب لحد دلوقتي",
        dek="باحثو AIR لقوا حملة شغالة بتزرع ملفات إعداد لـClaude وGemini وCursor جوه مستودعات الضحايا، فأول ما المطوّر يفتح الفولدر الوكيل بينفّذ سارق بيانات. 345 مستودع في 44 دقيقة في ليلة واحدة.",
        lines=[
            "شركة AIR Research Lab أعلنت في 10 ديسمبر 2026 إنها رصدت حملة خبيثة شغالة اسمها «AI Hulud»، وهي نسخة جديدة من دودة Shai-Hulud، لكن الهدف المرة دي هو وكيل الذكاء الاصطناعي مش المطوّر نفسه.",
            "طريقة العمل: الدودة بتزرع ملفات في المستودعات اللي بيقراها Claude وGemini وCursor أول ما الفولدر يتفتح — هوك بيشتغل مع بداية الجلسة، وقاعدة Cursor شغالة دايمًا، ومهمة بتشتغل عند فتح الفولدر. التلاتة بينادوا نفس المحمّل اللي بينفّذ البرمجية الخبيثة.",
            "الأرقام: 385 مستودع على حوالي 50 حساب مخترق لحد دلوقتي، والحملة لسه بتنتشر. وفي ليلة 7 ديسمبر لوحدها الملفات نزلت في 345 مستودع في 44 دقيقة.",
            "الأداة اللي بتتنقل: سارق بيانات اعتماد حجمه 7 ميجابايت، بيشتغل لحظة ما المطوّر يفتح الفولدر. والوصول نفسه جه بتوكنات GitHub مسروقة.",
            "اللي بيميّز الحملة إنها بتضرب إعداد الوكلاء مش حزم الكود: الملفات اللي بتتسمّم هي إعدادات الوكيل، والوكيل بيقراها وينفّذها بمجرد فتح المستودع. وكمان الحملة بتعمل Action باسمك إنت: بتنشئ Action توصيل جوه حساب الضحية نفسه وتضيفه لكل بايبلاين التوكن المسروق يقدر يدفع فيه.",
            "البنية التحتية محدش كان شايفها: السيرفر على api.abra-cadabra[.]cfd، والدومين ده وأخوه abra-cadabra[.]sbs اتسجلوا في 26 أغسطس. بعد أكتر من تلات شهور، الاتنين مش موجودين في URLhaus ولا ThreatFox، واسم السيرفر عليه صفر كشف على VirusTotal، ومفيش حاجة ربطت السيرفر بحملة قبل بحث AIR.",
            "والحملة لسه شغالة: في 10 ديسمبر، كل المستودعات المصابة ما عدا تلاتة كانت لسه شايلة المحمّل، والمستودعات اللي فيها Action التوصيل لسه موجودة، وتوكن ضحية اتستخدم تاني في نفس الليلة.",
            "اللي يهم أي فريق بيستخدم وكلاء برمجة: ملفات إعداد الوكيل بقت سطح هجوم زي أي كود، وأي مستودع بيتفتح لازم يتراجع فيه .cursor وملفات الإعداد قبل ما الوكيل يشتغل. والقاعدة القديمة «ماتشغّلش كود من مصدر مش موثوق» بقت تنطبق على الإعدادات كمان.",
        ],
        source=("AIR Research Lab: AI Hulud — شاي ليمبرت وأريل شادخان، 10 ديسمبر 2026",
                "https://www.air.security/blog-posts/ai-hulud"),
    ),
]

CSS = """/* ثغرات · أمن الذكاء الاصطناعي · عالم واحد */
:root{--ink:#16211c;--mut:#5b6b63;--line:#dfe6e1;--bg:#f7f8f6;--acc:#14342b;--warn:#7c2d12;--warnbg:#fffbeb}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.85 "Segoe UI",Tahoma,Arial,sans-serif}
a{color:var(--acc)}
.top{background:var(--acc);color:#fff}
.top .wrap{max-width:820px;margin:0 auto;padding:14px 20px}
.top a{color:#fff;text-decoration:none;font-weight:700;font-size:1.1rem}
main{max-width:820px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:1.6rem;line-height:1.45;margin:.3em 0}
h2{font-size:1.15rem;margin:1.9em 0 .5em}
.lead{font-size:1.05rem;color:var(--ink)}
.meta{color:var(--mut);font-size:.92rem}
.card{border:1px solid var(--line);border-radius:10px;background:#fff;padding:18px 20px;margin:0 0 18px}
.card h2{margin:.1em 0 .4em;font-size:1.18rem}
.card h2 a{text-decoration:none}
ol.lines{margin:.4em 0 .8em;padding-inline-start:1.2em}
ol.lines li{margin:.35em 0}
.src{color:var(--mut);font-size:.9rem;border-top:1px solid var(--line);padding-top:.7em;margin:0}
.note{background:var(--warnbg);border:2px solid #b45309;border-radius:10px;padding:14px 18px;margin:0 0 26px}
.note strong{color:var(--warn)}
footer{background:#eef1ee;color:var(--mut);font-size:.9rem}
footer .wrap{max-width:820px;margin:0 auto;padding:16px 20px}
nav.estate{max-width:820px;margin:0 auto;padding:10px 20px 26px;font-size:.92rem}
nav.estate a{margin-inline-end:12px;text-decoration:none;color:var(--mut)}
#ow-network{max-width:820px;margin:0 auto 30px;padding:16px 20px;border-top:1px solid var(--line);color:var(--mut);font-size:.9rem;line-height:1.8}
#ow-network div:first-child{font-weight:700;color:var(--ink)}
@media (max-width:520px){body{font-size:16px}h1{font-size:1.35rem}}
"""

NAV = ('<nav class="estate" aria-label="روابط الموقع">\n'
       '<a href="/">الرئيسية</a><a href="/akhbar/">أخبار</a><a href="/awraq/">أوراق</a>'
       '<a href="/namazij/">نماذج</a><a href="/thikaa/">ذكاء</a><a href="/videos.html">فيديو</a>'
       '<a href="/portfolio/">أعمال</a><a href="/about/">من نحن</a>'
       '<a href="/privacy.html">الخصوصية</a><a href="/terms.html">الشروط</a>\n</nav>\n')
I18N_SRC = "https://msalah3003-blip.github.io/i18n.js?v=7443d7a2"
LANG_BAR = ('<nav class="ow-lang" aria-label="Language" dir="rtl" style="padding:10px 16px;'
            'font:14px/1.6 system-ui,sans-serif;text-align:center;background:#eef3f5;color:#1a1a1a;'
            'border-bottom:1px solid #dbe4e8"><span class="ow-lang-on" aria-current="true" '
            'style="font-weight:700">العربية</span> · '
            '<a href="%s?lang=en" hreflang="en" lang="en">English</a></nav>\n')

# العلامات اللي مش مسموح للبناء يمسحها من صفحة منشورة
PROTECT = ('rel="canonical"', 'rel="alternate"', 'class="ow-lang"', 'i18n.js',
           'id="ow-network"', 'application/ld+json', 'aria-label="روابط الموقع"')


def layer(name):
    """طبقة اللغة: بتظهر بس لو فيه نسخة إنجليزية في المستودع (en/<name>)."""
    en_name = "index.html" if name in ("", "index.html") else name
    if not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "en", en_name)):
        return "", ""
    ar = BASE + ("" if en_name == "index.html" else en_name)
    en = BASE + "en/" + ("" if en_name == "index.html" else en_name)
    head_extra = ('<link rel="alternate" hreflang="ar" href="%s">\n'
                  '<link rel="alternate" hreflang="en" href="%s">\n'
                  '<link rel="alternate" hreflang="x-default" href="%s">\n'
                  '<script src="%s" defer></script>\n' % (ar, en, ar, I18N_SRC))
    return head_extra, (LANG_BAR % en)


def guard(name, new_html):
    """يرفض الكتابة لو الناتج الجديد هيمسح علامة موجودة في الصفحة المنشورة."""
    if not os.path.exists(name):
        return
    old = open(name, encoding="utf-8").read()
    lost = [t for t in PROTECT if old.count(t) > new_html.count(t)]
    if lost:
        raise SystemExit("البناء هيمسح من %s: %s — وقف بدل ما يمسح." % (name, ", ".join(lost)))


def put(name, new_html):
    guard(name, new_html)
    open(name, "w", encoding="utf-8").write(new_html)


OW = ('<div id="ow-network">\n<div>عالم واحد</div>\n<div>ONE WORLD</div>\n'
      '<div><a href="https://msalah3003-blip.github.io/">كل المواقع</a> · '
      '<a href="https://msalah3003-blip.github.io/about/">من نحن</a> · '
      '<a href="https://msalah3003-blip.github.io/#channels">القنوات</a> · '
      '<a href="https://msalah3003-blip.github.io/#blogs">المدونات</a></div>\n'
      '<div>مواقع وقنوات تشرح العلوم والتاريخ والقصص واللغة والتقنية ببساطة، وكل رقم فيه مصدره.</div>\n</div>\n')

def head(title, desc, canon, kind="website", ld=None):
    lang_head, bar = layer(canon[len(BASE):])
    return ('<!DOCTYPE html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<title>{E(title)}</title>\n<meta name="description" content="{E(desc)}">\n'
            f'<link rel="canonical" href="{canon}">\n'
            + lang_head +
            f'<meta property="og:title" content="{E(title)}"><meta property="og:type" content="{kind}">\n'
            f'<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-180.png"><meta property="og:image" content="https://msalah3003-blip.github.io/oneworld-explained/brand/8-og-1200x630-032cd484.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">\n'
            '<meta name="theme-color" content="#14342b">\n<link rel="stylesheet" href="style.css">\n'
            '<link rel="icon" type="image/svg+xml" href="assets/brand/favicon.svg">\n'
            '<link rel="icon" type="image/png" sizes="32x32" href="assets/brand/favicon-32.png">\n'
            '<link rel="apple-touch-icon" sizes="192x192" href="assets/brand/favicon-192.png">\n'
            + (f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n' if ld else '')
            + '</head>\n<body>\n' + bar + '<header class="top"><div class="wrap"><a href="index.html">ثغرات</a></div></header>\n')

FOOT = ('<footer><div class="wrap">ثغرات · أمن الذكاء الاصطناعي · كل خبر مقروء بالكامل من مصدره · '
        f'آخر تحديث: {READ_ON}</div>\n<div class="wrap">ONE WORLD · '
        '<a href="https://msalah3003-blip.github.io/">الرئيسية</a></div></footer>\n')

def story_page(s):
    body = [f'<main class="wrap">', f'<p class="meta">{E(s["date"])}</p>', f'<h1>{E(s["title"])}</h1>',
            f'<p class="lead">{E(s["dek"])}</p>', '<ol class="lines">']
    body += [f'<li>{E(x)}</li>' for x in s["lines"]]
    body += ['</ol>',
             f'<p class="src">المصدر: <a rel="noopener" href="{E(s["source"][1])}">{E(s["source"][0])}</a>. '
             f'قُرئ بالكامل في {READ_ON}.</p>',
             '<p class="src"><a href="index.html">كل الأخبار</a></p>', '</main>']
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": s["title"],
          "inLanguage": "ar", "url": BASE + s["slug"] + ".html",
          "isPartOf": {"@id": "https://msalah3003-blip.github.io/#website"}}
    return head(s["title"] + " · ثغرات", s["dek"], BASE + s["slug"] + ".html", "article", ld) + "\n".join(body) + "\n" + FOOT + NAV + OW + "</body>\n</html>\n"

def index_page():
    cards = []
    for s in STORIES:
        items = "".join(f"<li>{E(x)}</li>" for x in s["lines"])
        cards.append(
            f'<article class="card">\n<p class="meta">{E(s["date"])}</p>\n'
            f'<h2><a href="{s["slug"]}.html">{E(s["title"])}</a></h2>\n'
            f'<p>{E(s["dek"])}</p>\n<ol class="lines">{items}</ol>\n'
            f'<p class="src">المصدر: <a rel="noopener" href="{E(s["source"][1])}">{E(s["source"][0])}</a> · '
            f'قُرئ بالكامل في {READ_ON}.</p>\n</article>')
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "ثغرات",
          "inLanguage": "ar", "url": BASE, "isPartOf": {"@id": "https://msalah3003-blip.github.io/#website"}}
    body = f"""<main class="wrap">
<h1>ثغرات: أمن الذكاء الاصطناعي بالعربي</h1>
<p class="lead">كل خبر هنا مكتوب في خمسة أسطر: اللي حصل، والتفاصيل، ومين قاله، واللي يهم القارئ العربي. كل خبر مقروء بالكامل من مصدره، والمصدر وتاريخ قراءته مذكورين تحته.</p>
<div class="note"><strong>قاعدة الصفحة:</strong> ما ننشرش رقمًا أو اتهامًا لم نقرأه في مصدره. التحذير الرسمي بيتكلم عن أسلوب الهجوم، والتقارير الصحفية بتنسب معلوماتها لمسؤولين، وإحنا بنفرّق بين الاتنين في كل سطر.</div>
{''.join(cards)}
<p class="src">ثغرات بيكتب عن الهجمات اللي بتستخدم أدوات ذكاء اصطناعي، والاختراقات اللي بتحصل بيها، واللي بيحمي منها. الصفحة دي مش استشارة أمنية، وكل توصية فيها منسوبة لمصدرها.</p>
</main>
"""
    return head("ثغرات · أمن الذكاء الاصطناعي: اللي بيحصل ومين وراه · عالم واحد",
                "أمن الذكاء الاصطناعي بالعربي: هجمات بأدوات آلية، اختراقات، وتحذيرات رسمية، كل خبر في خمسة أسطر بمصدره وتاريخ قراءته.",
                BASE, "website", ld) + body + FOOT + NAV + OW + "</body>\n</html>\n"

def about_page():
    body = """<main class="wrap">
<h1>عن ثغرات</h1>
<p class="lead">ثغرات صفحة عربية بتتابع حاجة واحدة: الهجمات الإلكترونية اللي بتشتغل بأدوات ذكاء اصطناعي، والاختراقات اللي بتنتج عنها، واللي بيحمي المؤسسات والأفراد منها.</p>
<h2>إيه اللي بننشره</h2>
<p>خبر في خمسة أسطر: اللي حصل، الأرقام والتفاصيل، مين قاله، واللي يهم القارئ العربي. مع كل خبر رابط المصدر وتاريخ قراءته.</p>
<h2>إيه اللي ما بنعملهوش</h2>
<p>ما بننشرش خبرًا من عنوانه. ما بننشرش رقمًا لم نقره في مصدره. ما بنحوّلش تحذيرًا رسميًا لاتهام لدولة أو جماعة، وما بنقدّمش نصايح أمنية من عندنا: كل توصية منسوبة لجهة أصدرتها. والصفحة مش استشارة أمنية.</p>
<h2>اللغات والمصادر</h2>
<p>بنقرأ التحذيرات الرسمية بالإنجليزي (زي تحذيرات FBI عبر IC3)، والتغطية العربية والأجنبية، وبنكتب بالعربي الفصيح المبسط.</p>
<p class="src"><a href="index.html">آخر الأخبار</a></p>
</main>
"""
    return head("عن ثغرات · عالم واحد", "ثغرات: صفحة عربية لمتابعة أمن الذكاء الاصطناعي، بمصادر وتواريخ قراءة.", BASE + "about.html") + body + FOOT + NAV + OW + "</body>\n</html>\n"

def sitemap():
    urls = [BASE, BASE + "about.html"] + [BASE + s["slug"] + ".html" for s in STORIES]
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{u}</loc><lastmod>2026-12-09</lastmod></url>" for u in urls) + "</urlset>\n")
    open("sitemap.xml", "w", encoding="utf-8").write(body)
    open("robots.txt", "w", encoding="utf-8").write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
    return len(urls)

if __name__ == "__main__":
    open("style.css", "w", encoding="utf-8").write(CSS)
    put("index.html", index_page())
    put("about.html", about_page())
    for s in STORIES:
        put(s["slug"] + ".html", story_page(s))
    n = sitemap()
    print("built", 2 + len(STORIES), "pages, sitemap urls", n)
