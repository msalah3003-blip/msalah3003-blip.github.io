# 2.11.14 (order of 14 Dec 20:47): the feed read must survive a flaky connection.
#   1. two attempts, 9s each, 1.5s apart, before anything is called a failure
#   2. cache: 'no-store' stays on every attempt
#   3. the last successful read is kept on the device and shown with its own read
#      dates and how old it is, instead of an error screen - a figure without a
#      read date is not a figure, so the cached copy keeps every read_at it had.
#   4. the money view now publishes sources[] itself (closure), so the rows do not
#      depend on another view having run first.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

start = s.index('const eaPub=async()=>{')
end = s.index('\n};\n', start) + len('\n};\n')
old = s[start:end]
assert 'pubOnceLive(bustUrl(EA_FEED_LIVE),4000)' in old, 'eaPub block not found as expected'
assert old.rstrip().endswith('};'), 'eaPub block end looks wrong'

new = r"""const EA_LASTGOOD='eaLastGood';
const eaSaveLast=function(m){try{localStorage[EA_LASTGOOD]=JSON.stringify({at:new Date().toISOString(),feed:m});}catch(e){}};
const eaLoadLast=function(){try{const raw=localStorage[EA_LASTGOOD];if(!raw)return null;const o=JSON.parse(raw);
  if(!o||!o.feed||!Array.isArray(o.feed.accounts)||!o.feed.accounts.length)return null;return o;}catch(e){return null;}};
const eaMapFeed=function(m){
  const accts=Array.isArray(m.accounts)?m.accounts:[];
  const mapped=accts.filter(function(a){return a&&a.kind!=='product'&&a.state!=='product';}).map(function(a){
    const has=(a.state==='zero'||a.state==='read')&&a.amount!=null;
    const site=String(a.site||'');
    return {id:a.id,name:a.name,platform:a.platform,url:site?('https://'+site):(a.url||''),state:a.state,reason:'',
      read_at:a.read_at||null,available:!!a.figure_available,site:site,
      amount:has?a.amount:null,currency:has?(a.currency||''):'',period:a.period||'',figure_date:a.figure_date||''};});
  return {generated_at:m.generated_at,accounts:mapped,
    sources:(Array.isArray(m.sources)?m.sources:[]),
    products:accts.filter(function(a){return a&&(a.kind==='product'||a.state==='product');}),src:'feed'};};
/* محاولتين بمهلة 9 ثواني. لو الاتنين فشلوا: آخر قراءة ناجحة من الجهاز، ومعاها تاريخها وعمرها.
   الشاشة اللي بتقول «مش قادر أقرا» على نت متقطع مش صادقة ولا مفيدة. */
const eaPub=async()=>{
  let r=null;
  for(let i=0;i<2;i++){
    r=await pubOnceLive(bustUrl(EA_FEED_LIVE),9000);
    if(r&&r.ok&&r.data&&Array.isArray(r.data.accounts)&&r.data.accounts.length&&!r.stale)break;
    if(i===0)await new Promise(function(res){setTimeout(res,1500);});
  }
  try{
    if(r&&r.ok&&r.data&&Array.isArray(r.data.accounts)&&r.data.accounts.length&&!r.stale){
      const out=eaMapFeed(r.data);out.stale=false;eaSaveLast(r.data);return out;}
    const last=eaLoadLast();
    if(last){const out=eaMapFeed(last.feed);out.stale=true;out.cached=true;out.cached_at=last.at;return out;}
    if(r&&r.ok&&r.data&&Array.isArray(r.data.accounts)&&r.data.accounts.length){
      const out=eaMapFeed(r.data);out.stale=true;out.bundled=!!r.bundled;return out;}
    return null;
  }catch(e){return null;}
};
"""
s = s[:start] + new + s[end:]

OLD_F = "  const F=f?(eaFromAccounts(f)||eaNodes(f)):null;"
assert s.count(OLD_F) == 1, 'money view F line: %d' % s.count(OLD_F)
NEW_F = ("  const F=f?(eaFromAccounts(f)||eaNodes(f)):null;\n"
         "  /* 2.11.14: المصدر بيتحط هنا في نفس النطاق - مش على window من شاشة تانية. */\n"
         "  window.__eaSrcs=(f&&Array.isArray(f.sources))?f.sources:[];\n"
         "  const _cacheNote=(f&&f.cached)?('<div class=\"card\" style=\"border:2px solid var(--warn);line-height:1.9\"><b style=\"color:var(--warn)\">مفيش نت دلوقتي — دي آخر قراءة ناجحة</b><div class=\"mut\" style=\"margin-top:6px\">آخر قراءة ناجحة كانت '+esc(eaDT(f.cached_at))+' · '+esc(qAge(f.cached_at))+' فاتوا. الأرقام والحالات اللي تحت من الوقت ده، مش من دلوقتي.</div></div>'):'';")
s = s.replace(OLD_F, NEW_F, 1)

OLD_R = "return _cl+eaFileView(F)+prodH+EANAV;};"
assert s.count(OLD_R) == 1, 'money view return: %d' % s.count(OLD_R)
s = s.replace(OLD_R, "return _cl+_cacheNote+eaFileView(F)+prodH+EANAV;};", 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
for k in ['EA_LASTGOOD','eaMapFeed','cached_at','window.__eaSrcs','_cacheNote','pubOnceLive(bustUrl(EA_FEED_LIVE),9000)']:
    print('%s: %d' % (k, s.count(k)))
