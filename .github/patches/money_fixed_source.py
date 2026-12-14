# 2.11.5 (order of 14 Dec 18:34): the published feed moves to a fixed path and its sources[] is the
# single display source. A null balance is «مفيش قراءة», never zero. Currencies are never summed.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

OLD_URL = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json';"
NEW_URL = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/data/earnings.json';"
assert s.count(OLD_URL) == 1, 'live url: %d' % s.count(OLD_URL)
s = s.replace(OLD_URL, NEW_URL, 1)

OLD_BD = "  catch(e){const bd=bundledFor(url);"
NEW_BD = "  catch(e){const bd=bundledFor(EA_FEED);"
assert s.count(OLD_BD) == 1, 'bundled fallback: %d' % s.count(OLD_BD)
s = s.replace(OLD_BD, NEW_BD, 1)

OLD_BY = 'const bySite=[...PLATS.map(p=>[p[1],p[0]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k===\'other\'?\'أخرى\':k,k])]\n    .map(([k,code])=>{const st=platState(code,pm[code]);\n      const dt=st.date?\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(st.date)+\'</span>\':\'\';\n      const val=st.o?\'<b>\'+fmt(st.o)+\'</b>\'\n        :(st.label?\'<span class="mut">\'+esc(st.label)+\'</span>\'\n        :(st.date?\'\':\'<span class="mut">مفيش قراءة</span>\'));\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${dt}${val}</div>`;}).join(\'\');'
NEW_BY = 'const bySiteOld=[...PLATS.map(p=>[p[1],p[0]]),...Object.keys(pm).filter(k=>!known.includes(k)).map(k=>[k===\'other\'?\'أخرى\':k,k])]\n    .map(([k,code])=>{const st=platState(code,pm[code]);\n      const dt=st.date?\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(st.date)+\'</span>\':\'\';\n      const val=st.o?\'<b>\'+fmt(st.o)+\'</b>\'\n        :(st.label?\'<span class="mut">\'+esc(st.label)+\'</span>\'\n        :(st.date?\'\':\'<span class="mut">مفيش قراءة</span>\'));\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(k)}</span>${dt}${val}</div>`;}).join(\'\');\n  /* 2.11.5: the published feed\'s sources[] is the single display source when it is there.\n     One row per platform, with its own balance, currency, state and last-read date. A null\n     balance is «مفيش قراءة», never a zero. Currencies are shown as they arrive, never summed. */\n  const bySite=(_feed&&Array.isArray(_feed.sources)&&_feed.sources.length)\n    ?_feed.sources.map(function(s){\n      const dt=s.last_read?(\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(String(s.last_read).slice(0,10))+\'</span>\'):\'\';\n      const bal=(s.balance==null)?\'<span class="mut">مفيش قراءة</span>\'\n        :(\'<bdi dir="ltr" style="font-weight:700">\'+esc(String(s.balance))+\' \'+esc(String(s.currency||\'\'))+\'</bdi>\');\n      const st=s.state?(\'<span class="mut" style="margin-inline-start:8px">\'+esc(String(s.state))+\'</span>\'):\'\';\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(String(s.platform))}</span>${dt}${bal}${st}</div>`;\n    }).join(\'\')\n    :bySiteOld;'
assert s.count(OLD_BY) == 1, 'bySite statement: %d' % s.count(OLD_BY)
s = s.replace(OLD_BY, NEW_BY, 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('sources-first: %d | live url fixed: %d' % (s.count('bySiteOld'), s.count('earnings.json')))
