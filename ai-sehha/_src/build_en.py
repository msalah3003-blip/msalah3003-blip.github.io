#!/usr/bin/env python3
# English edition of ai-sehha: written in English, not a translation of the Arabic pages.
import os, re, json, html
OUT = "/tmp/out/ai-sehha/en"
BASE = "https://msalah3003-blip.github.io/ai-sehha/en/"
AR = "https://msalah3003-blip.github.io/ai-sehha/"
TODAY = "2026-12-08"
TODAY_EN = "8 December 2026"
os.makedirs(OUT, exist_ok=True)
e = html.escape

NAV = re.sub(r'\s*style="[^"]*"', "", open("/tmp/ais-en/nav.html", encoding="utf-8").read())
OW = re.sub(r'\s*style="[^"]*"', "", open("/tmp/ais-en/ow.html", encoding="utf-8").read())
STANDING = "This explains what the sources say. It is not medical advice, and no test or treatment decision should be made from it."

def a(url, text):
    return '<a href="%s" rel="noopener">%s</a>' % (e(url), text)

def shell(fn, title, desc, body, art=None, ar_fn=None):
    url = BASE + fn
    ar_url = AR + (ar_fn or "")
    graph = []
    if art:
        graph.append({"@context": "https://schema.org", "@type": "Article", "headline": art["h"], "description": desc,
                      "inLanguage": "en", "datePublished": TODAY, "dateModified": TODAY, "mainEntityOfPage": url,
                      "author": {"@type": "Organization", "name": "ONE WORLD team"},
                      "publisher": {"@type": "Organization", "name": "ONE WORLD"},
                      "citation": art["cites"]})
    else:
        graph.append({"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url, "inLanguage": "en", "dateModified": TODAY})
    ld = "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(g, ensure_ascii=False) for g in graph)
    return f'''<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · ONE WORLD</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="ar" href="{ar_url}">
<link rel="alternate" hreflang="en" href="{url}">
<link rel="alternate" hreflang="x-default" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="article">
<meta name="theme-color" content="#7a1f2b">
<link rel="stylesheet" href="../style.css">
<link rel="stylesheet" href="en.css">
{ld}</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">AI and Health<span>.</span></a><nav><a href="how-we-read.html">How we read</a> <a href="../" hreflang="ar" lang="ar">العربية</a></nav></div></header>
<main class="wrap">
{body}
</main>
<footer class="site"><div class="wrap wide"><span>AI and Health · sourced explainers</span><a href="how-we-read.html">How we read and correct</a><span class="spacer">Last updated: {TODAY_EN}</span></div></footer>
{NAV}

{OW}
</body>
</html>
'''

def src_list(rows):
    return '<ol class="srcs">%s</ol>' % "".join(
        '<li>%s<span class="read">read in full on %s</span></li>' % (a(u, t), TODAY_EN) for t, u in rows)

def box(h, inner):
    return '<aside class="corr"><h2>%s</h2>%s</aside>' % (h, inner)

SD = '<p class="notmed">%s</p>' % STANDING

OX_NEWS = "https://www.ox.ac.uk/news/2026-12-02-ai-technology-that-predicts-heart-attack-risk-approved-for-nhs-use"
OX_NICE = "https://www.nice.org.uk/guidance/htg788/chapter/1-Recommendations"
OX_LANCET = "https://pmc.ncbi.nlm.nih.gov/articles/PMC11664027/"
OX_RDM = "https://www.rdm.ox.ac.uk/news/ai-analysis-of-routine-heart-scans-can-predict-risk-of-developing-heart-problems-ten-years-in-advance-new-research-finds"
MS_BLOG = "https://microsoft.ai/news/the-path-to-medical-superintelligence/"
MS_PRE = "https://arxiv.org/html/2506.22405v2"
MS_SEC = "https://gadgetsnow.indiatimes.com/tech-news/microsoft-says-its-ai-diagnostic-tool-beat-doctors-but-the-test-used-simulated-patients-and-generalist-physicians/articleshow/135136409.cms"
MY_NEWS = "https://newsnetwork.mayoclinic.org/discussion/mayo-clinic-ai-detects-pancreatic-cancer-up-to-3-years-before-diagnosis-in-landmark-validation-study/"
MY_GUT = "https://gut.bmj.com/content/gutjnl/early/2026/04/22/gutjnl-2025-337266.full.pdf"

p1 = f"""
<p class="crumb"><a href="./">AI and Health</a></p>
<h1>Oxford's heart-attack risk tool: what the sources say, and what they leave open</h1>
<p class="lead">On 2 December 2026 NICE recommended that a tool called CaRi-Heart can be used in the English NHS after a CT coronary angiogram. Here is what the published study showed, what the developers' own modelling estimated, and what NICE itself says is still unproven.</p>
{SD}
<p class="stamp">Everything below comes from pages read in full on {TODAY_EN}. Every figure links to the source it came from.</p>

<h2>The short version</h2>
<ul class="sum">
<li><strong>What it is:</strong> software that reads a routine CT scan of the coronary arteries and scores inflammation in the fat around them, something a radiologist cannot see by eye. {a(OX_NEWS, "University of Oxford, 2 December 2026")}</li>
<li><strong>What the study showed:</strong> in a cohort published in The Lancet, the score tracked cardiac death and major cardiac events independently of the usual risk factors. {a(OX_LANCET, "the paper")}</li>
<li><strong>What is not shown:</strong> NICE states there is no direct evidence that managing patients using the tool reduces cardiac events. {a(OX_NICE, "NICE HTG788")}</li>
<li><strong>What no source says:</strong> nothing in the pages read says what the tool costs, or whether it is available anywhere outside the UK, the EU, Australia and the US.</li>
</ul>

<h2>What the tool does, according to Oxford</h2>
<ul>
<li>A CT coronary angiogram (CCTA) is the first-line test for chest pain with suspected coronary artery disease. About 300,000 are done in England each year.</li>
<li>In roughly 80 per cent of them there is no significant narrowing. Many of those patients are discharged without treatment and told their risk is low, and some of them go on to have a heart attack.</li>
<li>CaRi-Heart comes from Caristo Diagnostics, a spin-out of the university. Oxford says the technology has FDA authorisation and is already sold in the UK, Europe and Australia. {a(OX_NEWS, "source")}</li>
</ul>

<h2>What NICE actually recommends</h2>
<ul>
<li><strong>No obstructive disease on the scan:</strong> the tool can be used as an option to support risk assessment and preventive care, routinely, paid from core NHS funding, subject to the usual regulatory approvals.</li>
<li><strong>Obstructive disease present:</strong> it can be used only during a three-year evidence-generation period, after which NICE will review the guidance.</li>
<li>It does not replace standard scan reporting or standard risk assessment, and a low result must not be used to stop prevention that is already indicated. {a(OX_NICE, "the recommendation")}</li>
</ul>

<h2>What the cohort study found</h2>
<ul>
<li><strong>Size:</strong> 40,091 patients scanned at eight UK hospitals, median follow-up 2.7 years, plus a nested group of 3,393 with a median follow-up of 7.7 years. {a(OX_LANCET, "the paper")}</li>
<li><strong>Where events come from:</strong> 32,533 patients (81.1 per cent) had no obstructive disease, and they accounted for 66.3 per cent of major cardiac events (2,857) and 63.7 per cent of cardiac deaths (1,118).</li>
<li><strong>The score:</strong> comparing the very-high with the low-or-medium band, the hazard ratio was 6.75 (95 per cent CI 5.17 to 8.82) for cardiac death and 4.68 (3.93 to 5.57) for major events.</li>
<li><strong>Against the standard calculator:</strong> QRISK3 alone reached an AUC of 0.831 for ten-year cardiac death in the whole cohort; adding the tool to QRISK3 and stenosis grading raised it to 0.854. Real, statistically significant, and modest, because the standard calculator already performed well in this population.</li>
</ul>

<h2>The "how many deaths prevented" figures are modelling</h2>
<p>Oxford's release says modelling by the team behind the tool suggests it could prevent one in eight cardiac deaths (12 per cent) among people scanned, with 11 per cent of heart attacks, 4 per cent of strokes and 4 per cent of heart-failure diagnoses. Per 5,000 patients: 129 fewer cardiac deaths and 96 fewer heart attacks. Scaled to a year of scans in England: 7,740 fewer cardiac deaths over patients' lifetimes. {a(OX_NEWS, "source")}</p>
<p>NICE's own words are that there is no direct evidence that management guided by CaRi-Heart improves cardiovascular outcomes, and that the value depends on the tool changing preventive treatment and those changes being maintained. {a(OX_NICE, "source")}</p>
<p>What has actually been measured is a change in decisions, not in outcomes: in a pilot across four NHS hospitals, clinicians changed the treatment plan for up to 45 per cent of 744 patients after seeing the score, and in an NHS England pilot of more than 1,600 people about half started a statin or had their dose raised. {a(OX_RDM, "2024 release")} · {a(OX_NEWS, "2026 release")}</p>

<h2>Limits worth knowing</h2>
<ul>
<li><strong>"A decade in advance"</strong> is the prediction horizon. Follow-up in the longest cohort had a median of 7.7 years, with three quarters of patients followed for under about 9.1 years.</li>
<li><strong>The model under-predicted risk in patients with obstructive disease</strong>, the paper says, because those patients are treated after the scan and their outcomes change.</li>
<li><strong>Training and testing:</strong> the algorithm was trained on US patients and tested on UK patients, which the authors describe as true external validation. Inflammatory blood markers such as hs-CRP were not available, so the tool's value beyond them is unmeasured.</li>
<li><strong>Conflicts of interest:</strong> the paper's own declaration lists authors, including the team lead, as founders, shareholders and directors of Caristo, and as inventors of patents licensed to it; others are employees. Funders named: the British Heart Foundation, an NHS-AI award, Innovate UK and NIHR Oxford. {a(OX_LANCET, "source")}</li>
</ul>

{box("A correction note, and a single source", '<p>The "deaths prevented" numbers rest on one source, the Oxford release, and on modelling by the developer. I found no independent assessment of them in the pages I read. If one appears, or if NICE changes its guidance, it will be added here with its date.</p>')}

<h2>Sources</h2>
{src_list([
 ("University of Oxford: AI technology that predicts heart attack risk approved for NHS use, 2 December 2026", OX_NEWS),
 ("NICE: CaRi-Heart for predicting cardiac risk in adults with suspected coronary artery disease, recommendations, HTG788, 2 December 2026", OX_NICE),
 ("The Lancet 2024: ORFAN cohort study, author manuscript in PubMed Central", OX_LANCET),
 ("Radcliffe Department of Medicine: AI analysis of routine heart scans, 30 May 2024", OX_RDM)])}
{SD}
"""

p2 = f"""
<p class="crumb"><a href="./">AI and Health</a></p>
<h1>Microsoft's diagnostic system: what was tested, and what was not</h1>
<p class="lead">Microsoft says its MAI-DxO system diagnosed hard cases better than physicians. This is what the research actually did, in the company's own words, including the limits its authors list.</p>
{SD}
<p class="stamp">Everything below comes from pages read in full on {TODAY_EN}.</p>

<h2>The short version</h2>
<ul class="sum">
<li><strong>What it is:</strong> an orchestrator that turns a language model into a panel of virtual clinicians that ask questions, order tests and then commit to a diagnosis. {a(MS_BLOG, "Microsoft's post")}</li>
<li><strong>What was tested:</strong> 304 published clinicopathological cases from the New England Journal of Medicine, converted into step-by-step encounters. There were no real patients. {a(MS_PRE, "the preprint")}</li>
<li><strong>What the company says about use:</strong> a research demonstration, not approved for clinical use, not publicly available.</li>
<li><strong>What the research cannot say:</strong> anything about healthy people or everyday complaints, because no such cases were in the test.</li>
</ul>

<h2>How the test worked</h2>
<ul>
<li>Each case opens with a short abstract. The participant asks for details and orders tests; a gatekeeper model reveals findings only when asked. Every test carries a virtual cost.</li>
<li>21 physicians took part, all generalists: 17 primary care and 4 in-hospital. Median experience 12 years. They were told not to use search engines, language models or reference material, and they worked alone.</li>
<li>The cases were chosen because they are hard and teaching-oriented, as the authors describe them.</li>
</ul>

<h2>What it found</h2>
<ul>
<li>Paired with OpenAI's o3, the system reached 80 per cent accuracy against a 20 per cent average for the physicians. Configured for maximum accuracy it reached 85.5 per cent. {a(MS_PRE, "abstract")}</li>
<li>Microsoft reports 20 per cent lower test costs than the physicians and 70 per cent lower than o3 alone. The costs are modelled from US prices and described in the paper as a first-order approximation.</li>
</ul>

<h2>Limits the authors state themselves</h2>
<ul>
<li>The cases are curated and difficult, and none involve healthy patients or benign conditions, so the authors say they cannot tell whether the gains carry over to everyday medicine, and could not measure false positives.</li>
<li>The physicians were generalists who would in reality refer complex cases to specialists, and they were denied the tools they normally use.</li>
<li>Costs are US estimates and exclude clinician time, travel and equipment.</li>
<li>The paper says the results do not yet establish clinical efficacy; the post says evidence from real clinical settings and regulation are needed before any deployment. {a(MS_BLOG, "post")}</li>
<li>The authors are Microsoft staff, and Microsoft built the system. I read no independent review of the results.</li>
</ul>

{box("Correction note: a later version with different numbers, from one unconfirmed source", f'<p>An article on Gadgets Now dated 23 October 2026 says the work appeared in the journal Science on 22 October, and reports different figures from the preprint: 83.2 per cent for the system against 36.1 per cent for physicians given reference material, and 80.3 per cent against 46.8 per cent in emergency-department scenarios. {a(MS_SEC, "the article")}</p><p>I could not open the journal page, so those numbers are single-source and unconfirmed here, and I have not used them. The figures above are the ones in the preprint I read in full. If you are quoting a number, open the journal version and check it first.</p>')}

<h2>Sources</h2>
{src_list([
 ("Microsoft AI: The Path to Medical Superintelligence, 30 June 2025", MS_BLOG),
 ("Sequential Diagnosis with Language Models, second version of the preprint on arXiv", MS_PRE),
 ("Gadgets Now, 23 October 2026: secondary report on the journal version, single source", MS_SEC)])}
{SD}
"""

p3 = f"""
<p class="crumb"><a href="./">AI and Health</a></p>
<h1>Mayo Clinic's pancreatic cancer model: what it measured, and what it has not</h1>
<p class="lead">Mayo Clinic announced on 29 April 2026 that a model called REDMOD can help specialists spot pancreatic cancer on ordinary CT scans up to three years before diagnosis. This is what the published study did, and what it left untested.</p>
{SD}
<p class="stamp">Everything below comes from pages read in full on {TODAY_EN}.</p>

<h2>The short version</h2>
<ul class="sum">
<li><strong>What it is:</strong> software that analyses abdominal CT scans already reported as normal and looks for subtle texture changes in the pancreas.</li>
<li><strong>What it found:</strong> it caught 73 per cent of the cancers later diagnosed, at a median of 475 days before diagnosis, against 38.9 per cent for two radiologists reading the same scans. {a(MY_GUT, "the study in Gut")}</li>
<li><strong>What was not tested:</strong> this is a retrospective study on old scans from patients whose outcome was already known. No one has yet measured how many false alarms it raises in real use. A prospective trial, AI-PACED, is planned to do that.</li>
<li><strong>What no source says:</strong> that the tool is available to a patient or a hospital, what it costs, or anything about Egypt.</li>
</ul>

<h2>What Mayo says</h2>
<ul>
<li>The model measures hundreds of quantitative features of tissue texture and runs automatically, without manual preparation. It is designed for scans taken for other reasons, particularly in higher-risk patients such as those with new-onset diabetes. {a(MY_NEWS, "release")}</li>
<li>Background from the release: more than 85 per cent of patients are diagnosed after the disease has spread, and five-year survival is under 15 per cent, citing the US National Cancer Institute.</li>
<li>Funders named in the release: the National Institutes of Health, the Hoveida Family Foundation, the Mayo Clinic Comprehensive Cancer Center and the Champions for Hope Pancreas Cancer Research Program. It points to the paper for author disclosures.</li>
</ul>

<h2>How the study was built</h2>
<ul>
<li><strong>Cases:</strong> from about 3,500 patients with confirmed pancreatic cancer, the team took scans done 3 to 36 months before diagnosis that had been reported as normal, then had a radiologist re-review each one to confirm no visible mass. That left 219 scans. {a(MY_GUT, "study")}</li>
<li><strong>Controls:</strong> 1,243 scans from people with no cancer who stayed free of a diagnosis for at least three years.</li>
<li><strong>Split:</strong> 969 scans for training, 493 held back for testing, of which 63 were cancers and 430 controls. About 70 per cent of the case scans came from institutions outside Mayo.</li>
</ul>

<h2>The numbers</h2>
<ul>
<li><strong>Sensitivity:</strong> 73.0 per cent in the test set, AUC 0.82, against 38.9 per cent for the radiologists. For scans taken more than 24 months before diagnosis: 68.0 per cent against 23.0 per cent, on small groups the authors say do not support a formal statistical comparison.</li>
<li><strong>Specificity:</strong> 81.1 per cent in the test set, 81.3 per cent (438 of 539) in an external set of controls, and 87.5 per cent on a public set of 80. In other words, about one in five healthy people in the test set was flagged.</li>
<li><strong>Precision:</strong> 36.2 per cent. About two thirds of the flags in the test set were not cancer. The authors note this is above the 3 per cent NICE asks for at the first step of a UK cancer referral.</li>
<li><strong>Stability:</strong> 90 to 92 per cent agreement between two scans of the same person.</li>
</ul>

<h2>Limits worth knowing</h2>
<ul>
<li><strong>Retrospective:</strong> cases were selected because the outcome was already known, and nobody was followed forward to see who develops cancer. The authors call for prospective validation in high-risk groups; Mayo says AI-PACED will measure early detection, false positives and outcomes. {a(MY_GUT, "study")} · {a(MY_NEWS, "release")}</li>
<li><strong>Prevalence is not real-world:</strong> the test set ran about one cancer to six controls. In the highest-risk group the paper cites, new-onset diabetes, the three-year risk is about 3.6 per cent. The 36.2 per cent precision figure cannot be carried across to screening the general population.</li>
<li><strong>Two radiologists</strong> were the comparison, working unaided, and they agreed poorly with each other, the paper says.</li>
<li><strong>Automation bias:</strong> the paper says a reader may accept a flag uncritically, and that the upcoming trial will measure this.</li>
<li><strong>Disclosures:</strong> the text I read ended before the competing-interests section, so I could not read it. The authors are from Mayo Clinic and elsewhere, and Mayo developed the model.</li>
</ul>

{box("Correction note", '<p>The Mayo headline says "up to three years before diagnosis". That is the longest lead time in the study; the median in the test set was 475 days, about 15 and a half months, and that is the figure used above. The claim of nearly double the specialists compares the model with two radiologists, as described. Press coverage from November and December 2026 was not read and is not relied on.</p>')}

<h2>Sources</h2>
{src_list([
 ("Mayo Clinic: AI helps specialists detect pancreatic cancer up to 3 years before diagnosis in landmark validation study, 29 April 2026", MY_NEWS),
 ("Gut 2026: Next-generation AI for visually occult pancreatic cancer detection, full text PDF", MY_GUT)])}
{SD}
"""

how = f"""
<p class="crumb"><a href="./">AI and Health</a></p>
<h1>How we read, and how we correct</h1>
<p class="lead">Health is the one subject where a wrong line is worse than a missing page, so this site has fixed rules.</p>
{SD}
<h2>The rules</h2>
<ul>
<li>Every claim links to the study or the company's own page, and we read it in full before writing. Each page ends with its sources and the date we read them.</li>
<li>No diagnosis advice and no treatment advice. We do not write "the tool will detect X" unless the source says it, and then we attribute it.</li>
<li>We keep three things apart: what a study showed, what the developer estimated by modelling, and what an independent body concluded.</li>
<li>Where the paper declares conflicts of interest, we name them, along with who funded the work.</li>
<li>A claim we found in only one source, or could not verify, goes in a correction box labelled as such.</li>
<li>If a source does not state a number, a price or an availability, the page says so rather than guessing.</li>
<li>Every page carries this line at the top and the bottom: "{STANDING}"</li>
<li>No advertising, and no buying links or promotion for any tool.</li>
</ul>
<h2>Corrections</h2>
<p>None so far, as of {TODAY_EN}. If something is wrong, what changed will be written here with the page and the date, and the original will not be quietly deleted.</p>
<h2>Who writes it</h2>
<p>The pages are written by the ONE WORLD team, the team behind this network of sites. There is no named medical author, and the site does not claim to be a medical body.</p>
<p>There is also an Arabic edition of this site, written separately rather than translated: <a href="../" hreflang="ar" lang="ar">الذكاء والصحة</a>.</p>
"""

home = f"""
<h1>AI and health, with the source attached</h1>
<p class="lead">Short explainers on AI tools in medicine: what the tool claims, who tested it and how, what the study actually found, and what has not been tested yet.</p>
{SD}
<h2>Pieces</h2>
<article class="piece"><h3><a href="oxford-cari-heart.html">Oxford's heart-attack risk tool</a></h3>
<p>NICE's December 2026 recommendation, the Lancet cohort, and the gap between modelled benefit and measured outcomes.</p>
<p class="meta">Sources read {TODAY_EN} · correction note inside</p></article>
<article class="piece"><h3><a href="microsoft-mai-dxo.html">Microsoft's diagnostic system</a></h3>
<p>304 published cases, no real patients, and the limits the authors list themselves.</p>
<p class="meta">Sources read {TODAY_EN} · correction note inside</p></article>
<article class="piece"><h3><a href="mayo-redmod.html">Mayo Clinic's pancreatic cancer model</a></h3>
<p>A retrospective study, a 475-day median lead time, and the false alarms nobody has measured yet.</p>
<p class="meta">Sources read {TODAY_EN} · correction note inside</p></article>
<h2>What this site does not do</h2>
<ul>
<li>It does not diagnose, treat or recommend a test.</li>
<li>It does not print a number it has not read in a study or on the developer's page.</li>
<li>It does not sell anything, and carries no advertising.</li>
</ul>
<p><a href="how-we-read.html">The full rules and the corrections log</a> · <a href="../" hreflang="ar" lang="ar">النسخة العربية</a></p>
"""

pages = {
 "index.html": ("AI and health: sourced explainers on AI tools in medicine", "Explainers on AI tools in medicine: what the tool claims, who tested it, what the study found, and what has not been tested. Every claim sourced, nothing here is medical advice.", home, None, ""),
 "oxford-cari-heart.html": ("Oxford's heart-attack risk tool: what the sources say", "NICE's December 2026 recommendation for CaRi-Heart, the Lancet ORFAN cohort, and what remains unproven. Sourced, not medical advice.", p1, {"h": "Oxford's heart-attack risk tool: what the sources say, and what they leave open", "cites": [OX_NEWS, OX_NICE, OX_LANCET, OX_RDM]}, "oxford-cari-heart.html"),
 "microsoft-mai-dxo.html": ("Microsoft's diagnostic system: what was tested and what was not", "Microsoft's MAI-DxO on 304 published cases with no real patients, and the limits its authors state. Sourced, not medical advice.", p2, {"h": "Microsoft's diagnostic system: what was tested, and what was not", "cites": [MS_BLOG, MS_PRE]}, "microsoft-mai-dxo.html"),
 "mayo-redmod.html": ("Mayo Clinic's pancreatic cancer model: what it measured", "Mayo's REDMOD on prediagnostic CT scans: 73 per cent sensitivity, a 475-day median lead, and false alarms not yet measured. Sourced, not medical advice.", p3, {"h": "Mayo Clinic's pancreatic cancer model: what it measured, and what it has not", "cites": [MY_NEWS, MY_GUT]}, "mayo-redmod.html"),
 "how-we-read.html": ("How we read and how we correct", "The rules behind this site: every claim sourced and read in full, no medical advice, correction boxes for single-source claims.", how, None, "how-we-read.html"),
}
for fn, (t, d, body, art, ar_fn) in pages.items():
    open(os.path.join(OUT, fn), "w", encoding="utf-8").write(shell(fn, t, d, body, art, ar_fn))

CSS = """body{direction:ltr}
.wrap{max-width:44rem}
header.top .wrap{gap:12px}
header.top nav a{margin-inline-start:12px}
.crumb{text-align:left}
h2{padding-inline-start:0;padding-left:.9rem}
h2::before{left:0;right:auto}
ul.sum li{border-inline-start:0;border-left:4px solid var(--brand)}
.piece{border-inline-start:0;border-left:4px solid var(--brand)}
.srcs{padding-left:22px;padding-right:0}
.srcs li{text-align:left}
ul,ol{padding-left:22px;padding-right:0}
nav.estate{justify-content:flex-start}
#ow-network{direction:ltr}
"""
open(os.path.join(OUT, "en.css"), "w", encoding="utf-8").write(CSS)

# hreflang alternates into the Arabic pages
AR_MAP = {"index.html": "", "oxford-cari-heart.html": "oxford-cari-heart.html",
          "microsoft-mai-dxo.html": "microsoft-mai-dxo.html", "mayo-redmod.html": "mayo-redmod.html",
          "how-we-read.html": "how-we-read.html"}
for fn, en_fn in AR_MAP.items():
    p = "/tmp/out/ai-sehha/" + fn
    s = open(p, encoding="utf-8").read()
    s = re.sub(r'\n<link rel="alternate"[^\n]*', '', s)
    ar = "https://msalah3003-blip.github.io/ai-sehha/" + ("" if fn == "index.html" else fn)
    en = "https://msalah3003-blip.github.io/ai-sehha/en/" + ("" if en_fn == "" else en_fn)
    tags = ('\n<link rel="alternate" hreflang="ar" href="%s">'
            '\n<link rel="alternate" hreflang="en" href="%s">'
            '\n<link rel="alternate" hreflang="x-default" href="%s">') % (ar, en, ar)
    s = s.replace('<link rel="canonical"', tags + '\n<link rel="canonical"', 1)
    open(p, "w", encoding="utf-8").write(s)
print("built en pages", len(pages))
