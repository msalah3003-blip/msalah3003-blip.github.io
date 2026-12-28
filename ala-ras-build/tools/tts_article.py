#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tts_article.py — صوت المقال: mp3 من نص السجل، والملف بيتحط في audio/<slug>.mp3.

main، ٢٨/١٢ ١٠:٣٥: خط TTS في البايبلاين، صوت عربي مصري، والمشغّل بيركّبه الباني
لما الملف يكون موجود (render_new.py). القاعدة الحاكمة: **الصوت ما يوقفش النشر**.
كل فشل هنا بيخرج بكود 0 وبيكتب سطر في اللوج — الدورة بتكمّل من غيره.

    python3 tools/tts_article.py --slug <slug> [--voice ar-EG-ShakirNeural] [--force]

الصوت: ShakirNeural اتقاس على ١٢.١ حرف/ثانية مقابل ١٠.٣ لـ SalmaNeural على نفس
النص — أقرب لإيقاع نشرة إخبارية. الاتنين شغالين، والتغيير ثابت واحد.
"""
import argparse
import asyncio
import json
import time
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # ala-ras-build
SITE = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa")
AUDIO = os.path.join(SITE, "audio")
EDITORIAL = os.path.join(ROOT, "editorial")
LOG = os.path.join(ROOT, "data", "tts-log.jsonl")
VOICE = "ar-EG-ShakirNeural"


def _log(row):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def article_text(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    parts = [ar.get("title") or "", ar.get("dek") or ""]
    parts += [p for p in (ar.get("body") or []) if p]
    text = "\n".join(p.strip() for p in parts if p and p.strip())
    return text


def _chunks(text, limit=400):
    """يقسّم النص لفقرات تحت الحد اللي الخدمة بتقبله، وبيحافظ على ترتيب الفقرات."""
    out, cur = [], ""
    for para in [p.strip() for p in text.split("\n") if p.strip()]:
        while len(para) > limit:
            cut = para.rfind(" ", 0, limit)
            cut = cut if cut > 200 else limit
            if cur:
                out.append(cur)
                cur = ""
            out.append(para[:cut])
            para = para[cut:].strip()
        if cur and len(cur) + len(para) + 1 > limit:
            out.append(cur)
            cur = para
        else:
            cur = (cur + "\n" + para).strip() if cur else para
    if cur:
        out.append(cur)
    return out or [text]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--voice", default=VOICE)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--rate", default="+0%")
    a = ap.parse_args()

    path = os.path.join(EDITORIAL, a.slug + ".json")
    out = os.path.join(AUDIO, a.slug + ".mp3")
    if not os.path.exists(path):
        _log({"slug": a.slug, "status": "no_record"})
        print("tts: مفيش سجل للسلاج ده — مفيش صوت، والنشر ماشي")
        return 0
    if os.path.exists(out) and not a.force:
        print("tts: الملف موجود بالفعل — سيبته")
        return 0
    rec = json.load(open(path, encoding="utf-8"))
    text = article_text(rec)
    if len(text) < 200:
        _log({"slug": a.slug, "status": "text_too_short", "chars": len(text)})
        print("tts: نص أقصر من إنه يتقري — مفيش صوت")
        return 0
    try:
        import edge_tts
    except ImportError:
        _log({"slug": a.slug, "status": "no_edge_tts"})
        print("tts: edge-tts مش متاح هنا — المقال ينشر من غير صوت")
        return 0

    os.makedirs(AUDIO, exist_ok=True)
    # الخدمة بتقطع الاتصال على النصوص الطويلة (close code 1000)، فبنقسّم النص لفقرات
    # ونلزّق الـmp3 ورا بعضه — نفس الترميز، فالمشغّل بيقراه كملف واحد.
    chunks = _chunks(text)
    tmp_paths = []
    try:
        for i, ch in enumerate(chunks):
            tmp = out + ".part%d" % i
            # الخدمة بترفض النصوص الأطول بـclose code 1000، فبنجرب كل جزء تلات مرات
            # بفاصل قصير قبل ما نستسلم — والفشل هنا مش بيمنع النشر بأي حال.
            last = None
            for attempt in range(3):
                try:
                    asyncio.run(edge_tts.Communicate(ch, a.voice, rate=a.rate).save(tmp))
                    if os.path.exists(tmp) and os.path.getsize(tmp) >= 3000:
                        last = None
                        break
                    last = RuntimeError("chunk %d came back empty" % i)
                except Exception as e:  # noqa: BLE001
                    last = e
                time.sleep(1.5)
            if last is not None:
                raise last
            tmp_paths.append(tmp)
        with open(out, "wb") as w:
            for tmp in tmp_paths:
                with open(tmp, "rb") as r:
                    w.write(r.read())
    except Exception as e:  # noqa: BLE001
        for f in [out] + tmp_paths:
            try:
                os.remove(f)
            except OSError:
                pass
        _log({"slug": a.slug, "status": "failed", "error": str(e)[:200], "chunks": len(chunks)})
        print("tts: التوليد فشل (%s) — المقال ينشر من غير صوت" % str(e)[:80])
        return 0
    finally:
        for tmp in tmp_paths:
            try:
                os.remove(tmp)
            except OSError:
                pass

    size = os.path.getsize(out)
    if size < 20000:
        try:
            os.remove(out)
        except OSError:
            pass
        _log({"slug": a.slug, "status": "too_small", "bytes": size})
        print("tts: الملف صغير أوي (%d بايت) — اتشال" % size)
        return 0

    rec["audio"] = {"src": "audio/%s.mp3" % a.slug, "download": "%s.mp3" % a.slug}
    json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _log({"slug": a.slug, "status": "ok", "bytes": size, "chars": len(text), "voice": a.voice})
    print("tts: %s.mp3 · %d بايت · %d حرف · %s" % (a.slug, size, len(text), a.voice))
    return 0


if __name__ == "__main__":
    sys.exit(main())
