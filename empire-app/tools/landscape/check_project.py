# -*- coding: utf-8 -*-
"""فحص اللاندسكيب قبل أي تسليم — المشروع + الوحدة (26 جزء).

بيشتغل بأمر واحد وبيرجع 0 لو كله سليم، وغير صفر لو فيه أي مشكلة.
"""
import json, sys, math, re
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "data"
project = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "landscape/villa-garden.json"
V = json.loads(project.read_text(encoding="utf-8"))
D = V["detail"]
issues, notes = [], []
garden = D["plot"]["garden"]
if not math.isfinite(garden) or garden <= 0: sys.exit("invalid garden area")

# 1) المناطق
shares = sum(z["share"] for z in D["zones"])
areas = {z["id"]: round(z["share"] * garden, 2) for z in D["zones"]}
if abs(shares - 1.0) > 1e-9: issues.append("مجموع نسب المناطق %.4f ≠ 1" % shares)
if abs(sum(areas.values()) - garden) > 0.05: issues.append("مجموع مساحات المناطق %.2f ≠ %.2f" % (sum(areas.values()), garden))
notes.append("مناطق: " + " · ".join("%s %.1f" % (k, v) for k, v in areas.items()))

# 2) الشرائط
st = sum(t["area"] for t in D["garden_strips"])
if abs(st - garden) > 0.05: issues.append("مجموع الشرائط %.2f ≠ %.2f" % (st, garden))

# 3) جدول الزراعة مقابل المناطق
beds = D["planting_schedule"]["beds"]["area"]
if abs(beds - areas["border"]) > 0.05:
    issues.append("أحواض الزراعة %.2f ≠ منطقة الحدود %.2f" % (beds, areas["border"]))
bed = D["planting_schedule"]["beds"]
# Old data used depth for a plan width. The public screen must not repeat that claim.
width = bed.get("width_m")
edge = bed.get("edge_length_m", bed.get("edge_length"))
if width is None or edge is None or abs(edge * width - beds) > 0.05:
    issues.append("حساب الأحواض لا يساوي المساحة")

# 4) الكميات في BOQ مقابل عناصر الزراعة
def el(k):
    for e in D["elements"]:
        if e["id"] == "planting":
            for n in e["numbers"]:
                if n["k"] == k: return n["v"]
    return None
pairs = [("أشجار", "عدد الأشجار"), ("شجيرات", None), ("مغطيات أرضية", None), ("نجيلة طبيعية", "مساحة النجيلة")]
qmap = {b["item_ar"]: b["qty"] for b in D["boq"]}
if qmap.get("أشجار") != el("عدد الأشجار"): issues.append("BOQ أشجار %s ≠ عنصر %s" % (qmap.get("أشجار"), el("عدد الأشجار")))
if qmap.get("نجيلة طبيعية") != el("مساحة النجيلة"): issues.append("BOQ نجيلة %s ≠ عنصر %s" % (qmap.get("نجيلة طبيعية"), el("مساحة النجيلة")))
sched = {r["id"]: r["qty"] for r in D["planting_schedule"]["rows"]}
if qmap.get("شجيرات") != sched.get("shrub"): issues.append("BOQ شجيرات %s ≠ جدول %s" % (qmap.get("شجيرات"), sched.get("shrub")))
if qmap.get("مغطيات أرضية") != sched.get("ground"): issues.append("BOQ مغطيات %s ≠ جدول %s" % (qmap.get("مغطيات أرضية"), sched.get("ground")))
if qmap.get("نجيلة طبيعية") != sched.get("lawn"): issues.append("BOQ نجيلة %s ≠ جدول %s" % (qmap.get("نجيلة طبيعية"), sched.get("lawn")))

# 5) الرصف مقابل منطقة المسارات
if abs(qmap.get("رصف بازلت", 0) - areas["path"]) > 0.05:
    issues.append("BOQ رصف %.2f ≠ منطقة المسارات %.2f" % (qmap.get("رصف بازلت", 0), areas["path"]))

# 6) كل بند كميات لازم يكون له أساس حساب مكتوب
for b in D["boq"]:
    if not b.get("calc_ar"):
        issues.append("بند «%s» (%.2f %s) مفيش له حساب مكتوب — مسنود على %s" % (b["item_ar"], b["qty"], b["unit"], b.get("driven_by")))

# 7) عناصر جوه مناطقها + تعارض التاج مع عرض الشريط
def zone_area(z): return round([x for x in D["zones"] if x["id"]==z][0]["share"]*garden, 2)
perg = 12.0
if perg > zone_area("seating"): issues.append("البرجولة 12.0 > منطقة الجلوس %.1f" % zone_area("seating"))
basin = 2.40*0.60
if basin > zone_area("water"): issues.append("حوض النافورة %.2f > المنطقة المائية %.1f" % (basin, zone_area("water")))
room = 1.00*1.20
if room > zone_area("service"): issues.append("غرفة الخدمة %.2f > منطقة الخدمة %.1f" % (room, zone_area("service")))
strip_w = {t["id"]: t["w"] for t in D["garden_strips"]}
tree = next(r for r in D["planting_schedule"]["rows"] if r["id"].startswith("tree-"))
crown = re.search(r"التاج مُدار على ([0-9.]+) م", tree.get("basis_ar", ""))
if not crown: issues.append("تاج الشجرة المُدار مش محدد في جدول الزراعة")
tree_crown = float(crown.group(1)) if crown else None
avail = min(strip_w["west"], strip_w["east"])
if tree_crown is not None and tree_crown > avail:
    issues.append("تعارض مساحي: تاج شجرة الزيتون الناضج ≈ %.1f م في شريط عرضه %.2f م — التاج هيتداخل مع المبنى أو الجار" % (tree_crown, avail))

# 8) كل اعتماد تصميمي على صيانة لازم يقابله بند صيانة إلزامي
maint = {m["k"]: m for m in D["maintenance"]}
for dep in D.get("design_dependencies", []):
    m = maint.get(dep["maintenance_item"])
    if not m: issues.append("اعتماد «%s» بيشاور على بند صيانة مش موجود: %s" % (dep["id"], dep["maintenance_item"]))
    elif not m.get("mandatory"): issues.append("اعتماد «%s»: بند الصيانة «%s» مش معلَّم إلزامي" % (dep["id"], dep["maintenance_item"]))
    if not dep.get("client_note_ar"): issues.append("اعتماد «%s» مفيش له ملاحظة للعميل" % dep["id"])

# 9) كل رقم في عناصر المشروع لازم يكون معلَّم افتراض أو له مصدر
for e in D["elements"]:
    for n in e["numbers"]:
        if n.get("v") is None: continue
        if not n.get("asm") and not n.get("note_ar"):
            issues.append("رقم «%s / %s» مش افتراض ومفيش له تفسير" % (e["id"], n["k"]))

# ===== الوحدة (26 جزء) =====
U = json.load(open(BASE / "landscape.json", encoding="utf-8"))
A = json.load(open(BASE / "landscape/assets.json", encoding="utf-8"))
S = json.load(open(BASE / "landscape/standards.json", encoding="utf-8"))

# 10) الأعداد المعلنة لازم تطابق الواقع
parts = U["items"]
vals = [v for p in parts for s2 in p["sections"] for it in s2["items"] for v in it.get("values", [])]
c = U["counts"]
if c["parts"] != len(parts): issues.append("counts.parts %s ≠ %s" % (c["parts"], len(parts)))
if c["values"] != len(vals): issues.append("counts.values %s ≠ %s" % (c["values"], len(vals)))
src = sum(1 for v in vals if not v["needs_source"])
if c["values_sourced"] != src: issues.append("counts.values_sourced %s ≠ %s" % (c["values_sourced"], src))
if c["values_needs_source"] != len(vals) - src: issues.append("counts.values_needs_source لا يطابق")

# 11) حالة الجزء لازم تتوافق مع قيمه
for p in parts:
    pv = [v for s2 in p["sections"] for it in s2["items"] for v in it.get("values", [])]
    needs = any(v["needs_source"] for v in pv)
    if p["state"] == "sources_verified" and needs:
        issues.append("الجزء %d معلَّم «مصادره متأكدة» وفيه قيمة محتاجة مصدر" % p["n"])
    if p["state"] == "needs_source" and pv and not needs:
        issues.append("الجزء %d معلَّم «محتاج مصدر» وكل قيمه ليها مصدر" % p["n"])

# 12) كل قيمة محتاجة مصدر لازم تقول الناقص إيه
for p in parts:
    for s2 in p["sections"]:
        for it in s2["items"]:
            for v in it.get("values", []):
                if v["needs_source"] and not (v.get("note_ar") or it.get("note_ar")):
                    issues.append("قيمة محتاجة مصدر من غير تفسير: الجزء %d / %s" % (p["n"], v["k"]))

# 13) المعايير: اللي محتاج إصدار لازم يقول السبب
for st in S["standards"]:
    if st["status"] == "needs_source" and not st.get("note_ar"):
        issues.append("معيار محتاج إصدار من غير سبب: %s" % st["ref"])
    if st["status"] == "sourced" and not (st.get("edition") and st.get("url")):
        issues.append("معيار «مصدر متأكد» من غير إصدار أو رابط: %s" % st["ref"])

# 14) الأصول: اللي رخصته متأكدة لازم لها رابط وتاريخ تحقق
for a in A["assets"]:
    if a.get("license_verified") and not (a.get("url") and a.get("verified_at")):
        issues.append("أصل «%s» رخصته متأكدة من غير رابط أو تاريخ" % a.get("name"))
notes.append("وحدة: %d جزء · %d قيمة (%d بمصدر · %d محتاجة)" % (len(parts), len(vals), src, len(vals) - src))

if abs(qmap.get("نجيلة طبيعية", 0) - areas["green"]) > 0.05:
    issues.append("مساحة النجيلة لا تطابق منطقة المسطح الأخضر")
if qmap.get("أشجار") != tree["qty"]:
    issues.append("عدد الأشجار في جدول الزراعة لا يطابق جدول الكميات")

# 15) كل اعتماد تصميمي لازم يظهر في ملحق دفتر الشروط، والعكس
spec = D.get("spec_section") or {}
spec_ids = {i.get("dep_id") for i in spec.get("items", [])}
dep_ids = {d["id"] for d in D.get("design_dependencies", [])}
for missing in dep_ids - spec_ids:
    issues.append("اعتماد «%s» مش موجود في ملحق دفتر الشروط" % missing)
for extra_id in spec_ids - dep_ids:
    issues.append("ملحق الشروط فيه بند «%s» مش مسجل كاعتماد في البيانات" % extra_id)
for i in spec.get("items", []):
    for f in ("depends_on_ar","why_ar","if_missed_ar","obligation_ar"):
        if not i.get(f): issues.append("ملحق الشروط: بند %s ناقصه %s" % (i.get("n"), f))

# 16) ملحق الشروط لازم يكون قابل للتوقيع: حقول تعریف + إقرار
for f in ("fields_ar", "acknowledgement_ar"):
    if not spec.get(f): issues.append("ملحق الشروط ناقصه %s — ملحق من غير حقول أو إقرار مش ملحق" % f)
ack = spec.get("acknowledgement_ar") or {}
for f in ("title_ar","lead_ar","statements_ar","signatories_ar","requires_ar"):
    if not ack.get(f): issues.append("الإقرار ناقصه %s" % f)
if ack.get("signatories_ar") and len(ack["signatories_ar"]) < 2:
    issues.append("الإقرار لازم يكون فيه طرفين على الأقل للتوقيع")

# Never re-deploy private landscape provenance on Pages, including from a regenerated unit file.
forbidden_unit_keys = {"source_spec", "chat_id", "chat_ids", "message_id", "message_ids", "sent_at", "source_timestamp"}
def unit_contains_private(obj):
    if isinstance(obj, dict):
        return bool(forbidden_unit_keys.intersection(obj)) or any(unit_contains_private(v) for v in obj.values())
    if isinstance(obj, list):
        return any(unit_contains_private(v) for v in obj)
    return False
if unit_contains_private(U): issues.append("ملف الوحدة العام فيه مراجع محادثة خاصة.")
if "execution" in D: issues.append("ملف التدريب العام لا يحمل حزمة التنفيذ الخاصة.")
for row in U.get("project_coverage", []):
    if any(str(p).startswith("detail.execution") for p in row.get("artifacts", [])):
        issues.append("خريطة التغطية العامة تحيل إلى حزمة تنفيذ غير منشورة.")

print("== ملاحظات =="); [print(" ", n) for n in notes]
print("== مشاكل ==")
if issues:
    [print("  ✗", i) for i in issues]
else:
    print("  مفيش")
sys.exit(1 if issues else 0)
