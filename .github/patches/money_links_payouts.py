# 2.11.9 (order of 14 Dec 18:47): a dashboard link per source and the Egypt payout routes card.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

OLD_BY = 'const bySite=(_feed&&Array.isArray(_feed.sources)&&_feed.sources.length)\n    ?_feed.sources.map(function(s){\n      const dt=s.last_read?(\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(String(s.last_read).slice(0,10))+\'</span>\'):\'\';\n      const bal=(s.balance==null||s.balance===undefined)?\'<span class="mut">مفيش رقم — الفيد عام</span>\'\n        :(\'<span class="chip c-bad">رقم في فيد عام — مرفوض</span>\');\n      const st=s.state?(\'<span class="mut" style="margin-inline-start:8px">\'+esc(String(s.state))+\'</span>\'):\'\';\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(String(s.platform))}</span>${dt}${bal}${st}</div>`;\n    }).join(\'\')\n    :bySiteOld;'
NEW_BY = 'const DASH={adsense:\'https://www.google.com/adsense/\',adsterra:\'https://publishers.adsterra.com/\',youtube:\'https://studio.youtube.com/\'};\n  const bySite=(_feed&&Array.isArray(_feed.sources)&&_feed.sources.length)\n    ?_feed.sources.map(function(s){\n      const code=String(s.platform||\'\');\n      const dt=s.last_read?(\'<span class="mut" style="font-size:12px;margin-inline-end:8px">آخر قراءة \'+esc(String(s.last_read).slice(0,10))+\'</span>\'):\'\';\n      const bal=(s.balance==null||s.balance===undefined)?\'<span class="mut">مفيش رقم — الفيد عام</span>\'\n        :(\'<span class="chip c-bad">رقم في فيد عام — مرفوض</span>\');\n      const st=s.state?(\'<span class="mut" style="margin-inline-start:8px">\'+esc(String(s.state))+\'</span>\'):\'\';\n      const u=String(s.dashboard_url||DASH[code]||\'\');\n      const lnk=u?(\' <a href="\'+esc(u)+\'" target="_blank" rel="noopener" class="chip c-pri" style="text-decoration:none">لوحة التحكم</a>\'):\'\';\n      return `<div class="row" style="padding:6px 0"><span style="flex:1">${esc(code)}</span>${dt}${bal}${st}${lnk}</div>`;\n    }).join(\'\')\n    :bySiteOld;'
assert s.count(OLD_BY) == 1, 'sources renderer: %d' % s.count(OLD_BY)
s = s.replace(OLD_BY, NEW_BY, 1)

OLD_PAY = '</div>${poSec}'
NEW_PAY = '</div><h2>مسارات الدفع لمصر</h2><div class="card"><div class="mut" style="font-size:12px;margin-bottom:6px">حالة مسجّلة، مش قراءة حيّة — آخر تحقق ١٤ ديسمبر ٢٠٢٦</div>${[[\'Gumroad\',\'بيدفع لمصر بالجنيه — حد أدنى 100 دولار\',\'c-ok\'],[\'PayPal\',\'مقفول لمصر\',\'c-bad\'],[\'Payoneer\',\'تحت المراجعة\',\'c-warn\'],[\'Patreon\',\'بيدفع لمصر — محتاج حساب\',\'c-warn\'],[\'Lemon Squeezy\',\'بيدفع لمصر — محتاج حساب\',\'c-warn\']].map(function(r){return \'<div class=\\"row\\" style=\\"padding:6px 0;border-bottom:1px solid var(--line)\\"><span style=\\"flex:1\\">\'+esc(r[0])+\'</span><span class=\\"chip \'+r[2]+\'\\">\'+esc(r[1])+\'</span></div>\';}).join(\'\')}</div>${poSec}'
assert s.count(OLD_PAY) == 1, 'poSec anchor: %d' % s.count(OLD_PAY)
s = s.replace(OLD_PAY, NEW_PAY, 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('dash: %d | payouts: %d' % (s.count('لوحة التحكم'), s.count('مسارات الدفع لمصر')))
