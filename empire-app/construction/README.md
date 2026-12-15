# قسم المنشآت

فهرس القسم على الموقع: [`index.html`](index.html).

- [`systems/`](systems/) — مكتبة أنظمة التقييم والشهادات.
- [`foundations/`](foundations/) — وثيقة التأسيس والاستدامة.
- [`canvas/`](canvas/) — لوحة رسم حدود الأرض وتصدير معطيات المشروع.
- [`electrical/`](electrical/) — حزمة الكهرباء (E): `design.json` + `elec_engine.py` + `elec_engine.js` + الـPDF.
- [`plumbing/`](plumbing/) — حزمة الصحي/الميكانيكا (M): `plumb_design.json` + `plumb_engine.py` + الـPDF (مفيش نسخة JS للتخصص ده).
- [`artefacts/`](artefacts/) — ملفات البرنامج العاملة (محرك المساحات، التجاور، الأكواد، المطابقة) ومستندات المنهج.

كل صفحة حزمة بتتولد من `gen_page.py` اللي في نفس مجلدها: الأرقام بتتقرا من `design.json`، وقايمة الملفات والبصمات من `package.json`. مفيش رقم مكتوب بإيد في الـHTML.
