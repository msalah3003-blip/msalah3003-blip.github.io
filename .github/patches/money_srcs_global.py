# 2.11.13: the accounts rows must not depend on a neighbouring function's scope. The sources list is
# published on window when the money view builds it, and the rows read it from there.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD1 = "const _srcs2=((typeof _srcs!=='undefined'&&_srcs)||(_feed&&_feed.sources)||[]);\n    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];"
NEW1 = 'const _srcs2=(window.__eaSrcs||[]);\n    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];'
assert s.count(OLD1) == 1, 'rows lookup: %d' % s.count(OLD1)
s = s.replace(OLD1, NEW1, 1)
OLD2 = '  const _srcs=(d.sources)||(_feed&&_feed.sources)||[];'
NEW2 = '  const _srcs=(d.sources)||(_feed&&_feed.sources)||[];\n  window.__eaSrcs=_srcs;'
assert s.count(OLD2) == 1, 'srcs def: %d' % s.count(OLD2)
s = s.replace(OLD2, NEW2, 1)
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
print('window.__eaSrcs: %d' % s.count('window.__eaSrcs'))
