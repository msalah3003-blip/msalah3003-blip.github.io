#!/usr/bin/env python3
"""لقطة يومية لصفحات القنوات العامة: مشتركين · فيديوهات · لينك الموقع.
مصدر: صفحة /about العامة بـ curl (بلا API وبلا تسجيل دخول).
قاعدة: أي قناة ما اتقرأتش بتتكتب "unread" — ممنوع تتكتب صفر.
"""
import json, os, re, subprocess, sys, datetime

# الدومين من متغير - عشان نقل الدومين ما يكسرش القياس
SITE_HOST = os.environ.get('SITE_HOST', 'msalah3003-blip.github.io')

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
HANDLES = ["TheWorldExplainedAr","QasasAlAnbiyaBilDalil","AlAqeedahBilDalil","AlFiqhBilDalil",
"AlamAlQuloob","TarikhHikaya","UlumBasitaScience","AlAamaqAR","AlamAlHayawanBilArabi",
"EnglishBelArabiyy","HekayatAlNojoom","ArchitectureEngineer","LemazaNansa","GhumoodWaLoghz",
"CairoOnTheLine","SharhBebasata","waraqat_nahw","Mostaqbal3alam","efham-elkora","behaviorlab_ar",
"LoadLogicStudio","AtlasWaterAR","MapEvidenceFiles","RiyadhMovesAR","GeleceginDunyasi-k7m",
"LeMondeDuFutur4821","DieWeltDerZukunft2m","ElMundoDelFuturo-t3s"]

def num(s):
    if not s: return None
    s = s.strip().replace(',', '')
    mult = {'K':1e3,'M':1e6,'B':1e9}.get(s[-1].upper())
    return int(float(s[:-1])*mult) if mult else int(float(s))

def fetch(h):
    url = f"https://www.youtube.com/@{h}/about"
    p = subprocess.run(["curl","-s","-m","25","-A",UA,url], capture_output=True, text=True)
    return p.stdout or ""

def parse(h, html):
    if len(html) < 20000: return None
    out = {"handle": "@"+h}
    m = re.search(r'"subscriberCountText":"([^"]+)"', html) or re.search(r'([\d.,]+[KMB]?) subscribers', html)
    out["subscribers"] = num(m.group(1).split()[0]) if m else None
    m = re.search(r'"videosCountText":"([^"]+)"', html) or re.search(r'([\d.,]+[KMB]?) videos', html)
    out["videos"] = num(m.group(1).split()[0]) if m else None
    # روابط القسم الرسمي (Links) + الوصف
    links = re.findall(r'"channelExternalLinkViewModel":\{"title":\{"content":"[^"]*"\},"link":\{"content":"(https?://[^"]+)"', html)
    desc = re.findall(r'https?://' + re.escape(SITE_HOST) + r'[^\s"\\]*', html)
    out["site_links"] = sorted({u for u in links + desc if SITE_HOST in u})
    out["any_external_links"] = len(links)
    if out["subscribers"] is None and out["videos"] is None:
        return None
    return out

def main():
    day = sys.argv[1] if len(sys.argv)>1 else datetime.date.today().isoformat()
    rows, unread = [], []
    for h in HANDLES:
        html = fetch(h)
        r = parse(h, html)
        if r: rows.append(r)
        else: unread.append({"handle":"@"+h, "status":"unread"})
    total_subs = sum(r["subscribers"] for r in rows if r["subscribers"])
    with_site = [r["handle"] for r in rows if r["site_links"]]
    data = {"schema":"audience/daily/1","date":day,"source":"public /about page via curl",
            "totals":{"channels_read":len(rows),"channels_unread":len(unread),
                      "subscribers_sum_read":total_subs,"channels_with_site_link":len(with_site),
                      "channels_read_no_site_link":len(rows)-len(with_site)},
            "channels":rows,"unread":unread}
    print(json.dumps(data, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
