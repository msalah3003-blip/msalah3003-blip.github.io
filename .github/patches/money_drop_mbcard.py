# 2.11.10: remove the mbCard injection - one screen, one source of state.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD = "if(typeof VIEWS.ea==='function'&&!VIEWS.ea._mb){const _ea=VIEWS.ea;const _wrap=async()=>{const h=await _ea();return mbCard()+h;};_wrap._mb=1;VIEWS.ea=_wrap;}"
NEW = '/* 2.11.10 (order of 14 Dec 19:25): the «جسر الأموال» card is off the screen. It read its state from\n   the bundled bridge-money snapshot and said «مقروءش» for AdSense while the table below said\n   «قيد المراجعة» for the same account. One screen, one source of state. */'
assert s.count(OLD) == 1, 'mbCard injection: %d' % s.count(OLD)
s = s.replace(OLD, NEW, 1)
assert 'mbCard()+h' not in s, 'mbCard still injected'
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('mbCard calls left: %d' % s.count('mbCard()+h'))
