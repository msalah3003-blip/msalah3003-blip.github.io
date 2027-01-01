# 2.11.15 (order of 14 Dec 22:06): the money screen must carry, per row, the dashboard link, and the
# Egypt payout card must actually render on it; and the local numbers reader must stop painting a red
# error card at the bottom of a screen that reads the live feed.
#   1. every account row gets «لوحة التحكم» from sources[].dashboard_url, falling back to the same
#      platform map the old earnings view used (adsense / adsterra / youtube)
#   2. «مسارات الدفع لمصر» is included on the money screen (it lived only in the old view)
#   3. VIEWS.ea no longer appends VIEWS.mn(), which is what produced «ملف الأرباح لم يُقرأ» there;
#      a failed feed read now shows the last-good banner instead (already in place)
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

# 1. dashboard link on the row
OLD_SRC = "    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];"
assert s.count(OLD_SRC) == 1, 'row source lookup: %d' % s.count(OLD_SRC)
s = s.replace(OLD_SRC, OLD_SRC + "\n    const _dash=(_src&&_src.dashboard_url)?String(_src.dashboard_url):(EA_DASH[x.platform]||'');", 1)

OLD_TAIL = """    ${isU(x.url)?`<button class="btn ghost" style="width:100%;margin-top:8px" data-uo="${U(x.url)}">${ic('link')}المصدر الرسمي</button>`:''}</div>`;}).join('');"""
assert s.count(OLD_TAIL) == 1, 'row tail: %d' % s.count(OLD_TAIL)
NEW_TAIL = """    ${isU(x.url)?`<button class="btn ghost" style="width:100%;margin-top:8px" data-uo="${U(x.url)}">${ic('link')}المصدر الرسمي</button>`:''}${_dash?`<a class="btn ghost" href="${esc(_dash)}" target="_blank" rel="noopener" style="display:block;text-align:center;width:100%;margin-top:8px;text-decoration:none">لوحة التحكم</a>`:''}</div>`;}).join('');"""
s = s.replace(OLD_TAIL, NEW_TAIL, 1)

# 2 + 3: constants and the wrapper
OLD_WRAP = "const EA_BASE=VIEWS.ea;VIEWS.ea=async()=>{window.__eaSummary='';window.__eaNote='';await loadVerif();const b=await EA_BASE();let mnSec='';try{mnSec=await VIEWS.mn();}catch(e){}return (window.__eaSummary||'')+ADS_CARD()+EA_SUB_NOTE+b+mnSec;};"
assert s.count(OLD_WRAP) == 1, 'money wrapper: %d' % s.count(OLD_WRAP)
NEW_WRAP = (
"/* 2.11.15: لوحة تحكم لكل منصة، وكارت مسارات الدفع لمصر على شاشة المال نفسها. */\n"
"const EA_DASH={adsense:'https://www.google.com/adsense/',adsterra:'https://publishers.adsterra.com/',youtube:'https://studio.youtube.com/'};\n"
"const EA_PAYOUTS=(function(){\n"
"  const rows=[['Gumroad','بيدفع لمصر بالجنيه — حد أدنى 100 دولار','c-ok'],['PayPal','مقفول لمصر','c-bad'],['Payoneer','تحت المراجعة','c-warn'],['Patreon','بيدفع لمصر — محتاج حساب','c-warn'],['Lemon Squeezy','بيدفع لمصر — محتاج حساب','c-warn']];\n"
"  return '<h2>مسارات الدفع لمصر</h2><div class=\"card\"><div class=\"mut\" style=\"font-size:12px;margin-bottom:6px\">حالة مسجّلة، مش قراءة حيّة — آخر تحقق ١٤ ديسمبر ٢٠٢٦</div>'+rows.map(function(r){return '<div class=\"row\" style=\"padding:6px 0;border-bottom:1px solid var(--line)\"><span style=\"flex:1\">'+esc(r[0])+'</span><span class=\"chip '+r[2]+'\">'+esc(r[1])+'</span></div>';}).join('')+'</div>';\n"
"})();\n"
"const EA_BASE=VIEWS.ea;VIEWS.ea=async()=>{window.__eaSummary='';window.__eaNote='';await loadVerif();const b=await EA_BASE();return (window.__eaSummary||'')+ADS_CARD()+EA_SUB_NOTE+b;};")
s = s.replace(OLD_WRAP, NEW_WRAP, 1)

OLD_RET = "return _cl+_cacheNote+eaFileView(F)+prodH+EANAV;};"
assert s.count(OLD_RET) == 1, 'money return: %d' % s.count(OLD_RET)
s = s.replace(OLD_RET, "return _cl+_cacheNote+eaFileView(F)+prodH+EA_PAYOUTS+EANAV;};", 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, chars %d' % len(s))
for k in ['EA_DASH','EA_PAYOUTS','لوحة التحكم','mnSec','EA_PAYOUTS+EANAV']:
    print('%s: %d' % (k, s.count(k)))
