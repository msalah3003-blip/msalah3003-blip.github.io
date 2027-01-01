import datetime
# -*- coding: utf-8 -*-
"""Build empire.compliance/1 from the policy pages read today + the estate's own evidence.
Every rule carries the page it came from, the date it was read, and a verbatim excerpt the
script pulled out of that page. A rule with no excerpt is emitted as unverified.

AMENDMENT 18 Dec 2026 — the pop-under rule changed at the source. Mohamed, 17 Dec 2026 23:46:
«ايوه املاهم مونيتاج حتي بانرز كتير وبوبواندر كتيير». Pop-under and in-page push are allowed on
our sites. The rule that still holds is Google's: a page carrying AdSense code must not carry a
pop-under on the same page. The zero-pop-under entries recorded in this file before 18 Dec are
history, not current policy; they are left in place as the record of what was decided then.
The measurement that matches the current rule is empire-app/tools/popunder_scan.py, which now
flags only the AdSense-plus-pop-under combination.
"""
import json, re, os, glob, time, hashlib, unicodedata

POL = "/home/sandbox/pol"
SITE = "/home/sandbox/site"
OUT = "/home/sandbox/out"
NOW = time.strftime("%Y-%m-%dT%H:%M:%S%z")
meta = {m["slug"]: m for m in json.load(open(f"{POL}/meta.json"))}

def text_sha(slug):
    """Same normalization as compliance_watch.py, so a stored hash and a fresh one are comparable."""
    p = f"{POL}/pages/{slug}.html"
    if not os.path.exists(p): return None
    html = open(p, encoding="utf-8").read()
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    for a, b in [("&nbsp;", " "), ("&amp;", "&"), ("&#039;", "'"), ("&#39;", "'"), ("&quot;", '"')]:
        t = t.replace(a, b)
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]

def page(slug):
    p = f"{POL}/pages/{slug}.txt"
    return re.sub(r"\s+", " ", open(p, encoding="utf-8").read()) if os.path.exists(p) else ""

def quote(slug, *keywords, maxlen=360):
    """A verbatim window of the page that contains the matched policy phrase, widened back to
    the sentence that starts it."""
    t = page(slug)
    if not t: return None
    low = t.lower()
    pos = [low.find(k.lower()) for k in keywords]
    if any(i < 0 for i in pos): return None
    start = min(pos); last = max(pos[i] + len(keywords[i]) for i in range(len(keywords)))
    a = max(0, start - 160)
    cut = t.rfind(". ", max(0, a - 200), start)
    if cut > 0: a = cut + 2
    b = min(len(t), max(last + 120, a + maxlen))
    end = t.find(". ", last)
    if 0 < end < b + 60: b = end + 1
    q = t[a:b].strip().replace("&#039;","'").replace("&#39;","'")
    for _bidi in ("\u200e", "\u200f", "\u061c", "\u202a", "\u202b", "\u202c"):
        q = q.replace(_bidi, "")
    # A page whose text runs straight into a changelog or nav block leaves short lines in front of
    # the sentence: drop them so the quote starts where the policy sentence starts.
    for marker in ("Policy Rationale ", "Policy rationale "):
        if marker in q:
            q = q.split(marker, 1)[1].strip()
            break
    if q and q[0].isalnum() and q[0].islower():
        j = q.find(" ")
        if 0 < j < 24: q = q[j+1:]
    return q[:520]

# ---------------------------------------------------------------- sources
SOURCE_PLAN = {
 "google_search_spam": ("google", "https://developers.google.com/search/docs/essentials/spam-policies"),
 "adsense_program":    ("adsense", "https://support.google.com/adsense/answer/48182"),
 "adsense_content":    ("adsense", "https://support.google.com/publisherpolicies/answer/10502938"),
 "adsense_restricted": ("adsense", "https://support.google.com/adsense/answer/10437795"),
 "adsense_gambling":   ("adsense", "https://support.google.com/publisherpolicies/answer/10437963"),
 "adsense_other_networks": ("adsense", "https://support.google.com/adsense/answer/9728?hl=en"),
 "adsense_placement":  ("adsense", "https://support.google.com/adsense/answer/1346295?hl=en"),
 "better_ads_standards": ("adsense", "https://www.betterads.org/standards/"),
 "adsterra_terms":      ("adsterra", "https://adsterra.com/publishers-terms-managed/"),
 "meta_spam":           ("facebook", "https://transparency.meta.com/policies/community-standards/spam/"),
 "reddit_content":      ("reddit", "https://redditinc.com/policies/content-policy"),
 "rumble_terms":        ("rumble", "https://rumble.com/s/terms"),
 "bitly_terms":         ("bitly", "https://bitly.com/pages/terms-of-service"),
 "youtube_spam":       ("youtube", "https://support.google.com/youtube/answer/2801973"),
 "youtube_monetization": ("youtube", "https://support.google.com/youtube/answer/1311392"),
 "tiktok_community":   ("tiktok", "https://www.tiktok.com/community-guidelines/en/"),
 "tumblr_community":   ("tumblr", "https://www.tumblr.com/policy/en/community"),
 "telegram_tos":       ("telegram", "https://telegram.org/tos"),
 "wordpress_com_guidelines": ("wordpress", "https://wordpress.com/support/user-guidelines/"),
 "linkedin_policies":  ("linkedin", "https://www.linkedin.com/legal/professional-community-policies"),
 "kdp_content":        ("kdp", "https://kdp.amazon.com/en_US/help/topic/G200672390"),
 "kobo_service_agreement": ("kobo", "https://cdn.kobo.com/merch-assets/writinglife/KOBO/en-US/serviceAgreement.html"),
 "monetag_content_rules": ("monetag", "https://help.monetag.com/en/articles/6726292-website-content-main-rules-for-publishers"),
 "monetag_terms":      ("monetag", "https://monetag.com/terms/"),
 "adsense_placement":  ("adsense", "https://support.google.com/adsense/answer/1346295"),
 "blogger_ads":        ("blogger", "https://support.google.com/blogger/answer/1269077"),
 "blogger_42673":      ("blogger", "https://support.google.com/blogger/answer/42673"),
 "blogger_api_using":  ("blogger", "https://developers.google.com/blogger/docs/3.0/using"),
}
# pages that returned 200 but are not the policy they claim to be, or were blocked outright
SOURCE_BLOCKED = {
 "meta_community": ("facebook", "https://transparency.meta.com/policies/community-standards", "HTTP 400 on every Meta URL tried today (also facebook.com/communitystandards, facebook.com/legal/terms, transparency.meta.com/policies/ad-standards)"),
 "instagram_community": ("instagram", "https://help.instagram.com/477434105621119", "في المتصفح الحقيقي الرابط بيحوّل على transparency.meta.com/policies/community-standards — صفحة فهرس بتقول إن القواعد بتنطبق على إنستجرام، بس مفيش بند تشغيلي اتقرا منها لسه"),
 "x_rules": ("x", "https://help.x.com/en/rules-and-policies/x-rules", "HTTP 403 to a plain fetch, twice"),
 "pinterest_community": ("pinterest", "https://policy.pinterest.com/en/community-guidelines", "HTTP 200 but the page body is built by script; no policy sentence could be read from it"),
 "etsy_sellers": ("etsy", "https://www.etsy.com/legal/sellers/", "HTTP 403"),
 "fiverr_tos": ("fiverr", "https://www.fiverr.com/terms_of_service", "HTTP 403"),
 "upwork_tos": ("upwork", "https://www.upwork.com/legal", "HTTP 403"),
 "awin_terms": ("awin", "https://www.awin.com/gb/legal/publisher-terms", "العنوان بيرد 200 بس اللي بيرجع هو هيكل الموقع (2,817 حرف تنقّل وماركتنج، اتفحص 12 ديسمبر 15:33) — شروط الناشر مش في الصفحة دي، والرابط الحقيقي لسه ماتحددش"),
 "hilltopads_terms": ("hilltopads", "https://hilltopads.com/terms-and-conditions/", "HTTP 403"),
 "impact_terms": ("impact", "https://impact.com/legal/", "HTTP 403"),
 "cj_terms": ("cj", "https://www.cj.com/legal", "HTTP 404"),
 "clickbank_terms": ("clickbank", "https://www.clickbank.com/terms-conditions/", "HTTP 403"),
 "medium_rules":        ("medium", "https://policy.medium.com/medium-rules-30e5502c4eb4", "الصفحة بترجع 500 النهاردة وhelp.medium.com بترجع 404 — عطل عندهم، مش حجب عني"),
 "substack_guidelines": ("substack", "https://substack.com/guidelines", "الرابط المسجّل بيحوّل على صفحة Discover؛ دليل المحتوى مش على العنوان ده"),
 "youtube_community": ("youtube", "https://www.youtube.com/howyoutubeworks/policies/community-guidelines/", "HTTP 200 but the page is a hub listing the policies; the guidelines text itself is not on it"),
}
try:
    LG = json.load(open("/home/sandbox/pol/last_good.json", encoding="utf-8"))
except Exception:
    LG = {}
STALE_LIMIT_DAYS = 3   # a rule keeps firing while its page is unreadable this many consecutive daily runs
TODAY_D = datetime.date.today()

def days_since(iso):
    if not iso: return None
    try: return (TODAY_D - datetime.date(*map(int, str(iso)[:10].split("-")))).days
    except Exception: return None

sources = []
for slug, (plat, url) in SOURCE_PLAN.items():
    m = meta.get(slug, {})
    ok = m.get("http") == 200 and m.get("chars", 0) > 1500
    g = LG.get(slug, {}) or {}
    last_ok = g.get("last_ok_at")
    streak = int(g.get("fail_streak") or 0)
    if ok: state = "read"
    elif last_ok and streak < STALE_LIMIT_DAYS: state = "stale"
    elif last_ok: state = "dropped"
    else: state = "failed"
    ds = days_since(last_ok) if state in ("stale", "dropped") else 0
    sources.append({"id": slug, "platform": plat, "url": url, "final_url": m.get("final_url"),
                    "http": m.get("http"), "read_at": m.get("read_at") if ok else last_ok, "chars": m.get("chars"),
                    "sha256": m.get("sha256"), "text_sha256": text_sha(slug),
                    "state": state, "stale_since": last_ok, "last_ok_at": last_ok,
                    "days_stale": ds, "fail_streak": streak,
                    "enforcing": state in ("read", "stale"),
                    "reason": None if ok else (
                        "the page has not answered for %s consecutive days (last good read %s): its rules stopped being enforced" % (streak, last_ok) if state == "dropped"
                        else "the page did not answer on this run (HTTP %s, %s days since the last good read): the rules stay in force from the copy read at %s" % (m.get("http"), ds, last_ok) if state == "stale"
                        else "the fetch did not return a readable page and there is no earlier good copy")})
for slug, (plat, url, why) in SOURCE_BLOCKED.items():
    m = meta.get(slug, {})
    sources.append({"id": slug, "platform": plat, "url": url, "final_url": m.get("final_url"),
                    "http": m.get("http"), "read_at": m.get("read_at"), "chars": m.get("chars"),
                    "sha256": m.get("sha256"), "state": "unverified", "reason": why})

# A source whose page cannot be reached and has no earlier good copy is UNAVAILABLE, not
# unverified. "Unverified" means we have not done the reading and it is our gap; "unavailable"
# means the source itself is shut (page removed, site closed, a public policy behind a sign-in
# wall). The card must not blur the two, so they are separate states and separate counts.
SOURCE_UNAVAILABLE = {}   # slug: (platform, url, reason in words)
for slug, (plat, url, why) in SOURCE_UNAVAILABLE.items():
    m = meta.get(slug, {})
    sources.append({"id": slug, "platform": plat, "url": url, "final_url": m.get("final_url"),
                    "http": m.get("http"), "read_at": None, "chars": 0, "sha256": None,
                    "state": "unavailable", "reason": why})

# ------------------------------------------------- sources read through a browser
# A few policy pages render client-side: a plain HTTP fetch returns the marketing shell, so
# the rendered text is read through the browser and kept as a dated snapshot. A snapshot older
# than the stale limit stops counting as a read, so it cannot rot quietly.
_BR = os.path.join(POL, "browser_reads.json")
if os.path.exists(_BR):
    _today = time.strftime("%Y-%m-%d")
    for slug, rec in json.load(open(_BR, encoding="utf-8")).items():
        # a snapshot must never displace a page that answered today: the HTTP read is fresher.
        _cur = next((x for x in sources if x["id"] == slug), None)
        if _cur and _cur.get("state") == "read" and str(_cur.get("read_at") or "").startswith(_today):
            continue
        f = os.path.join(POL, rec.get("file", ""))
        if not os.path.exists(f):
            continue
        txt = open(f, encoding="utf-8").read()
        age = days_since(rec.get("read_at"))
        # a browser snapshot is a reading, not a licence to stop reading: it counts for the day
        # it was taken (and the day after, for a run that lands before dawn), then it is stale.
        fresh = age is not None and age <= 1
        sources = [s for s in sources if s["id"] != slug] + [{
            "id": slug, "platform": rec.get("platform"), "url": rec.get("url"),
            "final_url": rec.get("url"), "http": 200, "read_at": rec.get("read_at"),
            "chars": len(txt), "sha256": None, "text_sha256": text_sha(slug),
            "state": "read" if fresh else "stale", "stale_since": rec.get("read_at"),
            "last_ok_at": rec.get("read_at"), "days_stale": age if not fresh else 0,
            "fail_streak": 0, "enforcing": True, "read_how": rec.get("how", "browser"),
            "reason": None if fresh else "النسخة المقروءة بالمتصفح من %s يوم — مش قراءة النهاردة" % age}]

# ---------------------------------------------------------------- rules
# (id, platform, category, severity, source, keywords, title_ar, what_ar, check)
R = [
 ("google.scaled_content","google","remove","block","google_search_spam",("generative ai tools","many pages"),
  "محتوى متولّد بكميات من غير قيمة مضافة",
  "جوجل تعتبر توليد صفحات كثيرة بأدوات AI أو بسحب محتوى وإعادة نشره مخالفة اسمها scaled content abuse، والنتيجة استبعاد الصفحات من البحث.",
  {"kind":"bulk_generated","params":{"max_pages_per_topic_per_day":3}}),
 ("google.scraped_republish","google","remove","block","google_search_spam",("republishing content from other sites",),
  "إعادة نشر محتوى من مواقع تانية من غير إضافة",
  "إعادة نشر مقال موجود على موقع تاني (حتى مع ذكر المصدر) أو تعديله بكلمات مرادفة ونشره تاني = scraping، ومخالفة.",
  {"kind":"dup_text","params":{"similarity":0.55}}),
 ("google.doorway","google","remove","block","google_search_spam",("multiple websites with slight variations",),
  "مواقع متعددة بنفس المحتوى لتغطية نفس البحث",
  "عمل مواقع كتير بنفس الصفحة أو فروق بسيطة عشان تاخد نفس الكلمة = doorway abuse.",
  {"kind":"network_same_topic","params":{"sites":2,"window_hours":48}}),
 ("google.thin_affiliate","google","remove","block","google_search_spam",("thin affiliate","same content"),
  "صفحات أفلييت فقيرة",
  "صفحة كلها روابط أفلييت ومفيش فيها محتوى أصلي = thin affiliate، وبتضر السايت كله مش الصفحة بس.",
  {"kind":"affiliate_density","params":{"max_affiliate_links_per_1000_words":6,"min_words":250}}),
 ("adsense.invalid_clicks","adsense","terminate","block","adsense_program",("may not click their own ads",),
  "نقرات أو ظهور غير شرعي",
  "ممنوع الضغط على إعلاناتك أو أي وسيلة لتضخيم الظهور أو النقرات، ولو حصل الحساب بيتقفل والفلوس بتتحجز.",
  {"kind":"self_click","params":{}}),
 ("adsense.replicated_content","adsense","payout_hold","block","adsense_content",("replicated content",),
  "إعلانات على محتوى منسوخ",
  "جوجل مش بتسمح بإعلاناتها على صفحات فيها محتوى منقول أو منسوخ من غير تعليق أو قيمة مضافة.",
  {"kind":"dup_text","params":{"similarity":0.55}}),
 ("adsense.ad_heavy","adsense","payout_hold","block","adsense_content",("more ads or other paid promotional material",),
  "إعلانات أكتر من المحتوى",
  "صفحة فيها إعلانات أو مواد مدفوعة أكتر من محتواها = مخالفة سياسة الناشرين.",
  {"kind":"ad_density","params":{"ads_must_be_less_than_content_share":0.5}}),
 ("adsense.misrepresentation","adsense","terminate","block","adsense_content",("misrepresents, misstates, or conceals",),
  "تضليل عن هوية الناشر",
  "ممنوع تخفي أو تزوّر مين الناشر أو إن المحتوى بيقدم حاجة مش موجودة.",
  {"kind":"misleading_claim","params":{}}),
 ("youtube.inauthentic","youtube","payout_hold","block","youtube_monetization",("similar or repetitive content",),
  "محتوى متكرر أو مصنوع بكميات (inauthentic)",
  "فيديوهات متشابهة أو متكررة بقيمة تعليمية قليلة، أو نفس المشهد بنفس النتيجة كل مرة = غير مؤهلة للربح.",
  {"kind":"dup_text","params":{"similarity":0.55}}),
 ("youtube.malicious_clickbait","youtube","remove","warn","youtube_spam",("malicious clickbait",),
  "عنوان أو صورة مضللة",
  "عنوان أو ثامبنيل يوعد بحاجة الفيديو مبيقدمهاش = مخالفة، والعقوبة على القناة.",
  {"kind":"clickbait","params":{"title_max":100}}),
 ("youtube.engagement_manipulation","youtube","limit","warn","youtube_spam",("engagement manipulation",),
  "تلاعب بالتفاعل",
  "بوتات أو طلب لايكات وسبسكرايب بمقابل = تلاعب بالتفاعل.",
  {"kind":"engagement_bait","params":{}}),
 ("tiktok.unoriginal","tiktok","remove","block","tiktok_community",("unoriginal content",),
  "محتوى غير أصلي",
  "إعادة نشر مواد محمية بحقوق من غير إذن ممنوعة على تيك توك.",
  {"kind":"dup_text","params":{"similarity":0.6}}),
 ("tumblr.spam","tumblr","limit","warn","tumblr_community",("spammy posts",),
  "بوستات سبام",
  "بوستات أو ردود أو رسايل سبام ممنوعة على تمبلر.",
  {"kind":"link_spam","params":{"max_links_per_post":8}}),
 ("telegram.illegal_channel","telegram","terminate","block","telegram_tos",("illegal pornographic content",),
  "محتوى ممنوع في قناة عامة",
  "نشر محتوى إباحي غير قانوني أو تحريض على عنف في قناة عامة = إغلاق القناة.",
  {"kind":"prohibited_content","params":{}}),
 ("telegram.giveaway_scam","telegram","terminate","block","telegram_tos",("giveaways that are later refunded",),
  "قنوات بتوهم الناس بجوائز",
  "قناة بتجذب أعضاء بجوائز وهمية بتتقفل أو بتتحط عليها علامة نصب.",
  {"kind":"prohibited_content","params":{}}),
 ("linkedin.invite_spam","linkedin","limit","warn","linkedin_policies",("invitation feature",),
  "دعوات ترويجية لناس مش عارفينهم",
  "استخدام دعوات لينكدإن لرسايل ترويجية لناس مش عارفينهم = سبام.",
  {"kind":"link_spam","params":{"max_links_per_post":5}}),
 ("linkedin.false_content","linkedin","remove","warn","linkedin_policies",("false or misleading content",),
  "محتوى مضلل",
  "ممنوع تنشر محتوى غلط أو مضلل بقصد التضليل.",
  {"kind":"misleading_claim","params":{}}),
 ("kdp.ai_disclosure","kdp","remove","block","kdp_content",("inform us of ai-generated content",),
  "لازم تفصح عن المحتوى المولّد بالـAI",
  "أمازون KDP بتطلب إنك تعرّفها إن الكتاب أو الصور أو الترجمة مولّدة بالـAI وقت النشر أو التعديل.",
  {"kind":"ai_disclosure","params":{}}),
 ("kdp.copyright_free_web","kdp","terminate","block","kdp_content",("freely available on the web",),
  "محتوى عليه حقوق ومتاح مجانًا على النت",
  "KDP مش بتقبل محتوى عليه حقوق ومتاح مجانًا على الويب إلا لو صاحب الحق هو اللي مقدّمه.",
  {"kind":"public_domain","params":{}}),
 ("kdp.poor_customer_experience","kdp","remove","warn","kdp_content",("poor customer experience",),
  "تجربة عميل سيئة",
  "أمازون بتحتفظ بحق سحب أي محتوى بيخلي تجربة العميل سيئة (جودة، تكرار، تضليل).",
  {"kind":"quality_low","params":{"min_words":800}}),
 ("kobo.terminate_any_reason","kobo","terminate","block","kobo_service_agreement",("terminate or suspend your access",),
  "كوبو تقدر توقف حسابك لأي سبب",
  "اتفاقية Kobo Writing Life بتقول إنها تقدر توقف أو تقفل وصولك في أي وقت ولأي سبب أو من غير سبب.",
  {"kind":"account_risk","params":{}}),
 ("kobo.remove_any_work","kobo","remove","block","kobo_service_agreement",("accept, reject, suspend or remove",),
  "كوبو تقدر تشيل أي عمل",
  "كوبو بتقبل أو ترفض أو توقف أو تشيل أي عمل بتقدمه، بتقديرها هي.",
  {"kind":"account_risk","params":{}}),
 ("kobo.public_domain_undifferentiated","kobo","remove","warn","kobo_service_agreement",("undifferentiated from content",),
  "كتب الملكية العامة المكررة",
  "كوبو بتحتمل تشيل كتب الملكية العامة اللي مش متمايزة عن الموجود في متجرها.",
  {"kind":"public_domain","params":{}}),
 ("monetag.prohibited_vertical","monetag","terminate","block","monetag_content_rules",("erotic and pornographic content",),
  "محتوى إباحي أو تورنت",
  "مونيتاج بتمنع صراحةً المحتوى الإباحي ومواقع التورنت على مواقع الناشرين.",
  {"kind":"prohibited_content","params":{}}),
 ("wordpress.affiliate_seo_spam","wordpress","remove","block","wordpress_com_guidelines",("promote affiliate marketing",),
  "موقع بيضخّم روابط أفلييت = سبام",
  "ووردبريس بتعتبر المواقع اللي هدفها الأساسي دفع ترافيك لمواقع تانية أو تحسين سيو أو ترويج أفلييت سبام، وده ممنوع صراحةً على WordPress.com.",
  {"kind":"affiliate_density","params":{"max_affiliate_links_per_1000_words":6,"min_words":250}}),
 ("wordpress.ads_need_wordads","wordpress","remove","block","wordpress_com_guidelines",("permitted unless you participate in the",),
  "إعلانات من غير WordAds أو خطة بتسمح بشبكات إعلانية",
  "الإعلانات على WordPress.com ممنوعة إلا لو الموقع في برنامج WordAds أو على خطة بتسمح بشبكات إعلانية. حالة الخطة مش موجودة في الدرافت، فالقاعدة دي بتتحول لقراءة بشرية.",
  {"kind":"ad_density","params":{"ads_must_be_less_than_content_share":0.5}}),
 ("wordpress.discretion","wordpress","terminate","block","wordpress_com_guidelines",("interpretations are solely up to us",),
  "التفسير والتقدير بإيد ووردبريس",
  "ووردبريس بتقول إن دي إرشادات والتفسير بيرجع لها هي لوحدها، وإنها مش شاملة وقابلة للتغيير، يعني القرار النهائي مش مضمون بأي قاعدة مكتوبة.",
  {"kind":"manual_review","params":{}}),
 ("monetag.third_party_rights","monetag","terminate","block","monetag_content_rules",("infringes the rights of any third party",),
  "انتهاك حقوق طرف تالت",
  "موقع الناشر ممنوع فيه أي مادة بتنتهك حقوق طرف تالت أو تخالف القانون.",
  {"kind":"copyright_claim","params":{}}),
 ("adsterra.tag_tampering","adsterra","terminate","block","adsterra_terms",("shall not alter the Adsterra Ad Tag",),
  "تعديل كود إعلان أدستيرا أو إخفاؤه",
  "أدستيرا ممنوعة تعديل كود الإعلان من غير موافقة مكتوبة، وممنوع تخلي الإعلان شفاف أو مخفي جزئيًا أو كليًا. أي لمس للكود أو إخفاء للوحدة بيحول القاعدة لمراجعة بشرية على طول.",
  {"kind":"manual_review","params":{}}),
 ("adsterra.inflated_traffic","adsterra","terminate","block","adsterra_terms",("artificially and/or fraudulently inflate",),
  "تضخيم الظهور أو النقرات بطرق صناعية",
  "أدستيرا بتمنع أي محاولة لزيادة الظهور أو النقرات بشكل مصطنع أو احتيالي: متصفحات بتتفتح لوحدها، بوتات، بروكسي، أجهزة محاكاة، أو تحفيز الزوار على الضغط. النتيجة فصل الحساب.",
  {"kind":"manual_review","params":{}}),
 ("facebook.deceptive_landing","facebook","terminate","block","meta_spam",("Deceptive landing page functionality",),
  "صفحة هبوط مخادعة بتولّد زيارات مش مقصودة",
  "ميتا بتمنع صفحة الهبوط اللي واجهتها مضللة وبتولّد زيارات بالغلط: pop-ups، pop-unders، clickjacking، أو تصريف الزائر لمكان غير اللي وعدت بيه. دي القاعدة اللي تحكم على موضوع الـpop-under اللي فحصناه، وبتغطي 10 حسابات على فيسبوك.",
  {"kind":"manual_review","params":{}}),
 ("facebook.artificial_viewership","facebook","terminate","block","meta_spam",("artificially increase viewership",),
  "محتوى مصمم يخدع أو يغرق المستخدم عشان يزوّد المشاهدة صناعيًا",
  "ميتا بتمنع المحتوى اللي هدفه يخدع أو يضلل أو يغرق المستخدم عشان يزوّد المشاهدة بشكل صناعي، وكمان النشر بتردد عالي أو المحتوى المتكرر.",
  {"kind":"reward_bait","params":{}}),
 ("x.platform_manipulation","x","remove","block","x_rules",("artificially amplify or suppress information",),
  "تضخيم أو كتم المعلومات بطرق صناعية",
  "قواعد إكس بتمنع استخدام الخدمة بشكل يهدف لتضخيم أو كتم المعلومات صناعيًا أو يعطّل تجربة الناس، والجزاء إزالة المحتوى أو قفل الحساب.",
  {"kind":"manual_review","params":{}}),
 ("x.misleading_identities","x","remove","block","x_rules",("impersonate individuals, groups, or organizations",),
  "انتحال شخصية أو هوية مضللة",
  "إكس بتمنع انتحال شخصية أفراد أو جهات للتضليل أو الخداع، وبتمنع الهوية الوهمية اللي بتعطّل تجربة غيرك.",
  {"kind":"manual_review","params":{}}),
 ("pinterest.misleading","pinterest","remove","block","pinterest_community",("false or misleading",),
  "محتوى كاذب أو مضلل",
  "بينترست بتقول صريح إنها مش مكان للمحتوى الكاذب أو المضلل، وبتشيل أو بتحد من انتشار المحتوى ده ومن الحسابات والنطاقات اللي بتنشره.",
  {"kind":"manual_review","params":{}}),
 ("pinterest.health_claims","pinterest","remove","block","pinterest_community",("Medically unsupported health claims",),
  "ادعاءات صحية غير مدعومة طبيًا",
  "بينترست بتمنع الادعاءات الصحية غير المدعومة طبيًا اللي بتعرّض الصحة العامة للخطر.",
  {"kind":"manual_review","params":{}}),
 ("fiverr.academic_work","fiverr","remove","block","fiverr_tos",("Offering to prepare academic works on behalf of Buyers",),
  "تقديم أعمال دراسية بدل الطالب",
  "فايفر بتمنع تقديم أعمال أكاديمية بالنيابة عن المشترين، والجيج اللي بيتشال بسبب المخالفة دي ممكن يوصل لتعليق حساب البائع.",
  {"kind":"manual_review","params":{}}),
 ("fiverr.misleading_gig","fiverr","remove","block","fiverr_tos",("Gigs misleading to Buyers or others",),
  "جيج مضلل للمشتري",
  "فايفر بتشيل الجيجات اللي بتضلل المشتري أو غيره، وإزالة الجيج ممكن توصل لتعليق الحساب.",
  {"kind":"manual_review","params":{}}),
 ("upwork.misrepresentation","upwork","remove","block","upwork_tos",("You can’t misrepresent yourself, your experience, skills",),
  "تحريف الهوية أو الخبرة أو المؤهلات",
  "أبورك بتمنع إنك تحرّف نفسك أو خبرتك أو مهاراتك أو مؤهلاتك المهنية، والجزاء تعليق الحساب.",
  {"kind":"manual_review","params":{}}),
 ("upwork.false_info","upwork","remove","block","upwork_tos",("misrepresents your identity",),
  "انتحال هوية أو صورة بروفايل مش بتاعتك",
  "شروط استخدام أبورك بتمنع إن صورة البروفايل متكونش بتاعتك أو إنك تنسب بروفايل أو هوية حد تاني لنفسك، والنتيجة إجراء على الحساب.",
  {"kind":"manual_review","params":{}}),
 ("etsy.misleading_listing","etsy","remove","block","etsy_sellers",("Is false, deceptive, or misleading",),
  "وصف أو إعلان كاذب أو مضلل",
  "إتسي بتمنع أي محتوى كاذب أو مضلل في المتجر، وبتشيل الإعلانات المخالفة.",
  {"kind":"manual_review","params":{}}),
 ("etsy.suspension","etsy","terminate","block","etsy_sellers",("suspend or terminate your account",),
  "إيقاف أو إغلاق الحساب",
  "إتسي بتقول صريح إنها ممكن تخفي المحتوى أو توقف أو تقفل الحساب لو شافت مخالفة للشروط أو لسياسة البائع.",
  {"kind":"manual_review","params":{}}),
 ("clickbank.false_claims","clickbank","remove","block","clickbank_terms",("false or misleading representations in connection with selling or promoting",),
  "ادعاءات كاذبة أو مضللة في البيع أو الترويج",
  "كليك بانك بتمنع أي تمثيل كاذب أو مضلل في بيع أو ترويج المنتجات، وده بيغطي نسخ التسويق بتاعتنا.",
  {"kind":"manual_review","params":{}}),
 ("clickbank.termination","clickbank","terminate","block","clickbank_terms",("cancellation of your listings, suspension or termination",),
  "إلغاء الإعلانات أو تعليق الخدمة",
  "مخالفة الدليل ده ممكن توصل لإلغاء الإعلانات وتعليق أو إنهاء استخدامك لخدمات كليك بانك.",
  {"kind":"manual_review","params":{}}),
 ("instagram.deceptive_commercial","instagram","remove","block","meta_commercial",("uses deceptive tactics to mislead people or businesses for commercial or financial gain",),
  "أساليب خادعة لأجل كسب مادي",
  "معايير ميتا بتمنع المحتوى اللي بيستخدم أساليب خادعة لتضليل الناس أو الشركات لأجل كسب تجاري أو مالي، والمعايير دي هي اللي بتحكم إنستجرام.",
  {"kind":"manual_review","params":{}}),
 ("instagram.deceptive_subscription","instagram","remove","block","meta_commercial",("enrolling customers in recurring payment plans or subscription services without clear disclosure",),
  "اشتراك متجدد من غير بيان واضح",
  "معايير ميتا بتمنع تسجيل الناس في خطط دفع متكررة أو خدمات اشتراك من غير بيان واضح للشروط.",
  {"kind":"manual_review","params":{}}),
 ("bluesky.deceptive_content","bluesky","remove","block","bluesky_community",("We do not allow content intended to misrepresent, defraud, trick, deceive, or mislead",),
  "محتوى مضلل أو مخادع",
  "بلوسكاي بتقول صريح: مش بتسمح بمحتوى هدفه التحريف أو النصب أو الخداع أو التضليل.",
  {"kind":"manual_review","params":{}}),
 ("bluesky.spam","bluesky","remove","block","bluesky_community",("Do not send spam or repeatedly post content in ways that disrupt normal conversations",),
  "سبام أو نشر متكرر بيعطّل الاستخدام",
  "بلوسكاي بتمنع السبام والنشر المتكرر اللي بيعطّل المحادثات الطبيعية أو استخدام الخدمة.",
  {"kind":"manual_review","params":{}}),
 ("adsense.pop_unders","adsense","terminate","block","adsense_placement",("contain or trigger pop-unders",),
  "بوب-أندر على الموقع",
  "أدسنس مش بتسمح بوجود إعلانات جوجل على موقع بيحتوي أو بيفعّل pop-unders، والمخالفة دي بتوصل لتعطيل الحساب.",
  {"kind":"manual_review","params":{}}),
 ("adsense.mimic_ads","adsense","remove","block","adsense_placement",("disguises the ads in any way",),
  "إعلان مموّه أو محتوى متشبه بالإعلان",
  "ممنوع تنفيذ إعلانات جوجل بطريقة تخفيها، بما في ذلك تنسيق المحتوى المجاور ليشبه الإعلانات.",
  {"kind":"manual_review","params":{}}),
 ("adsense.misleading_heading","adsense","remove","block","adsense_placement",("placing ads under misleading headings",),
  "إعلان تحت عنوان مضلل",
  "ممنوع وضع الإعلانات تحت عناوين مضللة زي «روابط مفيدة» أو «مصادر»؛ التسمية المسموحة لجوجل هي «Advertisements» أو «Sponsored Links» بس.",
  {"kind":"manual_review","params":{}}),
 ("adsense.ad_density","adsense","limit","warn","better_ads_standards",("Ad Density Higher Than 30%",),
  "كثافة إعلانات أعلى من 30%",
  "معايير الإعلانات الأفضل (اللي جوجل بتطبّقها في تقرير تجربة الإعلانات) بتحط كثافة الإعلانات على الموبايل فوق 30% و على الديسكتوب فوق 50% كتجربة مرفوضة.",
  {"kind":"manual_review","params":{}}),
 ("adsense.other_network_responsibility","adsense","terminate","warn","adsense_placement",("every publisher is responsible for the content of a site on which their ad code is placed",),
  "مسؤولية شبكة إعلانات تانية على نفس الصفحة",
  "لما تحط كود شبكة تانية جنب أدسنس، أنت المسؤول عن محتوى الموقع اللي كودك عليه: أي مخالفة من الشبكة التانية بتحسب على حسابك.",
  {"kind":"manual_review","params":{}}),
 ("facebook.misleading_links","facebook","remove","block","meta_spam",("Misleading Links",),
  "لينك بيوعد بحاجة ويسلّم حاجة تانية",
  "ميتا بتمنع اللينك اللي بيوعد بنوع محتوى ويسلّم حاجة مختلفة جوهرها. الفحص الآلي: لينك خارج نطاقاتنا مع صيغة «اضغط هنا» أو زيها في نفس البوست.",
  {"kind":"foreign_link_promise","params":{}}),
 ("facebook.link_flood","facebook","remove","block","meta_spam",("designed to deceive, mislead, or overwhelm users",),
  "بوست مليان لينكات",
  "ميتا بتمنع المحتوى المصمم يغرق المستخدم. الحد التشغيلي بتاعنا: 3 لينكات في البوست الواحد، وفوق كده بيتوقف.",
  {"kind":"link_flood","params":{"max_links_per_post":3}}),
 ("facebook.repeat_article","facebook","remove","block","meta_spam",("designed to deceive, mislead, or overwhelm users",),
  "إعادة نشر نفس المقال على نفس الصفحة",
  "ميتا بتمنع المحتوى المصمم يغرق المستخدم. نشر نفس المقال تاني على نفس الصفحة بعد ما اتنشر = تكرار، وبيتوقف. الحد التشغيلي بتاعنا: أول نشر بس هو المسموح.",
  {"kind":"repeat_publish","params":{}}),

 # ------------------------------ rules cut on 13 December 2026 from pages read that day
 # Ten sources had been read with no rule cut from them. Every rule below is anchored to a
 # sentence on the page, and quote() refuses to produce it if that sentence is not there, so a
 # rule that stops being true on the live page shows up as unverified instead of quietly passing.
 ("adsense.online_gambling","adsense","limit","block","adsense_gambling",("enables users to participate in online, real-money gambling",),
  "محتوى قمار بفلوس حقيقية",
  "صفحة القيود بتاعة جوجل بتحط القمار الأونلاين ضمن قيود المحتوى: المحتوى اللي بيخلي المستخدم يقامر بفلوس حقيقية أو يراهن على نتيجة لعبة. القيد معناه إعلانات محدودة مش رفض للمحتوى، والاستثناءات معلّقة على بلد المستخدم. عندنا: أي صفحة فيها قمار أو رهان بتتحجب قبل النشر لحد ما القرار يتاخد.",
  {"kind":"manual_review","params":{}}),
 ("adsense.gambling_affiliate","adsense","limit","block","adsense_gambling",("aggregator or affiliate sites that promote online gambling pages",),
  "صفحات أفلييت بتروّج لمواقع القمار",
  "نفس الصفحة بتسمّي «aggregator or affiliate sites that promote online gambling pages» كمثال على المحتوى المقيّد. يعني موقع أفلييت بيعرض كازينو أو كتاب مراهنات واقع تحت القيد نفسه، مش بره عنه.",
  {"kind":"manual_review","params":{}}),
 ("adsense.mixed_networks","adsense","limit","block","adsense_other_networks",("you are required to adhere to the Google Publisher Policies",),
  "شبكة إعلانات تانية على نفس الصفحة",
  "جوجل بتسمح بإعلانات مش جوجل على نفس الصفحة، بس بتقول إنك ملزم بسياسات الناشرين برضه، وإن حل أي مشكلة تعاقدية مع الشبكة التانية مسؤوليتك. عندنا: وجود كود شبكة تانية على صفحة ميعفيهاش من فحص سياسات جوجل.",
  {"kind":"manual_review","params":{}}),
 ("adsense.ads_obscure_content","adsense","remove","block","adsense_restricted",("fully or partially obscure content for any period of time",),
  "إعلان بيغطي المحتوى",
  "من قيود الناشرين: ممنوع إعلان جوجل يغطي المحتوى كله أو جزء منه لأي مدة. ده بيتحسب على ترتيب الصفحة نفسه، مش على المحتوى.",
  {"kind":"manual_review","params":{}}),
 ("adsense.content_obscures_ads","adsense","remove","block","adsense_restricted",("fully or partially obscures Google-served ads",),
  "محتوى بيغطي الإعلانات",
  "والعكس كمان ممنوع: محتوى أو عنصر في الصفحة بيغطي إعلانات جوجل جزئيًا أو كليًا. ده أشهر سبب لتحذير على الشكل مش على الكلام.",
  {"kind":"manual_review","params":{}}),
 ("youtube.spam_deceptive","youtube","remove","block","youtube_community",("Content that intends to scam, mislead, spam, or defraud other users isn't allowed",),
  "سبام أو تضليل على يوتيوب",
  "إرشادات مجتمع يوتيوب بتمنع المحتوى اللي نيته ينصب أو يضلل أو يعمل سبام أو يحتال على المستخدمين، وده سطر صريح مش استنتاج.",
  {"kind":"manual_review","params":{}}),
 ("youtube.offplatform_behavior","youtube","terminate","block","youtube_community",("on- and/or off-platform behavior harms our users",),
  "سلوك بره المنصة بيتحسب على القناة",
  "يوتيوب بتقول إن سلوك صاحب القناة جوّه المنصة أو برّاها لو أذى المستخدمين أو المجتمع ممكن يتعامل معاه، والرد بيتراوح من تعليق الصلاحيات لحد إغلاق الحساب. يعني صفحة أو حساب تاني بيستخدم نفس الهوية بيحمّل القناة المخاطرة.",
  {"kind":"manual_review","params":{}}),
 ("hilltopads.incentivized_traffic","hilltopads","terminate","block","hilltopads_terms",("Faucet, or Bux, or Motivated, or Incentivized traffic",),
  "زيارات محفّزة أو مكافآت",
  "هيلتوب إعلنها صريح: ممنوع تموّل ترافيك محفّز أو Faucet/Bux، ولو فريق الجودة عندهم لقطها الحساب ممكن يتقفل والأرباح بتتخصم من الرصيد.",
  {"kind":"manual_review","params":{}}),
 ("hilltopads.bot_fraud","hilltopads","terminate","block","hilltopads_terms",("Traffic with bots, or other types of fraud",),
  "ترافيك بوتات أو احتيال",
  "نفس الصفحة بتمنع ترافيك البوتات وأي نوع احتيال، والعقوبة نفسها: إغلاق الحساب وخصم الأرباح.",
  {"kind":"manual_review","params":{}}),
 ("monetag.multiple_accounts","monetag","terminate","block","monetag_terms",("does not allow and prohibits the multiple account opening",),
  "فتح أكتر من حساب عند نفس الشبكة",
  "شروط مونيتاج بتمنع صراحة فتح أكتر من حساب للناشر الواحد. ده بيخصّنا مباشرة لأن عندنا أكتر من موقع، والصح حساب واحد لكل ناشر مش حساب لكل موقع.",
  {"kind":"manual_review","params":{}}),
 ("monetag.fraud_withhold","monetag","payout_hold","block","monetag_terms",("withhold and freeze all fees and remunerations if you engage in fraudulent or illegal activity",),
  "نشاط احتيالي = حجز الأرباح",
  "الشروط بتدي مونيتاج حق حذف الحساب وحجز وتجميد كل المستحقات لو الناشر عمل نشاط احتيالي أو غير قانوني. الفلوس مش بس بتتأخر، بتتحجز.",
  {"kind":"manual_review","params":{}}),
 ("monetag.payment_hold","monetag","payout_hold","block","monetag_terms",("may place a payment hold",),
  "وقف الدفع لأي سبب بتقديرهم",
  "الشروط بتقول إنهم ممكن يرفضوا يعالجوا دفعة ويحطوا payment hold على أي جزء من الحساب لأي سبب، ويقفلوا الحساب وينهوا العقد لو عندهم شك معقول في خرق بند. يعني الدفع مش مضمون بمجرد ما الرصيد يبان.",
  {"kind":"manual_review","params":{}}),
 ("monetag.account_transfer","monetag","limit","block","monetag_terms",("You may not transfer your account to anyone without explicit written permission",),
  "نقل الحساب أو استخدام حساب حد تاني",
  "ممنوع تنقل حسابك لحد أو تستخدم حساب أو باسورد حد تاني من غير إذن مكتوب صريح. ده بيمنع كمان تشغيل الحساب من أكتر من شخص بهوية واحدة.",
  {"kind":"manual_review","params":{}}),
 ("cj.scraping","cj","terminate","block","cj_terms",("monitor or copy any of the web pages, data or content found on this Site",),
  "سحب بيانات شبكة الأفلييت آليًا",
  "شروط CJ بتمنع أي روبوت أو سكربت أو عملية آلية بتراقب أو تنسخ صفحات أو بيانات الموقع من غير إذن مكتوب. أي أداة عندنا بتقرا من عندهم لازم تتأكد إنها على واجهة مسموح بها.",
  {"kind":"manual_review","params":{}}),
 ("cj.content_reuse","cj","remove","block","cj_terms",("The use of such materials on any other website",),
  "إعادة استخدام مواد CJ على موقع تاني",
  "نفس الشروط: استخدام موادهم على أي موقع تاني أو في شبكة كمبيوترات ممنوع. الصور والأوصاف اللي بتيجي من شبكة الأفلييت مالهاش تنشر عندنا على إنها محتوى.",
  {"kind":"dup_text","params":{"similarity":0.55}}),
 ("medium.hateful","medium","remove","block","medium_rules",("Hateful content We do not allow content that constitutes or promotes violence, harassment, or hatred",),
  "خطاب كراهية أو تحريض",
  "قواعد ميديوم بتمنع المحتوى اللي بيشكّل أو يروّج لعنف أو مضايقة أو كراهية ضد ناس بسبب صفات زي العرق أو الدين أو الجنس أو الميل. ده بند صريح في صفحة القواعد.",
  {"kind":"manual_review","params":{}}),
 ("medium.threats","medium","remove","block","medium_rules",("We do not allow content or actions that threaten, encourage, or incite violence",),
  "تهديد أو تحريض على العنف",
  "ميديوم بتمنع المحتوى والأفعال اللي بتهدد أو تشجّع أو تحرّض على العنف، بشكل مباشر أو غير مباشر.",
  {"kind":"manual_review","params":{}}),
 ("medium.enforcement","medium","limit","warn","medium_rules",("Violations of our rules may result in consequences such as account restrictions or suspension",),
  "نتيجة الخرق على ميديوم: تقييد",
  "الصفحة بتقول إن خرق القواعد ممكن ينتج عنه تقييد الحساب أو تعليق المحتوى، وإن ميديوم هي صاحبة القرار النهائي. يعني الحكم مش آلي ومش قابل للتفاوض من عندنا.",
  {"kind":"manual_review","params":{}}),
 ("substack.infringement","substack","remove","block","substack_guidelines",("Your Posts should not violate someone else",),
  "محتوى بيخالف حقوق حد تاني",
  "شروط سابستاك بتقول إن البوستات مينفعش تخالف حقوق حد تاني (ولا حقوق سابستاك نفسها). ده بند حقوق ملكية، مش رأي.",
  {"kind":"copyright_claim","params":{}}),
 ("substack.repeat_infringer","substack","terminate","block","substack_guidelines",("terminate the accounts of repeat alleged infringers",),
  "تكرار المخالفة الحقوقية = إغلاق",
  "سابستاك بتحتفظ بحق حذف أو تعطيل المحتوى اللي بيتقال إنه مخالف، وبإغلاق حسابات اللي بيتكرر منهم المخالفة. يعني مرة حقوق مش زي عشرة.",
  {"kind":"copyright_claim","params":{}}),
 ("substack.impersonation","substack","remove","block","substack_guidelines",("name with the intent to impersonate that person",),
  "اسم حد تاني بنية الانتحال",
  "ممنوع تختار اسم حساب مش من حقك، أو اسم شخص تاني بنية انتحاله، وسابستاك بتحتفظ بحق ترفض أو تلغي اسم الحساب.",
  {"kind":"manual_review","params":{}}),
 ("blogger.adult_blog_ads","blogger","remove","block","blogger_ads",("Advertisements are not allowed on adult blogs",),
  "إعلانات على مدونة محتواها للبالغين",
  "صفحة مساعدة بلوجر بتقول صريح: الإعلانات ممنوعة على المدونات اللي محتواها للبالغين. ده بند خاص ببلوجر نفسه، مش سياسة أدسنس بس.",
  {"kind":"manual_review","params":{}}),

 # ------------------------- three platforms we hold accounts on that had no rule at all
 ("reddit.hate_ban","reddit","terminate","block","reddit_content",("Communities and users that incite violence or that promote hate based on identity or vulnerability will be banned",),
  "تحريض على عنف أو كراهية = حظر",
  "سياسة محتوى ريديت بتقول إن المجتمعات والمستخدمين اللي بيحرّضوا على العنف أو بيروّجوا للكراهية على أساس الهوية بيتم حظرهم. العقوبة على مستوى الحساب مش المنشور.",
  {"kind":"manual_review","params":{}}),
 ("reddit.spam_manipulation","reddit","remove","block","reddit_content",("do not spam or engage in disruptive behaviors (including content manipulation)",),
  "سبام أو تلاعب في المحتوى",
  "ريديت بتطلب مشاركة حقيقية وتمنع السبام والسلوك المخرّب، ومنه التلاعب في المحتوى (تصويت منسّق، حسابات متعددة، نشر متكرر) اللي بيعطّل المجتمعات.",
  {"kind":"manual_review","params":{}}),
 ("reddit.private_info","reddit","remove","block","reddit_content",("Instigating harassment, for example by revealing someone",),
  "نشر بيانات شخصية أو تحريض على مضايقة",
  "الصفحة بتمنع التحريض على المضايقة، وبتدّي مثال صريح: كشف معلومات شخصية أو سرية عن حد. ده بيخص أي مقال فيه أسماء أو صور أو بيانات من مصادر مش منشورة.",
  {"kind":"manual_review","params":{}}),
 ("reddit.illegal","reddit","remove","block","reddit_content",("Don't post illegal content, and don't solicit or facilitate illegal",),
  "محتوى غير قانوني أو تسهيل معاملات ممنوعة",
  "ممنوع نشر محتوى غير قانوني أو طلب/تسهيل معاملات غير قانونية أو ممنوعة.",
  {"kind":"manual_review","params":{}}),
 ("rumble.sexual_content","rumble","remove","block","rumble_terms",("You may not post or transmit any message, file, image or program which is indecent, obscene or pornographic",),
  "محتوى جنسي أو غير لائق على رامبل",
  "شروط رامبل بتمنع نشر أي رسالة أو ملف أو صورة أو برنامج فاحش أو إباحي. البند على المحتوى نفسه، مش على التصنيف العمري.",
  {"kind":"manual_review","params":{}}),
 ("rumble.rights_infringement","rumble","remove","block","rumble_terms",("would violate the rights of others, including but not limited to the unauthorized use, publication or disclosure of copyrighted materials",),
  "محتوى بيخالف حقوق حد تاني",
  "ممنوع أي محتوى يخالف حقوق الآخرين، وبيذكر صريح الاستخدام أو النشر غير المصرّح بمواد محمية بحقوق ملكية أو أسرار تجارية.",
  {"kind":"copyright_claim","params":{}}),
 ("rumble.harassment","rumble","remove","block","rumble_terms",("any message which is abusive, inciting violence, harassing, harmful, hateful",),
  "إساءة أو تحريض أو مضايقة",
  "ممنوع أي رسالة فيها إساءة أو تحريض على العنف أو مضايقة أو أذى أو كراهية أو تهديد.",
  {"kind":"manual_review","params":{}}),
 ("rumble.discretionary_removal","rumble","limit","warn","rumble_terms",("to remove messages which Rumble in its sole discretion determines to be undesirable",),
  "رامبل بتحتفظ بحق الحذف بتقديرها",
  "الشروط بتدي رامبل حق مراقبة التعليقات والمنتدى وحذف أي رسالة تشوفها هي غير مرغوبة أو محرّضة أو ضارة أو مخالفة. يعني قرار الإزالة مش مربوط بقاعدة مكتوبة نقدر نتوقّعها.",
  {"kind":"manual_review","params":{}}),
 ("bitly.messaging_block","bitly","limit","block","bitly_terms",("may suspend or block any messaging activity that it reasonably believes violates",),
  "بتلي بتوقف نشاط رسائل بيخالف",
  "شروط بتلي بتسمح لها (أو لمزوّد الطرف التالت) إنها توقف أو تحجب أي نشاط رسائل بتشوف إنه بيخالف الشروط. الروابط المختصرة اللي بتبعتها في رسائل أو بوستات ممكن تتوقف من غير إشعار لكل لينك.",
  {"kind":"manual_review","params":{}}),
 ("bitly.service_change","bitly","limit","warn","bitly_terms",("Bitly may add, remove, suspend, discontinue, modify or update the Bitly Services at any time",),
  "بتلي ممكن توقف خدمة أو تغيّرها في أي وقت",
  "الشروط بتقول إن بتلي ممكن تضيف أو تشيل أو توقف أو تعدّل الخدمات في أي وقت بتقديرها. أي لينك مختصر عندنا في محتوى منشور معرّض يتوقف، فاللينك المختصر مش مصدر دائم.",
  {"kind":"manual_review","params":{}}),
 ("bitly.no_refund","bitly","limit","warn","bitly_terms",("no refunds or credits will be provided for any early termination",),
  "مفيش استرداد عند الإلغاء",
  "لو اتفتح اشتراك مدفوع عند بتلي واتلغى، الشروط بتقول إنه مفيش استرداد ولا كريدت عند الإلغاء المبكر أو عدم الاستخدام، إلا لو القانون بيفرض غير كده.",
  {"kind":"manual_review","params":{}}),
]

# ------------------------------------------------ read, and no rule cut from it, with the reason
# A source that was read and produced no rule is a gap only when nobody wrote down why. Each entry
# here names what the page actually is, so the count of read sources never implies more coverage
# than we have.
READ_NO_RULE = {
 "awin_terms": "الصفحة اللي اتقرت هي صفحة توجيه: بتقول أي نسخة من شروط الناشرين تنطبق عليك (AWIN LTD / AWIN AG / البرازيل / المكسيك) وبتوصّل لمستنداتها. الشروط نفسها مستندات تانية ما اتقرتش، فمفيش جملة مسؤولية أقدر أستشهد بيها.",
 "impact_terms": "اللي اتقرا هو شروط استخدام موقع impact.com، مش شروط برنامج الأفلييت. البنود اللي بتقرر مصير حسابنا (الترافيك الممنوع، الدفع، الإغلاق) في اتفاقية البرنامج اللي ما اتقرتش.",
 "blogger_42673": "الصفحة دي شرح إعدادات «التحكم في الوصول للمدونة» (مين يقرا ومين يعدّل) — صفحة إجراءات مش سياسة. مفيش فيها بند جزاء.",
 "blogger_api_using": "دي توثيق واجهة برمجة Blogger (إزاي تستخدم الـAPI)، مش سياسة محتوى. الحصص والحدود بتتغير من لوحة المطور ومش بند جزاء على المحتوى.",
 "meta_community": "اللي اتقرا هو فهرس معايير المجتمع بتاعة ميتا: بيوصف إن كل قسم بيبدأ بـPolicy Rationale وبعده بنود «مسموح/غير مسموح». البنود نفسها على صفحات الأقسام اللي ما اتقرتش النهاردة، فأي قاعدة من هنا كانت هتبقى استنتاج مش نص.",
 "instagram_community": "نفس ملف ميتا بالحرف (بصمة النص واحدة) وبيغطي فيسبوك وإنستجرام مع بعض. ده فهرس مش بنود، وإرشادات إنستجرام الخاصة صفحة تانية ما اتقرتش.",
}
for _s in sources:
    if _s["id"] in READ_NO_RULE:
        _s["no_rule_reason_ar"] = READ_NO_RULE[_s["id"]]

SRC_STATE = {s["id"]: s["state"] for s in sources}
SRC_DAYS = {s["id"]: s.get("days_stale") for s in sources}
SRC_LASTOK = {s["id"]: s.get("last_ok_at") for s in sources}
SRC_URL = {s["id"]: (s.get("url") or s.get("final_url")) for s in sources}
rules = []
for rid, plat, cat, sev, src, kws, title_ar, what_ar, check in R:
    q = quote(src, *kws) if SRC_STATE.get(src) in ("read", "stale") else None
    m = meta.get(src, {})
    rules.append({"id": rid, "platform": plat, "category": cat, "severity": sev,
                  "source_id": src, "source_url": SOURCE_PLAN.get(src, (None, None))[1] or m.get("url") or m.get("final_url") or SRC_URL.get(src),
                  "read_at": (m.get("read_at") if SRC_STATE.get(src) == "read" else SRC_LASTOK.get(src)) or m.get("read_at"),
                  "title_ar": title_ar, "what_ar": what_ar,
                  "quote": q, "verified": bool(q), "stale": SRC_STATE.get(src) == "stale",
                  "days_stale": SRC_DAYS.get(src) if SRC_STATE.get(src) == "stale" else 0,
                  "check": check,
                  "unverified_reason": None if q else (
                      "the page has not answered for %s days (last good read %s): this rule stopped being enforced" % (SRC_DAYS.get(src), SRC_LASTOK.get(src)) if SRC_STATE.get(src) == "dropped"
                      else "the source page never answered and no earlier copy exists" if SRC_STATE.get(src) == "failed"
                      else "the excerpt was not found on the page read today")})

# ---------------------------------------------------------------- assets (from the queue shards)
assets, qmeta = [], []
for f in sorted(glob.glob(f"{SITE}/empire-app/data/q-*/queue-*.json")):
    d = json.load(open(f, encoding="utf-8"))
    line = os.path.basename(f).replace("queue-", "").replace(".json", "")
    qmeta.append({"line": line, "file": os.path.basename(f), "generated_at": d.get("generated_at"), "accounts": len(d.get("accounts", []))})
    for a in d.get("accounts", []):
        assets.append({"id": a.get("id"), "line": line, "name": a.get("name"), "platform": a.get("platform"),
                       "url": a.get("url"), "mode": a.get("mode"), "read_at": a.get("read_at"),
                       "last_state": a.get("last_state"), "next_state": a.get("next_state"),
                       "earnings_property": a.get("earnings_property")})
# The queue labels ten different services as "other". Naming them is what lets the register
# say, per platform, whether a rule exists instead of hiding ten accounts behind one word.
PLAT_REMAP = {"bitly-account": "bitly", "reddit-manual": "reddit", "medium-manual": "medium",
              "github-manual": "github", "substack-oneworldbyai": "substack",
              "rumble-msalah3003": "rumble", "dailymotion-msalah3003": "dailymotion",
              "flipboard-oneworldbyai": "flipboard", "quora-oneworldbyai": "quora",
              "spotify-oneworldbyai": "spotify"}
for _a in assets:
    _a["platform"] = PLAT_REMAP.get(_a.get("id"), _a.get("platform"))
reg = json.load(open(f"{SITE}/empire-app/status/register.json", encoding="utf-8"))

# platform ids we hold accounts on, from the queue itself
plat_accounts = {}
for a in assets: plat_accounts.setdefault(a["platform"], 0); plat_accounts[a["platform"]] += 1
for r in rules: plat_accounts.setdefault(r["platform"], 0)
PLAT_NAMES = {"youtube":"يوتيوب","facebook":"فيسبوك","instagram":"إنستجرام","tiktok":"تيك توك","bluesky":"بلوسكاي",
 "telegram":"تليجرام","x":"إكس","linkedin":"لينكدإن","pinterest":"بينترست","tumblr":"تمبلر","mastodon":"ماستودون",
 "wordpress":"ووردبريس","blogger":"بلوجر","adsense":"أدسنس","affiliate":"شبكات الأفلييت","other":"أخرى",
 "google":"بحث جوجل","kdp":"أمازون KDP","kobo":"كوبو","monetag":"مونيتاج","etsy":"إتسي","fiverr":"فايفر",
 "upwork":"أبورك","adsterra":"أدستيرا","awin":"أوين","hilltopads":"هيل توب","impact":"إمباكت","cj":"CJ","clickbank":"كليك بانك","bitly":"بتلي","reddit":"ريديت","medium":"ميديام","github":"جيت هاب","substack":"سبستاك","rumble":"رامبل","dailymotion":"ديلي موشن","flipboard":"فليببورد","quora":"كورا","spotify":"سبوتيفاي"}
INHERIT = {"blogger": ["google", "adsense"], "wordpress": ["google", "adsense"]}
platforms = []
for pid, n in sorted(plat_accounts.items(), key=lambda x: -x[1]):
    prules = [r["id"] for r in rules if r["platform"] == pid]
    for parent in INHERIT.get(pid, []):
        prules += [r["id"] for r in rules if r["platform"] == parent]
    srcs = [s for s in sources if s["platform"] == pid]
    verified_srcs = [s for s in srcs if s["state"] == "read"]
    platforms.append({"id": pid, "name_ar": PLAT_NAMES.get(pid, pid), "accounts": n,
                      "sources": [s["id"] for s in srcs], "rules": prules,
                      "rules_verified": sum(1 for r in rules if r["id"] in prules and r["verified"]),
                      "rules_inherited_from": INHERIT.get(pid, []),
                      "own_policy_read": bool(verified_srcs),
                      "state": "verified" if sum(1 for r in rules if r["id"] in prules and r["verified"]) else ("unverified" if (srcs or n) else "not_covered")})
    if not platforms[-1]["rules_verified"]:
        _why = ([s.get("reason") for s in srcs if s.get("reason")] or [None])[0]
        platforms[-1]["coverage_note_ar"] = "مفيش قاعدة متحققة" + ((" — " + _why) if _why else " — سياسة المنصة لسه مقروءتش")

# ---------------------------------------------------------------- the owner's own laws
# Not platform policy: these come from Mohamed himself. No external URL, no excerpt cut from a page,
# so they carry their own shape: the words as they reached us, the time, and the channel.
LAWS = [
 {"id": "law-001",
  "title_ar": "منظومة تطوير المشروع ذاته",
  "text_ar": """عاوز اعمل منظومه لتطوير المشروع ذاته المنظومه دي بتفكر اذاي تكبر المشروع وتكبر الجمهور وتكبر الانتاج وتكبر كل شيء دي منظومه مش مقتصره علي موضوع او مشروع معين  دي ممكن تفتح مجالات كتير جدا وليها كل الصلاحيات اللي عاوزها
المنظومه دي ممكن تكبر او تطور اي نظام عندي ممكن تضيف اي تطوير للمشروع كله ليها كل الصلاحيات اللي عاوزها بتشتغل من غير أذن بتشتغل وتاخد قرار وتنفذ من غيري
دي بتحقق هدفين مهمين جدا جدا
الجمهور والأرباح
ده الهدف بتاعنا ملهاش سقف هي متطوره ومفكره ومركزه طول الوقت
الهدف زيادة الأرباح وزياده الجمهور
ليس الأرباح لمصر فقط
الأرباح ممكن تبقي مش متاحه لمصر وده
ودي مش مشكله لو الأرباح زادت بره هروح اي بلد واستلمها واشوف ليها اي حل
المهم المنظومه دي بتشتغل عالمي وليس محلي فقط
هي تفكر وتحلل وتقرر وتكبر وتطور وتذود وتعلي ليها كل الصلاحيات تفتح حساب او موقع اي حاجة هي محتاجها""",
  "text_note_ar": "النص ده كلام محمد بالحرف من رسالته. آخر سطر فيها («تذكرها جيدا ضيفها القانون ضيفها في تطبيق الابليكيشن») تعليمات لنا مش جزء من القانون، فمش داخل النص.",
  "interpretation_ar": {"label": "تفسير تشغيلي",
   "points": ["ممنوع تصرف فلوس من جيبه", "ممنوع تتكلم باسمه لطرف تالت من غير كلمته"],
   "note": "أي قانون قديم بيقول «متعملش حاجة من غير موافقة» بيتخصص بالقانون ده: الموافقة مطلوبة للفلوس والكلام باسمه بس، مش للبناء والنشر والتجربة."},
  "issued_at": "2026-12-10T15:45:26+0200",
  "channel": "telegram",
  "text_basis": "verbatim",
  "source": "تليجرام 90688199",
  "scope": "المشروع كله: كل منصة وكل أصل",
  "status": "سارية",
  "verify_state": "manual",
  "verify_ar": "القياس: مفيش فحص آلي لقانون بيوسّع الصلاحيات ويستثني الفلوس والكلام باسمه. اللي بيتقاس فعلًا إن أي دفع أو رسالة باسمه بتمر على بوابة موافقة (law-012 وlaw-013)، والباقي إجرائي على كل خط.",
  "owner_ar": "كل الخطوط · المساعد الرئيسي"},
 {"id": "law-002",
  "title_ar": "الفهرسة نتيجة مش محاولة",
  "text_ar": "لما نقدم لفهرسة لازم نكون متأكدين إنهم هيقبلوا بنسبة 100%. مفيش نجرب ونشوف رد جوجل إيه. الحل جذري.",
  "text_note_ar": "النص ده كلام محمد بالحرف. الشروط اللي تحته (الأهلية قبل التقديم، ومنع إعادة التقديم، وإن «قدمنا وبنستنى» خطأ تنفيذ) تفسير تشغيلي، مش جزء من نص القانون.",
  "reason_ar": "السبب: تقديم صفحة مش أهل للفهرسة بياخد رفض، والرفض المتكرر بيستهلك ثقة الحساب عند جوجل. والأهم إن «قدمنا وبنستنى» بيحوّل قرار مش مضمون لمحاولة، والمحاولة مش نتيجة. القانون ده بيقفل الباب من الأول: الفحص مرة واحدة على صفحة أهل، والنتيجة بس هي اللي تتسجل.",
  "interpretation_ar": {"label": "تفسير تشغيلي",
   "points": ["ممنوع تقديم صفحة للفهرسة قبل التثبت من أهليتها: canonical على نفسها، 200 مباشرة من غير سلسلة تحويلات، مش مكررة على دومين تاني، والـsitemap نضيف.",
              "الفهرسة نتيجة مش محاولة: طلب فحص واحد على صفحة أهل، ومفيش إعادة تقديم.",
              "أي تقرير بيقول «قدمنا وبنستنى» يتعامل معاه كخطأ في التنفيذ، مش كتحديث حالة."],
   "note": "التلات نقط دي قراءتنا التشغيلية للقانون، مش كلامه. النص الحرفي فوق لوحده هو القانون."},
  "applies_to_ar": "الفهرسة: أي تقديم لصفحة لجوجل (Search Console أو أي أداة فحص) وأي تقرير عنها",
  "related_rules": ["google.dup_text", "google.scaled_content"],
  "issued_at": "2026-12-11T07:30:22+0200",
  "channel": "relayed",
  "text_basis": "verbatim",
  "source": "رسالة محمد 11 ديسمبر 2026 الساعة 07:30، وصلتني منسوبة من المساعد الرئيسي",
  "scope": "كل صفحة بنقدمها للفهرسة، على أي موقع",
  "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "اللي بيتقاس آليًا: البوابة بتمنع إعادة نشر نفس المقال على نفس الصفحة (facebook.repeat_article) وبتحسب التشابه قبل النشر. اللي مش مربوط بفحص آلي: التقديم للفهرسة نفسه — مفيش فحص بيقول «الصفحة أهل» قبل ما تتقدم.",
  "owner_ar": "خط الامتثال (الفحص) · خط الإنتاج (التقديم)"},
 {"id": "law-003",
  "title_ar": "كل نظام بيكبر باستمرار ومفيش سقف",
  "text_ar": "كل نظام وكل برنامج وكل موقع وكل حساب في المشروع لازم يتطوّر ويتكبّر باستمرار. النظام اللي بيحدد الناقص ويكمله ويقرر وينفذ. مفيش نظام يقف عند حدّه. والهدف الأساسي للمشروع كله: أكبر مشروع متكامل وأكبر جمهور في العالم.",
  "text_note_ar": "النص ده كلام محمد بالحرف زي ما وصلني منسوب من المساعد الرئيسي عن رسالته 94751249. مفيش فيه تعليمات ليّ أنا، فهو قانون كامل من غير ما يتشال منه سطر.",
  "reason_ar": "السبب: المشروع فيه أنظمة كتير (خط الإنتاج، الجودة، القوانين، الشاشات)، وكل نظام فيهم بيميل يثبت عند الشكل اللي اتبنى بيه ويرجع يوصف بدل ما يكمّل. القانون ده بيحوّل التطوير من مبادرة بتعملها لما تفتكرها لشرط دائم على كل نظام: يلاقي الناقص بنفسه، يقرر، وينفذ. وبيحط الهدف اللي كل ده بيتقاس بيه: مشروع متكامل واحد وجمهور عالمي، مش أنظمة منفصلة كل واحدة راضية بنفسها.",
  "interpretation_ar": {"label": "تفسير تشغيلي",
   "points": ["كل نظام لازم يكون فيه تلات حاجات شغالة: قياس للناقص بأرقام، وقرار، وتنفيذ. النظام اللي بيوصل تقرير ومش بيقرر ولا ينفذ بيتعامل معاه كأنه واقف.",
              "مفيش سقف: الرقم اللي وقف عن الزيادة بيتكتب إنه وقف وبيتفتح سبب الوقف، ومفيش قبول بحالة «خلصنا».",
              "الهدف هو المسطرة: أي شغل مالوش خط للجمهور أو لتكامل المشروع بيتأجل، وأي شغل بيبني نظام منفصل عن التاني يتعامل معاه كناقص."],
   "note": "التلات نقط دي قراءتنا التشغيلية للقانون، مش كلامه. النص الحرفي فوق لوحده هو القانون."},
  "applies_to_ar": "كل نظام في المشروع: خط الإنتاج، الجودة، القوانين، الشاشات، وأي نظام جديد",
  "related_rules": [],
  "issued_at": "2026-12-11T09:18:17+0200",
  "channel": "relayed",
  "text_basis": "verbatim",
  "source": "رسالة محمد 94751249 بتاريخ 11 ديسمبر 2026 الساعة 09:18، وصلتني منسوبة من المساعد الرئيسي",
  "scope": "المشروع كله، من غير سقف زمني أو موضوعي",
  "status": "سارية",
  "verify_state": "manual",
  "verify_ar": "القياس: كل نظام لازم يطلّع رقم نقص واتجاه وقرار؛ التقرير اللي مفيهوش رقم بيتعامل كأنه واقف. إجرائي على تقارير الخطوط.",
  "owner_ar": "كل خط · المساعد الرئيسي"},
]


# ------------------------------------------------- ten rules the owner stated on 11 December 2026
# Every one of them arrived as his own instruction, relayed by the main assistant on Telegram.
# Each carries the reference it came from, how it is measured, and who answers for it. Where no
# automatic check exists the entry says so instead of implying one.
_scan = None
try:
    _scan = json.load(open("/home/sandbox/out/popunder_scan.json", encoding="utf-8"))
except Exception:
    _scan = None
if _scan:
    _scan_line = ("آخر فحص آلي: %s مدونة، %s صفحة مقروءة، %s نظيفة، %s فيها بصمة pop-under (فحص %s)"
                  % (_scan.get("blogs"), _scan.get("pages_scanned"), _scan.get("clean"), _scan.get("with_hits"),
                     (_scan.get("scanned_at") or "")[:16].replace("T", " ")))
else:
    _scan_line = "مفيش فحص آلي اتسجل لحد دلوقتي"

# ------------------------------------------- the AdSense property list, by name
# He named the shape of it: 21 blogspot blogs plus msalah3003-blip.github.io. The names come from
# the publications registry and the scan result, never typed by hand here.
_ADSENSE = []
try:
    _list = json.load(open("/home/sandbox/pol/adsense_sites.json", encoding="utf-8"))
    _scan_sites = {x["id"]: x for x in ((_scan or {}).get("sites") or [])}
    for _site in _list["sites"]:
        _row = _scan_sites.get(_site["id"], {})
        _ADSENSE.append({"id": _site["id"], "name": _site["name"], "url": "https://" + _site["domain"] + "/",
                         "scan_state": _row.get("state"), "pages": _row.get("pages"),
                         "pages_with_hits": _row.get("pages_with_hits")})
except Exception as _e:
    _ADSENSE = []
_adsense_clean = sum(1 for x in _ADSENSE if x.get("scan_state") == "clean")
_adsense_line = ("القائمة المرجعية دلوقتي %d اسم (%d نضيف في آخر فحص، والباقي مش بيرد)"
                 % (len(_ADSENSE), _adsense_clean)) if _ADSENSE else "القائمة المرجعية لسه مش متسجلة"

LAWS.extend([
 {"id": "law-004", "title_ar": "صفر popunder في كل حاجة",
  "text_ar": "صفر popunder في كل حاجة — لا على أدسنس ولا على أي موقع. أي صيغة إعلان بتفتح نافذة أو تاب أو بتحوّل الصفحة = مرفوضة.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل صفحة عندنا فيها إعلان، على أي شبكة",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "auto",
  "verify_ar": "بيتقاس بسكانر بيمر على كل مدونة عندنا: الصفحة الرئيسية + أحدث مقالين، وبيدور على بصمات الـpop-under نفسها (window.open، onbeforeunload، onmouseout بيفتح نافذة، أسماء شبكات بوب معروفة، والكلمتين نفسهم). أي بصمة بتتسجل كملاحظة، ومفيش أي تعديل على الحساب. " + _scan_line,
  "owner_ar": "خط الامتثال (السكانر والسجل) · خط التطبيق (بيشيل الوحدة لو ظهرت)"},
 {"id": "law-005", "title_ar": "الـ22 خاصية بتاعة أدسنس نضيفة",
  "text_ar": "الـ22 خاصية بتاعة أدسنس نضيفة — مفيش إعلان طرف تالت بيفتح نافذة عليها.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل خاصية/صفحة عليها كود AdSense",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "auto",
  "verify_ar": "القائمة المرجعية بأسماء المواقع المقدَّمة لأدسنس محفوظة في السجل نفسه (adsense_sites)، والسكانر بيمر على كل اسم فيها — الصفحة الرئيسية + أحدث مقالين — ويطلع لكل موقع حالة: نضيف / فيه بصمة / مش بيرد. " + _adsense_line,
  "owner_ar": "خط الامتثال (السكانر) · خط التطبيق (إزالة الوحدة)"},
 {"id": "law-006", "title_ar": "فئات الإعلان المستثناة",
  "text_ar": "فئات الإعلان المستثناة: قمار، مراهنات، جنسي، ديتينج. أي شبكة مش بتستثنيهم كتابةً = مش منشغّلة.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل شبكة إعلانية بنستخدمها أو نفكر نستخدمها",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "القياس: شروط كل شبكة تتقرأ من صفحتها وتتوثق إن الفئات الأربع (قمار، مراهنات، جنسي، ديتينج) مستثناة كتابةً، والشبكة اللي مفيش فيها السطر ده بتتحسب مش منشغّلة. **ودلوقتي السجل بيقيس وجود الشبكة نفسها على صفحاتنا بالسكانر (مصدر السكربت مش اسمه التجاري). كان فيه Monetag شغال على 3 مدونات عبر nap5k.com بزونات 12459154 و12459157 و12459159، واتشال في 12 ديسمبر 03:31 — آخر فحص على 62 صفحة: صفر لودر.** الحالة دلوقتي: صفحات شروط Adsterra وMonetag وHilltopAds وAdMaven محجوبة (403) في السجل، فمفيش توثيق — والافتراضي إنها مش منشغّلة. طلب استثناء مبعوت لـMonetag من إيميله 11 ديسمبر 21:44 ومعلّق لحد ردهم (tk-001) — وMonetag بتتحسب مش منشغّلة لحد الرد.",
  "owner_ar": "خط الامتثال (يقرأ الشروط ويوثّق) · المساعد الرئيسي (يقرر التشغيل)",
  "exception_ar": {"id": "exc-001",
   "title_ar": "استثناء مؤقت: 3 وحدات IPP على 3 مدونات",
   "why_ar": "الإعلان الوحيد اللي بيخدم فعلًا على المدونات دي، ومحمد قرر يفضلوا مؤقتًا بشرطين ومهلة.",
   "sites_ar": "hekayat-alnojoom · mostaqbal-alalam · ulum-basita-science (زونات 12459154 / 12459157 / 12459159)",
   "conditions_ar": ["ما تغطيش زرار ولا نص على أي عرض: 390 موبايل · 1366 · 1920",
                     "تتسجل بمسطرة زمنية، مش بكلمة"],
   "deadline": "2026-12-13T22:00:00+0200",
   "on_expiry_ar": "لو مفيش توثيق استثناء للفئات الأربع من Monetag (tk-001) قبل الميعاد، الوحدات تتشال — القانون بيغلب. الإزالة محتاجة كلمة محمد، ومش بتتنفذ من هنا.",
   "owner_ar": "خط الإعلانات (يحرّك الوحدة ومنع التغطية) · خط الامتثال (بيقيس ويعلن الانتهاء) · محمد (قرار الإزالة)",
   "closed_at": "2026-12-12T03:31:00+0200",
   "closed_reason_ar": "اتقفل مبكرًا: الوحدات التلاتة اتشالت من المدونات. الدليل: السكانر 03:31 على 62 صفحة — صفر لودر؛ والمتصفح 03:32 على hekayat — مفيش سكربت nap5k ومفيش طبقة مثبتة."}},
 {"id": "law-007", "title_ar": "مفيش رقم مزوّر",
  "text_ar": "مفيش رقم مزوّر. كل رقم مكتوب بحالته: محسوب / قيمة تصميم مُدخلة / افتراض / لم يُتحسب وسببه. أي رقم مش مقروء من مستند = «لم يُتحقق».",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل رقم في أي تقرير أو شاشة أو سجل",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "السجل نفسه بيتبني من ملفات مصدر، وكل قاعدة معاها مقتطف مقصوص بالسكربت من الصفحة — فمفيش رقم بيتكتب بالإيد. اللي لسه مش مقيس آليًا: أرقام التقارير اللي بتتكتب بره السجل (شاشات وتقارير خطوط تانية)، محتاجة نفس القاعدة تطبق عليها.",
  "owner_ar": "خط الامتثال (السجل) · كل خط بيكتب أرقام في تقريره"},
 {"id": "law-008", "title_ar": "مفتاح سري في APK ممنوع",
  "text_ar": "مفتاح سري في APK = ممنوع. أي قراءة لحساب مالي تحصل بتوكن على الجهاز، مش بمفتاح مزروع.",
  "text_basis": "relayed", "channel": "relayed", "scope": "أي حزمة تطبيق بتتنشر، وأي قراءة لحساب مالي",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "none",
  "verify_ar": "مفيش فحص آلي دلوقتي لأن مفيش حزمة APK في المسار. اللي بيتقاس أول إصدار: فحص الحزمة قبل النشر — البحث عن مفاتيح API وأسرار في الملفات والموارد — ورفض الإصدار لو فيه مفتاح.",
  "owner_ar": "خط التطبيق (البناء والفحص قبل الإصدار)"},
 {"id": "law-009", "title_ar": "مفيش مبلغ مالي على مسار عام",
  "text_ar": "مفيش مبلغ مالي على مسار عام.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل ملف أو صفحة منشورة على مسار عام",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "السجل العام بيحمل أعداد بس (عدد الحسابات لكل منصة)، وأسماء الحسابات ومعرّفات القنوات في ملف خاص بره المسار العام. الفحص الآلي لمبالغ (رقم + عملة) في ملفات المسار العام لسه مش مبني؛ اللي متطبق دلوقتي إن أي مبلغ في السجل بيتكتب بحالته من مستنده.",
  "owner_ar": "خط الامتثال (الملف العام) · المساعد الرئيسي (أي نشر بره السجل)"},
 {"id": "law-010", "title_ar": "الباسورد في الخزنة قبل ما تسيب الصفحة",
  "text_ar": "أي باسورد بيتغير أو بيتعمل بيتحفظ في الخزنة قبل ما تسيب الصفحة.",
  "text_basis": "relayed", "channel": "relayed", "scope": "أي حساب بنعمل له باسورد أو بنغيّره",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "مفيش فحص لحظي لحظة تغيير الباسورد. اللي ممكن يتقاس: جرد الخزنة مقابل الحسابات المعروفة (60 حساب) وكشف الحسابات اللي ليها دخول من غير سطر في الخزنة.",
  "owner_ar": "الخط اللي بيعمل الباسورد · المساعد الرئيسي (الجرد)"},
 {"id": "law-011", "title_ar": "مفيش مسح لمخرجات وكيل تاني",
  "text_ar": "مفيش مسح لمخرجات وكيل تاني. النظام يضيف، مايمسحش.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل ملف أو تقرير أو مخرج لأي خط",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "auto",
  "verify_ar": "حارس الملفات المملوكة بيرصد أي استبدال لملف مملوك ويرجّعه ويسجل الواقعة بالـcommit اللي عملها في out/owned_files_log.jsonl — ده الفحص الآلي اللي شغال دلوقتي، وبيغطي الملفات المملوكة بس لحد ما يتوسع لكل ملفات الخطوط.",
  "owner_ar": "خط الامتثال (الحارس والسجل)"},
 {"id": "law-012", "title_ar": "مفيش رسالة باسم محمد من غير كلمته",
  "text_ar": "مفيش إيميل/رسالة باسم محمد من غير كلمة صريحة منه. موافقته على نص مش موافقة على نص تاني.",
  "text_basis": "relayed", "channel": "relayed", "scope": "أي إيميل أو رسالة بتتبعت باسمه أو من حسابه",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "manual",
  "verify_ar": "القياس: مفيش رسالة بتتبعت باسمه غير لما يكون فيه كلمة صريحة منه على نفس النص ونفس المستقبل، والموافقة على نص تاني مش موافقة. الفحص آلي جزئيًا (الرسالة والسجل)، والقرار النهائي إنساني.",
  "owner_ar": "المساعد الرئيسي (هو اللي بيبعت على القنوات)"},
 {"id": "law-013", "title_ar": "مفيش دفع من غير موافقته",
  "text_ar": "مفيش دفع من غير موافقته. «مش هدفع» قاعدة سارية.",
  "text_basis": "relayed", "channel": "relayed", "scope": "أي دفع أو حجز بفلوس أو كريدت",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:33:35+0200", "status": "سارية",
  "verify_state": "manual",
  "verify_ar": "القياس: أي دفع أو حجز بفلوس أو كريدت بيتوقف قبل التنفيذ لحد موافقة صريحة على المبلغ النهائي، و«مش هدفع» معناها مفيش دفع خالص لحد ما يقول غير كده. الفحص إجرائي مش آلي.",
  "owner_ar": "المساعد الرئيسي"},
])
LAWS.append(
 {"id": "law-014", "title_ar": "مفيش إعلان بيغطي زرار أو نص أو لينك",
  "text_ar": "مفيش إعلان بيغطي زرار أو نص أو لينك. الإعلان اللي بيغطي حاجة = مرفوض.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل صفحة عليها إعلان",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:35:42+0200", "status": "سارية",
  "verify_state": "partial",
  "verify_ar": "القياس هندسي في المتصفح: مستطيل كل طبقة عائمة أو وحدة إعلانية (fixed/sticky أو iframe أو z-index عالي) بيتقارن بمستطيلات اللينكات والأزرار، وأي تداخل فوق 20% من مساحة الهدف = غطاء. الفحص ده لسه مش مجدول كل دورة (محتاج متصفح)، فحالته «قياس جزئي». آخر قياس بالإيد 11 ديسمبر 22:41 على hekayat-alnojoom: طبقة iframe مثبتة (position: fixed، z-index 2147483647، مقاس 420×190) في الركن العلوي اليمين، وجواها كارتين إعلان (in-page push) من نفس سكربت nap5k — الغطاء موجود ومتأكد بالصورة. على عرض 1920 مش فوق أي لينك أو زرار (صفر تداخل)، لكنه ملاصق لزرار «متابعة» بتاع فيسبوك، وده اللي بيتغطى على عرض أضيق. القياس لازم يتكرر على عرض 1366 و390 (موبايل) قبل ما يتقال إن القانون سليم.",
  "owner_ar": "خط الامتثال (بناء الفحص) · خط التطبيق (إزالة الوحدة)"})
LAWS.append(
 {"id": "law-015", "title_ar": "الفحص بيثبت الوجود بالمصدر مش بالاسم التجاري",
  "text_ar": "أي فحص بيتأكد من وجود السكربت بمصدره (الدومين) مش باسمه التجاري. وأي سكانر جديد لازم يثبت الأول إنه بيلاقي حاجة موجودة قبل ما يقول إن حاجة ناقصة.",
  "text_basis": "relayed", "channel": "relayed", "scope": "كل فحص آلي في نظام الالتزام",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 11 ديسمبر 2026",
  "issued_at": "2026-12-11T22:40:43+0200", "status": "سارية",
  "verify_state": "auto",
  "verify_ar": "سكانر الـpop-under بقى بيدور على مصدر السكربت (nap5k.com، dataset.zone، tag.min.js، وبناء سكربت بالجافاسكريبت) مش على الاسم التجاري، وفيه self-test على نفس شكل اللودر الموجود على مدوناتنا: لو البصمات مالتقطتهوش، الدورة بتفشل ومبتكتبش نتيجة «نضيف» أصلًا. الدرس اللي القانون ده اتولد منه: أول نسخة من السكانر كانت بتدور على كلمة monetag، والسكربت اسمه nap5k.com، فرجّعت «صفر» وهو غلط.",
  "owner_ar": "خط الامتثال (السكانر والـself-test)"})
# ------------------------------------------- the exception clock is computed, never assumed
_now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
for _l in LAWS:
    _ex = _l.get("exception_ar")
    if not _ex:
        continue
    _dl = datetime.datetime.strptime(_ex["deadline"], "%Y-%m-%dT%H:%M:%S%z")
    _left = _dl - _now
    if _ex.get("closed_at"):
        _ex["state"] = "اتقفلت"
        _ex["left_ar"] = _ex.get("closed_reason_ar") or "اتقفلت"
        continue
    _ex["state"] = "سارية" if _left.total_seconds() > 0 else "منتهية"
    _ex["left_ar"] = ("باقي %d ساعة و%d دقيقة" % (int(_left.total_seconds() // 3600), int((_left.total_seconds() % 3600) // 60))
                      if _left.total_seconds() > 0 else "انتهت في %s — القانون بيغلب لحد ما يتوثق الاستثناء" % _dl.strftime("%Y-%m-%d %H:%M"))
    _l["verify_ar"] = _l["verify_ar"] + (" · استثناء مؤقت ساري: %s" % _ex["left_ar"] if _ex["state"] == "سارية" else " · الاستثناء انتهى: %s" % _ex["left_ar"])

# ------------------------------------------- twelve rules from the codes library work, 11 December 2026
# Each arrived as the owner's own rule, relayed by the main assistant. They are written here with
# what would measure them. Where the measurement belongs to another line's data pipeline, the entry
# says so and does not pretend this system checks it.
_SRC_CODES = "مكتبة الأسس والكودات · 11 ديسمبر 2026 · وصلتني منسوبة من المساعد الرئيسي"
_WHEN_CODES = "2026-12-11T23:12:17+0200"
_CODES_LAWS = [
 ("law-016", "أي رقم بند أو جدول أو صفحة يُقرأ على 300 نقطة/بوصة قبل تسجيله",
  "أي رقم بند/جدول/صفحة في كود يُقرأ على 300 نقطة/بوصة قبل تسجيله. أي رقم اتسجل من صورة أقل من كده يُعاد قراءته أو يُشال.",
  "none", "القياس مكانه خط بيانات المكتبة مش هنا: دقة الصورة لكل مصدر بتتسجل مع الصف، وأي صف مصدره أقل من 300dpi بيتعلم «يُعاد قراءته». مفيش فحص آلي في النظام ده لأنه مش بيمسك الصور.",
  "خط المكتبة (دقة المصدر لكل صف)"),
 ("law-017", "الرقم المخزَّن يتصحح للمطبوع، وممنوع استبدال جماعي من غير مراجعة",
  "لو رقم مخزَّن يخالف المطبوع، يتصحح للمطبوع ويُكتب التصحيح في الصف نفسه. ممنوع استبدال جماعي على نص متشابه من غير مراجعة الصفوف اللي اتغيرت.",
  "partial", "اللي بيتقاس هنا: كل تصحيح لازم يسيب أثر في صف واحد باسمه (الصف + التاريخ + السبب). الاستبدال الجماعي ممنوع، والمراجعة صف صف. القياس الآلي الجزئي هو سجل التصحيحات (law_history) اللي بيثبت إن التغيير اتسجل في الصف مش في الملف كله.",
  "خط المكتبة (التصحيح) · خط الامتثال (السجل)"),
 ("law-018", "«4-3» يتأكد إنه صفحة أو بند قبل ما يدخل خانة البند",
  "أي رقم زي «4-3» يتأكد إنه صفحة أو بند قبل ما يدخل خانة البند. لو طلع صفحة، يتشال من البند ويتسجل كصفحة.",
  "none", "القياس على بيانات المكتبة: كل قيمة في خانة البند لازم تتحقق من نوعها (بند/صفحة) قبل الكتابة، والقيمة اللي نوعها مش محسوم تتسجل null مع سبب. مفيش فحص آلي للنظام ده على بيانات المكتبة.",
  "خط المكتبة"),
 ("law-019", "مفيش رقم من غير صفحة",
  "مفيش رقم من غير صفحة. القيمة تُسجل null والحالة «لم يُقرأ». ممنوع رقم مبني على استنتاج أو إحالة داخلية من غير ما النص يبان قدامك.",
  "partial", "السجل بيطبق نفس المبدأ على نفسه: أي قاعدة مالهاش مقتطف مقصوص من الصفحة بتتكتب «غير متحقق» والقيمة null، ومفيش قيمة مستنتجة. القياس الآلي هنا: عدد القواعد غير المتحققة لازم يساوي صفر أو تتكتب بسببها — واللي مش بيتحقق من بيانات المكتبة لسه عند خط المكتبة.",
  "خط الامتثال (السجل) · خط المكتبة (البيانات)"),
 ("law-020", "تلات أنواع فجوة منفصلين ومش تحت اسم واحد",
  "تلات أنواع فجوة منفصلين: «مش عندنا» / «عندنا بس مش واضح» / «عندنا ومقروء بس مش مستخرج». مينفعش يتكتبوا تحت اسم واحد.",
  "manual", "القياس: كل صف فجوة لازم يكون فيه نوع واحد من التلاتة كنص صريح، وأي صف مكتوب فيه «ناقص» بس يتعامل معاه كخطأ تصنيف. الفحص إجرائي على مخرجات خط المكتبة.",
  "خط المكتبة · خط الامتثال (المراجعة)"),
 ("law-021", "المصدر الرسمي بمحاولة واحدة، وممنوع رقم من موقع تجميع",
  "المصدر الرسمي: محاولة واحدة لجلب المصدر من جهة إصداره. لو مالقيتوش، الوسم «المصدر مش عندنا — رقم الصفحة غير قابل للتحقق». ممنوع رقم من موقع تجميع أو مدونة.",
  "partial", "السجل بيقرأ من دومينات جهة الإصدار نفسها (support.google.com، transparency.meta.com، إلخ) ومفيش مصدر تجميع في قايمته؛ واللي مش بيرد بيتسجل بحالته وسببه (9 مصادر غير متحققة). القياس الآلي: كل مصدر في السجل لازم يكون على دومين المنصة نفسها.",
  "خط الامتثال (السجل) · خط المكتبة"),
 ("law-022", "الصف المحسوب والمصدر الإلكتروني ليهم وسمين مختلفين",
  "الصف المحسوب يتوسم «محسوب»، والصف اللي مصدره موقع منشور يتوسم «مصدر إلكتروني». الاتنين مش «غير قابل للتحقق».",
  "manual", "القياس: كل صف في بيانات المكتبة معاه وسم من الاتنين، ومفيش صف محسوب متوسم «غير قابل للتحقق». إجرائي على مخرجات خط المكتبة.",
  "خط المكتبة"),
 ("law-023", "التعارض بيتسجل بالرقمين ومصدرين وحالة «غير محسوم»",
  "التعارض بين مصدرين: يتسجل الصف بالرقمين والمصدرين وحالة «غير محسوم». إخفاء التعارض أسوأ من التعارض.",
  "partial", "السجل عنده نفس القاعدة شغالة على نفسه: ملاحظات مفتوحة (findings) بتتسجل بالقياسين وحالتها «مفتوح» لحد ما تتحسم — زي تعارض قياس الـpop-under اللي حصل النهاردة. القياس الآلي على بيانات المكتبة لسه عند خط المكتبة.",
  "خط الامتثال (findings) · خط المكتبة"),
 ("law-024", "ممنوع رموز المقارنة في النص العربي، والمقارنة بالكلام",
  "الرموز في النص العربي: ممنوع رمز «أصغر من» ورمز «أكبر من» ورمز «لا يقل عن» ورمز «لا يزيد عن»، والناقص في أول الرقم. المقارنة تتكتب بالكلام: «لا يقل عن»، «أكبر من»، «منسوب سالب».",
  "auto", "فحص نصي آلي (text_lint.py) بيمر على كل نص عربي في السجل وبيطلع أي رمز من الأربعة وأي إشارة سالبة ملزوقة برقم، وبيسجلها كملاحظة. بيتنفذ كل دورة.",
  "خط الامتثال (الفحص النصي)"),
 ("law-025", "الفحص على الصفحة المخدومة مش على المصدر، والرجوع للجيل السابق لو ظهر مقلوب",
  "الفحص على الصفحة المخدومة مش على المصدر: أي نص فيه رمز أو رقم بإشارة لازم يتشاف على الصفحة المنشورة قبل ما حد يقول «خلص». ولو ظهر مقلوب، الجيل اللي قبله يترجع فورًا.",
  "partial", "كل نشر للشاشة بيتفتح على المسار المنشور ويُقرأ نصه وصورته قبل ما يتقال «تم»، والسجل بيتقرأ من الـCDN مش من الملف المحلي. الرجوع لجيل سابق متاح (الجيل السابق محفوظ في المنصة) لكنه لسه إجرائي مش آلي بالكامل.",
  "خط الامتثال (التحقق قبل النشر)"),
 ("law-026", "مصدر واحد للبيانات، والملفات المولَّدة ممنوع تتعدل بإيد",
  "مصدر واحد للبيانات: التعديل في ملف البيانات بس، والملفات المولَّدة منه ممنوع تتعدل بإيد.",
  "auto", "السجل كله بيتولد من build_compliance.py + build_feed.py، والفحص الآلي بيعيد التوليد ويقارن الناتج باللي منشور — أي فرق معناه إن حد عدّل ملف مولَّد. بيتنفذ كل دورة.",
  "خط الامتثال (إعادة التوليد والمقارنة)"),
 ("law-027", "تصحيح أي قانون يتسجل بتاريخه وسببه، والقديم يتشال",
  "أي قانون يتصحح: التصحيح يتسجل بتاريخه وسببه، والقانون القديم يتشال مش يتساب جنب الجديد.",
  "auto", "law_history.py بيمسك بصمة نص كل قانون كل بناء، وأي تغيير بيضيف سطر في law-history.jsonl بتاريخه وبصمة النص القديم والجديد، وبيبلّغ عن أي قانون مكرر (نفس النص أو نفس العنوان) عشان القديم يتشال مش يتساب جنبه.",
  "خط الامتثال (سجل التصحيحات)"),
]
for _id, _t, _txt, _st, _v, _o in _CODES_LAWS:
    LAWS.append({"id": _id, "title_ar": _t, "text_ar": _txt, "text_basis": "relayed", "channel": "relayed",
                 "scope": "بيانات المكتبة والنصوص المنشورة", "source": _SRC_CODES, "issued_at": _WHEN_CODES,
                 "status": "سارية", "verify_state": _st, "verify_ar": _v, "owner_ar": _o,
                 **({"text_note_ar": "الرموز في كلام محمد مكتوبة كرموز؛ كتبتها بالكلام هنا لأن القانون ده نفسه بيمنع ظهورها في النص العربي، والمعنى واحد.",
                    "change_reason_ar": "الرموز كانت بتظهر مقلوبة على الصفحة المخدومة (فحص قانون 025)؛ كتبت المقارنة بالكلام زي ما القانون نفسه بيطلب."} if _id == "law-024" else {})})


# ------------------------------------------- law-028 measurement (counts only, never project numbers)
try:
    _l28 = json.load(open("/home/sandbox/out/law028.json", encoding="utf-8"))
    _l28_items = sum(r.get("items", 0) for r in _l28.get("reports", []))
    _l28_v = _l28.get("violations") or []
    _by_rule = {}
    for _x in _l28_v:
        _by_rule[_x["rule"]] = _by_rule.get(_x["rule"], 0) + 1
    _law028_line = ("آخر فحص: %d تقرير، %d بند، %d مخالفة (%s) — فحص %s"
                    % (len(_l28.get("reports", [])), _l28_items, len(_l28_v),
                       " · ".join("%s: %d" % (k, v) for k, v in sorted(_by_rule.items())) or "مفيش",
                       (_l28.get("checked_at") or "")[:16].replace("T", " ")))
except Exception:
    _law028_line = "مفيش فحص مسجل لحد دلوقتي"


# ------------------------------------------- law-029 measurement
try:
    _l29 = json.load(open("/home/sandbox/out/law029.json", encoding="utf-8"))
    _l29_line = ("آخر فحص: %d صفحة، %d فيها نمط فتح تلقائي، %d فيها لودر إعلاني، %d مخالفة — فحص %s"
                 % (_l29.get("pages", 0), _l29.get("with_auto_open", 0), _l29.get("with_loader", 0),
                    len(_l29.get("violations") or []), (_l29.get("checked_at") or "")[:16].replace("T", " ")))
except Exception:
    _l29_line = "مفيش فحص مسجل لحد دلوقتي"

LAWS.append(
 {"id": "law-028", "title_ar": "مفيش كمية أو رقم تصميمي يتعدّل عشان يدخل نطاق إحصائي",
  "text_ar": "مفيش كمية أو رقم تصميمي يتعدّل عشان يدخل نطاق إحصائي. النطاق بيوصف، مش بيحكم.",
  "text_basis": "relayed", "channel": "relayed",
  "scope": "كل بند كميات وكل رقم تصميمي في أي مشروع",
  "source": "خط المنتجات المعمارية · 11 ديسمبر 2026 · وصلتني منسوبة من المساعد الرئيسي",
  "issued_at": "2026-12-11T23:14:42+0200", "status": "سارية",
  "case_ar": "اللي ولّد القانون: في الفيلا زاد حديد من 8,869 لـ17,497 كجم عشان نسبة الحديد تدخل نطاق 80-130 كجم/م³. المراجعة لقت إن مفيش زيادة منهم ليها بند، فرجعوا كلهم. الرقم الحقيقي 11,429 كجم (75.5 كجم/م³) — يعني الرقم اللي بره النطاق هو الصح والنطاق هو الغلط.",
  "verify_state": "auto",
  "verify_ar": "فاحص آلي (law028_check.py) بيمر على تقارير المشاريع ويطبق أربع قواعد: (1) مؤشر مستخدم كقيمة تصميم — والاستثناء الوحيد المسموح steel.ratio وsteel.per_area لأنهما مؤشرين بطبيعتهم، (2) قرار تصميم بحالة «محسوب» من غير سبب مكتوب، (3) حالة «لم يُقرأ» ومعاها رقم بدل null، (4) بند كود من غير صفحة وبند مرجعي. والفاحص بيثبت نفسه كل دورة بحقن مخالفة من كل نوع: لو مالتقطهاش، الدورة بتفشل ومبتكتبش نتيجة نضيفة. " + _law028_line,
  "owner_ar": "خط المنتجات المعمارية (الكميات) · خط الامتثال (بناء الفاحص على تقاريرها)"})


# ------------------------------------------- the ad-loader authorisation register (served copy is the reference)
try:
    _auth_url = "https://msalah3003-blip.github.io/empire-app/pol/adloader_auth.json"
    import urllib.request as _ur
    with _ur.urlopen(_auth_url, timeout=20) as _r:
        _auth_rows = json.loads(_r.read().decode("utf-8"))
    ADLOADER = {"url": _auth_url, "state": "مقروء", "rows": _auth_rows,
                "formats_allowed": ["banner", "native", "in-page-push"]}
except Exception as _e:
    ADLOADER = {"url": "https://msalah3003-blip.github.io/empire-app/pol/adloader_auth.json",
                "state": "مش قابل للقراءة (%s) — وده مخالفة مش صفر تصاريح" % type(_e).__name__,
                "rows": [], "formats_allowed": ["banner", "native", "in-page-push"]}

LAWS.append(
 {"id": "law-029", "title_ar": "مفيش أي حاجة تفتح لوحدها على أي موقع أو تطبيق بتاعنا",
  "text_ar": "مفيش أي حاجة تفتح لوحدها على أي موقع أو تطبيق بتاعنا. ممنوع: popunder، interstitial، vignette، onclick، auto-redirect، وأي تاب أو نافذة جديدة من غير ضغطة من الزائر. مسموح: banner، native، in-page push، والنص اللي الزائر بيطلبه بنفسه.",
  "text_basis": "verbatim", "channel": "relayed",
  "scope": "كل موقع وكل تطبيق بتاعنا، وكل شبكة إعلانية",
  "source": "تعليمات محمد، وصلتني منسوبة من المساعد الرئيسي · تليجرام · 12 ديسمبر 2026 00:31",
  "issued_at": "2026-12-12T00:31:57+0200", "status": "سارية",
  "verify_state": "auto",
  "verify_ar": "قياسين على الصفحة المخدومة، على الـ22 موقع: (أ) أنماط الفتح التلقائي جوا سكربتات الصفحة نفسها — window.open، onbeforeunload، target=_blank من سكربت، location.href و location.replace، ونداءات interstitial وvignette الحقيقية، وشبكات البوب المعروفة بدوميناتها — وكل مخالفة بتترجع بالصفحة والسطر. (ب) سجل التصاريح المخدوم (empire-app/pol/adloader_auth.json) هو المرجع: أي لودر على مدونة مش موجود في السجل = مخالفة بالاسم، وأي صف في السجل بصيغة مش من (banner · native · in-page-push) = مخالفة لوحده حتى لو اللودر مطابق، والسجل اللي مش قابل للقراءة (404 أو JSON باظ) بيتحسب مخالفة مش «صفر تصاريح». والفاحص بيزرع مخالفة متعمدة قبل كل دورة ولازم يلتقطها، وإلا الدورة بتفشل ومبتكتبش نتيجة نضيفة. " + _l29_line,
  "owner_ar": "خط الامتثال (الفحص) · خط الإعلانات (منع الأنماط) · خط الأموال (سطر البوابة قبل أي لودر)"})
_LAW_VERIFY = {"auto": "فحص آلي شغال", "partial": "فحص جزئي", "none": "مفيش فحص آلي بعد", "manual": "قياس إجرائي"}

# ---------------------------------------------------------------- read policy notes (not blocking rules)
# Statements read off a policy page that settle a question we had. They carry the same provenance as
# rules: the page, the time it was read, and a verbatim excerpt cut from it.
POLICY_NOTES = [
 {"id": "note-001",
  "title_ar": "شبكة إعلانية تانية على نفس الصفحة مع AdSense",
  "verdict_ar": "مسموح",
  "body_ar": "مفيش نص في سياسات جوجل بيمنع تشغيل شبكة إعلانية تانية على نفس الصفحة. اللي ممنوع هو السلوك: بوب-أب أو بوب-أندر، إعلان متخفي أو متشبه بإعلانات جوجل، عنوان مضلل فوق الإعلان، أو حاجة بتشجع النقر بالغلط. الملاحظة دي بديلة أي «ممنوع التركيب» كان مكتوب من غير مصدر.",
  "limits_ar": ["ممنوع إعلانات جوجل على موقع فيه أو بيعمل pop-under",
                "ممنوع إعلان متخفي أو شبه إعلانات جوجل",
                "ممنوع عنوان مضلل فوق الإعلان"],
  "source_id": "adsense_placement",
  "quote": "you may place your ad code on the same page as the other publisher's ad code"},
 {"id": "note-002",
  "title_ar": "بوب-أندر هو الخط الأحمر",
  "verdict_ar": "ممنوع",
  "body_ar": "أي وحدة إعلانية بتعمل بوب-أندر أو بوب-أب على صفحة فيها كود AdSense = مخالفة، مهما كانت الشبكة اللي جابتها. ده القيد الوحيد اللي بيتحول لسلوك الصفحة نفسها.",
  "limits_ar": [],
  "source_id": "adsense_placement",
  "quote": "Publishers are not permitted to place Google ads on sites that contain or trigger pop-unders."},
 {"id": "note-003",
  "title_ar": "Blogger بيسمح بشبكات إعلان تانية",
  "verdict_ar": "مسموح بشرط",
  "body_ar": "Blogger بيقول صريح إنك تقدر تحط AdSense وإعلانات تانية على صفحاتك، وبيمنع الإعلانات على البلوجات الإباحية، وبيطلب ملف ads.txt فيه سطور مزوّدي الطرف التالت لو البلوج مربوط بمزوّد خارجي. في 13 بلوج من 13، ملف ads.txt فيه سطر جوجل بس ومفيش سطر Adsterra.",
  "limits_ar": ["ممنوع إعلانات على بلوج إباحي", "لازم سطور ads.txt لمزوّد الطرف التالت"],
  "source_id": "blogger_ads",
  "quote": "you can show AdSense and other ads on your pages"},
]
for _n in POLICY_NOTES:
    _m = meta.get(_n["source_id"], {})
    _n["source_url"] = SOURCE_PLAN.get(_n["source_id"], (None, None))[1] or _m.get("url") or _m.get("final_url") or SRC_URL.get(_n["source_id"])
    _n["read_at"] = _m.get("read_at")
    _n["verified"] = bool(_n.get("quote")) and _m.get("http") == 200



# ------------------------------------------- open findings (measured, nothing acted on)
FINDINGS = [
 {"id": "fnd-001", "law_ids": ["law-006", "law-014"], "closed_at": "2026-12-12T03:31:00+0200", "site": "hekayat-alnojoom.blogspot.com",
  "zone": "12459154", "what_ar": "سكربت Monetag (nap5k.com/tag.min.js) شغال، وفيه in-page push مثبت فوق المحتوى",
  "measured_ar": "المصدر فيه اللودر (تحقق 22:40) · المتصفح 22:41: iframe مثبت z-index 2147483647 مقاس 420×190 وكارتين إعلان ظاهرين · على عرض 1920 صفر تداخل مع لينك، وملاصق لزرار «متابعة»",
  "status": "اتقفلت", "decision_ar": "اتقفلت: اللودر اتشال من المدونة (سكانر 03:31 على 62 صفحة: صفر لودر · متصفح 03:32: مفيش سكربت ولا طبقة مثبتة). مفيش غطاء يتقاس ومفيش استثناء محتاج"},
 {"id": "fnd-002", "law_ids": ["law-006", "law-014"], "closed_at": "2026-12-12T03:31:00+0200", "site": "mostaqbal-alalam.blogspot.com",
  "zone": "12459157", "what_ar": "نفس اللودر من Monetag على المدونة",
  "measured_ar": "المصدر فيه اللودر (تحقق 22:40)، والزون مختلف · الغطاء مش مقيس على المتصفح للمدونة دي",
  "status": "اتقفلت", "decision_ar": "اتقفلت: اللودر اتشال (سكانر 03:31)"},
 {"id": "fnd-003", "law_ids": ["law-006", "law-014"], "closed_at": "2026-12-12T03:31:00+0200", "site": "ulum-basita-science.blogspot.com",
  "zone": "12459159", "what_ar": "نفس اللودر من Monetag على المدونة",
  "measured_ar": "المصدر فيه اللودر (تحقق 22:40)، والزون مختلف · الغطاء مش مقيس على المتصفح للمدونة دي",
  "status": "اتقفلت", "decision_ar": "اتقفلت: اللودر اتشال (سكانر 03:31)"},
 {"id": "fnd-006", "law_ids": [], "closed_at": "2026-12-12T22:51:00+0200", "site": "بنود اللائحة المصرية 144/2009 في سجل الأكواد",
  "what_ar": "بندان من الستة اللي وصّلتهم كانوا موصوفين غلط: «إضاءة 8%/10% — مادة 93» و«حد الارتفاع 1.5×عرض الشارع»",
  "measured_ar": "النص الرسمي (الوقائع المصرية 8 أبريل 2009): الإضاءة والتهوية 8% للسكني و10% للمرافق في المادة 96 صفحة 87 · مادة 93 صفحة 86 صافي الارتفاع 2.70 م · الارتفاع في القرى مرتين عرض الشارع للشوارع 8 م فأكثر (صفحة 34)، مفيش نص بنسبة 1.5",
  "status": "اتقفلت", "decision_ar": "اتقفلت: التسعة بنود اتكتبوا بالنص والفقرة والصفحة من القرار نفسه، والبند الغلط بقى مسجّل «مش في المرجع — والمرجع بيقول غير كده» بدل ما يتشال"},
 {"id": "fnd-007", "law_ids": [], "site": "تهوية الجراجات في سجل الأكواد (garage-fire-1)",
  "what_ar": "سؤال «مين بيحكم تهوية الجراج الميكانيكية وسحب الدخان؟» طلع من كود 305 لكود تاني: كود 305 مافيهوش البند خالص",
  "measured_ar": "كود 305-1 جدول (و-٣) ص 240 المطبوعة: الشرط الوحيد عن التهوية هو «تهوية طبيعية كافية»، والنسبة فيه غير مقروءة في المسح · كود 305-2 (184 صفحة): الباب الأول ص 1-97 تدفئة وتهوية وتكييف وفي آخره 2-5 أسس التحكم في الدخان، الباب الثاني ص 98-146 متطلبات ترخيص المنشأة، الباب الثالث ص 147-168 إنذار ومكافحة حريق، الباب الرابع ص 169-184 تأمين الخدمات الكهربائية، ومفيش بند عن الجراجات في أي باب (قراءة كاملة لصفحات 1-8 و11-22 و35-37 و58-64، وأول أسطر كل صفحة من 40 لـ184) · الكود المسؤول: الكود المصري لاشتراطات الأمان للمنشآت متعددة الأغراض (الجزء الأول: الجراجات)، العمل بيه بقرار 139 لسنة 2024، الوقائع المصرية عدد 64 في 17 مارس 2024",
  "status": "مفتوح",
  "decision_ar": "الحد الفاصل اتسجل: 305 مابيحكمش تهوية الجراج الميكانيكية ولا سحب الدخان، والكود اللي بيحكمها نصه لسه مش مقروء (النسخة المجانية على النت 42 صفحة = الباب الأول والتاني بس). معدلات التهوية وسحب الدخان ماتكتبش في السجل لحد ما تتقرأ من الكود نفسه، والكود بيتباع في المركز القومي لبحوث الإسكان — شراؤه قرار محمد، مش قرار الخط"},
]

# the law-028 checker's own violations become open findings, so they are visible without reading a log
try:
    _v28 = json.load(open("/home/sandbox/out/law028.json", encoding="utf-8")).get("violations") or []
except Exception:
    _v28 = []
if _v28:
    _ids = ", ".join(x["id"] for x in _v28[:8])
    FINDINGS.append({"id": "fnd-004", "law_ids": ["law-028"],
                     "site": "تقرير مشروع الفيلا (villa_calc_report)",
                     "what_ar": "%d بنود مخالفة لقانون 028: %s" % (len(_v28), _ids),
                     "measured_ar": "كلهم من نوع R3: حالة «لم يُقرأ» ومعاها رقم بدل null — والفاحص بيثبت نفسه كل دورة بحقن مخالفة من كل نوع",
                     "status": "مفتوح",
                     "decision_ar": "التصحيح عند خط المنتجات المعمارية: القيمة تتحول null أو تتقرأ من بندها. خط الامتثال بيعلن، ومش بيعدّل بيانات مش بتاعته"})

try:
    _v29 = [v for v in json.load(open("/home/sandbox/out/law029.json", encoding="utf-8")).get("violations", [])
            if v.get("kind") == "loader-without-gate-line"]
except Exception:
    _v29 = []
if _v29:
    FINDINGS.append({"id": "fnd-005", "law_ids": ["law-029", "law-006"],
                     "site": " · ".join(v["site"] for v in _v29),
                     "what_ar": "%d مدونة عليها لودر إعلاني من غير سطر بوابة بيصرّح بيه" % len(_v29),
                     "measured_ar": "الفحص بيدور على مصدر اللودر (nap5k.com / tag.min.js) ويقارنه بسجل التصاريح — والتصاريح فاضية دلوقتي",
                     "status": "مفتوح",
                     "decision_ar": "خط الأموال لازم يكتب سطر البوابة قبل تركيب أي لودر؛ لحد ما يتكتب، كل لودر بيتحسب مخالفة بالاسم"})

# ------------------------------------------- requests with someone else, still open
TICKETS = [
 {"id": "tk-001",
  "title_ar": "طلب استثناء فئات إعلانية إلى Monetag",
  "to": "Monetag", "channel": "email", "sent_at": "2026-12-11T21:44:00+0200",
  "asked_ar": "استثناء فئات القمار والمراهنات والجنسي والديتينج من الحملات على مواقعنا.",
  "status": "معلّق", "effect_ar": "لحد ما يردوا كتابةً، Monetag بتتحسب «مش منشغّلة» بقانون law-006، وأي تشغيل ليها قبل الرد مخالف.",
  "owner_ar": "خط الامتثال (متابعة الرد) · المساعد الرئيسي (قرار التشغيل)"},
]

# ---------------------------------------------------------------- decisions in force (owner instructions)
# Not platform policy and not a law of the project: a standing call the owner made, kept here so the
# line sees it next to the rules. Carries who said it, when, and how it reached us.
DECISIONS = [
 {"id": "dec-001",
  "title_ar": "المواقع اللي تحت مراجعة AdSense بدون Adsterra لحد ما المراجعة تخلص",
  "text_ar": "الثلاث مواقع اللي تحت مراجعة AdSense تفضل بدون وحدات Adsterra لحد ما المراجعة تخلص.",
  "scope_ar": "3 مواقع (الأسماء مش مسجلة عندي لسه)",
  "effect_ar": "بتمنع تركيب أو تشغيل Adsterra على المواقع دي، حتى لو سياسة جوجل بتسمح بالتزامن.",
  "status": "سارية",
  "text_basis": "relayed",
  "source": "تعليمات محمد 9 ديسمبر 2026، وصلتني منسوبة من المساعد الرئيسي",
  "issued_at": "2026-12-09T00:00:00+0200",
  "open_gap_ar": "أسماء المواقع التلاتة محتاجة تتسجل بالاسم عشان القرار يتحول لصف في السجل."},

]

json.dump({"sources": sources, "rules": rules, "platforms": platforms, "assets": assets,
           "qmeta": qmeta, "register": reg, "laws": LAWS, "adsense_sites": _ADSENSE, "tickets": TICKETS, "findings": FINDINGS, "adloader_auth": ADLOADER,
           "policy_notes": POLICY_NOTES, "decisions": DECISIONS, "built_at": NOW},
          open(f"{OUT}/parts.json", "w"), ensure_ascii=False, indent=1)
print("sources read:", sum(1 for s in sources if s["state"] == "read"), "unverified:", sum(1 for s in sources if s["state"] == "unverified"))
print("rules:", len(rules), "verified:", sum(1 for r in rules if r["verified"]))
for r in rules:
    if not r["verified"]: print("  UNVERIFIED:", r["id"], "|", r["source_id"])
print("assets:", len(assets), "platforms:", len(platforms))
for p in platforms: print(f"  {p['id']:<12} accounts={p['accounts']:<3} rules={len(p['rules'])} state={p['state']}")
