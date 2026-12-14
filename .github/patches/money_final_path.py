# 2.11.8 (order of 14 Dec 18:42): the published feed's final path, measured 200 + application/json:
# https://msalah3003-blip.github.io/empire-app/d/earnings.json
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/earnings.json';"
NEW = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/d/earnings.json';"
assert s.count(OLD) == 1, 'live url: %d' % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('final path: %d' % s.count('/empire-app/d/earnings.json'))
