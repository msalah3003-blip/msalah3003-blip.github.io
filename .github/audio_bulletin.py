#!/usr/bin/env python3
"""Put the daily audio bulletin on the homepage: one player, its transcript, and a
reserved height so the player cannot shift the page.

Data lives in `ala-ras-build/data/bulletins.json` (newest first), so tomorrow's
bulletin is a data change, not a code change. The mp3 itself is committed under
`ala-ras-kol-daqiqa/audio/`. Bulletins older than seven days are removed from the
list and their files deleted.

Idempotent: anchors asserted, existing entry replaced not duplicated.
Run from the repository root:  python3 .github/audio_bulletin.py
"""
import json
import os
import re
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "ala-extra.css")
DATA = os.path.join(ROOT, "ala-ras-build", "data", "bulletins.json")
AUDIO = os.path.join(ROOT, "ala-ras-kol-daqiqa", "audio")

ENTRY = {
    "date": "2026-12-25",
    "file": "audio/ala-ras-bulletin-2026-12-25-v2-ba8a341b.mp3",
    "duration": "1:58",
    "title": "ملخص اليوم: مصر، كوريا، تسلا، ألتمان، اليابان، موسكو، ومانشستر يونايتد",
    "seconds": 118,
    "transcript": [
        "أهلاً بكم في ملخص «على رأس كل دقيقة» لهذا اليوم.",
        "نبدأ من مصر: خدمة «تيلدا» مع بنك القاهرة تتيح الدفع بهاتف أندرويد دون بطاقة ودون إنترنت. الخدمة بدأت في الحادي والعشرين من ديسمبر، وتحتاج هاتفاً متوافقاً وماكينة تدعم الدفع اللاتلامسي، ولم تعلن الشركتان الرسوم بعد.",
        "وفي كوريا الجنوبية، قالت هيئة الجمارك إن وصولاً مشبوهاً يُشتبه في استخدام الذكاء الاصطناعي فيه استهدف موقع الإقرارات الجمركية للمسافرين، وأن بيانات نحو ثمانمئة وستين ألف مسافر قد تكون تعرضت للكشف. الهيئة تقول «يُشتبه»، ولا تؤكد أن الهجوم كان بذكاء اصطناعي.",
        "وفي الولايات المتحدة، سلّمت تسلا أول سيارة «سايبر كاب» لعميل بسعر تسعة وعشرين ألفاً وتسعمائة وتسعين دولاراً، في أوستن يوم الثالث والعشرين من ديسمبر. التسليم جاء والوكالة الأميركية لسلامة الطرق تحقق في السيارة.",
        "وفي واشنطن أيضاً، نشر سام ألتمان خمسة مبادئ لجهاز فيدرالي يراقب شركات الذكاء الاصطناعي القليلة، بينها أن يكون الحد من قدرة النماذج نسبةً إلى قدرة الإنسان. والسناتور وارنر قال إن هذا لن يحدث.",
        "وفي اليابان، وافقت طوكيو على دفع عشرة مليارات ومئتين وخمسين مليون دولار على خمس سنوات لاستضافة القوات الأميركية، وهو نحو نصف ما طلبته واشنطن.",
        "وفي موسكو، أعلن الأمن الفيدرالي الروسي إحباط محاولة اغتيال ضابط رفيع المستوى بسيارة مفخخة، وثلاثة من المشتبه بهم من مواليد ألفين وثمانية.",
        "وننتقل إلى الشأن الرياضي: مانشستر يونايتد في قاع الدوري الإنكليزي باحدى عشرة نقطة من ست عشرة مباراة، وعلى نقطتين فقط من منطقة الأمان.",
        "التفاصيل ومصادر كل خبر على موقع «على رأس كل دقيقة».",
    ],
}

FUNC = '''def bulletin_block(prefix=''):
    """\u0645\u0644\u062e\u0635 \u0635\u0648\u062a\u064a \u0648\u0627\u062d\u062f \u0641\u064a \u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629: \u0645\u0634\u063a\u0651\u0644 + \u0627\u0644\u0646\u0635 \u0627\u0644\u0645\u0643\u062a\u0648\u0628. \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0645\u0646 data/bulletins.json.
    \u0627\u0644\u0627\u0631\u062a\u0641\u0627\u0639 \u0645\u062d\u062c\u0648\u0632 \u0641\u064a ala-extra.css \u0642\u0628\u0644 \u0627\u0644\u062a\u062d\u0645\u064a\u0644\u060c \u0641\u0627\u0644\u0645\u0634\u063a\u0651\u0644 \u0645\u0627\u064a\u062d\u0635\u0644\u0634 \u0628\u064a\u0647 \u0625\u0632\u0627\u062d\u0629 \u0644\u0645\u0627 \u064a\u0648\u0635\u0644."""
    rows = _audit_json("../data/bulletins.json") or []
    if not isinstance(rows, list) or not rows:
        return ''
    b = rows[0]
    if not b.get('file'):
        return ''
    paras = ''.join('<p>%s</p>' % esc(t) for t in (b.get('transcript') or []))
    return ('<section class="band tight bulletin"><div class="wrap"><div class="bcard">'
            '<div class="btop"><span class="bkick">\u0645\u0644\u062e\u0635 \u0635\u0648\u062a\u064a</span>'
            '<h2>%s</h2><span class="bmeta">%s \u00b7 %s</span></div>'
            '<audio controls preload="none" src="%s%s"></audio>'
            '<details class="btrans"><summary>\u0627\u0644\u0646\u0635 \u0627\u0644\u0645\u0643\u062a\u0648\u0628 \u0644\u0644\u0645\u0644\u062e\u0635</summary>%s</details>'
            '</div></div></section>') % (
        esc(b.get('title') or '\u0645\u0644\u062e\u0635 \u0627\u0644\u064a\u0648\u0645'),
        esc(b.get('date') or ''), esc(b.get('duration') or ''),
        prefix, attr(b['file']), paras)


'''

HOME_OLD = """    body = [cover(lead, prefix, site), coverlines(side, prefix)]"""
HOME_NEW = """    body = [bulletin_block(prefix), cover(lead, prefix, site), coverlines(side, prefix)]"""

CSS_BLOCK = """
/* الملخص الصوتي في الرئيسية: المشغّل بارتفاعه المحجوز، والنص مقفول تحته. */
.bulletin .bcard{border:1px solid var(--rule-2, #e6e1d6);background:var(--paper-2, #fdfbf6);
  padding:clamp(14px,1.8vw,20px) clamp(14px,2vw,22px);border-radius:3px}
.bulletin .btop{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:10px}
.bulletin .bkick{font-family:var(--ui);font-size:11px;font-weight:700;letter-spacing:.04em;
  color:var(--accent);border:1px solid currentColor;border-radius:2px;padding:2px 7px}
.bulletin h2{font-family:var(--display);font-size:clamp(15px,1.6vw,18px);margin:0;font-weight:700}
.bulletin .bmeta{margin-inline-start:auto;font-family:var(--ui);font-size:11.5px;color:var(--muted)}
.bulletin audio{display:block;width:100%;height:54px;max-width:100%}
.bulletin details.btrans{margin-top:8px;border-top:1px solid var(--rule-1, #f0ece2);padding-top:6px}
.bulletin details.btrans summary{font-family:var(--ui);font-size:12px;font-weight:700;color:var(--ink-2);
  cursor:pointer;list-style:none;min-height:44px;display:flex;align-items:center}
.bulletin details.btrans summary::-webkit-details-marker{display:none}
.bulletin details.btrans summary::after{content:"+";margin-inline-start:auto;color:var(--accent)}
.bulletin details.btrans[open] summary::after{content:"\\2212"}
.bulletin details.btrans p{font-family:var(--body);font-size:15.5px;line-height:1.85;color:var(--ink-2);margin:0 0 9px}
@media(max-width:560px){.bulletin .bmeta{margin-inline-start:0}}
"""


def main():
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    rows = []
    if os.path.exists(DATA):
        try:
            rows = json.load(open(DATA, encoding="utf-8")) or []
        except Exception:
            rows = []
    rows = [r for r in rows if r.get("date") != ENTRY["date"]]
    rows.append(ENTRY)
    rows.sort(key=lambda r: r.get("date") or "", reverse=True)

    # الأقدم من أسبوع بيتشال من القائمة، وملفه بيتمسح
    cutoff = time.time() - 7 * 86400
    keep = []
    for r in rows:
        try:
            ts = time.mktime(time.strptime(r["date"], "%Y-%m-%d"))
        except Exception:
            ts = time.time()
        if ts < cutoff:
            p = os.path.join(ROOT, "ala-ras-kol-daqiqa", r.get("file") or "")
            if r.get("file") and os.path.exists(p):
                os.remove(p)
                print("removed old bulletin:", r["date"])
            continue
        keep.append(r)
    rows = keep
    with open(DATA, "w", encoding="utf-8") as f:
        f.write(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    print("bulletins in the list:", len(rows))

    with open(RD, encoding="utf-8") as f:
        src = f.read()
    if "def bulletin_block(" not in src:
        anchor = "def home_page(site, stories):"
        if anchor not in src:
            sys.exit("::error::home_page anchor not found")
        src = src.replace(anchor, FUNC + anchor, 1)
        print("render_design.py: bulletin_block added")
    else:
        print("render_design.py: bulletin_block already present")
    if "body = [bulletin_block(prefix)," not in src:
        if HOME_OLD not in src:
            sys.exit("::error::home_page body anchor not found")
        src = src.replace(HOME_OLD, HOME_NEW, 1)
        print("render_design.py: bulletin wired into the homepage")
    else:
        print("render_design.py: homepage already wired")
    with open(RD, "w", encoding="utf-8") as f:
        f.write(src)

    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    if ".bulletin .bcard" in css:
        print("ala-extra.css: styles already present")
    else:
        with open(CSS, "a", encoding="utf-8") as f:
            f.write(CSS_BLOCK)
        print("ala-extra.css: styles appended")


if __name__ == "__main__":
    main()
