# 2.11.17 (order of 14 Dec 22:52): three defects the owner saw on a real 320x640 screen.
#   1. the header took ~45% of the screen: the status block is now ONE line (the update line), and the
#      two extra lines (customs / plan) are hidden - their facts already feed the notifications tab.
#   2. the bottom tab labels collided: shorter labels, smaller font, smaller icon pill, ellipsis.
#   3. the cards get the room the header gives back; fitSc() already measures the real header height.
# Also removes the dead mbCard function (no call sites since the card was dropped).
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()

needle = 'function mbCard(){'
assert s.count(needle) == 1, 'mbCard definitions: %d' % s.count(needle)
i = s.index(needle); k = s.find('{', i); depth = 0; end = None
while k < len(s):
    if s[k] == '{': depth += 1
    elif s[k] == '}':
        depth -= 1
        if depth == 0:
            end = k + 1; break
    k += 1
assert end and 1000 < end - i < 5000, 'unexpected span %r' % (end - i)
s = s[:i] + s[end:]
assert s.count('mbCard') == 0, 'mbCard still present'

OLD_TABS = "const TABS=[['home','home','الرئيسية'],['nm','chart','الأرقام'],['pln','list','الخطة'],['ea','dollar','الأرباح'],['gy','users','الحسابات'],['cn','layers','المنشآت'],['con','box','المشروع الإنشائي'],['ct','msg','تواصل'],['egr','bolt','التطوير'],['mo','more','المزيد']];"
assert s.count(OLD_TABS) == 1, 'TABS: %d' % s.count(OLD_TABS)
NEW_TABS = "const TABS=[['home','home','الرئيسية'],['nm','chart','أرقام'],['pln','list','الخطة'],['ea','dollar','الأرباح'],['gy','users','حسابات'],['cn','layers','منشآت'],['con','box','إنشائي'],['ct','msg','تواصل'],['egr','bolt','تطوير'],['mo','more','المزيد']];"
s = s.replace(OLD_TABS, NEW_TABS, 1)

CSS = ("/* 2.11.17: header took half the screen at 320px and the bottom tab labels ran into each other. */\n"
       ".top{padding:6px 12px 2px}\n"
       ".top h1{font-size:17px}\n"
       ".top small{font-size:10.5px}\n"
       ".top img{width:26px;height:26px;border-radius:7px}\n"
       "#cusyn,#plnln{display:none!important}\n"
       ".htabs{padding:4px 12px 0;gap:5px}\n"
       ".htab{font-size:11px;padding:4px 9px}\n"
       ".tabbar{height:62px;padding:5px 3px 7px}\n"
       ".tabbar div{font-size:8.5px;gap:1px;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n"
       ".tabbar i{width:30px;height:22px;border-radius:11px}\n")
assert s.count('</style>') >= 1
i = s.index('</style>')
s = s[:i] + CSS + s[i:]

io.open(P, 'w', encoding='utf-8').write(s)
print('patched, chars %d' % len(s))
for k in ['mbCard', "['gy','users','حسابات']", '2.11.17', '#cusyn,#plnln']:
    print('%s: %d' % (k, s.count(k)))
