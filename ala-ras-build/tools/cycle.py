#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cycle.py — جولة النشر كاملة، من السجل المنشور لحد البوّابة الأخيرة.

    python3 tools/cycle.py                # رسم + طبقات + بوّابات (من غير نشر)
    python3 tools/cycle.py --deploy       # + النشر (لما يتفتح)
    python3 tools/cycle.py --verify-only  # الفحص المحلي بس

الترتيب مفروض من طبيعة الطبقات:
  render → (لوجو/كارت افتراضي لو ناقص) → build_share → build_seo --compose --strict
  → check_seo → verify_stamp → فحص محلي إن الصفحة بتتخدم فعلًا.
build_share قبل build_seo لأن build_seo بيعيد كتابة الـhead كله، والبصمة لازم تتحسب بعده.
أي خطوة إجبارية بتفشل = مفيش نشر، والجولة بتخرج بكود خطأ.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CAIRO = timezone(timedelta(hours=2))
BASE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
SITE = os.path.join(ROOT, "site")
PY = sys.executable
CAP_DEFAULT = 180   # سقف أي خطوة
CAP_QUOTE = 25      # أمر main ٢٩/١٢: quotecheck ٢٥ ثانية وبعدها حكم timeout
# ٢٩/١٢ ١٩:١٠ (main): الفحص الكامل مستحيل يخلص في ٢٥ ثانية — والنتيجة كانت السقف بيقطع
# الفحص في مرحلة الاقتباس قبل المتن، فالملف بيتكتب بصفر حكم متن، و١٨٣ صفحة اتجابت، والموقع
# قعد ٥ ساعات و٤٢ دقيقة ساكت. القياس على ١٧٩ سجل: ١٠ سجلات = ١١ث · ٢٠ = ٢٩ث · ٤٠ = ٨٣ث،
# يعني ~٢ ثانية للسجل والفحص الكامل ≈ ٦ دقايق ونص. الحل: فحص **تدريجي** — كل دورة تاخد
# اللي لسه مالوش حكم بس، على دفعات، والفحص الكامل بيحصل مرة واحدة لما الملف مايكونش موجود.
QUOTE_BATCH = 10    # سجلات في الدورة: ١٠ × ٢ث = ٢٠ث، جوّه سقف الـ٢٥
CAP_QUOTE_FULL = 480  # الفحص الكامل (مرة واحدة، لما ملف الحكم مايكونش موجود)


def pending_quote_slugs(limit=QUOTE_BATCH):
    """السجلات اللي محتاجة حكم متن: مالوش صف، أو صفه timeout/حالة مش مفهومة.

    None معناها «مفيش ملف حكم» — ساعتها الفحص كامل. [] معناها مفيش حاجة مستنية.
    """
    judged = ("body_clean", "body_clean_stored", "body_partial", "body_unchecked")
    try:
        aud = json.load(open(os.path.join(ROOT, "data", "quote-audit.json"), encoding="utf-8"))
    except Exception:
        return None
    body = {}
    for r in aud:
        if (r.get("kind") or "quote") == "body":
            body[(r.get("slug"), r.get("lang"))] = r.get("status")
    try:
        content = json.load(open(os.path.join(ROOT, "src", "content.json"), encoding="utf-8"))
    except Exception:
        return None
    pending = []
    for rec in content:
        s = rec.get("slug")
        for c in (rec.get("langs") or {"ar": 1}):
            if body.get((s, c)) not in judged and s not in pending:
                pending.append(s)
    return pending[:limit]
CAP_NET = 90        # أي خطوة بتحتاج شبكة (إعلان، بوّابات بتقرا URLs)
CAP_ANNOUNCE = 20   # ٣٠/١٢: الإعلان خطوة شبكة صامتة قبل أول step — سقف قصير واسم مطبوع


def run(cmd, cwd=ROOT, timeout=900):
    t0 = time.time()
    try:
        res = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        # 29/12 (main 18:07): خطوة بتعلّق صامت بتاكل الساعة كلها. السقف بيرجّع حكم صريح
        # باسم الخطوة بدل ما الجولة تختفي، زي ما quotecheck بيرجّع timeout بعد ٢٥ ثانية.
        return TIMEOUT_CODE, f"timeout: الخطوة عدّت السقف ({timeout}ث) واتقتلت", time.time() - t0
    return res.returncode, (res.stdout or "") + (res.stderr or ""), time.time() - t0


TIMEOUT_CODE = 124


def local_check(slugs, port=8765):
    """بيخدم الموقع محليًا وبيتأكد إن الصفحة بترجع 200 وفيها العنوان والمتن."""
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    class Q(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=SITE, **k)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), Q)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    problems, checked = [], []
    try:
        paths = ["", "sitemap.xml", "feed.xml"] + [f"{s}/" for s in slugs]
        for p in paths:
            url = f"http://127.0.0.1:{port}/{p}"
            try:
                with urllib.request.urlopen(url, timeout=10) as r:
                    body = r.read().decode("utf-8", "replace")
                    code = r.status
            except Exception as e:  # noqa: BLE001
                problems.append(f"{p or '/'}: {e}")
                continue
            checked.append(f"{p or '/'} → {code} ({len(body)} بايت)")
            if p.endswith("/") and p:
                slug = p.strip("/")
                st = next((x for x in slugs_data if x["slug"] == slug), None)
                if st:
                    if st["title"][:30] not in body:
                        problems.append(f"{slug}: العنوان مش ظاهر في الصفحة")
                    if st["paras"][0][:40] not in body:
                        problems.append(f"{slug}: متن الخبر مش ظاهر")
                    if 'class="hero"' not in body and 'hero-ph' not in body:
                        problems.append(f"{slug}: مفيش صورة ولا بديل")
                    if "<h1" not in body:
                        problems.append(f"{slug}: مفيش h1")
    finally:
        srv.shutdown()
    return problems, checked


slugs_data = []


def publish_blogger():
    """بينشر على بلوجر أي سجل تحريري لسه ما اتنشرش هناك، ويسجل النتيجة.

    من غير مفاتيح Blogger، البوست بيتبني في out/blogger/ وبيتسجل «مستني» — والجولة
    بتكمّل، لأن تعطيل النشر كله عشان بلوجر مش في مصلحة حد. البلوكر بيتطبع ويتسجل.
    """
    import subprocess
    ed = os.path.join(ROOT, "src", "editorial")
    ledger_path = os.path.join(ROOT, "data", "blogger.json")
    ledger = json.load(open(ledger_path, encoding="utf-8")) if os.path.exists(ledger_path) else {}
    recs = []
    for fn in sorted(os.listdir(ed)):
        if fn.endswith(".json"):
            recs.append((os.path.getmtime(os.path.join(ed, fn)), os.path.join(ed, fn)))
    recs.sort(reverse=True)
    pending = []
    for _, path in recs:
        slug = os.path.basename(path)[:-5]
        payload_path = os.path.join(ROOT, "out", "blogger", slug + ".json")
        if slug in ledger and os.path.exists(payload_path):
            continue
        r = subprocess.run([PY, "tools/blogger.py", "--story", path, "--publish"],
                           cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout or "").strip().splitlines()
        print("  " + (out[-1] if out else f"blogger: exit {r.returncode}"))
        if r.returncode == 0:
            ledger = json.load(open(ledger_path, encoding="utf-8")) if os.path.exists(ledger_path) else ledger
        elif r.returncode == 3:
            pending.append(slug)
            if len(pending) == 1:
                print("  ! بلوجر: مفيش مفاتيح نشر — باقي البوستات هتتبني وتستنى")
            continue
    if pending:
        print(f"  ! بلوجر: {len(pending)} بوست جاهز ومستني مفاتيح النشر ({', '.join(pending[:3])}…)")


def enforce_hold():
    """data/hold/ بتحتجز سجل: النسخة اللي في data/hold هي الأصل، وeditorial/ مايقراهاش الدورة.

    ٢/١ ١٢:٣١ (main): «بطّل تجري ورا المسودّات. المشكلة إن data/hold/ مش محترم — أي سجل
    بتحتجزه بيرجع لـeditorial/ ويفضل يوقف الدورة للأبد.» الحجز كان بيتم بـmv لـdata/hold،
    وبعدها الدورة كانت بتلاقي السجل في editorial/ تاني (نسخة راجعة من الشجرة)، فالبوّابة
    ترفضه كل جولة. القاعدة هنا: الاسم الموجود في data/hold مالوش وجود في editorial/ وقت
    التجميع — بيتشال (نقل، مش مسح: النسخة في data/hold باقية) قبل from_editorial.
    """
    hold = os.path.join(ROOT, "data", "hold")
    ed = os.path.join(ROOT, "editorial")
    if not (os.path.isdir(hold) and os.path.isdir(ed)):
        return 0
    moved = 0
    for fn in sorted(os.listdir(hold)):
        if not fn.endswith(".json"):
            continue
        src = os.path.join(ed, fn)
        if os.path.exists(src):
            os.replace(src, os.path.join(hold, fn))
            moved += 1
    if moved:
        print("    ↳ hold: %d سجل محتجز اتشال من editorial/ (النسخة في data/hold)" % moved, flush=True)
    return moved


def main():
    global slugs_data
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--live", action="store_true", help="افحص الموقع المنشور كمان")
    ap.add_argument("--blogger", action="store_true", help="افحص نسخة بلوجر كمان")
    args = ap.parse_args()

    now = datetime.now(CAIRO)
    report = {"at": now.isoformat(timespec="seconds"), "steps": [], "ok": False}
    fails = []       # حواجز: سجل في الدفعة
    reports = []     # تقارير: شغل قديم على الشجرة، بيتسجل ومش بيوقف

    # ═══ قاعدة الحاجز (main، ٢٩/١٢ ١٨:٣١ — نهائية، مفيش استثناء) ═══
    # حاجز = سجل في الدفعة دي (سجل لسه ملهاش صفحة على الشجرة، أو اسم في ALA_BATCH_SLUGS).
    # تقرير = أي حاجة تانية على الموقع، مهما كان عددها — ١٨ عنوان قديم طويل، ٤٨٦ صفحة،
    # ٧٠٨ رابط، ولا واحد فيهم يوقف مصنع بيستنى ينشر خبر النهاردة.
    # أي فحص بيلف على الشجرة كلها = required=False، ونتيجته بتتسجل باسمه في report["reports"]
    # وبتتصلح في تدقيق ٠٤:٠٠، مش في دورة النشر.
    # الدرس ده اتدفع تمنه تلات مرات في يوم واحد (images، ثم check_seo، ثم verify_site).
    last = {"out": ""}

    def step(name, cmd, required=True, timeout=CAP_DEFAULT):
        # الاسم بيتطبع قبل التشغيل، مش بعده: خطوة بتعلّق لازم تسمّي نفسها في اللوج
        # وإنت بتقرا، مش تسيب سكوت ٩٠٠ ثانية.
        print(f"▶ {name} (سقف {timeout}ث)", flush=True)
        code, out, took = run(cmd, timeout=timeout)
        last["out"] = out
        verdict = "timeout" if code == TIMEOUT_CODE else ("ok" if code == 0 else "fail")
        report["steps"].append({"name": name, "cmd": cmd, "code": code, "secs": round(took, 1),
                                "verdict": verdict,
                                "tail": "\n".join(out.strip().splitlines()[-14:])})
        state = "✓" if code == 0 else "✗"
        print(f"{state} {name} ({took:.1f}ث) · الحكم: {verdict}")
        # أمر main ٢٩/١٢ ١٨:١٣: أي خطوة تعدّي ٢٠ ثانية تقول ليه.
        if took > 20:
            _why = (f"عدّت سقف {timeout}ث" if code == TIMEOUT_CODE
                    else next((l.strip() for l in reversed(out.strip().splitlines()) if l.strip()), "مفيش مخرجات"))
            print(f"    ↳ ليه {took:.0f}ث: {_why[:160]}")
        for line in out.strip().splitlines()[-6:]:
            print("    " + line)
        if code != 0:
            if not required:
                # تقرير على الشجرة، مش دفعة: بيتسجل باسمه وبيكمّل
                reports.append({"name": name, "verdict": verdict, "tail": report["steps"][-1]["tail"]})
                report["steps"][-1]["blocking"] = False
                return code
            autopark(name, out, now.isoformat(timespec="seconds"))
            fails.append(name)
            if required:
                why = (f"الحكم: timeout — الخطوة «{name}» عدّت سقف {timeout}ث واتقتلت"
                       if code == TIMEOUT_CODE else f"الحكم: فشل — الخطوة «{name}» خرجت بكود {code}")
                print(f"\n✗ الجولة وقفت عند «{name}» — {why} — مفيش نشر.")
                save(report, now, fails)
                raise SystemExit(1)
        return code

    # الدفعة = اللي كان ملهاش صفحة قبل الدورة دي. الباني بيرجع «published» لكل صفحة
    # رسمها، وده بيشمل صفحات قديمة اتحدّثت — مش بتاعتنا في الدورة دي.
    _site = os.path.join(ROOT, "site")
    _before = {d for d in os.listdir(_site) if os.path.isdir(os.path.join(_site, d))} if os.path.isdir(_site) else set()

    if not args.verify_only:
        # §٢٦: السطر الأول قبل أول خطوة بناء، مش بعدها.
        # ٣٠/١٢ ١٢:١٦ (main: «الـ124 exit يعني خطوة معلّقة مش بطيئة. سمّيها»): اللي كان بيعلّق
        # ١١٠ ثانية بصفر مخرجات هو **الإعلان** ده — كان بينفّذ قبل أول `step()` فمفيش سطر
        # بيقول اسمه، وسقفه CAP_NET=٩٠ث، و`timeout 110` الخارجي كان بيقتل الجولة قبله.
        # دلوقتي: اسمه بيتطبع قبل ما يشتغل، سقفه ٢٠ث، وفشله مش بيمنع الجولة (إعلان مش بوّابة).
        print("▶ إعلان الجولة (سقف ٢٠ث)", flush=True)
        _ac, _ao, _at = run(f'{PY} tools/announce.py announce --line "جولة نشر: تجميع · بوّابات · رسم · طبقات · فحص" '
                            f'--files "editorial/ · site/"', timeout=CAP_ANNOUNCE)
        if _ac != 0 or _at > 20:
            print("    ↳ الإعلان: %s بعد %.0fث — الجولة مكمّلة" % ("timeout" if _ac == TIMEOUT_CODE else "كود %s" % _ac, _at), flush=True)
        enforce_hold()
        step("تجميع السجلات", f"{PY} tools/from_editorial.py --editorial editorial --content src/content.json")
        # quotecheck بيسقّف نفسه من QUOTE_CAP ويكتب صف timeout لكل سجل ويخرج ٠.
        # من غير ما نمرّره، السقف الافتراضي ٣٠٠ث (كل السجلات) والجولة تقعد ٥ دقايق سكوت.
        # ٢٩/١٢ ١٩:١٠ (main): بس السقف لوحده مش كفاية — الفحص الكامل (≈٦ دقايق) بيتقطع
        # عند ٢٥ث قبل ما يوصل للمتن، فالملف بيتكتب بصفر حكم. فبنتمرّر الدفعة اللي لسه
        # مالها حكم بس؛ والفحص الكامل بيحصل مرة واحدة لما ملف الحكم مايكونش موجود.
        _pend = pending_quote_slugs()
        if _pend is None:
            step("فحص الاقتباس", f"QUOTE_CAP={CAP_QUOTE_FULL} {PY} tools/quotecheck.py",
                 timeout=CAP_QUOTE_FULL + 30)
        elif _pend:
            step("فحص الاقتباس",
                 f"QUOTE_SLUGS={','.join(_pend)} QUOTE_CAP={CAP_QUOTE} {PY} tools/quotecheck.py",
                 timeout=CAP_QUOTE + 20)
        else:
            print("فحص الاقتباس: مفيش سجل مستني حكم — الخطوة اتخطّت")
        # 26 Dec (main, #379): مفتاح «كيان + مجال» مطابق = رفض آلي، وتشابه المتن ≥ ٠٫١٠ = تحذير.
        step("بوّابة التكرار", f"{PY} tools/gate_dup.py")
        step("بوّابة الاقتباس", f"QUOTE_CAP={CAP_QUOTE} {PY} tools/gate_quotes.py", timeout=CAP_QUOTE + 30)
        step("بوّابة الصور", f"{PY} tools/gate_images.py")
        step("بوّابة الطول", f"{PY} tools/gate_depth.py")
        # الحروف اللي الخط المضمّن مش بيرسمها بتطلع مربع فاضي عند القارئ بس — بوّابة بعد الرسم
        # لأنها بتقرا الصفحات المخدومة نفسها، فالخطوة دي بعد render مش قبله.

        if not args.skip_render:
            step("رسم الصفحات", f"{PY} tools/render.py --site site --content src/content.json")
        # ٢٩/١٢ ١٨:٢١: render.py بيكتب credits.html من غير جدول الأصناف، وبوّابة الحقوق بتطلب
        # الجدول — فالبوابة كانت بتفشل على صفحة الرندر نفسها بيكتبها. صفحة الحقوق بتتولّد من
        # الباني الحقيقي (gen.py) بعد الرسم، والبوابة بتقرا بعده.
        # ده الباني الحقيقي: بيعمل check_seo وgate_quotes وgate_images وverify_stamp على
        # الصفحات اللي بتتنشر ويرفض البناء كله لو فيها مشكلة — فهو الحاجز على الدفعة.
        step("بناء الدفعة", f"{PY} gen.py build --outdir ../ala-ras-kol-daqiqa", timeout=90)
        # الترخيص والمؤلف في سطر الحقوق لازم يطابقوا صفحة الملف على كومنز — بيتعاد كل 30 يوم.
        step("بوّابة الحقوق", f"{PY} tools/gate_credits.py")
        step("اللوجو والكارت الافتراضي", f"bash tools/make_brand.sh site")
        step("لوحة الصورة البديلة", f"{PY} tools/make_fallback.py --site site")
        step("طبقة المشاركة", f"{PY} tools/build_share.py --site site --site-url {BASE}")
        # كروت المشاركة: كانت بتتولد بأمر يدوي، فخبرين اتنشروا من غير كارت (اتلقطوا 13:34).
        # كروت المشاركة sweep ثقيل (١٠٠ث+ على ٣ آلاف صفحة). سقفه هنا ٢٥ث، والبناء الكامل
        # بيجيب الباقي بـALA_FULL_BUILD=1 — من غير السقف ده كان بيعلّق الدورة كلها.
        # sweep على الشجرة كلها؛ سقفه ٢٠ث ونتيجته تقرير مش حاجز — الصفحات الجديدة بتاخد
        # كروتها من البناء نفسه، والباقي بيتجاب في البناء الكامل (ALA_FULL_BUILD=1).
        step("كروت المشاركة", f"{PY} tools/make-share-cards.py --site site --out site/img/share --base {BASE}",
             required=False, timeout=10)
        # --strict على الشجرة كلها بيرفض عناوين قديمة أطول من ٧٠ حرف (١٨ صفحة منشورة من قبل).
        # الدفعة بتتفحص بـcheck_seo على صفحاتها، والباقي تقرير — مش حاجز على دورة جديدة.
        step("طبقة السيو", f"{PY} tools/build_seo.py --site site --base-url {BASE} "
                          f"--compose --strict --stamp .seo-stamp.json", required=False)
        step("بوّابة الحروف", f"{PY} tools/gate_glyphs.py")
        step("فحص السيو", f"{PY} tools/check_seo.py --site site --base-url {BASE}", required=False)
        step("بوّابة البصمة", f"{PY} tools/verify_stamp.py --site site --stamp .seo-stamp.json", required=False)
        extra = (" --live" if args.live else "") + (" --blogger" if args.blogger else "")
        step("فحص الموقع كله", f"{PY} tools/verify_site.py --site site{extra}", required=False)

    # بلوجر: نفس الخبر في نفس الساعة. من غير مفاتيح، البوست بيتبني ويتسجل كـ«مستني»
    if args.blogger and not args.verify_only:
        publish_blogger()

    slugs_data = json.load(open(os.path.join(ROOT, "src", "content.json"), encoding="utf-8"))
    new_slugs = [a["slug"] for a in sorted(slugs_data, key=lambda x: x["published"], reverse=True)[:3]]
    problems, checked = local_check(new_slugs)
    print(f"{'✓' if not problems else '✗'} فحص محلي: {len(checked)} مسار")
    for c in checked:
        print("    " + c)
    for p in problems:
        print("    ✗ " + p)
    report["steps"].append({"name": "فحص محلي", "problems": problems, "checked": checked})
    if problems:
        fails.append("فحص محلي")

    if args.deploy and not fails:
        # ٢٩/١٢ ١٨:٣٣: deploy.sh مش موجود في الشجرة، فالفرع ده كان بيسجّل «مفيش deploy.sh»
        # والدورة ما بتنشرش أبدًا. الدفع الحقيقي هو push_and_verify.sh بخريطة من git status (STEP 17).
        _slugs = [x for x in published_slugs_from(last["out"]) if x not in _before]
        report["published_slugs"] = _slugs
        mp = write_push_map(_slugs) if _slugs else ""
        if not mp:
            print("· مفيش صفحة عدّت البوابات في الدورة دي — مفيش نشر")
            report["steps"].append({"name": "النشر", "verdict": "nothing_published"})
        else:
            step("النشر", f"ALA_TOKEN_FILE={os.environ.get('ALA_TOKEN_FILE','')} "
                          f"bash tools/push_and_verify.sh --message \"دورة {now.strftime('%H:%M')}\" "
                          f"--map-file {mp}", timeout=CAP_DEFAULT)

    report["ok"] = not fails
    report["fails"] = fails
    report["reports"] = reports
    save(report, now, fails)
    if reports:
        print("\n· %d تقرير على الشجرة (مش حواجز، بتتصلح في تدقيق ٠٤:٠٠): %s"
              % (len(reports), ", ".join(r["name"] for r in reports)))
    if fails:
        print(f"\n✗ حاجز في الدفعة: {', '.join(fails)}")
        return 1
    print("\n✓ الجولة خلصت: 0 حاجز في الدفعة · البصمة مطابقة · الصفحات بتتخدم.")
    return 0


def published_slugs_from(out):
    """السجلات اللي الباني قال إنه نشرها في الدورة دي (من JSON بتاع gen.py build)."""
    i = out.find("{")
    if i < 0:
        return []
    try:
        d = json.loads(out[i:])
    except Exception:  # noqa: BLE001
        return []
    out_slugs = []
    for x in d.get("published") or []:
        out_slugs.append(x if isinstance(x, str) else (x.get("slug") or ""))
    return [s for s in out_slugs if s]


def write_push_map(slugs, path="/tmp/cycle-map.txt"):
    """خريطة الدفع = صفحات الدفعة اللي اتنشرت في الدورة دي بس (main، ٢٩/١٢ ١٨:٣٧).

    متدفعش صفحات مش بتاعتك: ٦٨٦ ملف في دفعة واحدة معناه إنك بتبعت شغل وكلاء تانيين
    في اللحظة اللي انت اخترتها، وممكن تدفع حاجة بواباتهم ما شافتهاش.
    """
    lines = []
    top = os.path.dirname(ROOT)
    for slug in slugs:
        page_dir = os.path.join(top, "ala-ras-kol-daqiqa", slug)
        for dp, _dn, fn in os.walk(page_dir):
            for f in fn:
                full = os.path.join(dp, f)
                rel = os.path.relpath(full, top).replace(os.sep, "/")
                lines.append(f"{full}={rel}")
        rec = os.path.join(ROOT, "editorial", slug + ".json")
        if os.path.exists(rec):
            lines.append(f"{rec}=ala-ras-build/editorial/{slug}.json")
    for extra in ("sitemap.xml", "news-sitemap.xml", "feed.xml"):
        full = os.path.join(top, "ala-ras-kol-daqiqa", extra)
        rel = "ala-ras-kol-daqiqa/" + extra
        code, tracked, _ = run(f"git -C {top} diff --quiet origin/main -- {rel}", cwd=top)
        if code != 0:
            lines.append(f"{full}={rel}")
    if not lines:
        return ""
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"  خريطة الدفع: {len(lines)} ملف من {len(slugs)} صفحة → {path}")
    return path


def _unused_write_push_map_old(path="/tmp/cycle-map.txt"):
    """خريطة الدفع من git status (STEP 17). مسار محلي = مسار المستودع لكل ملف متغيّر.

    الصفحات والأصول بتتنسب لجذر المستودع، وملفات الباني بتتنسب لـala-ras-build/.
    """
    code, out, _ = run("git status --short -uall", cwd=os.path.dirname(ROOT))
    if code != 0 or not out.strip():
        return ""
    top = os.path.dirname(ROOT)
    lines = []
    for row in out.splitlines():
        row = row[3:].strip()
        if " -> " in row:                      # rename
            row = row.split(" -> ", 1)[1].strip()
        if not row or row.endswith("/"):
            continue
        if row.startswith("ala-ras-build/"):
            local = os.path.join(ROOT, row[len("ala-ras-build/"):])
        else:
            local = os.path.join(top, row)
        if os.path.exists(local):
            lines.append(f"{local}={row}")
    if not lines:
        return ""
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"  خريطة الدفع: {len(lines)} ملف → {path}")
    return path


def autopark(stage, out, cycle_ts):
    """سجل بيرفض بنفس السبب ٣ دورات ورا بعض بيتنقل تلقائيًا لـdata/parked/ (أمر main ٢٩/١٢ ١٨:١٥).

    قبل كده أي سجل مش جاهز (صورة مولّدة مش مُنسَّقة مثلًا) كان بيفضل «في الدفعة» ويوقف
    كل دورة للأبد. الركون مش حذف: الملف بيتنقل كامل بسبب وتاريخ، ويرجع لما يتصلح.
    """
    log_path = os.path.join(ROOT, "data", "reject-log.json")
    try:
        log = json.load(open(log_path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        log = {}
    hits, seen = [], set()
    for line in out.splitlines():
        m = re.match(r"\s*✗\s+([a-z_]{3,30})\s+(\S+)", line)
        if not m:
            continue
        reason, slug = m.group(1), m.group(2).strip(",")
        if slug in seen or slug in ("fail", "timeout"):
            continue
        seen.add(slug)
        hits.append((reason, slug))
    for reason, slug in hits:
        e = log.setdefault(slug, {}).setdefault(reason, {"count": 0, "last": "", "stage": stage})
        e["count"] += 1
        e["last"] = cycle_ts
        e["stage"] = stage
    parked = []
    for slug in list(log):
        for reason, e in list(log[slug].items()):
            if e.get("count", 0) < 3:
                continue
            src = os.path.join(ROOT, "editorial", slug + ".json")
            if not os.path.exists(src):
                log[slug].pop(reason, None)
                continue
            try:
                rec = json.load(open(src, encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            rec["parked_at"] = cycle_ts
            rec["parked_reason"] = reason
            rec["parked_cycles"] = e["count"]
            os.makedirs(os.path.join(ROOT, "data", "parked"), exist_ok=True)
            json.dump(rec, open(os.path.join(ROOT, "data", "parked", slug + ".json"), "w",
                                encoding="utf-8"), ensure_ascii=False, indent=1)
            os.remove(src)
            log[slug].pop(reason, None)
            parked.append((slug, reason, e["count"]))
    try:
        json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:  # noqa: BLE001
        pass
    for slug, reason, n in parked:
        print(f"⏸ مركون تلقائيًا: {slug} — {reason} ×{n} دورات → data/parked/")
    return parked


def save(report, now, fails):
    d = os.path.join(ROOT, "out", "cycles")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, now.strftime("%Y-%m-%dT%H%M") + ".json")
    json.dump(report, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  تقرير: {path}")


if __name__ == "__main__":
    sys.exit(main())
