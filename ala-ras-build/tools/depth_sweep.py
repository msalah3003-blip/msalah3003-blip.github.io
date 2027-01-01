#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""depth_sweep.py — يمسح كل السجلات المنشورة كل دورة ويسمّي اللي متنها تحت الأرضية.

ليه البوابة اللي في `gate_depth.py` مش كفاية: هي بتحمي السجل الجديد وقت الكتابة بس.
السجل اللي اتكتب فوق الأرضية وبعدين **اتعدّل** بينزل متنًا وهو منشور ومخدوم ومفهرس،
ومحدش بيشوفه: `trend-إيران-...` كان ١٠٢٩ وقت النشر وبقى ٩٥٨، و`giza-zoo-orman-tourism-plan`
كان ١٣٢٥ وبقى ٦٨٨ (كوميت fc7379638a، ١/١ ٠٤:٠٧Z). الاتنين كانوا لايف.

فالرصد هنا شغّال بالعكس: مش «امنع التعديل»، لكن «امسح كل السجلات كل دورة وسمّي اللي
تحت الأرضية + الكوميت اللي قصّه». بيكتب النتيجة في `data/status.json` جوه `depth`،
زي `below_floor` بالظبط، ومعاها المسار والطول والكوميت.

    python3 tools/depth_sweep.py            # يمسح ويكتب النتيجة (بيخرج ٠ دايماً)
    python3 tools/depth_sweep.py --list     # يطبع كل السجلات وطولها
    python3 tools/depth_sweep.py --check    # يخرج ١ لو فيه سجل تحت الأرضية (للاستخدام كبوابة)

ده **رصد مش بوابة**: البوابة بتوقف الدورة، والرصد بيبلّغ. عشان كده الخروج ٠
إلا لو `--check` اتطلب صراحةً.
"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # ala-ras-build/
REPO = os.path.dirname(ROOT)          # جذر الريبو (اللي فيه .git)
FLOOR = 1000


def floor():
    """الأرضية من المصدر الواحد: DEPTH_FLOOR في gen.py. لو مش مقروء، ١٠٠٠ والبلاغ بيقول كده."""
    try:
        with open(os.path.join(ROOT, "gen.py"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("DEPTH_FLOOR"):
                    return int(line.split("=", 1)[1].split("#")[0].strip()), True
    except Exception:  # noqa: BLE001
        pass
    return FLOOR, False


def body_chars(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    return sum(len(p or "") for p in (ar.get("body") or []))


def git(*args, cwd=REPO, timeout=25):
    """git بلا شبكة وبلا قشرة. بيرجع None لو git مش موجود أو الأمر فشل — مش صفر."""
    try:
        p = subprocess.run(("git",) + args, cwd=cwd, capture_output=True,
                           text=True, timeout=timeout)
        if p.returncode != 0:
            return None
        return p.stdout
    except Exception:  # noqa: BLE001
        return None


def shorten_commit(relpath, floor_n, cwd=REPO):
    """أحدث كوميت قصّر المتن تحت الأرضية، بالطول قبله وبعده.

    بيقرا الملف في كل كوميت لمسه (الأحدث للأقدم) ويدوّر على أول انتقال
    من ≥ الأرضية لـ < الأرضية. لو مفيش تاريخ (نسخة بلا .git)، بيرجع
    `{"measured": False}` — مش صفر ومش تخمين.
    """
    log = git("log", "--format=%H%x09%aI%x09%an%x09%s", "-n", "80", "--", relpath, cwd=cwd)
    if log is None:
        return {"measured": False, "why": "git log مش متاح (نسخة بلا .git أو تاريخ مقصوص)"}
    commits = [l.split("\t") for l in log.splitlines() if l.count("\t") >= 3]
    if not commits:
        return {"measured": False, "why": "مفيش تاريخ للملف ده"}
    prev = None            # (sha, at, author, subject, body_chars) للكوميت الأحدث
    for sha, at, author, subject in commits:          # الأحدث → الأقدم
        blob = git("show", "%s:%s" % (sha, relpath), cwd=cwd)
        if blob is None:
            continue
        try:
            n = body_chars(json.loads(blob))
        except Exception:  # noqa: BLE001
            continue
        # الاتجاه: الأحدث (prev) تحت الأرضية والأقدم (n) فوقها → prev هو اللي قصّر.
        # ١/١ ٠٨:٠٥: الشرط الأول كان معكوس (n < floor <= prev) وكان بيرجع
        # «مفيش انتقال» على تاريخ فيه انتقال واضح — الاختبار على 1325→688→700 لقطه.
        if prev is not None and prev[4] < floor_n <= n:
            return {"measured": True, "commit": prev[0][:10], "at": prev[1],
                    "author": prev[2], "subject": prev[3].strip()[:120],
                    "before": n, "after": prev[4]}
        prev = (sha, at, author, subject, n)
    return {"measured": False, "why": "مفيش انتقال تحت الأرضية في آخر %d كوميت لمسوا الملف"
            % len(commits)}


SITE = os.path.join(REPO, "ala-ras-kol-daqiqa")


def is_live(slug):
    """السجل المنشور = اللي ليه صفحة على القرص. نفس تعريف gen.py (`live=live_slugs`).

    من غير الفلتر ده بيطلع سجلين وهميين: `roundup-2026-12-23` (kind=example-roundup،
    الباني بيستثنيه) و`trend-poultry-prices` (صيغة قديمة بلا langs ومفيش لها صفحة).
    الرقم لازم يطابق `depth.below_floor` في gen.py، وإلا بنخترع إنذار.
    """
    return os.path.isfile(os.path.join(SITE, slug, "index.html"))


def scan(with_history=True):
    floor_n, floor_from_gen = floor()
    rows, broken, not_live = [], [], []
    live_known = os.path.isdir(SITE)
    paths = sorted(glob.glob(os.path.join(ROOT, "editorial", "*.json")))
    for p in paths:
        try:
            rec = json.load(open(p, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            broken.append({"path": os.path.relpath(p, REPO), "error": str(e)[:120]})
            continue
        # ملف واحد ممكن يشيل قايمة سجلات (editorial/_legacy-*.json) — نفس قاعدة gen.py
        recs = rec if isinstance(rec, list) else [rec]
        for one in recs:
            if not isinstance(one, dict):
                continue
            if str(one.get("kind") or "").startswith(("example", "hub")):
                continue
            slug = one.get("slug") or os.path.basename(p)[:-5]
            row = {"slug": slug, "path": os.path.relpath(p, REPO),
                   "body_chars": body_chars(one),
                   "published_at": one.get("published_at") or one.get("published") or ""}
            if live_known and not is_live(slug):
                row["why_not_live"] = "مفيش صفحة على القرص (أو صيغة قديمة بلا langs)"
                not_live.append(row)
                continue
            rows.append(row)
    under = [r for r in rows if r["body_chars"] < floor_n]
    under.sort(key=lambda r: r["body_chars"])
    if with_history:
        for r in under:
            r["shortened_by"] = shorten_commit(r["path"], floor_n)
    return floor_n, floor_from_gen, rows, under, broken, not_live, live_known


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-history", action="store_true",
                    help="من غير git log (أسرع، وبيسيب الكوميت not measured)")
    a = ap.parse_args()

    (floor_n, floor_from_gen, rows, under, broken,
     not_live, live_known) = scan(with_history=not a.no_history)
    print("عمق المنشور: %d سجل حيّ · الأرضية %d%s" % (
        len(rows), floor_n, "" if floor_from_gen else " (افتراضي — DEPTH_FLOOR مش مقروء من gen.py)"))
    if not live_known:
        print("⚠ مجلد الصفحات مش موجود — فلتر «حيّ» اتصفّح كله (الرقم ممكن يكون أكبر من gen.py)")
    if not_live:
        print("· %d سجل مش حيّ (اتخطّى، ومسجّل برضه): %s" % (
            len(not_live), ", ".join("%s=%d" % (r["slug"], r["body_chars"]) for r in not_live[:6])))
    if broken:
        print("⚠ سجلات مش مقروءة: %d — أول واحد: %s" % (len(broken), broken[0]["path"]))
    if a.list:
        for r in sorted(rows, key=lambda r: r["body_chars"]):
            print("  %5d  %s" % (r["body_chars"], r["slug"]))
    if not under:
        print("✓ مفيش سجل منشور تحت الأرضية")
    else:
        print("✗ %d سجل منشور تحت الأرضية:" % len(under))
        for r in under:
            s = r.get("shortened_by") or {}
            if s.get("measured"):
                why = "قصّه %s (%s · %s · %s→%s)" % (
                    s["commit"], s.get("at", "")[:19], s.get("author", ""),
                    s.get("before"), s.get("after"))
            else:
                why = "الكوميت: not measured — %s" % s.get("why", "بلا سبب مكتوب")
            print("  %5d  %s\n         %s\n         %s" % (
                r["body_chars"], r["slug"], r["path"], why))

    # النتيجة في status.json جوه depth — نفس مكان below_floor، عشان الرقم والاسم يقعدوا مع بعض.
    st_path = os.path.join(ROOT, "data", "status.json")
    payload = {
        "measured_at": None,
        "floor": floor_n,
        "records": len(rows),
        "count": len(under),
        "records_below": [{"slug": r["slug"], "path": r["path"], "body_chars": r["body_chars"],
                           "published_at": r["published_at"],
                           "shortened_by": r.get("shortened_by") or {"measured": False}} for r in under],
        "unreadable": broken,
        "not_live": not_live,
    }
    try:
        import datetime
        payload["measured_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        pass
    try:
        os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
        with open(os.path.join(ROOT, "data", "depth-sweep.json"), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        st = {}
        if os.path.exists(st_path):
            try:
                st = json.load(open(st_path, encoding="utf-8"))
            except Exception:  # noqa: BLE001
                st = {}
        if not isinstance(st, dict):
            st = {}
        st.setdefault("depth", {})
        if isinstance(st["depth"], dict):
            st["depth"]["below_depth_floor"] = payload["records_below"]
            st["depth"]["below_depth_floor_measured_at"] = payload["measured_at"]
            st["depth"]["below_depth_floor_definition"] = (
                "سجلات editorial/*.json اللي مجموع حروف langs.ar.body أقل من الأرضية وقت "
                "المسح — مش الصفحات المخدومة. المسح بيمشي كل دورة من tools/depth_sweep.py.")
            with open(st_path, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False, indent=1)
            print("  كتب: data/status.json → depth.below_depth_floor (%d)" % len(under))
        else:
            print("  ⚠ depth في status.json مش كائن — status.json ما اتلمسش")
        print("  كتب: data/depth-sweep.json")
    except Exception as e:  # noqa: BLE001
        print("  ⚠ فشل الكتابة: %s" % str(e)[:140])
    if a.check and under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
