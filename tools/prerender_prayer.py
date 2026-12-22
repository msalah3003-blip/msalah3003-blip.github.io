#!/usr/bin/env python3
"""Write today's times and this month's table into prayer-times/index.html.

The page computes everything in the browser, so a crawler that runs no JavaScript saw an
empty table and about 198 words. This writes the same markup the page's own script writes,
between markers, for the default city and the current month. The browser still recomputes
and replaces it on load, so the live view is unchanged.

The numbers come from tools/prayer_times.py, which is a port of this page's own method.

    python3 tools/prerender_prayer.py
    python3 tools/prerender_prayer.py --check
"""
import datetime
import html
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import prayer_times as pt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = ROOT / "prayer-times" / "index.html"
START = "<!-- prerender:start -->"
END = "<!-- prerender:end -->"
NAMES = [("fajr", "الفجر"), ("sunrise", "الشروق"), ("dhuhr", "الظهر"),
         ("asr", "العصر"), ("maghrib", "المغرب"), ("isha", "العشاء")]
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
HM = ["محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
      "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة"]
ANCHOR = {"y": 1448, "m": 7, "start": "2026-12-10"}  # 1 رجب 1448 حسب إعلان دار الإفتاء


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def hijri(day):
    """Only inside the anchored month, where the announcement is known. Outside it the page's
    own script fills the line with the Umm al-Qura conversion, and a static copy that guessed
    would be wrong for up to a day either side."""
    start = datetime.date.fromisoformat(ANCHOR["start"])
    diff = (day - start).days
    if 0 <= diff < 30:
        return "%d %s %d هـ" % (diff + 1, HM[ANCHOR["m"] - 1], ANCHOR["y"])
    return ""


def render(day):
    city = pt.find("القاهرة")
    t = pt.times(city["lat"], city["lon"], day.year, day.month, day.day)
    today = "".join('<div class="t"><b>%s</b><span>%s</span></div>' % (pt.hm(t[k]), esc(label))
                    for k, label in NAMES)
    imsak = "الإمساك: " + pt.hm(t["fajr"] - 10 / 60)
    h = hijri(day)
    hijri_txt = ("التاريخ الهجري: " + h) if h else ""

    def qibla(lat, lon):
        import math
        kl, ko = 21.4225, 39.8262
        b = math.atan2(math.sin((ko - lon) * pt.D),
                       math.cos(lat * pt.D) * math.tan(kl * pt.D) - math.sin(lat * pt.D) * math.cos((ko - lon) * pt.D)) / pt.D
        return (b + 360) % 360

    qibla_txt = "اتجاه القبلة: %.1f° من الشمال" % qibla(city["lat"], city["lon"])

    days = (datetime.date(day.year + (day.month == 12), day.month % 12 + 1, 1)
            - datetime.date(day.year, day.month, 1)).days
    rows = []
    for d in range(1, days + 1):
        x = pt.times(city["lat"], city["lon"], day.year, day.month, d)
        rows.append('<tr%s><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                    % (' class="now"' if d == day.day else "", d, pt.hm(x["fajr"]), pt.hm(x["sunrise"]),
                       pt.hm(x["dhuhr"]), pt.hm(x["asr"]), pt.hm(x["maghrib"]), pt.hm(x["isha"]),
                       pt.hm(x["fajr"] - 10 / 60)))
    title = "مواقيت %s %d في %s" % (AR_MONTHS[day.month - 1], day.year, city["n"])
    return {"today": today, "imsak": imsak, "hijri": hijri_txt, "qibla": qibla_txt,
            "rows": "".join(rows), "mTitle": title, "city": city["n"]}


def fill(text, pattern, block):
    m = re.search(pattern, text, re.S)
    if not m:
        return text, False
    at = m.end(1)
    if text.startswith(START, at):
        end = text.index(END, at) + len(END)
    else:
        end = m.end(2)
    return text[:at] + START + block + END + text[end:], True


def main():
    check = "--check" in sys.argv
    day = datetime.datetime.now(ZoneInfo("Africa/Cairo")).date()
    parts = render(day)
    text = PAGE.read_text(encoding="utf-8")
    out = text
    for el, key in (("today", "today"), ("imsak", "imsak"), ("hijri", "hijri"),
                    ("qibla", "qibla"), ("mTitle", "mTitle")):
        out, ok = fill(out, r'(<[^>]*id="%s"[^>]*>)(.*?)(</)' % el, parts[key])
        if not ok:
            raise SystemExit("element #%s not found" % el)
    out, ok = fill(out, r'(<table id="month".*?<tbody>)(.*?)(</tbody>)', parts["rows"])
    if not ok:
        raise SystemExit("month table not found")
    if check:
        if out != text:
            print("prayer-times/index.html is out of date with today's date")
            return 1
        print("prayer-times/index.html matches %s for %s" % (day, parts["city"]))
        return 0
    PAGE.write_text(out, encoding="utf-8")
    print("prayer-times/index.html: %s, %s, month rows written" % (day, parts["city"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
