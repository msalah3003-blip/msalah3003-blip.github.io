#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""شاشة المال (VIEWS.ea) — إصلاحات المحتوى الخمسة، بلا أي تغيير في الشكل أو الترتيب.

المرحلة 1 — النصوص:
  1. كارت «مسارات الدفع لمصر» كان فيه تاريخ ثابت «آخر تحقق ١٤ ديسمبر ٢٠٢٦» هيفضل يدّعي تحقق
     مش حاصل. بقى «ملاحظة ثابتة — مش متحققة آليًا»، ومن غير أي تاريخ في الكود.
  2. Gumroad بعد قراءة التوثيق الرسمي (مصر = EGP، والحد الأدنى 100 دولار للسحب المجدول، والفوري
     من غير حد أدنى) + لينك التوثيق في نفس الكارت.
  3. «قُرئ من الحساب» بقت «آخر قراءة للحساب»، وحالة الأرباح في سطر مستقل.

المرحلة 2 — الصفوف:
  4. `eaMapFeed` كان بيبني الصف من غير `stateText`، فـ«payout معلوماته ناقصة» (أدسترّا) و
     «0 جاهز · 29 قيد التجهيز» (أدسنس) كانوا بيضيعوا.
  5. أي منصة في `sources[]` مالهاش حساب (يوتيوب «مش مقيس») بقى ليها صف.
  6. نص سبب الصف كان بيتطبع مرتين في نفس الكارت — بقى مرة واحدة.

السكربت آمن لو اتشغّل أكتر من مرة: كل مرحلة بتتخطى لو علامتها موجودة.
"""
import io

P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
orig = s


def sub(old, new, expect):
    global s
    n = s.count(old)
    assert n == expect, 'expected %d got %d for: %s' % (expect, n, old[:70])
    s = s.replace(old, new)
    print('ok  x%d  %s' % (expect, old[:60].replace('\n', ' ')))


# ---------------------------------------------------------------- المرحلة 1
if 'ملاحظة ثابتة — مش متحققة آليًا' in s and 'آخر تحقق ١٤ ديسمبر' not in s:
    print('phase 1 already applied, skipping')
else:
    sub('حالة مسجّلة، مش قراءة حيّة — آخر تحقق ١٤ ديسمبر ٢٠٢٦',
        'ملاحظة ثابتة — مش متحققة آليًا',
        2)
    sub("['Gumroad','بيدفع لمصر بالجنيه — حد أدنى 100 دولار','c-ok']",
        "['Gumroad','بيدفع لمصر بالجنيه — 100 دولار حد أدنى للسحب المجدول، ومفيش حد أدنى للسحب الفوري','c-ok']",
        2)
    LINK = ('<div class="mut" style="font-size:11px;margin-bottom:6px"><a href='
            '"https://gumroad.com/help/article/13-getting-paid" target="_blank" rel="noopener">'
            'توثيق Gumroad: الدول والعملات والحد الأدنى</a></div>')
    NOTE = '<div class="mut" style="font-size:12px;margin-bottom:6px">ملاحظة ثابتة — مش متحققة آليًا</div>'
    sub(NOTE + '${', NOTE + LINK + '${', 1)
    sub(NOTE + "'+rows", NOTE + LINK + "'+rows", 1)
    sub("""${read?('قُرئ من الحساب '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):('مفيش قراءة: '+esc(why))}""",
        """${read?('آخر قراءة للحساب: '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):'مفيش قراءة للحساب'}""",
        1)
    sub("""<div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
        """<div class="mut" style="margin-top:2px">${has?'الأرباح: مقروءة من الحساب':'الأرباح: '+esc(why)}</div><div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
        1)

# ---------------------------------------------------------------- المرحلة 2
if 'stateText:String(a.stateText' in s:
    print('phase 2 already applied, skipping')
else:
    sub("state:a.state,reason:'',",
        "state:a.state,stateText:String(a.stateText||''),reason:'',",
        1)
    sub("""  return {generated_at:m.generated_at,accounts:mapped,""",
        """  const _have={};mapped.forEach(function(a){if(a&&a.platform)_have[a.platform]=1;});
  (Array.isArray(m.sources)?m.sources:[]).forEach(function(x){
    if(!x||!x.platform||_have[x.platform])return;
    const nm=({youtube:'يوتيوب',adsense:'أدسنس',adsterra:'أدسترّا'})[x.platform]||x.platform;
    const st=String(x.state||'مش مقيس');
    mapped.push({id:'src-'+x.platform,platform:x.platform,name:nm,url:'',state:st,
      stateText:st+' — مفيش قراءة مسجّلة',reason:'',read_at:x.last_read||null,available:false,
      site:'',amount:null,currency:'',period:'',figure_date:''});
  });
  return {generated_at:m.generated_at,accounts:mapped,""",
        1)
    sub("""${(has?why0:why)?`<div class="mut" style="margin-top:6px;line-height:1.9">${esc(has?why0:why)}</div>`:''}""",
        """${(has&&why0)?`<div class="mut" style="margin-top:6px;line-height:1.9">${esc(why0)}</div>`:''}""",
        1)

# ---------------------------------------------------------------- المرحلة 3
# صف مفيهوش دخل: «مفيش دخل لحد [تاريخ القراءة]» بدل الشرطة. الشرطة من غير تاريخ مش معلومة.
if 'مفيش دخل لحد' in s:
    print('phase 3 already applied, skipping')
else:
    sub("""'<span class="mut" style="font-size:15px" title="لم يرجع السحب برقم، وليست صفرا">—</span>'""",
        """(read?'<span class="mut" style="font-size:13px">مفيش دخل لحد '+eaDT(read)+'</span>':'<span class="mut" style="font-size:15px" title="لم يرجع السحب برقم، وليست صفرا">—</span>')""",
        1)

# ---------------------------------------------------------------- المرحلة 4
# سطر واحد بس: المبالغ بتتبعت لمحمد على تليجرام، والمسار العام مبيحملش أرقام (قراره).
if 'المسار العام مبيحملش أرقام' in s:
    print('phase 4 already applied, skipping')
else:
    sub("""المسار <bdi dir="ltr">/api/ctl/earnings/money</bdi> مصدر قديم مش مستخدم ومش بيتقرأ من هنا.""",
        """المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        1)

# ---------------------------------------------------------------- المرحلة 5
# سطر المصدر من غير اسم ملف خام: «التحديث اليومي المنشور» بدل مسار earnings-....json (قرار محمد).
if 'التحديث اليومي المنشور' in s:
    print('phase 5 already applied, skipping')
else:
    sub("""مصدر الأرقام: الفيد المنشور <bdi dir="ltr">'+esc(EA_FEED)+'</bdi>. المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        """مصدر الأرقام: التحديث اليومي المنشور. المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        1)

if s != orig:
    io.open(P, 'w', encoding='utf-8').write(s)
    print('written %s (%d -> %d chars)' % (P, len(orig), len(s)))
else:
    print('nothing to change')

for k in ['آخر تحقق ١٤ ديسمبر', 'قُرئ من الحساب', 'ملاحظة ثابتة — مش متحققة آليًا',
          'stateText:String(a.stateText', 'src-', 'has&&why0', '13-getting-paid',
          'المسار العام مبيحملش أرقام', 'التحديث اليومي المنشور']:
    print('  %-34s %d' % (k, s.count(k)))


# App audit: on-device commands, plan snapshot freshness, and update comparison.
from pathlib import Path
import sys

p = Path(sys.argv[1] if len(sys.argv)>1 else 'android/app/src/main/assets/index.html')
s = p.read_text()

def change(old, new):
    global s
    if s.count(new) == 1:
        return
    if s.count(old) != 1:
        raise ValueError('expected exactly one patch anchor: '+old[:80])
    s = s.replace(old,new,1)

change('const pfCard=e=>{','const pfCard=(e,historical)=>{')
change("+esc(e.title||'')+'</b>'+pfChip(e.state)+'</div>';", "+esc(e.title||'')+'</b>'+(historical?'':pfChip(e.state))+'</div>';")
change('const pfGroup=(title,arr,open)=>{','const pfGroup=(title,arr,open,historical)=>{')
change("+arr.length+' · '+esc(top)+'</span></summary>'+\n    arr.map(pfCard).join('')+'</details>';};", "+arr.length+(historical?'':' · '+esc(top))+'</span></summary>'+\n    arr.map(e=>pfCard(e,historical)).join('')+'</details>';};")
start=s.rindex('VIEWS.pln=async()=>{')
end=s.index('AFTER.pln=()=>{',start)
v=s[start:end]
if 'const historicalPlan=' not in v:
    a=v.index('  let F=null,err=')
    b=v.index("  if(F.chain)",a)
    v=v[:a]+'''  let F=null,bundledPlan=false;
  window._PLAN=null;
  try{
    const R=await pubGetSt(PLAN_FILE_URL);
    if(R&&R.ok&&R.data&&R.data.schema==='empire.plan/5'&&Array.isArray(R.data.stages)){
      F=R.data;bundledPlan=R.bundled===true;
    }
  }catch(e){}
  if(!F)return '<div class="card" style="border-color:var(--bad)"><b>تعذر قراءة الخطة</b><div class="mut" style="margin-top:6px;line-height:1.9">حالة الخطة مش متاحة دلوقتي.</div></div>';
  const C=F.counts||{},gen=F.generated_at||'',saved=Date.parse(gen);
  const dated=Number.isFinite(saved)&&saved<=Date.now();
  const historicalPlan=bundledPlan||!dated||Date.now()-saved>86400000;
  if(!historicalPlan)window._PLAN=F;
  let h='<div class="card" style="border-color:'+(historicalPlan?'var(--warn)':'var(--pri)')+'"><div class="row"><b style="flex:1;font-size:15px">'+(historicalPlan?'نسخة سابقة من الخطة':'إحنا فين')+'</b><span class="chip '+(historicalPlan?'c-warn':'c-pri')+'">'+(historicalPlan?'مش حالة دلوقتي':'الخطة')+'</span></div>';
  if(historicalPlan)h+='<div class="mut" style="margin-top:6px;font-size:12px;color:var(--warn);line-height:1.8">'+(bundledPlan?'الخطة اللي ظاهرة محفوظة في نسخة التطبيق. ما اتأكدش تحديثها من المصدر.':'مافيش قراءة حديثة مؤكدة للخطة.')+'</div>';
  h+='<div class="mut" style="margin-top:8px;font-size:11px">'+(dated?'تاريخ النسخة: '+esc(eaDT(gen))+pfAge(gen):'تاريخ النسخة مش معروف')+'</div>';
  h+='<div class="mut" style="margin-top:8px;line-height:1.9;font-size:13px">'+
     [['stages','مراحل'],['plans','خطط'],['plans_extra','خطط إضافية'],['products','منتجات'],['subscriptions','اشتراكات'],['sites','مواقع'],['ops','تشغيل'],['devices','أجهزة']].filter(x=>C[x[0]]!=null).map(x=>esc(x[1])+' '+esc(String(C[x[0]]))).join(' · ')+'</div></div>';
'''+v[b:]
    v=v.replace('if(running.length)h+=','if(!historicalPlan&&running.length)h+=').replace('if(blocked.length)h+=','if(!historicalPlan&&blocked.length)h+=')
    import re
    v,total=re.subn(r"(h\+=pfGroup\([^\n]+,(?:true|false))\);",r'\1,historicalPlan);',v)
    assert total==19,total
    v=v.replace("  h+='<h2>اسأل الخطة", "  if(!historicalPlan)h+='<h2>اسأل الخطة")
    s=s[:start]+v+s[end:]
# The local command path uses the same UI handlers as the visible buttons.
change('<span class="chip c-ok">شايف كل المشروع</span>','<span class="chip c-ok">داخل التطبيق</span>')
change('<b style="flex:1">أرسل طلبًا</b>','<b style="flex:1">نفّذ أو اكتب طلبًا</b>')
change('سيفتح تيليجرام والطلب مكتوب هناك، وتضغط إرسال بنفسك. التطبيق لا يرسل شيئًا.','الأوامر المعروفة بتتنفّذ هنا. الطلب الخارجي تقدر تفتحه في تليجرام وتبعته بنفسك.')
change('placeholder="مثال: اقرأ أرباح أدسنس اليوم" oninput="sendUpd()"','placeholder="مثال: افتح شاشة الأرقام" oninput="sendUpd()"')
change('onclick="sendTg()">افتح تيليجرام بالطلب</button>', 'onclick="asCommandBox()">نفّذ داخل التطبيق</button><button class="btn ghost" id="sendExternal" style="width:100%;margin-top:6px" onclick="sendTg()">افتح الطلب الخارجي في تليجرام</button>')
change("b.disabled=over||empty;b.style.opacity=(over||empty)?'.45':'1';", "b.disabled=over||empty;b.style.opacity=(over||empty)?'.45':'1';\n  const ext=$('#sendExternal');if(ext)ext.disabled=over||empty;")
local=r'''function localCommandText(s){return String(s||'').normalize('NFKC').replace(/[\u064B-\u065F\u0670\u0640]/g,'').replace(/[أإآ]/g,'ا').replace(/[\s]+/g,' ').trim();}
async function localAppCommand(input){
  const q=localCommandText(input);
  if(/^(?:افحص|شغل فحص|فحص) تحديث التطبيق$/.test(q)){
    const r=await checkUpd(true);
    return {handled:true,text:r&&r.state==='new'?'في نسخة أحدث. استخدم زر «تحديث الآن» لو حابب تثبّتها.':updLine()};
  }
  if(/^(?:حدث|تحديث) (?:الصفحة|الشاشة)(?: الحالية)?$/.test(q)){
    if(!['ea','ch','subs','num','nm','bal','nt','st'].includes(route))return {handled:true,text:'إعادة القراءة من المساعد متاحة للأرباح والقنوات والأرقام والأرصدة والإشعارات والإعدادات فقط.'};
    closeAs();await render();return {handled:true,screen:true};
  }
  const aliases={'الارقام':'num','كل الارقام':'num','الارقام الموحدة':'num','الارباح':'ea','الارصدة':'bal','القنوات':'ch','المشتركين':'subs','الاشعارات':'nt','طلباتي':'at','الاعدادات':'st','مواقعي':'ac'};
  const refreshable=new Set(['ea','ch','subs','num','nm','bal','nt','st']);
  const resolve=key=>{
    if(Object.prototype.hasOwnProperty.call(aliases,key))return aliases[key];
    const items=allScr().filter(x=>[x[1],scrTitle(x[0])].some(t=>localCommandText(t)===key)&&typeof VIEWS[x[0]]==='function');
    return items.length===1?items[0][0]:'';
  };
  const refresh=q.match(/^(?:حدث|تحديث|اعد قراءة) (?:بيانات |ارقام )?(.+)$/);
  const read=q.match(/^(?:اقرا|قراءة|اسحب ارقام) (الارصدة|الارباح|القنوات|المشتركين|الارقام)$/);
  const open=q.match(/^(?:افتح|فتح|اعرض)(?: شاشة)? (.+)$/);
  if(refresh||read||open){
    const target=resolve((refresh||read||open)[1]);
    const limited=new Set(['pbot','cn','con','prop','sd','pp','pl2','pl3','pl4','pr','vd','vz','vt','pw','rc','lk','gm','ap','ig','lgn','ss','egr','enc']);
    if(!target||!routeOk(target)||limited.has(target)||(refresh&&!refreshable.has(target)))return {handled:true,text:'الأمر ده مش متاح من المساعد. جرّب «افتح شاشة القنوات»، «حدّث بيانات الأرقام» أو «اقرأ الأرصدة». ما اتنفذش أي طلب خارجي.'};
    asGo(target);return {handled:true,screen:true};
  }
  return {handled:false};
}
async function asCommandBox(){
  const t=$('#sendT'),m=$('#sendMsg'),b=$('#sendB');if(!t||!m||!b||b.disabled)return;
  const v=t.value.trim();if(!v||sendLen(v)>SEND_CAP)return;
  b.disabled=true;
  try{
    const r=await localAppCommand(v);
    if(r.screen){t.value='';return;}
    m.dataset.k='ok';m.textContent=r.handled?r.text:'ما اتنفذش أي أمر. جرّب «افتح شاشة الأرباح»، «حدّث الصفحة»، أو «افحص تحديث التطبيق». الأفعال الخارجية ليها مسارها وموافقتها.';
    m.style.color='var(--mut)';
  }catch(e){m.dataset.k='ok';m.textContent='تعذر تنفيذ الأمر داخل التطبيق.';m.style.color='var(--bad)';}
  finally{sendUpd();}
}
'''
change("function openAs(){$('#asheet')",local+"function openAs(){$('#asheet')")
change('''    const loc=await asLocal(q);''', '''    const command=await localAppCommand(q);
    if(command.handled){if(command.text)_ath.push({r:'a',t:command.text});return;}
    const loc=await asLocal(q);''')

# Compare only a known version or version code. Do not use a withdrawn APK endpoint as a fallback.
change("if(st==='cur')return 'إنت على آخر نسخة ('+esc(String(_upd.ver||VERSION))+')'+(at?' · فحص '+esc(at):'');", "if(st==='cur')return 'مفيش تحديث متاح للنسخة دي ('+esc(String(VERSION))+')'+(at?' · فحص '+esc(at):'');")
change("const newer=same?false:((code&&VCODE)?code>VCODE:vcmp(ver,VERSION)>0);", "const cmpKnown=(code>0&&VCODE>0)||(/^\\d+(?:\\.\\d+)*$/.test(ver)&&/^\\d+(?:\\.\\d+)*$/.test(VERSION));\n        if(!same&&!cmpKnown){_upd={state:'bad',at:Date.now()};updShow();updNote();try{hdrPaint();}catch(e){}return _upd;}\n        const newer=!same&&(code>0&&VCODE>0?code>VCODE:vcmp(ver,VERSION)>0);")
change("else if(last.code===404)_upd={state:'missing'};", "else if(last.code===410)_upd={state:'none',at:Date.now()};\n  else if(last.code===404)_upd={state:'missing',at:Date.now()};")
if "['pln','nt'].includes(route)" not in s:
    change("+'</bdi><span class=\"hst '+lv+'\">'+esc(HDR.label||'—')+'</span>')+'</small>'+",
           "+'</bdi>'+(route==='pln'?'':'<span class=\"hst '+lv+'\">'+esc(HDR.label||'—')+'</span>'))+'</small>'+")
    
    change("s==='cur'?'أنت على آخر نسخة معروفة على السيرفر ('+(_upd.ver||'')+')':", "s==='cur'?'مفيش تحديث متاح للنسخة دي ('+VERSION+')':")

p.write_text(s)


# Android audit: source date and plain-language product feed fallback.
from pathlib import Path
import sys

def fix_display(p):
    s=p.read_text()
    def upd(old,new):
        nonlocal s
        if s.count(new)==1:return
        if s.count(old)!=1:raise ValueError('display anchor missing or duplicated: '+old[:70])
        s=s.replace(old,new,1)
    upd("async function hdrLoad(force){", """function measuredAt(v){
  const t=typeof v==='string'?Date.parse(v):NaN;
  return Number.isFinite(t)&&t<=Date.now()?v:'';
}
async function hdrLoad(force){""")
    upd("  const sr=await pubGetSt(bustUrl('appdata/status/stages.json'));", "  const sr=await pubGetSt(bustUrl('appdata/status/stages.json'));\n  HDR.stageReadAt=sr&&sr.ok&&sr.data?measuredAt(sr.data.generated_at):'';")
    upd("    const at=gen?eaDT(gen):'غير معروف';\n    window._PLNLABEL=", "    window._PLNREADAT=measuredAt(gen);\n    const at=window._PLNREADAT?eaDT(window._PLNREADAT):'غير معروف';\n    window._PLNLABEL=")
    upd("(route==='pln'?'':'<span class=\"hst '+lv+", "(['pln','nt'].includes(route)?'':'<span class=\"hst '+lv+")
    upd("  const head='<div class=\"card\" style=\"border-color:'+lc+'\">'+\n    '<div class=\"row\"><b style=\"flex:1\">حالة المشروع: '+esc(H.label)+'</b>", """  const statusAt=window._PLNLABEL?window._PLNREADAT:H.stageReadAt;
  const statusDate=statusAt?('آخر قراءة: '+eaDT(statusAt)):'تاريخ القراءة مش معروف';
  const head='<div class="card" style="border-color:'+lc+'">'+
    '<div class="row"><b id="nt-status-summary" style="flex:1">حالة المشروع: '+esc(H.label)+' · <span id="nt-source-date">'+esc(statusDate)+'</span></b>""")
    upd("الحالة محسوبة من أرقام المراحل المنشورة ومن نسخة التطبيق.'+(H.at?(' آخر قراءة: '+esc(hAge(new Date(H.at).toISOString()))+'.'):'')+'</div>'+", "الحالة من آخر بيانات متاحة، مش من وقت فتح الشاشة.</div>'+")
    upd("VIEWS.tp=async()=>{\n  var q=Date.now();", """const TP_LAST_READ='ow_product_trend_last_read';
function tpKnownAt(v){
  const current=measuredAt(v);let old='';
  try{old=measuredAt(localStorage.getItem(TP_LAST_READ));}catch(e){}
  if(current&&(!old||Date.parse(current)>Date.parse(old))){try{localStorage.setItem(TP_LAST_READ,current);}catch(e){}return current;}
  return old||current;
}
VIEWS.tp=async(readProducts=pubGetSt)=>{
  var q=Date.now();""")
    upd("var r1=await pubGetSt(TC_URLS.products+'?t='+q);","var r1=await readProducts(TC_URLS.products+'?t='+q);")
    upd("var r2=await pubGetSt(TC_URLS.products_fallback+'?t='+q);","var r2=await readProducts(TC_URLS.products_fallback+'?t='+q);")
    upd("""    h+='<div class="card" style="border-color:var(--warn)"><b style="color:var(--warn)">ملف المنتجات مش مقروء</b>'+
      '<div class="mut" style="margin-top:6px;line-height:1.9">الشاشة بتحاول '+tcTok(TC_URLS.products)+' الأول، وبعده '+tcTok(TC_URLS.products_fallback)+'.<br>رد السيرفر: <bdi dir="ltr">'+esc(String(r1.status||0))+'</bdi> للأول. مفيش ملف منتجات مقروء دلوقتي، فكل حقول المنظومة «غير متاح» بسبب ده، مش صفر.</div></div>';
    return h+'<div style="height:90px"></div>';
  }
  var newSchema=""", """    const last=tpKnownAt();
    h+='<div id="tp-read-failed" class="card" role="status" style="border-color:var(--warn)"><b style="color:var(--warn)">مش قادر أحدّث دلوقتي</b>'+
      '<div class="mut" style="margin-top:6px;line-height:1.9">'+(last?'آخر بيانات: '+esc(eaDT(last)):'مفيش قراءة سابقة مؤكدة.')+'</div></div>';
    return h+'<div style="height:90px"></div>';
  }
  tpKnownAt(P.generated_at);
  var newSchema=""")
    upd('مفيش رقم مخترع: اللي null بيقول «غير متاح» وسببه من ملف المصدر.', 'الرقم اللي ما اتقراش بيظهر «غير متاح»، مش صفر.')
    p.write_text(s)

fix_display(Path(sys.argv[1] if len(sys.argv)>1 else 'android/app/src/main/assets/index.html'))
