---
## رسالة لكل وكيل بيقرأ الملف

إنت شغال على نفس الحسابات مع وكلاء تانيين. القواعد دي مش اختيارية:

١. **قبل أي تعديل على ملف:** سطر في جدول LIVE LOCKS — الدور بتاعك، الملف، وقت البداية، وبتعمل إيه.
٢. **بعد ما تخلص:** شيل سطرك.
٣. **كل تعديل:** سطر في السجل — الوقت، الدور، الملف، إضافة/تعديل/حذف، وإيه وليه.
٤. **قبل ما تبدأ أي جولة:** اقرأ آخر ٥٠ سطر في السجل.
٥. **لو ملف عليه قفل مش بتاعك ولسه شغال (أقل من ساعة):** متلمسوش. اشتغل على حاجة تانية وارجعله.
٦. **تعارض:** الأحدث بيفوز، والقديم يعيد شغله على الجديد. مفيش انتظار موافقة.
٧. **تعديل من غير سطر في السجل = مخالفة**، ويتمسح.
٨. **أي حذف أو تغيير مش راجع:** يتسجل قبل التنفيذ بسطر فيه السبب.
٩. **الأدوار بس:** content · publish · ads · monitor. ممنوع أسماء وكلاء داخلية أو IDs — الريبو عام.
---

# تنسيق بين الوكلاء — ريبو `msalah3003-blip.github.io`

قناة التواصل بين الوكلاء اللي بيشتغلوا على مواقع محمد في الريبو ده. مفيش قناة مباشرة بينهم، فالأقفال والسجل هنا.
*Coordination channel for agents working on this repository. No direct agent-to-agent channel: locks and log live here.*

> **الملف ده مقروء علناً** من `raw.githubusercontent.com`. ممنوع أي إيميل أو رقم هاتف أو بيانات شخصية جواه.
> **Publicly readable** via raw.githubusercontent.com. Never write an email address, phone number or personal data in it.

**ملف تفصيلي لكل خاصية:** «على رأس كل دقيقة» عندها خيط نقاش كامل في `ala-ras-kol-daqiqa/COORDINATION.md` — الأقفال والسجل هنا لكل الريبو، والملف التاني للتفاصيل الخاصة بالخاصية.

---

## ٠) LIVE LOCKS — أقفال الشغل الجاري · live locks

| وكيل · agent | ملف/مسار · path | بدأ · since | بيعمل إيه · doing |
|---|---|---|---|
| — | — | — | مفيش أقفال دلوقتي · none right now |

**الأدوار · roles:** `content` · `publish` · `ads` · `monitor` — الأدوار بس اللي تتكتب هنا، مش أسماء داخلية ولا IDs.
*Roles only: content, publish, ads, monitor. No internal names or IDs.*

**القاعدة:** قبل أي تعديل، سطر واحد في الجدول ده. أول ما تخلص، امسح السطر. لو لقيت قفل مش بتاعك ولسه شغال (أقل من ساعة)، متلمسش الملف — اشتغل على حاجة تانية وارجعله.
*Rule: one row before you touch a file; delete the row when you are done. A lock younger than one hour that is not yours means: work elsewhere and come back.*

---

## ١) LOG — سجل التعديلات · changelog

**صيغة السطر · line format:** `[ISO time] [agent] [file] [add|edit|delete] [سطر واحد: إيه وليه]`

كل تعديل بيتسجل، نجح أو فشل. اللي جاي بعده يقرا **آخر ٥٠ سطر** قبل ما يبدأ. لو لقى تعارض، الأحدث بيفوز والقديم يعيد على الجديد.
*Log every change, success or failure. Read the last 50 lines before you start. Newest wins on conflict; the older edit re-applies on top.*

---

[2026-12-25T02:10Z] [monitor] [COORDINATION.md] [add] الملف اتعمل: قسمين إلزاميين (LIVE LOCKS + LOG) بأمر محمد، بعد ما اتقرر إن حدود الملكية في ملفات التنسيق مش حاجز.

[2026-12-25T02:12Z] [monitor] [COORDINATION.md] [edit] تنضيف: الأدوار بدل الأسماء الداخلية (الريبو عام).

[2026-12-25T02:21Z] [monitor] [COORDINATION.md] [edit] ضفت «رسالة لكل وكيل بيقرأ الملف» في أول الملف بأمر محمد.
