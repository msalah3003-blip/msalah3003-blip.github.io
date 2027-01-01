#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tts_article.py — صوت المقال: mp3 من نص السجل، والملف بيتحط في audio/<slug>.mp3.

main، ٢٨/١٢ ١٠:٣٥: خط TTS في البايبلاين، صوت عربي مصري، والمشغّل بيركّبه الباني
لما الملف يكون موجود (render_new.py). القاعدة الحاكمة: **الصوت ما يوقفش النشر**.
كل فشل هنا بيخرج بكود 0 وبيكتب سطر في اللوج — الدورة بتكمّل من غيره.

main، ٢٨/١٢ ١١:٤٠: وضع --queue بدل الاعتماد على السلاجات اللي جاية من git diff.
السبب: رن اتلغى (والـworkflow بيلغي رناته بنفسه لو دفعنا مرتين ورا بعض) = الكوميت
بتاعه مالوش وجود، فالمقال اللي فيه كان بيضيع من الأوديو للأبد. وضع --queue بياخد
أقدم N سجل مفيهوش صوت، فالمقال الجديد بياخد صوته في نفس الدورة، والرنات الملغية
مش بتضيّع حاجة، والباكفيل بيحصل لوحده N كل دورة من غير باس منفصل.

main، ٢٨/١٢ ١١:٤٥: تلات محركات، والتبديل بينهم بكلمة، والتطبيع/الـlimiter في كل
الحالات مهما كان المحرك:
    edge  — edge-tts، مصري (سلمى/شاكر)، أسرع إيقاع، بس خدمة سحابية وقعت فعلًا.
    gtts  — MSA محايد، آمن المستوى، endpoint جوجل برضه (نفس فئة الخطر).
    piper — offline بالكامل، موديل `ar_JO-kareem-medium`، لهجة أردنية.
`--engine auto` بيجرب بالترتيب اللي في ENGINE_ORDER وبيقف عند أول واحد ينجح.

    python3 tools/tts_article.py --slug <slug> [--engine gtts] [--force]
    python3 tools/tts_article.py --queue 3            # الدورة العادية: أحدث ٣ من غير صوت
    python3 tools/tts_article.py --queue 20 --order oldest   # باكفيل يدوي: الأقدم الأول
    python3 tools/tts_article.py --queue 3 --dry-run  # يقول هيعمل إيه من غير ما يعمله

مهلة لكل جزء (20 ثانية) وسقف 90 ثانية للسجل: الخدمة أحيانًا بتفتح الاتصال وما بتبعتش
حاجة وما بتقفلوش، فالمحاولة كانت بتعلّق لآخر عمر الرن (رن 52265442240 قعد ١٨ دقيقة
في الخطوة). المهلة بتحوّل التعليق لفشل عادي، والسقف بيمنع سجل واحد ياكل الرن.
"""
import argparse
import asyncio
import datetime as dt
import glob
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # ala-ras-build
SITE = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa")
AUDIO = os.path.join(SITE, "audio")
EDITORIAL = os.path.join(ROOT, "editorial")
LOG = os.path.join(ROOT, "data", "tts-log.jsonl")
VOICE = "ar-EG-ShakirNeural"
CHUNK_TIMEOUT = 20          # ثانية لكل جزء
MAX_FAILS = 3               # بعد كده السجل بيتخطى لحد ما --retry-failed
RECORD_BUDGET = 90          # ثانية لكل سجل — السجل ما ياكلكش الرن
PERMANENT = ("text_too_short",)

# ترتيب --engine auto، بقرار main ٢٨/١٢ ١١:٤٦: gTTS أساسي (MSA محايد على جمهور
# مصري)، piper احتياطي offline، edge لو رجع يبقى الأساسي (مصري وأسرع إيقاع).
ENGINE_ORDER = ("gtts", "piper", "edge")
ENGINES = ("edge", "gtts", "piper")
PIPER_MODEL_DEFAULT = os.environ.get(
    "PIPER_MODEL", "/opt/piper/ar_JO-kareem-medium.onnx")
PIPER_LENGTH_SCALE = "0.9"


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


def _log_state():
    """آخر حالة لكل سلاج: عدد مرات الفشل، والسلاجات اللي نصها أقصر من إنه يتقري."""
    fails, permanent, done = {}, set(), set()
    if not os.path.exists(LOG):
        return fails, permanent, done
    try:
        with open(LOG, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                slug, status = row.get("slug"), row.get("status")
                if not slug:
                    continue
                if status in ("ok", "attached"):
                    done.add(slug)
                    fails.pop(slug, None)
                elif status in PERMANENT:
                    permanent.add(slug)
                elif status in ("failed", "too_small"):
                    fails[slug] = fails.get(slug, 0) + 1
    except OSError:
        pass
    return fails, permanent, done


def _record_date(rec):
    """(ترتيب، تاريخ) — اللي مالوش تاريخ يروح آخر الطابور."""
    pa = rec.get("published_at") or ""
    return (0, pa) if pa else (1, "")

def _age_hours(rec):
    """عمر السجل بالساعات من published_at، أو None لو مالوش تاريخ مفهوم."""
    pa = rec.get("published_at") or ""
    try:
        when = dt.datetime.fromisoformat(pa)
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return (dt.datetime.now(dt.timezone.utc) - when).total_seconds() / 3600.0


def queue_candidates(n, retry_failed=False, include_done=False, order="newest"):
    """أحدث N سجل مفيهوش صوت (الافتراضي)، أو الأقدم بـorder="oldest" للباكفيل.

    main، ٢٨/١٢ ١٢:٢٣: الترتيب اتعكس. الأقدم-أول كان بيأجل صوت المقال الجديد ورا ١٤٦
    سجل قديم (٤٨ ساعة)، وده غلط: اللي نزل النهاردة لازم ياخد صوته في نفس الدورة.
    """
    fails, permanent, done = _log_state()
    rows = []
    for path in glob.glob(os.path.join(EDITORIAL, "*.json")):
        slug = os.path.basename(path)[:-5]
        if slug.startswith("_"):
            continue
        # main، ٢٨/١٢ ٢٢:٢٦: صوت لسجل مالوش صفحة = ملف مالوش مكان. الأوديو بيتولد قبل
        # البناء (خطوة ٩٦ قبل ١٤٢)، فسجل جديد لسه من غير مجلد صفحة وده طبيعي — بنستنى
        # ١٢ ساعة قبل ما نعتبر السجل مش مقال.
        if not os.path.isdir(os.path.join(SITE, slug)):
            age = _age_hours(rec)
            if age is None or age > 12:
                continue
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        if rec.get("audio") and not include_done:
            continue
        if slug in permanent:
            continue
        if not retry_failed and fails.get(slug, 0) >= MAX_FAILS:
            continue
        if len(article_text(rec)) < 200:
            continue
        rows.append((_record_date(rec), slug, rec))
    # ترتيبين مستقرين: الأول بالتاريخ (الجديد الأول، ومالوش تاريخ يروح آخر)،
    # والتاني بيثبّت اللي مالوش تاريخ في الآخر من غير ما يلخبط تواريخ الباقي.
    rows.sort(key=lambda r: r[0][1], reverse=(order == "newest"))
    rows.sort(key=lambda r: 1 if not r[0][1] else 0)
    return [(slug, rec) for _, slug, rec in rows[:n]]


# ---------------------------------------------------------------- المحركات

async def _edge_save(text, voice, rate, path):
    await asyncio.wait_for(
        edge_tts.Communicate(text, voice, rate=rate).save(path),
        timeout=CHUNK_TIMEOUT,
    )


def _synth_edge(text, voice, rate, raw_out, t0):
    """edge-tts على أجزاء: الخدمة بتقطع النصوص الطويلة (close code 1000)."""
    chunks = _chunks(text)
    parts = []
    try:
        for i, ch in enumerate(chunks):
            tmp = raw_out + ".part%d" % i
            last = None
            for _attempt in range(2):
                if time.time() - t0 > RECORD_BUDGET:
                    raise RuntimeError("record budget %ds exceeded" % RECORD_BUDGET)
                try:
                    asyncio.run(_edge_save(ch, voice, rate, tmp))
                    if os.path.exists(tmp) and os.path.getsize(tmp) >= 3000:
                        last = None
                        break
                    last = RuntimeError("chunk %d came back empty" % i)
                except Exception as e:  # noqa: BLE001
                    last = e
                time.sleep(1.5)
            if last is not None:
                raise last
            parts.append(tmp)
        with open(raw_out, "wb") as w:
            for tmp in parts:
                with open(tmp, "rb") as r:
                    w.write(r.read())
    finally:
        for tmp in parts:
            try:
                os.remove(tmp)
            except OSError:
                pass


GTTS_TIMEOUT = 30           # ثانية للسجل الواحد


def _synth_gtts(text, voice, rate, raw_out, t0):
    """gTTS في ثريد بمهلة — بينده requests من غير مهلة، والتعليق بياكل الرن."""
    import threading
    from gtts import gTTS
    box = {}

    def run():
        try:
            gTTS(text, lang="ar", slow=False).save(raw_out)
        except Exception as e:  # noqa: BLE001
            box["err"] = e

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(GTTS_TIMEOUT)
    if th.is_alive():
        raise RuntimeError("gtts timeout after %ds" % GTTS_TIMEOUT)
    if box.get("err"):
        raise box["err"]


def _piper_bin():
    return (os.environ.get("PIPER_BIN")
            or shutil.which("piper")
            or os.path.expanduser("~/.local/bin/piper"))


def _synth_piper(text, voice, rate, raw_out, t0):
    model = PIPER_MODEL_DEFAULT
    if not os.path.exists(model):
        raise RuntimeError("piper model not found at %s" % model)
    exe = _piper_bin()
    if not exe or not os.path.exists(exe):
        raise RuntimeError("piper binary not found")
    wav = raw_out + ".wav"
    try:
        subprocess.run(
            [exe, "-m", model, "-f", wav, "--length-scale", PIPER_LENGTH_SCALE],
            input=text.encode("utf-8"), check=True, timeout=RECORD_BUDGET,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        shutil.move(wav, raw_out)
    finally:
        if os.path.exists(wav):
            try:
                os.remove(wav)
            except OSError:
                pass


SYNTH = {"edge": _synth_edge, "gtts": _synth_gtts, "piper": _synth_piper}


def _looks_mp3(path):
    """mp3 حقيقي ولا لأ — من الهيدر، مش من الامتداد."""
    try:
        head = open(path, "rb").read(3)
    except OSError:
        return False
    if head[:3] == b"ID3":
        return True
    return len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0


def _normalize(raw, out):
    """التطبيع والـlimiter — لكل محرك، مش مربوط بواحد. بيرجّع (التسمية، المسار النهائي).

    piper بيطلع الذروة عند 0.0dB (بيلمس الحد)، وgTTS عند ‎-2.2dB. loudnorm بيوحّد
    المستوى على ‎-16 LUFS وبينزّل الذروة لـ‎-1.5dB، فالصوت ما بيتقطّعش.
    لو ffmpeg مش موجود، بناخد الملف زي ما هو ونسجّل ده — الصوت أهم من التطبيع.
    بس مش بنسمّي WAV باسم mp3: piper بيطلع PCM، والملف بيتحفظ `.wav` واسمه في
    السجل بيتغيّر معاه، لأن مشغل iOS بيرفض mp3 مش mp3.
    """
    ff = shutil.which("ffmpeg")
    if not ff:
        if _looks_mp3(raw):
            shutil.move(raw, out)
            return "no_ffmpeg", out
        wav_out = os.path.splitext(out)[0] + ".wav"
        shutil.move(raw, wav_out)
        return "no_ffmpeg_wav", wav_out
    r = subprocess.run(
        [ff, "-y", "-v", "error", "-i", raw,
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-ac", "1", "-ar", "44100", "-b:a", "96k", out],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120,
    )
    try:
        os.remove(raw)
    except OSError:
        pass
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("ffmpeg normalize failed: %s" % r.stderr.decode()[:120])
    return "ok", out


def duration_of(path):
    """مدة الملف بالثواني — mutagen، وإلا ffprobe، وإلا صفر (صفر = نخزّن فاضي، مش رقم مخترع)."""
    try:
        from mutagen.mp3 import MP3
        return float(MP3(path).info.length)
    except Exception:
        pass
    ff = shutil.which("ffprobe")
    if ff:
        try:
            r = subprocess.run([ff, "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=nw=1:nk=1", path],
                               capture_output=True, timeout=30)
            return float((r.stdout or b"0").decode().strip() or 0)
        except Exception:
            pass
    return 0.0


def _existing_audio(slug):
    """الملف الصوتي الموجود للسجل، بأي امتداد سليم (mp3 أو wav)."""
    for ext in (".mp3", ".wav"):
        cand = os.path.join(AUDIO, slug + ext)
        if os.path.exists(cand) and os.path.getsize(cand) >= 20000:
            return cand
    return None


def _page_body_text(slug):
    """نص المتن من الصفحة المرسومة نفسها.

    قرار main (31/12 14:31): الصوت يتولّد من الصفحة اللي بتتنشر، مش من سجل التحرير —
    السجل اسمه ممكن يختلف عن اسم الصفحة (أو يبقى جوه حزمة قديمة)، والصفحة هي الحقيقة.
    المتن بس: مش العنوان ولا بلوك المصادر ولا «ذات صلة» ولا الفوتر.
    """
    import re as _re
    import html as html_module
    p = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa", slug, "index.html")
    if not os.path.isfile(p):
        return ""
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            h = f.read()
    except OSError:
        return ""
    # نهاية المتن: بلوك المصادر أو نهاية المقال — مش أول <aside> جوه المتن (إعلان/اقتباس
    # مسحوب كان بيقطع النص عند ٤٠٠ حرف).
    m = _re.search(r'(?s)<div class="prose">(.*?)(?:<div class="srcs"|<section class="sources"|</article>)', h)
    if not m:
        return ""
    box = m.group(1)
    # بلوكات مش متن: أرقام، اقتباس مسحوب، صور
    box = _re.sub(r"(?is)<(script|style|figure|aside)\b.*?</\1>", " ", box)
    box = _re.sub(r'(?is)<div class="(pull|figures|context|adslot|ala-listen|sharebar)\b.*?</div>', " ", box)
    box = _re.sub(r"(?is)</p>", "\n", box)
    box = _re.sub(r"(?s)<[^>]+>", " ", box)
    box = html_module.unescape(box)
    lines = [" ".join(l.split()) for l in box.split("\n")]
    return "\n".join(l for l in lines if len(l) > 40)


def voice_one(slug, engine, voice, rate, force=False):
    """يولّد صوت سجل واحد (أو يربط ملف موجود). بيرجّع حالة نصية، وما بيرفعش استثناء."""
    path = os.path.join(EDITORIAL, slug + ".json")
    out = os.path.join(AUDIO, slug + ".mp3")
    if not os.path.exists(path):
        # 2026-12-31 14:29 (main): اسم السجل مش دايمًا اسم الصفحة — صفحة زي
        # `uk-fca-ai-agents-bank-passwords` سجلها `uk-fca-ai-agents.json` (الاسم اتطوّل بعد
        # الكتابة). السكربت كان بيرجع no_record بهدوء والصفحة تنشر بمشغّل مخفي. بنوّر على
        # السجل بأطول بادئة مطابقة، ولو فيه أكتر من واحد بنرفض بدل ما نخمّن.
        _cands = []
        try:
            for _f in os.listdir(EDITORIAL):
                if not _f.endswith(".json") or _f.startswith("_"):
                    continue
                _s = _f[:-len(".json")]
                # الاتنين ممكن يكونوا أطول: الصفحة أطول من السجل، أو السجل أطول من الصفحة
                # (زي `yemen-fourth-...-shukri-killed-aa150dfc.json`).
                if _s == slug or slug.startswith(_s + "-") or _s.startswith(slug + "-"):
                    _cands.append((len(_s), os.path.join(EDITORIAL, _f)))
        except OSError:
            _cands = []
        _cands.sort(reverse=True)
        if not _cands:
            # مفيش سجل مطابق → المتن من الصفحة المرسومة (قرار main 14:31).
            _txt = _page_body_text(slug)
            if len(_txt) < 400:
                _log({"slug": slug, "status": "no_record", "page_text_chars": len(_txt)})
                return "no_record"
            _log({"slug": slug, "status": "record_from_page", "chars": len(_txt)})
            rec = {"slug": slug, "langs": {"ar": {"body": _txt.split("\n"), "title": ""}}}
            path = None
        if len(_cands) > 1 and _cands[0][0] == _cands[1][0]:
            _log({"slug": slug, "status": "record_ambiguous",
                  "candidates": [os.path.basename(c[1]) for c in _cands[:3]]})
            return "record_ambiguous"
        if _cands:
            path = _cands[0][1]
            _log({"slug": slug, "status": "record_by_prefix", "record": os.path.basename(path)})
    if path is not None:
        rec = json.load(open(path, encoding="utf-8"))
    # 2026-12-31 09:53 (main): المفتاح `audio` مش دليل إن الملف موجود. سجلات كتير عندها
    # المفتاح والـmp3 مش متولّد، فالسكربت كان بيرجع "exists" والقالب بيخفي المشغّل لأن
    # الملف مش على الديسك — 14 من 24 صفحة جديدة بلا مشغّل. الشرط بقى: المفتاح **و**
    # الملف موجود. لو المفتاح لوحده، بنولّد.
    if rec.get("audio") and _existing_audio(slug) and not force:
        return "exists"
    existing = _existing_audio(slug)
    if existing and not force:
        ext = os.path.splitext(existing)[1]
        rec["audio"] = {"src": "audio/%s%s" % (slug, ext),
                        "download": "%s%s" % (slug, ext)}
        if path is not None:
            json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        _log({"slug": slug, "status": "attached", "bytes": os.path.getsize(existing),
              "container": ext.lstrip(".")})
        return "attached"
    text = article_text(rec)
    if len(text) < 200:
        _log({"slug": slug, "status": "text_too_short", "chars": len(text)})
        return "text_too_short"

    order = ENGINE_ORDER if engine == "auto" else (engine,)
    os.makedirs(AUDIO, exist_ok=True)
    errors = []
    for name in order:
        raw = out + ".raw"
        t0 = time.time()
        try:
            SYNTH[name](text, voice, rate, raw, t0)
            if not os.path.exists(raw) or os.path.getsize(raw) < 5000:
                raise RuntimeError("%s came back empty" % name)
            norm, final = _normalize(raw, out)
            size = os.path.getsize(final)
            if size < 20000:
                raise RuntimeError("%s produced %d bytes" % (name, size))
            ext = os.path.splitext(final)[1] or ".mp3"
            _dur = duration_of(final)
            rec["audio"] = {"src": "audio/%s%s" % (slug, ext),
                            "download": "%s%s" % (slug, ext),
                            "duration": int(round(_dur or 0))}
            # مسار الصفحة (مفيش سجل) مالوش ملف نكتب فيه — الملف الصوتي نفسه هو الناتج.
            if path is not None:
                json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            _log({"slug": slug, "status": "ok", "engine": name, "bytes": size,
                  "chars": len(text), "voice": voice, "normalize": norm,
                  "container": ext.lstrip("."),
                  "secs": round(time.time() - t0, 1)})
            print("tts: %s%s · %d بايت · %d حرف · %s · %.1fث"
                  % (slug, ext, size, len(text), name, time.time() - t0))
            return "ok"
        except Exception as e:  # noqa: BLE001
            errors.append("%s: %s" % (name, (str(e) or type(e).__name__)[:120]))
            for f in (raw, out, os.path.splitext(out)[0] + ".wav"):
                try:
                    os.remove(f)
                except OSError:
                    pass
        finally:
            for f in glob.glob(out + ".raw*"):
                try:
                    os.remove(f)
                except OSError:
                    pass

    _log({"slug": slug, "status": "failed", "error": " | ".join(errors)[:400],
          "engines": list(order)})
    print("tts: %s فشل على كل المحركات (%s) — المقال ينشر من غير صوت"
          % (slug, errors[0] if errors else ""))
    return "failed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", default=None)
    ap.add_argument("--queue", type=int, default=0)
    ap.add_argument("--order", default="newest", choices=("newest", "oldest"))
    ap.add_argument("--engine", default="auto", choices=ENGINES + ("auto",))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--voice", default=VOICE)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--rate", default="+0%")
    a = ap.parse_args()

    if not a.slug and not a.queue:
        ap.error("محتاج --slug أو --queue N")

    if a.slug:
        voice_one(a.slug, a.engine, a.voice, a.rate, a.force)
        return 0

    picked = queue_candidates(a.queue, a.retry_failed, order=a.order)
    if not picked:
        print("tts: الطابور فاضي — كل السجلات ليها صوت")
        return 0
    if a.dry_run:
        for slug, rec in picked:
            has = bool(_existing_audio(slug))
            print("queue: %s · %s · %s" % (slug, rec.get("published_at") or "بلا تاريخ",
                                           "mp3 موجود — هيتلزق" if has else "هيتولّد"))
        print("queue: اختار %d سجل" % len(picked))
        return 0

    counts = {}
    for slug, _rec in picked:
        status = voice_one(slug, a.engine, a.voice, a.rate, a.force)
        counts[status] = counts.get(status, 0) + 1
    print("tts queue: " + " · ".join("%s=%d" % (k, v) for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
