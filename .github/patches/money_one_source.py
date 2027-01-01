# 2.11.2 (order of 14 Dec 17:42): one source of state on the money screen.
# The «الفلوس — صف لكل حساب» card above the table read its state from the published
# earnings feed (MON_URL), and that feed can lag: it said «متابع / مقروء» for AdSense
# while the table below said «قيد المراجعة» for the same account. Two answers for one
# account on one screen is worse than either alone, so the card goes and the table is
# the only place a state is said. The card carried no money figure (the published feed
# has none), so nothing measurable is lost; the per-row «آخر قراءة <date>» stays.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

OLD = '(function(){\n  var _ea=VIEWS.ea;\n  if(_ea){ VIEWS.ea=async function(){ var h=await _ea.apply(this,arguments); try{ return (await monCard())+h; }catch(e){ return h; } }; }\n})();'
NEW = """/* 2.11.2: the per-account card above the table is gone on purpose. It read its state from the
  published earnings feed, which lagged the real state and contradicted the table for the same
  account (AdSense read «متابع» there and «قيد المراجعة» here). The table under «حسب الموقع» is
  now the only place a state is said: مقروء + تاريخ · صفر حقيقي · قيد المراجعة · مش مقيس. */"""

n = s.count(OLD)
assert n == 1, 'card wrapper not found exactly once: %d' % n
s = s.replace(OLD, NEW, 1)
assert s.count('(await monCard())') == 0, 'card wrapper survived'

io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
