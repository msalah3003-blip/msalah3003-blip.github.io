#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_served.py — الفرق بين «كاش» و«عيب نشر» (main، ٢٩/١٢ ٠٧:٠٧).

CDN بتاع GitHub Pages بيأخر قراءة الصفحة ٨٠–١٠٠ ثانية بعد الدفع (مقاس عند وكيل الترند).
فمقارنة «المخدوم بالريبو» بعد الدفع مباشرة بتطلع فرق مش حقيقي، وبتفتح إيشوهات من غير سبب.

القاعدة هنا:
  - الحالة المدفوعة تُقرأ من `raw.githubusercontent.com` (بيخدم من git نفسه) = الحكم.
  - الـCDN بيتقرا للتحقق النهائي، ولو اختلف بنستنى ونعيد مرة واحدة.
  - اختلف تاني بعد الانتظار = فرق حقيقي، مش كاش.

الاستخدام:
  python3 tools/verify_served.py --path ala-ras-kol-daqiqa/<slug>/index.html \
      --base-url https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/
خروج: 0 متطابق أو كاش · 1 فرق حقيقي · 2 مش قادر يقرا الأصل (مش متاح، مش نضيف)
"""
import argparse
import hashlib
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; ala-ras-verify/1.0)"}
REPO = "msalah3003-blip/msalah3003-blip.github.io"


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read(), None
    except urllib.error.HTTPError as e:
        return None, "HTTP %d" % e.code
    except Exception as e:  # noqa: BLE001
        return None, type(e).__name__


def _digest(b):
    return hashlib.sha256(b).hexdigest()[:16], len(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True, help="مسار الملف جوه الريبو، مثل ala-ras-kol-daqiqa/<slug>/index.html")
    ap.add_argument("--base-url", default="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/")
    ap.add_argument("--repo", default="/tmp/pristine", help="نسخة الريبو المحلية")
    # Pages بيخدم من gh-pages مش من main (مقاس ٢٩/١٢: /repos/.../pages → source.branch=gh-pages).
    # مقارنة المخدوم بـmain بتطلع فرق دايمًا، فالحكم لازم يكون على الفرع اللي بيتنشر فعلًا.
    # افتراضيًا main: المحتوى المخدوم بيطابق main في القياس (صفحة كوبا اتحدثت ٠٦:٠٤ وظهرت على
    # المخدوم، ومسارها مش موجود في gh-pages أصلًا). Pages API بيقول source=gh-pages وده تناقض
    # مفتوح — سجّلناه في التقرير، وبنقيس على main لأنه اللي بيظهر فعلًا.
    ap.add_argument("--ref", default="origin/main", help="الفرع اللي بنقارن بيه (main)")
    ap.add_argument("--wait", type=int, default=100, help="ثواني انتظار قبل إعادة قراءة الـCDN")
    ap.add_argument("--no-wait", action="store_true")
    args = ap.parse_args()

    # الحكم من git المحلي (`git show origin/main:<path>`) — raw.githubusercontent بيكاش
    # لحد ٥ دقايق، فبيقرا نسخة قديمة وبيخلّي الفرق يبان كأنه عيب نشر.
    raw, err = None, ""
    try:
        import subprocess
        subprocess.run(["git", "-C", args.repo, "fetch", "-q", "origin",
                        "%s:refs/remotes/%s" % (args.ref.split("/", 1)[1], args.ref)],
                       capture_output=True, timeout=60)
        r = subprocess.run(["git", "-C", args.repo, "show", "%s:%s" % (args.ref, args.path.lstrip("/"))],
                           capture_output=True, timeout=30)
        if r.returncode == 0:
            raw = r.stdout
        else:
            err = "git show فشل: %s" % (r.stderr.decode("utf-8", "replace").strip()[:80] or r.returncode)
    except Exception as e:  # noqa: BLE001
        err = type(e).__name__
    if raw is None:
        print("✗ مش متاح: مقدرتش أقرا الأصل من git (%s) — دي مش نتيجة نضيفة" % err)
        return 2
    raw_d, raw_n = _digest(raw)

    rel = args.path.split("/", 1)[1] if "/" in args.path else args.path
    if rel.endswith("index.html"):
        rel = rel[: -len("index.html")]
    cdn_url = args.base_url.rstrip("/") + "/" + rel.lstrip("/")
    cdn, cerr = _get(cdn_url)
    if cdn is None:
        print("✗ مش متاح: الـCDN رجّع %s لـ %s" % (cerr, cdn_url))
        return 2
    cdn_d, cdn_n = _digest(cdn)

    if cdn_d == raw_d:
        print("· متطابق · git=%s(%d بايت) · CDN=%s(%d بايت)" % (raw_d, raw_n, cdn_d, cdn_n))
        return 0

    if args.no_wait:
        print("· مختلف · git=%s(%d) · CDN=%s(%d) — من غير انتظار، الحكم مش نهائي"
              % (raw_d, raw_n, cdn_d, cdn_n))
        return 1

    print("· مختلف دلوقتي · git=%s(%d) · CDN=%s(%d) — بستنى %d ثانية وأقرا الـCDN تاني"
          % (raw_d, raw_n, cdn_d, cdn_n, args.wait))
    time.sleep(args.wait)
    cdn2, cerr2 = _get(cdn_url)
    if cdn2 is None:
        print("✗ مش متاح بعد الانتظار (%s)" % cerr2)
        return 2
    cdn2_d, cdn2_n = _digest(cdn2)
    if cdn2_d == raw_d:
        print("· كاش: اتأخر %d ثانية وبعدها طابق · git=%s · CDN=%s" % (args.wait, raw_d, cdn2_d))
        return 0
    print("✗ فرق حقيقي: بعد %d ثانية الـCDN لسه %s(%d) والأصل %s(%d) — ده مش كاش"
          % (args.wait, cdn2_d, cdn2_n, raw_d, raw_n))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
