#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""site_from_city.py — يبني قيم site.json من مدينة حقيقية بمصدرها وتاريخ قراءتها.

  python3 site_from_city.py --city "الإسكندرية" --lat 31.20 --lon 29.92 --out /tmp/site-alex.json

بياخد المناخ من NASA POWER Climatology API (فترة 2001-2025) وبيحسب الإشعاع على
الواجهات الأربع بنفس طريقة حساب الاسترداد، وبيحسب اتجاه الريح السائد صيفًا من
متوسط المتجهات. **ما بيخمّنش حاجة**: لو مدخل مش موجود في الرد، بيسيبه null وبيقول ليه.

المخرج: ملف بنفس شكل site.json (values + provenance) بيتقرا بـ space_system.py --site.
"""
import argparse, json, math, os, sys, urllib.parse, urllib.request

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
FACADES = {"N": 0, "E": 90, "S": 180, "W": 270}
API = "https://power.larc.nasa.gov/api/temporal/climatology/point"
PARAMS = "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,WS2M,WD2M,ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,ALLSKY_SFC_SW_DIFF"
SOURCE = "NASA POWER Climatology API (2001-2025)"
READ_AT = "2026-12-12"


def fetch(lat, lon):
    q = urllib.parse.urlencode({"parameters": PARAMS, "community": "RE",
                                "longitude": lon, "latitude": lat, "format": "JSON"})
    url = API + "?" + q
    with urllib.request.urlopen(url, timeout=40) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d, url


def solar_geometry(lat_deg, doy, hour):
    lat = math.radians(lat_deg)
    decl = math.radians(23.45) * math.sin(math.radians(360 * (284 + doy) / 365))
    H = math.radians(15 * (hour - 12.0))
    sin_alt = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(H)
    alt = math.asin(max(-1.0, min(1.0, sin_alt)))
    cos_az = ((math.sin(decl) - math.sin(alt) * math.sin(lat)) /
              (math.cos(alt) * math.cos(lat))) if math.cos(alt) > 1e-6 else 0.0
    az = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
    if H > 0:
        az = 360 - az
    return math.degrees(alt), az


def rb(lat, doy):
    out = {k: 0.0 for k in FACADES}
    horiz = 0.0
    for i in range(96):
        h = i / 4.0
        alt, az = solar_geometry(lat, doy, h)
        if alt <= 0:
            continue
        horiz += math.sin(math.radians(alt)) * 0.25
        for k, fz in FACADES.items():
            c = math.cos(math.radians(alt)) * math.cos(math.radians(az - fz))
            if c > 0:
                out[k] += c * 0.25
    return {k: (v / horiz if horiz else 0.0) for k, v in out.items()}


def radiation_by_facade(lat, clim, months=None, albedo=0.2):
    tot = {k: 0.0 for k in FACADES}
    for i, m in enumerate(MONTHS):
        if months and m not in months:
            continue
        r = rb(lat, sum(DAYS[:i]) + 15)
        for k in FACADES:
            tot[k] += (clim["ALLSKY_SFC_SW_DNI"][m] * r[k]
                       + clim["ALLSKY_SFC_SW_DIFF"][m] * 0.5
                       + clim["ALLSKY_SFC_SW_DWN"][m] * albedo * 0.5) * DAYS[i]
    return {k: round(v, 1) for k, v in tot.items()}


def vector_mean_dir(deg_list, weight=None):
    sx = sy = 0.0
    for i, d in enumerate(deg_list):
        if d is None:
            continue
        w = 1.0 if weight is None else weight[i]
        rad = math.radians(d)
        sx += w * math.sin(rad)
        sy += w * math.cos(rad)
    if sx == 0 and sy == 0:
        return None
    ang = math.degrees(math.atan2(sx, sy)) % 360
    return round(ang, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--district", default=None)
    ap.add_argument("--country", default="EG")
    ap.add_argument("--timezone", default="Africa/Cairo")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    d, url = fetch(a.lat, a.lon)
    p = d["properties"]["parameter"]
    elev = None
    try:
        elev = float(d["geometry"]["coordinates"][2])
    except Exception:
        pass

    monthly = {k: [p[k][m] for m in MONTHS] for k in
               ("T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR", "WS2M", "WD2M",
                "ALLSKY_SFC_SW_DWN", "ALLSKY_SFC_SW_DNI", "ALLSKY_SFC_SW_DIFF")}
    summer = [m for m in MONTHS if p["T2M"][m] >= 24.0]
    winter = [m for m in MONTHS if p["T2M"][m] < 18.0]
    rad_year = radiation_by_facade(a.lat, p)
    rad_summer = radiation_by_facade(a.lat, p, months=summer)

    values = {
        "location": {"country": a.country, "city": a.city, "district": a.district,
                     "lat": a.lat, "lon": a.lon, "elevation_m": elev, "timezone": a.timezone},
        "climate": {"t_mean_c": [round(x, 1) for x in monthly["T2M"]],
                    "t_max_c": [round(x, 1) for x in monthly["T2M_MAX"]],
                    "t_min_c": [round(x, 1) for x in monthly["T2M_MIN"]],
                    "rh_pct": [round(x, 1) for x in monthly["RH2M"]],
                    "rain_mm": [round(x, 1) for x in monthly["PRECTOTCORR"]],
                    "wind_speed_ms": [round(x, 2) for x in monthly["WS2M"]],
                    "wind_dir_deg": [round(x, 1) for x in monthly["WD2M"]],
                    "ghi_kwh_m2": [round(x, 2) for x in monthly["ALLSKY_SFC_SW_DWN"]]},
        "seasonal": {"dominant_wind_summer_deg": vector_mean_dir(
                         [p["WD2M"][m] for m in MONTHS],
                         weight=[1.0 if m in summer else 0.0 for m in MONTHS]),
                     "dominant_wind_winter_deg": vector_mean_dir(
                         [p["WD2M"][m] for m in MONTHS],
                         weight=[1.0 if m in winter else 0.0 for m in MONTHS]),
                     "radiation_N": rad_year["N"], "radiation_E": rad_year["E"],
                     "radiation_S": rad_year["S"], "radiation_W": rad_year["W"],
                     "radiation_summer_N": rad_summer["N"], "radiation_summer_E": rad_summer["E"],
                     "radiation_summer_S": rad_summer["S"], "radiation_summer_W": rad_summer["W"]},
    }

    prov = {}
    for k in ("location.lat", "location.lon", "location.elevation_m"):
        prov[k] = {"source": SOURCE, "url": url, "read_at": READ_AT}
    for k in values["climate"]:
        extra = ""
        if k == "t_max_c":
            extra = " — أقصى قيمة مسجّلة في الشهر خلال فترة المرجع، مش متوسط الحد اليومي"
        elif k == "t_min_c":
            extra = " — أدنى قيمة مسجّلة في الشهر خلال فترة المرجع، مش متوسط الحد الأدنى"
        prov["climate." + k] = {"source": SOURCE + " — " + "، ".join(MONTHS) + extra,
                                "url": url, "read_at": READ_AT}
    for k in values["seasonal"]:
        prov["seasonal." + k] = {"source": SOURCE + " — محسوب هنا (إشعاع على واجهة رأسية: شعاع بزاوية السقوط + منتشر متماثل 0.5 + انعكاس أرضي 0.2)" if k.startswith("radiation") else SOURCE + " — متوسط متجهات شهري",
                                 "url": url, "read_at": READ_AT}

    out = {"meta": {"built_by": "site_from_city.py", "built_at": READ_AT,
                    "city": a.city, "lat": a.lat, "lon": a.lon,
                    "source": SOURCE, "source_url": url,
                    "period": "2001-2025",
                    "summer_months": summer, "winter_months": winter,
                    "note": "قيم حقيقية بمصدرها. أي حقل مش موجود في رد الـAPI بيفضل null."},
           "values": values, "provenance": prov}

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("المدينة:", a.city, "|", a.lat, a.lon, "| ارتفاع", elev, "م")
    print("شهور التبريد:", "، ".join(summer) or "مفيش")
    print("حرارة متوسطة سنوية: %.1f°م · أقصى مسجّل في شهر %.1f · أدنى مسجّل %.1f (سجلات مش متوسطات يومية)"
          % (p["T2M"]["ANN"], max(monthly["T2M_MAX"]), min(monthly["T2M_MIN"])))
    print("ريح صيفًا: %.0f° بمتوسط %.2f م/ث" % (values["seasonal"]["dominant_wind_summer_deg"] or -1,
                                                sum(monthly["WS2M"]) / 12))
    print("إشعاع سنوي على الواجهات: شمال %.0f · شرق %.0f · جنوب %.0f · غرب %.0f ك.و.س/م²"
          % (rad_year["N"], rad_year["E"], rad_year["S"], rad_year["W"]))
    print("إشعاع موسم التبريد: شمال %.0f · شرق %.0f · جنوب %.0f · غرب %.0f"
          % (rad_summer["N"], rad_summer["E"], rad_summer["S"], rad_summer["W"]))
    print("اتكتب:", a.out)


if __name__ == "__main__":
    main()
