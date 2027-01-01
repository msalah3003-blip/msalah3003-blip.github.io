import io, re, sys
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

OLD_BYSITE = """  const bySite=[...PLATS.map(p=>[p[1],pm[p[0]]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k==='other'?'أخرى':k,pm[k]])].map(([k,o])=>`<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${o?'<b>'+fmt(o)+'</b>':'<span class="mut">--</span>'}</div>`).join('');"""

NEW_BYSITE = """  /* 2.11.1 (order of 14 Dec): a figure without a reading date is not a figure. Four states are kept
     apart and each one is named: a reading (with its date), a real zero, under review, and not measured.
     `d.sources` is used when the server sends it; until then the review state comes from REVIEWING,
     which records the project's own state and must move into the data once the server carries it. */
  const REVIEWING=['adsense'];
  const platState=(code,o)=>{const it=(d.items||[]).filter(x=>!x.voided&&x.platform_code===code);
    if(it.length){const last=it.map(x=>String(x.period_end||x.month||'').slice(0,10)).sort().pop();
      const zero=!o||Object.values(o).every(v=>Number(v)===0);
      return {o:o,date:last,state:zero?'صفر حقيقي':'مقروء'};}
    const src=((d.sources)||[]).find(x=>x.platform===code);
    if(src&&src.state)return {o:null,date:src.last_read?String(src.last_read).slice(0,10):'',state:src.state};
    if(REVIEWING.indexOf(code)>=0)return {o:null,date:'',state:'قيد المراجعة'};
    return {o:null,date:'',state:'مش مقيس'};};
  const bySite=[...PLATS.map(p=>[p[1],p[0]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k==='other'?'أخرى':k,k])]
    .map(([k,code])=>{const st=platState(code,pm[code]);
      const val=st.o?'<b>'+fmt(st.o)+'</b>':'<span class="mut">'+esc(st.state)+'</span>';
      const dt=st.date?'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة '+esc(st.date)+'</span>':'';
      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${dt}${val}</div>`;}).join('');"""

assert s.count(OLD_BYSITE) == 1, 'bySite line not found exactly once: %d' % s.count(OLD_BYSITE)
s = s.replace(OLD_BYSITE, NEW_BYSITE, 1)

OLD_H = """  <h2>حسب الموقع</h2><div class="card">${bySite}</div>"""
NEW_H = """  <h2>حسب الموقع</h2><div class="card">${bySite}<div class="mut" style="margin-top:8px;font-size:12px;line-height:1.9">الحالات: مقروء (ومعه تاريخ آخر قراءة) &middot; صفر حقيقي (المصدر قرأ وطلع صفر) &middot; قيد المراجعة &middot; مش مقيس (مفيش قراءة). مفيش رقم من غير تاريخ.</div></div>"""
assert s.count(OLD_H) == 1, 'heading line not found exactly once: %d' % s.count(OLD_H)
s = s.replace(OLD_H, NEW_H, 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('REVIEWING present: %d, platState present: %d' % (s.count("const REVIEWING"), s.count('const platState')))
