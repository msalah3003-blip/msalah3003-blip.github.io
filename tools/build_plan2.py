#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds plan2.json - the seven stages of خطة 2 (the freelance line).

Rules this file follows:
  * a stage shows a number only when a page was actually read;
  * a page that answers with a block page is not a read - it is reported as the
    HTTP status it returned, and the stage stays unavailable;
  * a browser read recorded in the registry (observed) is used with its own
    timestamp and its age, and is never presented as a live script read.

The registry is data, not code: empire-app/status/plan2-profiles.json holds one
entry per platform, and adding a platform needs no change here.

Run: python3 tools/build_plan2.py <out.json> [registry.json]
"""
import json, sys, os, re, datetime, urllib.request, urllib.error

NOW = datetime.datetime.now(datetime.timezone.utc)
REGISTRY_URL = "https://msalah3003-blip.github.io/empire-app/status/plan2-profiles.json"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
OBSERVED_MAX_HOURS = 24


def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hours_since(s):
    try:
        d = datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return (NOW - d).total_seconds() / 3600.0
    except Exception:
        return None


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception:
        return 0, ""


def load_registry(path=None):
    raw = None
    if path and os.path.exists(path):
        raw = open(path, encoding="utf-8").read()
    elif os.environ.get("PLAN2_REGISTRY") and os.path.exists(os.environ["PLAN2_REGISTRY"]):
        raw = open(os.environ["PLAN2_REGISTRY"], encoding="utf-8").read()
    else:
        st, body = get(REGISTRY_URL)
        if st == 200:
            raw = body
    if not raw:
        return None
    try:
        reg = json.loads(raw)
    except Exception:
        return None
    if not isinstance(reg.get("profiles"), dict):
        return None
    return reg


def parse_profile(html):
    """Only what the page actually prints. Nothing is inferred."""
    out = {}
    m = re.search(r'<meta property="og:title" content="([^"]{1,120})"', html)
    if m:
        out["display_name"] = m.group(1).strip()
    m = re.search(r'Member since ([A-Za-z]{3,9}\s+\d{4})', html)
    if m:
        out["member_since"] = m.group(1)
    gigs = set(re.findall(r'/gig/([A-Za-z0-9\-_]{4,80})', html))
    if gigs:
        out["gig_slugs"] = sorted(gigs)[:40]
    out["photo"] = bool(re.search(r'<img[^>]+(profile|avatar|seller)[^>]*>', html, re.I))
    return out


def stage_from_profiles(reg):
    """Stage 2 (profile complete) and stage 3 (services offered at an intro price)."""
    profiles = reg.get("profiles") or {}
    read, blocked, notes = [], [], []
    gigs_total, prices = 0, []
    for key, p in sorted(profiles.items()):
        label = p.get("label") or key
        url = p.get("url") or ""
        obs = p.get("observed")
        if obs and obs.get("read_at"):
            age = hours_since(obs["read_at"])
            if age is not None and age <= OBSERVED_MAX_HOURS:
                read.append((label, "browser", age, obs))
                for g in (obs.get("gigs") or []):
                    gigs_total += 1
                    if g.get("from"):
                        prices.append(str(g.get("from")))
                notes.append("%s: قراءة متصفح عمرها %s" % (label, "%d" % round(age) + " ساعة"))
                continue
            notes.append("%s: قراءة المتصفح أقدم من %d ساعة" % (label, OBSERVED_MAX_HOURS))
        st, html = get(url) if url else (0, "")
        if st == 200:
            parsed = parse_profile(html)
            if parsed.get("display_name"):
                read.append((label, "script", 0.0, parsed))
                for _ in parsed.get("gig_slugs", []):
                    gigs_total += 1
                notes.append("%s: الصفحة العامة قُرئت الآن" % label)
            else:
                blocked.append((label, 200, "الصفحة ردت 200 لكن بلا بيانات ملف (غالبا صفحة تحقق)"))
        else:
            blocked.append((label, st, "الصفحة لم تُقرأ: %s" % (("HTTP %d" % st) if st else "لا رد")))

    n_reg, n_read = len(profiles), len(read)
    if n_reg == 0:
        s2 = dict(state="unavailable",
                  reason_ar="لا رابط ملف عام مسجل لأي منصة بعد. السجل فارغ.",
                  fields={})
    elif n_read == 0:
        why = "; ".join("%s %s" % (b[0], b[2]) for b in blocked) or "لا قراءة"
        s2 = dict(state="unavailable",
                  reason_ar="الروابط مسجلة، لكن لا صفحة قُرئت: " + why +
                            ". سكربت الساعة يقرأ من مضيف لا يقبله فيفر (كابتشا)، فالقراءة تحتاج متصفح حقيقي.",
                  fields={"profiles_registered": n_reg, "profiles_read": 0,
                          "urls": [p.get("url") for p in profiles.values() if p.get("url")]})
    else:
        s2 = dict(state=("live" if n_read == n_reg else "partial"),
                  fields={"profiles_registered": n_reg, "profiles_read": n_read,
                          "notes": notes},
                  value_ar="%d من %d ملف مقروء. %s" % (n_read, n_reg, " · ".join(notes)))
        s2["reason_ar"] = None

    if gigs_total:
        s3 = dict(state="live",
                  fields={"gigs_seen": gigs_total, "prices": prices},
                  value_ar="%d خدمة ظاهرة على الصفحات المقروءة." % gigs_total)
        s3["reason_ar"] = None
    else:
        s3 = dict(state="unavailable",
                  reason_ar="لا خدمة منشورة قُرئت. الصفحات التي فيها خدمات لم تُقرأ بعد، فلا عدد ولا سعر.",
                  fields={"gigs_seen": None})
    return s2, s3


def build(reg):
    s2, s3 = stage_from_profiles(reg) if reg else (
        dict(state="unavailable", reason_ar="ملف السجل لم يُقرأ، فلا رابط ملف معروف.", fields={}),
        dict(state="unavailable", reason_ar="ملف السجل لم يُقرأ، فلا صفحة خدمة معروفة.", fields={}))

    stages = [
        dict(id=1, title_ar="الحساب جاهز",
             done_rule_ar="حساب موجود على المنصة، والدخول شغال، والحساب معتمد مش موقوف ولا محدود.",
             state="unavailable",
             reason_ar="لا مصدر يقرأ حالة الحساب: هل الدخول شغال، وهل الحساب معتمد أم موقوف. "
                       "الخزنة تعرف أن الحساب موجود، لكنها لا تعرف حالته على المنصة.",
             source="لا مصدر", fields={}, done=None),
        dict(id=2, title_ar="الملف الشخصي كامل",
             done_rule_ar="صورة، ونبذة مكتوبة، ومهارات، ولغة، وروابط الأعمال — كلها ظاهرة على الصفحة العامة.",
             state=s2["state"], source=REGISTRY_URL,
             fields=s2.get("fields", {}), done=None),
        dict(id=3, title_ar="الخدمات معروضة بسعر تقديمي",
             done_rule_ar="خدمة منشورة وظاهرة للعامة، بسعر تقديمي لأول عميل، وبوصف يقول ما سيحصل عليه المشتري.",
             state=s3["state"], source=REGISTRY_URL,
             fields=s3.get("fields", {}), done=None),
        dict(id=4, title_ar="التواصل مع العميل",
             done_rule_ar="رسالة أولى تشرح ما بنيناه فعلا، وسؤال واحد واضح عن المطلوب. الخصم يقال عنه إنه سعر تقديمي لأول عميل، ولا يُربط بالتقييم أبدا.",
             state="unavailable",
             reason_ar="رسائل المنصات لا تُقرأ إلا من حساب مفتوح، ولا مسار قراءة عندنا. "
                       "القاعدة محفوظة هنا حتى لا تُخالف: لا يُقال للعميل إن الخصم مقابل تقييم، ولا يُخرج أي اتفاق خارج المنصة.",
             source="لا مصدر", fields={}, done=None),
        dict(id=5, title_ar="تنفيذ الشغل",
             done_rule_ar="أوردر مفتوح على المنصة، والشغل تحت التنفيذ، والموعد المتفق عليه محترم.",
             state="unavailable",
             reason_ar="لا أوردر مفتوح مسجل بعد، فلا شيء يُقاس. هذا ليس صفرا، هذا لا شيء بعد.",
             source="لا مصدر", fields={}, done=None),
        dict(id=6, title_ar="التسليم والتقييم",
             done_rule_ar="تسليم مقبول من العميل، وبعده طلب تقييم مؤدب كخدمة، من غير أي ربط بالسعر.",
             state="unavailable",
             reason_ar="لا تسليم مسجل بعد، فلا تقييم يُقرأ.",
             source="لا مصدر", fields={}, done=None),
        dict(id=7, title_ar="تحصيل الفلوس",
             done_rule_ar="مبلغ متاح للسحب على المنصة، ومسار الدفع جاهز، ووصل المبلغ للحساب البنكي.",
             state="unavailable",
             reason_ar="حساب Payoneer تحت مراجعة، وبعثوا طلبين معلومات زيادة، والرد عند صاحبه على تليفونه. "
                       "المبلغ غير متاح، ومش صفر.",
             source="لا مصدر", fields={}, done=None),
    ]
    for st, extra in ((2, s2), (3, s3)):
        if extra.get("value_ar"):
            stages[st - 1]["value_ar"] = extra["value_ar"]
        if extra.get("reason_ar"):
            stages[st - 1]["reason_ar"] = extra["reason_ar"]

    return {
        "schema": "empire.plan2/1",
        "plan": "خطة 2",
        "generated_at": iso(NOW),
        "refresh_seconds": 3600,
        "registry_read": bool(reg),
        "profiles_registered": len((reg or {}).get("profiles") or {}),
        "stages": stages,
    }


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "plan2.json"
    reg_path = sys.argv[2] if len(sys.argv) > 2 else None
    registry = load_registry(reg_path)
    data = build(registry)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("wrote", out, "| registry read:", data["registry_read"], "| profiles:", data["profiles_registered"])
    for st in data["stages"]:
        print(" stage %d: %s | %s" % (st["id"], st["state"], st["title_ar"]))
