#!/usr/bin/env python3
"""Plumbing / mechanical (M) engine — supply loading units, drainage discharge units,
water demand, storage and heater sizing. Every input carries its status in plumbing.json."""
import json, math, os

D = json.load(open('plumbing.json')); P = json.load(open('project.json'))
PLAN = json.load(open(P['source_plan']))
rects = {s['id']: s['rect'] for s in PLAN['spaces']}
LU = D['lu_table']; DU = D['du_table']; PP = D['pp_table']

def dn_for_lu(total_lu):
    for i, mx in enumerate(PP['max_lu']):
        if total_lu <= mx:
            return PP['da_x_s'][i], PP['di_mm'][i]
    return PP['da_x_s'][-1], PP['di_mm'][-1]

# ---------- 1. supply ----------
supply = []
per_space = {}
for f in P['fixtures']:
    lu = LU[f['type']]['lu']
    per_space.setdefault(f['space'], []).append((f['id'], f['type'], lu))
for sp, items in per_space.items():
    tot = sum(i[2] for i in items)
    pipe, di = dn_for_lu(tot)
    supply.append(dict(space=sp, fixtures=[{'id': a, 'type': b, 'lu': c} for a, b, c in items],
                       lu=tot, pipe=pipe, di=di))
total_lu = sum(s['lu'] for s in supply)
main_pipe, main_di = dn_for_lu(total_lu)

# ---------- 2. drainage ----------
drains = []
for g in P['drains']:
    du = sum(DU[t]['du'] for t in g['types'])
    has_wc = 'wc' in g['types']
    branch_dn = max([D['drainage']['branch_min_dn'].get(t, 50) for t in g['types']] + ([100] if has_wc else [50]))
    drains.append(dict(id=g['id'], space=g['space'], types=g['types'], du=round(du, 2), branch_dn=branch_dn))
total_du = round(sum(d['du'] for d in drains), 2)
stack_dn = D['drainage']['min_dn_with_wc'] if any('wc' in d['types'] for d in drains) else 75
ground_dn = max(D['drainage']['ground_pipe_min_dn'], stack_dn)

# ---------- 3. demand, storage, heater ----------
pr = D['practice']
daily = pr['persons'] * pr['demand_l_per_person_day']
tank = daily * pr['storage_days']
heater = pr['persons'] * pr['heater_l_per_person']

# ---------- 4. pipe lengths from the riser shaft ----------
shaft = {'x': 8.3, 'y': 7.0}
def dist(sid):
    x0, y0, x1, y1 = rects[sid]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return round(abs(shaft['x'] - cx) + abs(shaft['y'] - cy) + 1.2, 1)
lengths = {sid: dist(sid) for sid in rects}

out = dict(schema='empire.plumb.design/1', project=P['id'], computed_at=D['generated_at'], status=D['status'],
           supply=dict(branches=supply, total_lu=total_lu, main_pipe=main_pipe, main_di=main_di),
           drainage=dict(groups=drains, total_du=total_du, stack_dn=stack_dn, ground_dn=ground_dn,
                         slope_pct=D['drainage']['ground_pipe_slope_pct'], k=D['drainage']['k_residential']),
           demand=dict(persons=pr['persons'], l_per_person_day=pr['demand_l_per_person_day'], daily_l=daily,
                       storage_days=pr['storage_days'], tank_l=tank, heater_l=heater,
                       status=pr['status']),
           lengths=lengths, shaft=shaft)
json.dump(out, open('out/plumb_design.json', 'w'), ensure_ascii=False, indent=1)

print('== SUPPLY (EN 806-3 LU) ==')
for s in supply:
    print('  %-5s %2d LU  %-9s di %.1f mm  (%s)' % (s['space'], s['lu'], s['pipe'], s['di'],
          ' · '.join(f"{f['type']}={f['lu']}" for f in s['fixtures'])))
print('  TOTAL %d LU -> %s (di %.1f mm)' % (total_lu, main_pipe, main_di))
print('\n== DRAINAGE (EN 12056-2 DU) ==')
for d in drains:
    print('  %-3s %-5s DU %4.1f  branch DN %d' % (d['id'], d['space'], d['du'], d['branch_dn']))
print('  TOTAL DU %.1f · stack DN %d · ground DN %d at %.1f%%' % (total_du, stack_dn, ground_dn, D['drainage']['ground_pipe_slope_pct']))
print('\n== DEMAND ==')
print('  %d persons x %d L/day = %d L/day · tank %d L (%d day) · heater %d L' % (
    pr['persons'], pr['demand_l_per_person_day'], daily, tank, pr['storage_days'], heater))
print('\n== LENGTHS from shaft (%.1f, %.1f) ==' % (shaft['x'], shaft['y']))
print('  ' + ' · '.join(f'{k} {v}' for k, v in sorted(lengths.items(), key=lambda kv: -kv[1])[:6]))
