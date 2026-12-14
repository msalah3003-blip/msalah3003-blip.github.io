# 2.11.3 (order of 14 Dec 18:00): the money table shows two axes and never a hand-written state.
# Replaces the 2.11.1 block. Reading axis = did we read the dashboard, and when (date always shown).
# Project axis = the platform's own state, taken from the feed's sources[].state only. No state in
# the feed means the row shows the date and no judgement. The hardcoded REVIEWING list is gone.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

OLD = '  /* 2.11.1 (order of 14 Dec): a figure without a reading date is not a figure. Four states are kept\n     apart and each one is named: a reading (with its date), a real zero, under review, and not measured.\n     `d.sources` is used when the server sends it; until then the review state comes from REVIEWING,\n     which records the project\'s own state and must move into the data once the server carries it. */\n  const REVIEWING=[\'adsense\'];\n  const platState=(code,o)=>{const it=(d.items||[]).filter(x=>!x.voided&&x.platform_code===code);\n    if(it.length){const last=it.map(x=>String(x.period_end||x.month||\'\').slice(0,10)).sort().pop();\n      const zero=!o||Object.values(o).every(v=>Number(v)===0);\n      return {o:o,date:last,state:zero?\'صفر حقيقي\':\'مقروء\'};}\n    const src=((d.sources)||[]).find(x=>x.platform===code);\n    if(src&&src.state)return {o:null,date:src.last_read?String(src.last_read).slice(0,10):\'\',state:src.state};\n    if(REVIEWING.indexOf(code)>=0)return {o:null,date:\'\',state:\'قيد المراجعة\'};\n    return {o:null,date:\'\',state:\'مش مقيس\'};};\n  const bySite=[...PLATS.map(p=>[p[1],p[0]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k===\'other\'?\'أخرى\':k,k])]\n    .map(([k,code])=>{const st=platState(code,pm[code]);\n      const val=st.o?\'<b>\'+fmt(st.o)+\'</b>\':\'<span class="mut">\'+esc(st.state)+\'</span>\';\n      const dt=st.date?\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(st.date)+\'</span>\':\'\';\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${dt}${val}</div>`;}).join(\'\');'
NEW = '  /* 2.11.3 (order of 14 Dec 18:00): two axes, named separately, and no state written by hand.\n     Reading axis: was the dashboard read, and when. Project axis: the platform\'s own state\n     (under review / accepted / rejected), and it comes from the feed (`sources[].state`) only.\n     If the feed has no state for a platform, the row says the reading date and nothing else -\n     no guessed state, no hardcoded list. A figure still needs its date to be shown at all. */\n  const _srcs=(d.sources)||(_feed&&_feed.sources)||[];\n  const platState=(code,o)=>{const it=(d.items||[]).filter(x=>!x.voided&&x.platform_code===code);\n    const facct=(_feed&&_feed.accounts)?_feed.accounts.filter(a=>a.platform===code).sort((a,b)=>String(b.read_at||\'\').localeCompare(String(a.read_at||\'\')))[0]:null;\n    let date=it.length?it.map(x=>String(x.period_end||x.month||\'\').slice(0,10)).sort().pop():\'\';\n    if(!date&&facct&&facct.read_at)date=String(facct.read_at).slice(0,10);\n    const src=_srcs.filter(x=>x.platform===code).sort((a,b)=>String(b.last_read||\'\').localeCompare(String(a.last_read||\'\')))[0];\n    let label=(src&&src.state)?String(src.state):\'\';\n    if(!label&&it.length){const zero=!o||Object.values(o).every(v=>Number(v)===0);label=zero?\'صفر حقيقي\':\'مقروء\';}\n    return {o:it.length?o:null,date:date,label:label};};\n  const bySite=[...PLATS.map(p=>[p[1],p[0]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k===\'other\'?\'أخرى\':k,k])]\n    .map(([k,code])=>{const st=platState(code,pm[code]);\n      const dt=st.date?\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(st.date)+\'</span>\':\'\';\n      const val=st.o?\'<b>\'+fmt(st.o)+\'</b>\'\n        :(st.label?\'<span class="mut">\'+esc(st.label)+\'</span>\'\n        :(st.date?\'\':\'<span class="mut">مفيش قراءة</span>\'));\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${dt}${val}</div>`;}).join(\'\');'

n = s.count(OLD)
assert n == 1, '2.11.1 block not found exactly once: %d' % n
s = s.replace(OLD, NEW, 1)
assert 'REVIEWING' not in s, 'REVIEWING survived'
assert s.count("const EA_OLD=async()=>{const d=await ctl('earnings');") == 1
s = s.replace("const EA_OLD=async()=>{const d=await ctl('earnings');",
              "const EA_OLD=async()=>{const d=await ctl('earnings');let _feed=null;try{_feed=await eaPub();}catch(e){}", 1)

OLD_LEG = '<div class="mut" style="margin-top:8px;font-size:12px;line-height:1.9">الحالات: مقروء (ومعه تاريخ آخر قراءة) &middot; صفر حقيقي (المصدر قرأ وطلع صفر) &middot; قيد المراجعة &middot; مش مقيس (مفيش قراءة). مفيش رقم من غير تاريخ.</div>'
NEW_LEG = '<div class="mut" style="margin-top:8px;font-size:12px;line-height:1.9">محورين، وكل واحد باسمه: <b>القراءة</b> (آخر قراءة وتاريخها) و<b>حالة المنصة</b> (قيد المراجعة / مقبول / مرفوض). الحالة بتيجي من الفيد، ولو الفيد مفيهوش حالة مفيش حكم بيتقال. ومفيش رقم من غير تاريخ.</div>${(_feed&&_feed.stale)?(\'<div class="mut" style="margin-top:6px;font-size:12px;color:var(--warn)">آخر تحديث: \'+esc(String(_feed.generated_at||\'\').slice(0,10))+\' — الشبكة مش متاحة</div>\'):\'\'}'
assert s.count(OLD_LEG) == 1, 'legend not found once: %d' % s.count(OLD_LEG)
s = s.replace(OLD_LEG, NEW_LEG, 1)

# ---- 2.11.4: the earnings feed is read from the network first; the bundled copy is a dated fallback.
OLD_LIVE = "  const r=await pubOnce(bustUrl(CONSTRUCTION_ROOT+EA_FEED),9000);"
NEW_LIVE = "  const r=await pubOnceLive(bustUrl(EA_FEED_LIVE),4000);"
assert s.count(OLD_LIVE) == 1, 'eaPub fetch line: %d' % s.count(OLD_LIVE)
s = s.replace(OLD_LIVE, NEW_LIVE, 1)

HELPER_ANCHOR = "const eaPub=async()=>{"
HELPER = """/* 2.11.4: the published copy of the earnings feed, read over the network. The bundled copy is a
   fallback that carries its own date; it is never presented as current. */
const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json';
const pubOnceLive=async(url,ms)=>{try{const c=new AbortController();const t=setTimeout(function(){c.abort();},ms);
  const res=await fetch(url,{signal:c.signal,cache:'no-store'});clearTimeout(t);
  if(!res.ok)throw new Error('HTTP '+res.status);
  const data=await res.json();
  return {ok:true,status:res.status,data:data,body:'',why:''};}
  catch(e){const bd=bundledFor(url);
    if(bd)return {ok:true,status:200,data:bd,body:'',why:'',bundled:true,stale:true};
    return {ok:false,status:0,data:null,body:'',why:String((e&&e.message)||e)};}};
"""
assert s.count(HELPER_ANCHOR) == 1
s = s.replace(HELPER_ANCHOR, HELPER + HELPER_ANCHOR, 1)

OLD_SRC = "src:'feed'}"
NEW_SRC = "src:'feed',stale:!!r.stale}"
assert s.count(OLD_SRC) == 1, 'src feed marker: %d' % s.count(OLD_SRC)
s = s.replace(OLD_SRC, NEW_SRC, 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('REVIEWING %d | pubOnceLive %d | stale line %d' % (s.count('REVIEWING'), s.count('pubOnceLive'), s.count('الشبكة مش متاحة')))
