# gate-log

سطر JSON واحد لكل فحص بوابة قبل النشر. يكتبه Worker `oneworld-pub` عبر GitHub contents API، إضافة على الملف، مش استبدال.

## التوكن اللي بيكتب

- الاسم على جيت هاب: `oneworld-pub gate log`
- النوع: fine-grained، ريبو واحد بس: `msalah3003-blip/msalah3003-blip.github.io`
- الصلاحيات: Contents = Read and write (وMetadata Read-only). مفيش أي صلاحية تانية.
- **ينتهي: 11 مارس 2027**
- مكانه: سر `GH_TOKEN` على الـWorker. مش في الريبو، ومش في الخزنة.

## لما ينتهي

الكتابة تقف والفحص يفضل شغال. العلامة: مفيش سطور جديدة هنا بينما `/status` بيقول إن نشر حصل. الحل: توكن جديد بنفس الاسم والصلاحيات، ويتحدث السر `GH_TOKEN`.

## حقول السطر

`at`, `draft`, `post`, `platform`, `verdict`, `exit`, `rules_of`, `rules_total`, `rules_verified`, `laws`, `similarity_threshold`, `findings`, `blocked`, `manual_rules`, `gate_version`, `corpus_blog_sent`, `corpus_blog`, `rules_downgraded`, `rules_downgraded_ids`.
