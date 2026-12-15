#!/usr/bin/env python3
"""Money tab, 15 Dec: four fields per card, Arabic state, and no raw provider reply.

Applied by .github/workflows/money-cards.yml. index.html is 1.5 MB and the web editor takes it one
file at a time, so the change is applied here as exact string replacements: each one refuses to run
when its target text is no longer there, and reports SAME when it was already applied.

  account card : platform name (Arabic) + state (Arabic) + amount + read date. Nothing else.
  source card  : the provider metrics table is gone.
  state        : a row with no reading reads «مقروءش» - a state, not an error.
  arClean()    : any run of more than three Latin words is dropped, even across · - | /
"""
import hashlib, sys

IPATH = 'android/app/src/main/assets/index.html'
EDITS = [
  ("const eaSt=s=>EA_SS[s]||['c-warn','غير متاح'];",
   "const eaSt=s=>EA_SS[s]||['c-warn','غير متاح'];\n/* 15 Dec (his point): no provider sentence in English on an Arabic screen. A run of more than three\n   Latin words in a row is dropped whole, even when the words are separated by · - | / (a provider\n   writes its reply as a list, not as a sentence); a short token (a name, a currency, a URL) stays. */\nfunction arClean(t){\n  try{\n    let v=String(t==null?'':t);\n    v=v.replace(/[A-Za-z0-9'\\u2019.\\-]+(?:[ \\t]*[\\u00b7|/\\u2013\\u2014\\-][ \\t]*[A-Za-z0-9'\\u2019.\\-]+|[ \\t]+[A-Za-z0-9'\\u2019.\\-]+){3,}/g,'');\n    v=v.replace(/[ \\t]{2,}/g,' ').replace(/^[\\s\\u00b7:\\u060c,\\-]+|[\\s\\u00b7:\\u060c,\\-]+$/g,'');\n    return v;\n  }catch(e){return '';}\n}\n/* The platform's name in Arabic. An unknown platform keeps its own short name rather than a\n   translation nobody can check. */\nconst EA_PLAT={adsense:'أدسنس',adsterra:'أدسترّا',digistore24:'ديجي ستور',youtube:'يوتيوب',facebook:'فيسبوك',\n  instagram:'إنستجرام',tiktok:'تيك توك',pinterest:'بينترست',medium:'ميديوم',reddit:'ريديت',rumble:'رامبل',\n  payhip:'بيهيب',rakuten:'راكوتن',awin:'أوين',cj:'سي جيه',impact:'إمباكت',teepublic:'تي بابليك',redbubble:'ريد بابل',\n  admaven:'أد ميفن',infolinks:'إنفو لينكس',monetag:'مونيتاج',clarity:'كلاريتي',superprof:'سوبر بروف',yumpu:'يومبو',\n  paypal:'باي بال',stripe:'سترايب',gumroad:'جم رود',amazon:'أمازون',\n  /* 15 Dec, his decision: a brand he knows in Arabic is Arabic. «affiliate» is not a brand, it is a\n     category, so it says what it is - «شبكة عمولة». Any name not in this map stays as the feed wrote\n     it, in Latin: a wrong translation is worse than a name he can still recognise. */\n  affiliate:'شبكة عمولة'};"),
  ('h+=_ord.map(x=>{\n    /* 2.11.15 (15 Dec, his point): the card carries FOUR things and nothing else - the platform\'s\n       name in Arabic, its state in Arabic, the amount, and the date that amount was read. What was\n       here before was the provider\'s own reply in English (Promoclocks / Order form visitors /\n       Conversion rate / Gross / Refunds ...), which is not his language and not his question. */\n    const _srcs2=(window.__eaSrcs||[]);\n    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];\n    const _dash=(_src&&_src.dashboard_url)?String(_src.dashboard_url):(EA_DASH[x.platform]||\'\');\n    const read=x.read_at||x.readAt||x.pulledAt||null;\n    const has=x.amount!=null&&x.amount!==\'\'&&read;\n    const hrs=eaH(read),old=hrs!=null&&hrs>24;\n    const rawState=(_src&&_src.state)?String(_src.state):String(x.state||\'\');\n    /* Arabic state. A row with no reading is «مقروءش» - a state, not an error. A row that WAS read\n       but came back without a number says so, because «مقروء» next to a dash reads as a contradiction. */\n    let st;\n    if(rawState===\'blocked\'||rawState===\'error\'||rawState===\'failed\') st=EA_MST[rawState];\n    else if(!read) st=[\'c-warn\',\'مقروءش\'];\n    else if(has) st=[\'c-ok\',\'مقروء\'];\n    else st=[\'c-warn\',\'مقروء من غير رقم\'];\n    /* The name: his account\'s own name when it is already Arabic (نون أفلييت), else the Arabic brand\n       map, else the name as the feed wrote it - a Latin name he can still recognise beats a wrong\n       translation. «affiliate» is a category, so it says «شبكة عمولة» and not a brand. */\n    const ownName=String(x.name||x.account||\'\');\n    const pname=/[\u0600-ۿ]/.test(ownName)\n      ? arClean(ownName)\n      : (EA_PLAT[String(x.platform||\'\').toLowerCase()]||arClean(ownName||String(x.platform||x.id||\'\')));\n    return `<div class="card"${rawState===\'blocked\'?\' style="border:1px solid var(--bad)"\':\'\'}><div class="row"><b style="flex:1">${esc(pname)}</b><span class="chip ${st[0]}">${esc(st[1])}</span></div>     <div class="row" style="margin-top:8px;gap:8px"><span class="mut" style="flex:1">المبلغ</span><b dir="ltr" style="text-align:left;font-size:17px">${has?esc(money(x.amount,x.currency||\'\')):\'<span class="mut" style="font-size:15px">—</span>\'}</b></div>     <div class="mut" style="margin-top:6px">${read?(\'اتقرأ \'+eaDT(read)+(hrs==null?\'\':(hrs<1?\' · الآن\':\' · قبل \'+Number(Math.round(hrs)).toLocaleString(\'en-US\')+\' ساعة\'))):\'مقروءش\'}</div>     ${old?\'<div class="mut" style="margin-top:2px"><b style="color:var(--warn)">الرقم قديم</b></div>\':\'\'}     ${isU(x.url)?`<button class="btn ghost" style="width:100%;margin-top:8px" data-uo="${U(x.url)}">${ic(\'link\')}المصدر الرسمي</button>`:\'\'}${_dash?`<a class="btn ghost" href="${esc(_dash)}" target="_blank" rel="noopener" style="display:block;text-align:center;width:100%;margin-top:8px;text-decoration:none">لوحة التحكم</a>`:\'\'}</div>`;}).join(\'\');',
   'h+=_ord.map(x=>{\n    /* 2.11.15 (15 Dec, his point): the card carries FOUR things and nothing else - the platform\'s\n       name in Arabic, its state in Arabic, the amount, and the date that amount was read. What was\n       here before was the provider\'s own reply in English (Promoclocks / Order form visitors /\n       Conversion rate / Gross / Refunds ...), which is not his language and not his question. */\n    const _srcs2=(window.__eaSrcs||[]);\n    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];\n    const _dash=(_src&&_src.dashboard_url)?String(_src.dashboard_url):(EA_DASH[x.platform]||\'\');\n    const read=x.read_at||x.readAt||x.pulledAt||null;\n    const has=x.amount!=null&&x.amount!==\'\'&&read;\n    const hrs=eaH(read),old=hrs!=null&&hrs>24;\n    const rawState=(_src&&_src.state)?String(_src.state):String(x.state||\'\');\n    /* Arabic state. A row with no reading is «مقروءش» - a state, not an error. A row that WAS read\n       but came back without a number says so, because «مقروء» next to a dash reads as a contradiction. */\n    let st;\n    if(rawState===\'blocked\'||rawState===\'error\'||rawState===\'failed\') st=EA_MST[rawState];\n    else if(!read) st=[\'c-warn\',\'مقروءش\'];\n    else if(has) st=[\'c-ok\',\'مقروء\'];\n    else st=[\'c-warn\',\'مقروء من غير رقم\'];\n    /* The name: his account\'s own name when it is already Arabic (نون أفلييت), else the Arabic brand\n       map, else the name as the feed wrote it - a Latin name he can still recognise beats a wrong\n       translation. «affiliate» is a category, so it says «شبكة عمولة» and not a brand. */\n    const ownName=String(x.name||x.account||\'\');\n    const pname=/[\u0600-ۿ]/.test(ownName)\n      ? arClean(ownName)\n      : (EA_PLAT[String(x.platform||\'\').toLowerCase()]||arClean(ownName||String(x.platform||x.id||\'\')));\n    return `<div class="card"${rawState===\'blocked\'?\' style="border:1px solid var(--bad)"\':\'\'}><div class="row"><b style="flex:1">${esc(pname)}</b><span class="chip ${st[0]}">${esc(st[1])}</span></div>     <div class="row" style="margin-top:8px;gap:8px"><span class="mut" style="flex:1">المبلغ</span><b dir="ltr" style="text-align:left;font-size:17px">${has?esc(money(x.amount,x.currency||\'\')):\'<span class="mut" style="font-size:15px">—</span>\'}</b></div>     <div class="mut" style="margin-top:6px">${read?(\'اتقرأ \'+eaDT(read)+(hrs==null?\'\':(hrs<1?\' · الآن\':\' · قبل \'+Number(Math.round(hrs)).toLocaleString(\'en-US\')+\' ساعة\'))):\'مقروءش\'}</div>     ${old?\'<div class="mut" style="margin-top:2px"><b style="color:var(--warn)">الرقم قديم</b></div>\':\'\'}     ${isU(x.url)?`<button class="btn ghost" style="width:100%;margin-top:8px" data-uo="${U(x.url)}">${ic(\'link\')}المصدر الرسمي</button>`:\'\'}${_dash?`<a class="btn ghost" href="${esc(_dash)}" target="_blank" rel="noopener" style="display:block;text-align:center;width:100%;margin-top:8px;text-decoration:none">لوحة التحكم</a>`:\'\'}</div>`;}).join(\'\');'),
  ('<div style="margin-top:6px">${eaMetrics(x.metrics)}</div>${x.waiting?`<div class="mut" style="margin-top:6px">${esc(x.waiting)}</div>`:\'\'}',
   '${x.waiting?`<div class="mut" style="margin-top:6px">${esc(arClean(x.waiting))}</div>`:\'\'}'),
  ("${eaAr(_missRows.length)} حساب من غير بيانات${_parts.length?' ('+_parts.join('، ')+')':''} · الشرطة تعني أن السحب لم يرجع برقم، وليست صفرا.",
   "${eaAr(_missRows.length)} حساب مقروءش${_parts.length?' ('+_parts.join('، ')+')':''} · «مقروءش» حالة مش خطأ: الرقم مش موجود في آخر قراءة، وده مش صفر."),
  ("var LGT_ORDER=['vault_password','google_session','oauth','email_code_login','dead','unknown'];",
   "var LGT_ORDER=['vault_password','google_session','oauth','email_code_login','dead','unknown'];\n/* 15 Dec (his point): a locked vault must not read «غير مقروء» for something the bundled vault file\n   already knows. The file says which accounts have a saved password, so that count is shown and named\n   as coming from the file; the other types say «مش معروف» instead of pretending nothing is known. */\nfunction lgChipCount(k,n,read,vltPw){\n  if(read||n)return ppN(n);\n  if(k==='vault_password'&&vltPw)return ppN(vltPw)+' في الخزنة';\n  return 'مش معروف';\n}"),
  ("esc(LGT[k].ar)+' '+((CNT[k]===0&&!lgRead)?'غير مقروء':ppN(CNT[k]))+'</button>'",
   "esc(LGT[k].ar)+' '+lgChipCount(k,CNT[k],lgRead,vltPw)+'</button>'"),
  ("var ALLR=reg.concat(prop),CNT={all:ALLR.length},F=window._lgF||'all';",
   "var ALLR=reg.concat(prop),CNT={all:ALLR.length},F=window._lgF||'all';   var _vs=BUNDLED['vault-status'],vltPw=(_vs&&Array.isArray(_vs.entries))?_vs.entries.filter(function(e){return e.has_password;}).length:0;"),
  ("+(lgRead?'':' الخزنة مقفولة، فمفيش صف نوعه مقروء، فمكان الصفر مكتوب «غير مقروء».')",
   "+(lgRead?'':' الخزنة مقفولة: عدد اللي عليهم باسورد من ملف الخزنة المدمج، والباقي «مش معروف» لحد ما تتفتح.')"),
]


def main():
  s = open(IPATH, encoding="utf-8").read()
  start = s
  for old, new in EDITS:
    if new in s:
      print("SAME  (already applied): %s..." % old[:60].replace("\n", " "))
      continue
    if old not in s:
      print("NOT FOUND: %s..." % old[:120].replace("\n", " "))
      return 1
    s = s.replace(old, new, 1)
    print("EDIT  %d -> %d chars" % (len(old), len(new)))
  if s == start:
    print("nothing to do")
    return 2
  open(IPATH, "w", encoding="utf-8").write(s)
  print("wrote %s (%d bytes, sha %s)" % (IPATH, len(s.encode("utf-8")), hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]))
  return 0


if __name__ == "__main__":
  sys.exit(main())
