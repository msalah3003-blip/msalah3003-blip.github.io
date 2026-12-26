#!/usr/bin/env python3
"""قياس مرحلة «مدونة → مشترك»: كل مدونة من مدونات محمد، هل فيها طريق للمشترك؟

القايمة مصدرها صفحة `book/all-channels.html` المخدومة (مش قايمة مكتوبة بالإيد)،
وكل مدونة بتتقري بـcurl من صفحتها الرئيسية.

العلامات اللي بتتقاس لكل مدونة:
  site_link   لينك لموقع msalah3003-blip.github.io
  sub_link    لينك اشتراك مباشر على يوتيوب (?sub_confirmation=1)
  gosub       لينك على /go/sub/ (اللينك اللي بيتعدّ)
  counter     عدّاد (abacus أو goatcounter)

قاعدة: صفحة «unusual traffic» بتاعة بلوجر (~٣٣٠٠ بايت) بتتكتب `unread` — مش صفر.
"""
import json
import re
import subprocess
import time
import sys
import datetime

LIST_URL = "https://msalah3003-blip.github.io/book/all-channels.html"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")


def get(url, timeout="25"):
    p = subprocess.run(["curl", "-s", "-m", timeout, "-A", UA, url],
                       capture_output=True, text=True)
    return p.stdout or ""


def blog_hosts():
    html = get(LIST_URL)
    hosts = re.findall(r"https?://([a-z0-9-]+\.blogspot\.com)", html)
    return sorted(set(hosts))


def measure(host):
    url = "https://" + host + "/"
    body = get(url)
    row = {"host": host, "url": url, "bytes": len(body)}
    if len(body) < 5000 or "enable javascript" in body.lower()[:2000]:
        row["status"] = "unread"
        return row
    row["status"] = "read"
    row["site_link"] = "msalah3003-blip.github.io" in body
    row["sub_link"] = "sub_confirmation" in body
    row["gosub"] = "/go/sub/" in body
    row["counter"] = ("abacus" in body) or ("goatcounter" in body)
    return row


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    hosts = blog_hosts()
    rows = []
    for h in hosts:
        r = measure(h)
        if r['status'] == 'unread':
            time.sleep(6)          # بلوجر بيحجب على التسارع — استراحة وإعادة واحدة
            r = measure(h)
        rows.append(r)
        time.sleep(2.5)
    read = [r for r in rows if r["status"] == "read"]
    data = {
        "schema": "audience/blogs/1", "date": day,
        "source": LIST_URL + " (قايمة المدونات) + صفحة كل مدونة عبر curl",
        "note": "unread = صفحة حجب/صغيرة، مش صفر",
        "totals": {
            "blogs": len(rows),
            "read": len(read),
            "unread": len(rows) - len(read),
            "with_site_link": sum(1 for r in read if r["site_link"]),
            "with_sub_link": sum(1 for r in read if r["sub_link"]),
            "with_gosub": sum(1 for r in read if r["gosub"]),
            "with_counter": sum(1 for r in read if r["counter"]),
            "with_any_subscribe_path": sum(1 for r in read if r["sub_link"] or r["gosub"]),
        },
        "rows": rows,
    }
    print(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
