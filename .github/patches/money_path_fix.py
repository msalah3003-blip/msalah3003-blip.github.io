# 2.11.7 (order of 14 Dec 18:39): empire-app/data/** is excluded from Pages publishing, so the feed
# lives at the site root path instead: /empire-app/earnings.json.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/data/earnings.json';"
NEW = "const EA_FEED_LIVE='https://msalah3003-blip.github.io/empire-app/earnings.json';"
assert s.count(OLD) == 1, 'live url: %d' % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('path: %d' % s.count('empire-app/earnings.json'))
