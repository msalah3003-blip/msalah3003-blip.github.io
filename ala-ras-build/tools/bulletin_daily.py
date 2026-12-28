#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bulletin_daily.py — «ملخص اليوم» الصوتي، يتولّد كل يوم من أخبار اليوم نفسه.

main، ٢٨/١٢ ١٢:٥٣: البلوك في الرئيسية كان بيعرض نشرة ٢٥/١٢ تحت عنوان «ملخص اليوم»،
والقارئ بيدوس play فيسمع الخميس. الإخفاء اتعمل في render_design (البلوك ما يظهرش لو
تاريخه مش النهاردة)، والأداة دي هي النص التاني: نشرة كل يوم.

    python3 tools/bulletin_daily.py [--limit 7] [--force] [--dry-run]

بياخد أخبار النهاردة (بتوقيت القاهرة) الأحدث أولًا، بيكتب سكربت قصير من عنوان كل خبر
وأول جملة منه، بيولّده بصوت السلسلة نفسها (gTTS ← piper ← edge من tts_article)،
بيطبّعه بـloudnorm، وبيكتب السطر في data/bulletins.json.

القاعدة الحاكمة زي الأوديو: **ما يوقفش النشر**. أي فشل = خروج 0 وسطر في اللوج.
لو النشرة بتاعة النهاردة موجودة بالفعل، الأداة ما بتعملش حاجة (--force بيجبرها).
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa")
AUDIO = os.path.join(SITE, "audio")
EDITORIAL = os.path.join(ROOT, "editorial")
BULLETINS = os.path.join(ROOT, "data", "bulletins.json")
LOG = os.path.join(ROOT, "data", "tts-log.jsonl")
CAIRO = dt.timezone(dt.timedelta(hours=2))

sys.path.insert(0, HERE)
import tts_article as T  # noqa: E402  نفس السلسلة واللوج والتطبيع


def _log(row):
    row.setdefault("kind", "bulletin")
    T._log(row)


def today_cairo():
    return dt.datetime.now(CAIRO).strftime("%Y-%m-%d")


def today_records(limit):
    """أخبار النهاردة اللي ليها متن، الأحدث أولًا."""
    out = []
    for path in glob.glob(os.path.join(EDITORIAL, "*.json")):
        slug = os.path.basename(path)[:-5]
        if slug.startswith("_") or slug.startswith("trend-"):
            continue
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        pa = str(rec.get("published_at") or "")
        if not pa.startswith(today_cairo()):
            continue
        if len(T.article_text(rec)) < 400:
            continue
        out.append((pa, slug, rec))
    out.sort(key=lambda r: r[0], reverse=True)
    return out[:limit]


def first_sentence(text, cap=220):
    for sep in ("।", "؟", "!", ".", "،"):
        i = text.find(sep)
        if 40 < i < cap:
            return text[:i + 1].strip()
    return text[:cap].strip()


def script_for(rows):
    lines = ["أهلاً بكم في ملخص «على رأس كل دقيقة» ليوم %s." % dt.datetime.now(CAIRO).strftime("%d/%m")]
    for _pa, _slug, rec in rows:
        ar = (rec.get("langs") or {}).get("ar") or {}
        title = (ar.get("title") or "").strip()
        body = [p for p in (ar.get("body") or []) if isinstance(p, str)]
        lead = first_sentence(body[0]) if body else (ar.get("dek") or "")
        lines.append("%s. %s" % (title, lead))
    lines.append("ده ملخص اليوم. التفاصيل الكاملة على الموقع، ونجدد كل ساعة.")
    return lines


def _short_title(t, cap=34):
    """قطع العنوان على آخر مسافة — القطع في نص الكلمة طلع «حسينة أُ» على المخدوم."""
    t = (t or "").strip()
    if len(t) <= cap:
        return t
    cut = t.rfind(" ", 0, cap)
    t = t[:cut if cut > 12 else cap].rstrip("،: -")
    # ما نسيبهاش معلّقة على حرف جر: «... أعلنها ترامب من» مش عنوان
    for tail in (" من", " في", " على", " إلى", " عن", " مع", " بعد", " قبل", " بين", " عند", " ضد"):
        if t.endswith(tail):
            t = t[:-len(tail)].rstrip("،: -")
    return t


def title_for(rows):
    return "ملخص اليوم: " + "، ".join(
        _short_title(((r[2].get("langs") or {}).get("ar") or {}).get("title", "")) for r in rows[:3])


def duration_of(path):
    """مدة الملف بالثواني، مقاسة مش مقدّرة.

    الترتيب: ffprobe، وبعده ffmpeg (اللي بنستخدمه في التطبيع أصلًا فمضمون وجوده)، وأخيرًا صفر = «مش عارف».
    الدرس (٢٨/١٢ ١٣:٢٣): نسخة قدّرت المدة من حجم الملف على أساس 96k CBR، والملف الحقيقي ~64k،
    فطلعت 2:48 لملف مدته 4:12. ونسخة قبلها قدّرتها من عدد الحروف فطلعت 3:11. القياس بس هو الصح.
    """
    ff = shutil.which("ffprobe")
    if ff:
        try:
            r = subprocess.run([ff, "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30)
            secs = int(float(r.stdout.strip()))
            if secs > 0:
                return secs
        except (ValueError, subprocess.SubprocessError):
            pass
    ffm = shutil.which("ffmpeg")
    if ffm:
        # الطريقة اللي بتشتغل على أي نسخة: المدة في سطر Duration وقت فتح الملف.
        # (المحاولة الأولى كانت بتقرا سطر time= من تقدم التحويل، وما طلعتش على الـrunner.)
        try:
            r = subprocess.run([ffm, "-nostdin", "-i", path], capture_output=True, text=True, timeout=90)
            hits = re.findall(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
            if hits:
                h, m, sec = hits[0]
                secs = int(int(h) * 3600 + int(m) * 60 + float(sec))
                if secs > 0:
                    return secs
        except subprocess.SubprocessError:
            pass
    # مفيش أدوات = مدة مش معروفة. ما بنخترعش رقماً: main بيكتب المدة فاضية بدل 0:00.
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=7)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--engine", default="auto", choices=T.ENGINES + ("auto",))
    a = ap.parse_args()

    day = today_cairo()
    out = os.path.join(AUDIO, "ala-ras-bulletin-%s.mp3" % day)
    try:
        rows = today_records(a.limit)
    except Exception as e:  # noqa: BLE001
        _log({"slug": "bulletin-" + day, "status": "failed", "error": ("select: " + str(e))[:200]})
        return 0
    if not rows:
        print("bulletin: مفيش أخبار النهاردة — مفيش نشرة")
        return 0
    lines = script_for(rows)
    text = "\n".join(lines)

    if os.path.exists(out) and not a.force:
        # النشرة موجودة: بنصلّح بياناتها بس (المدة والعنوان) من غير إعادة توليد.
        # ٢٨/١٢: السطر اتكتب بمدة مقدّرة 3:11 والملف 4:12، والعنوان اتقطع في نص كلمة.
        secs = duration_of(out)
        title = title_for(rows)
        try:
            prev = json.load(open(BULLETINS, encoding="utf-8"))
            if not isinstance(prev, list):
                prev = []
        except (OSError, ValueError):
            prev = []
        cur = next((e for e in prev if isinstance(e, dict) and e.get("date") == day), None)
        fresh = bool(cur) and cur.get("seconds") and secs and abs(cur["seconds"] - secs) <= max(3, secs * 0.05) \
            and (cur.get("title") or "") == title
        if fresh:
            print("bulletin: نشرة النهاردة موجودة وبياناتها صح (%d بايت · %d ثانية) — سيبتها"
                  % (os.path.getsize(out), secs))
            return 0
        mm, ss = divmod(secs or 0, 60)
        entry = {"date": day, "file": "audio/ala-ras-bulletin-%s.mp3" % day,
                 "duration": ("%d:%02d" % (mm, ss)) if secs else "", "title": title,
                 "seconds": secs, "transcript": lines}
        json.dump([entry] + [e for e in prev if not (isinstance(e, dict) and e.get("date") == day)],
                  open(BULLETINS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        _log({"slug": "bulletin-" + day, "status": "meta_fixed", "seconds": secs,
              "was": (cur or {}).get("seconds")})
        print("bulletin: صلّحت بيانات النشرة الموجودة — %d:%02d بدل %s (من غير إعادة توليد)"
              % (mm, ss, (cur or {}).get("duration")))
        return 0
    if a.dry_run:
        print("bulletin: %d خبر · %d حرف" % (len(rows), len(text)))
        for ln in lines:
            print("  -", ln[:110])
        return 0

    os.makedirs(AUDIO, exist_ok=True)
    raw = out + ".raw"
    order = T.ENGINE_ORDER if a.engine == "auto" else (a.engine,)
    errors = []
    for name in order:
        try:
            T.SYNTH[name](text, T.VOICE, "+0%", raw, __import__("time").time())
            if not os.path.exists(raw) or os.path.getsize(raw) < 20000:
                raise RuntimeError("%s came back empty" % name)
            T._normalize(raw, out)
            if os.path.getsize(out) < 40000:
                raise RuntimeError("bulletin too small (%d bytes)" % os.path.getsize(out))
            secs = duration_of(out)   # 0 = مش معروفة، بنكتبها صفر بدل رقم مخترع
            mm, ss = divmod(secs, 60)
            title = title_for(rows)
            entry = {"date": day, "file": "audio/ala-ras-bulletin-%s.mp3" % day,
                     "duration": ("%d:%02d" % (mm, ss)) if secs else "", "title": title,
                     "seconds": secs, "transcript": lines}
            try:
                rows_prev = json.load(open(BULLETINS, encoding="utf-8"))
                if not isinstance(rows_prev, list):
                    rows_prev = []
            except (OSError, ValueError):
                rows_prev = []
            rows_prev = [r for r in rows_prev if not (isinstance(r, dict) and r.get("date") == day)]
            json.dump([entry] + rows_prev, open(BULLETINS, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            _log({"slug": "bulletin-" + day, "status": "ok", "engine": name,
                  "bytes": os.path.getsize(out), "chars": len(text), "seconds": secs,
                  "stories": len(rows)})
            print("bulletin: %s.mp3 · %d بايت · %d:%02d · %d خبر · %s"
                  % (day, os.path.getsize(out), mm, ss, len(rows), name))
            return 0
        except Exception as e:  # noqa: BLE001
            errors.append("%s: %s" % (name, (str(e) or type(e).__name__)[:120]))
            for f in (raw, out):
                try:
                    os.remove(f)
                except OSError:
                    pass

    _log({"slug": "bulletin-" + day, "status": "failed", "error": " | ".join(errors)[:400],
          "engines": list(order)})
    print("bulletin: فشل على كل المحركات (%s) — مفيش نشرة النهاردة" % (errors[0] if errors else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
