# 2.11.11 (order of 14 Dec 19:45): the accounts rows take their state from sources[] only.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD = 'h+=_ord.map(x=>{const st=eaMSt(x.state);'
NEW = "h+=_ord.map(x=>{/* 2.11.11: the state comes from the feed's sources[] only. No translation table in the app:\n     an unknown or missing state says «حالة غير معروفة», never «لم تُقرأ». */\n    const _src=(_srcs||[]).filter(z=>z.platform===x.platform)[0];\n    const st=(_src&&_src.state)?['c-pri',String(_src.state)]:['c-warn','حالة غير معروفة'];"
assert s.count(OLD) == 1, 'accounts state: %d' % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('eaMSt uses: %d | unknown label: %d' % (s.count('eaMSt('), s.count('حالة غير معروفة')))
