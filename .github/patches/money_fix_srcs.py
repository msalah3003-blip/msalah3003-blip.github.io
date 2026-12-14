# 2.11.12: fix «srcs is not defined» - the accounts rows are built in a scope where _srcs was not
# in scope. Use a local, guarded lookup instead.
import io
P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
OLD = 'const _src=(_srcs||[]).filter(z=>z.platform===x.platform)[0];'
NEW = "const _srcs2=((typeof _srcs!=='undefined'&&_srcs)||(_feed&&_feed.sources)||[]);\n    const _src=_srcs2.filter(z=>z.platform===x.platform)[0];"
assert s.count(OLD) == 1, 'lookup: %d' % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, 'w', encoding='utf-8').write(s)
print('patched ok, new size %d bytes' % len(s))
