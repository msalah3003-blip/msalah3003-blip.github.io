#!/usr/bin/env python3
"""Prayer times for Egypt, computed exactly as /prayer-times/ computes them in the browser.

This is a port of the page's own script (prayer-times/index.html), not a second
implementation: same Julian day, same solar routine, same angles (fajr 19.5, isha 17.5,
sunrise/maghrib -0.833), same Asr shadow rule, same 2-hour offset baked into the transit,
same rounding to the nearest minute, same 10-minute imsak. If the page's method changes,
this file changes with it; the two must not drift.

    python3 tools/prayer_times.py --city القاهرة --date 2026-12-22
    python3 tools/prayer_times.py --month القاهرة --year 2026 --month-no 12
"""
import argparse
import datetime
import json
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = ROOT / "prayer-times" / "index.html"
D = math.pi / 180.0


def cities():
    text = PAGE.read_text(encoding="utf-8")
    m = re.search(r"var CITIES = (\[.*?\]);", text, re.S)
    if not m:
        raise SystemExit("CITIES not found in prayer-times/index.html")
    return json.loads(m.group(1))


def jd(y, mo, d):
    if mo <= 2:
        y -= 1
        mo += 12
    a = math.floor(y / 100)
    b = 2 - a + math.floor(a / 4)
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (mo + 1)) + d + b - 1524.5


def sun(jdv):
    t = (jdv - 2451545.0) / 36525
    l0 = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = m * D
    c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * t)
         + math.sin(3 * mr) * 0.000289)
    lam = l0 + c - 0.00569 - 0.00478 * math.sin((125.04 - 1934.136 * t) * D)
    eps0 = 23 + (26 + ((21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60)) / 60
    eps = eps0 + 0.00256 * math.cos((125.04 - 1934.136 * t) * D)
    dec = math.asin(math.sin(eps * D) * math.sin(lam * D)) / D
    y = math.tan(eps * D / 2) ** 2
    eq = 4 * (y * math.sin(2 * l0 * D) - 2 * e * math.sin(mr)
              + 4 * e * y * math.sin(mr) * math.cos(2 * l0 * D)
              - 0.5 * y * y * math.sin(4 * l0 * D)
              - 1.25 * e * e * math.sin(2 * mr)) / D
    return dec, eq


def times(lat, lon, y, mo, d):
    jdv = jd(y, mo, d) + 0.5 - 2 / 24
    dec, eq = sun(jdv)
    noon = 12 + 2 - lon / 15 - eq / 60

    def ang(h):
        c = (math.sin(h * D) - math.sin(lat * D) * math.sin(dec * D)) / (math.cos(lat * D) * math.cos(dec * D))
        c = max(-1.0, min(1.0, c))
        return math.acos(c) / D / 15

    asr_alt = math.atan(1 / (1 + math.tan(abs(lat - dec) * D))) / D
    return {
        "fajr": noon - ang(-19.5),
        "sunrise": noon - ang(-0.833),
        "dhuhr": noon,
        "asr": noon + ang(asr_alt),
        "maghrib": noon + ang(-0.833),
        "isha": noon + ang(-17.5),
    }


def hm(x):
    x = (x % 24 + 24) % 24
    h = int(math.floor(x))
    mi = int(round((x - h) * 60))
    if mi == 60:
        h += 1
        mi = 0
    return "%02d:%02d" % (h % 24, mi)


def row(city, day):
    t = times(city["lat"], city["lon"], day.year, day.month, day.day)
    out = {k: hm(v) for k, v in t.items()}
    out["imsak"] = hm(t["fajr"] - 10 / 60)
    return out


def find(name):
    for c in cities():
        if c["n"] == name:
            return c
    raise SystemExit("city not found: %s" % name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", default="القاهرة")
    ap.add_argument("--date")
    ap.add_argument("--month", help="city name; prints the whole month")
    ap.add_argument("--year", type=int)
    ap.add_argument("--month-no", type=int)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.month:
        city = find(a.month)
        y = a.year or datetime.date.today().year
        mo = a.month_no or datetime.date.today().month
        days = (datetime.date(y + (mo == 12), mo % 12 + 1, 1) - datetime.date(y, mo, 1)).days
        rows = []
        for d in range(1, days + 1):
            r = row(city, datetime.date(y, mo, d))
            r["day"] = d
            rows.append(r)
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            for r in rows:
                print("%2d  %s  %s  %s  %s  %s  %s  %s" % (r["day"], r["fajr"], r["sunrise"], r["dhuhr"],
                                                           r["asr"], r["maghrib"], r["isha"], r["imsak"]))
        return

    day = datetime.date.fromisoformat(a.date) if a.date else datetime.date.today()
    city = find(a.city)
    r = row(city, day)
    r["city"] = city["n"]
    r["date"] = day.isoformat()
    print(json.dumps(r, ensure_ascii=False) if a.json else
          "%s %s  fajr %s  sunrise %s  dhuhr %s  asr %s  maghrib %s  isha %s  imsak %s"
          % (r["city"], r["date"], r["fajr"], r["sunrise"], r["dhuhr"], r["asr"], r["maghrib"], r["isha"], r["imsak"]))


if __name__ == "__main__":
    main()
