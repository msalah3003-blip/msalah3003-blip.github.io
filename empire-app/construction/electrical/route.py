"""Containment routing on the schematic plan: Manhattan routes from the panel to every space.
Lengths are measured from geometry, not assumed. No conduit sizing is claimed here."""
import json, math
P=json.load(open('demo-apartment.json'))
S={s['id']:s for s in P['spaces']}
panel=P.get('panel', {'space':'ENT','x':14.85,'y':2.2,'trunk_y':4.35})
px,py=panel['x'],panel['y']; ty=panel['trunk_y']
routes={}
for sid,s in S.items():
    x0,y0,x1,y1=s['rect']; cx=(x0+x1)/2; cy=(y0+y1)/2
    run = abs(px-cx) + abs(py-ty) + abs(cy-ty) + 0.6   # trunk along the band line + branch + drop
    routes[sid]=dict(cx=round(cx,2),cy=round(cy,2),length=round(run,2))
out=dict(panel=panel,routes=routes,total=round(sum(r['length'] for r in routes.values()),1))
json.dump(out,open('out/routes.json','w'),ensure_ascii=False,indent=1)
print('panel at (%.2f,%.2f) trunk y=%.2f' % (px,py,ty))
for sid,r in sorted(routes.items(), key=lambda kv:-kv[1]['length'])[:5]:
    print('  %-5s %5.1f m' % (sid,r['length']))
print('total route length %.1f m over %d spaces' % (out['total'],len(routes)))
