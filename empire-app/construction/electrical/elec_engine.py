#!/usr/bin/env python3
"""Electrical discipline engine — loads, circuits, panel schedule, cable sizing, BOQ counts.

Every input value carries its status in electrical.json (read_secondary / practice /
engineering_model / assumption). This module computes; it never invents a source.
"""
import json, math, sys

import os
D = json.load(open('electrical.json'))
ROUTES = json.load(open('out/routes.json')) if os.path.exists('out/routes.json') else None
P = json.load(open('demo-apartment.json'))
A = D['assumptions']
LUM = A['luminaire']; SOCK = A['sockets_per_space']
AMP = {float(k): v for k, v in D['ampacity_b52_2_pvc_b2'].items()}
BRK = D['breakers_a']; VDL = D['vd_limit_pct']
RHO = A['cu_resistivity_ohm_mm2_per_m_70c']
RUN = A['run_length_m']
V = P['voltage_v']

def pick_breaker(ib, extra=1.0):
    for b in BRK:
        if b >= ib * extra:
            return b
    return BRK[-1]

def pick_cable(ib, brk):
    for size in sorted(AMP):
        if AMP[size] >= brk and size >= 1.5:
            return size
    return max(AMP)

def vd_pct(size, ib, length):
    mv_per_a_m = 2 * 1000 * RHO / size
    return mv_per_a_m * ib * length / 1000 / V * 100

def size_cable(ib, brk, length, limit):
    size = pick_cable(ib, brk)
    while vd_pct(size, ib, length) > limit and size < max(AMP):
        size = min([s for s in sorted(AMP) if s > size])
    return size

# ---------- 1. lighting and points per space ----------
spaces = []
for s in P['spaces']:
    if 'rect' in s:
        x0, y0, x1, y1 = s['rect']; s['area'] = round((x1 - x0) * (y1 - y0), 2)
    lux = D['illuminance'][s['type']]['lux']
    n = max(1, math.ceil(lux * s['area'] / (LUM['lm'] * LUM['uf'] * LUM['mf'])))
    sockets = SOCK.get(s['type'], 2)
    switches = 1 + (1 if s['area'] > 15 else 0)
    spaces.append(dict(id=s['id'], name=s['name_ar'], type=s['type'], area=s['area'],
                       lux=lux, lights=n, sockets=sockets, switches=switches))

total_lights = sum(x['lights'] for x in spaces)
total_sockets = sum(x['sockets'] for x in spaces)
total_switches = sum(x['switches'] for x in spaces)

# ---------- 2. circuits ----------
circuits = []
MIN_BRK = {'lighting': 10, 'socket': 16, 'dedicated': 16}
MIN_CABLE = {'lighting': 1.5, 'socket': 2.5, 'dedicated': 2.5}

def add(desc, kind, points, va, run_key, extra=1.0):
    ib = va / V
    brk = max(pick_breaker(ib, extra), MIN_BRK[kind])
    limit = VDL['lighting'] if kind == 'lighting' else VDL['other']
    length = RUN[run_key]
    if ROUTES:
        ids = [x['id'] for x in cur_ids] if cur_ids else []
        if ids:
            length = round(sum(ROUTES['routes'][i]['length'] for i in ids) + 2.0, 1)
    size = max(size_cable(ib, brk, length, limit), MIN_CABLE[kind])
    circuits.append(dict(desc=desc, kind=kind, points=points, va=round(va, 1),
                         ib=round(ib, 2), breaker=brk, cable=size, length=length,
                         vd=round(vd_pct(size, ib, length), 2)))

# lighting circuits: pack spaces, max 12 points each
cur, pts = [], 0
def flush_light(cur):
    global cur_ids
    if not cur: return
    cur_ids = cur
    va = sum(x['lights'] * LUM['w'] / A['power_factor_lighting'] for x in cur)
    add('إنارة — ' + ' · '.join(x['name'] for x in cur), 'lighting', sum(x['lights'] for x in cur), va, 'lighting')
for x in spaces:
    if pts + x['lights'] > A['lighting_max_points_per_circuit'] and cur:
        flush_light(cur); cur, pts = [], 0
    cur.append(x); pts += x['lights']
flush_light(cur)

# socket circuits: pack spaces, max 8 points each
cur, pts = [], 0
def flush_sock(cur):
    global cur_ids
    if not cur: return
    cur_ids = cur
    n = sum(x['sockets'] for x in cur)
    add('برايز — ' + ' · '.join(x['name'] for x in cur), 'socket', n, n * A['socket_va_per_point'], 'socket')
for x in spaces:
    if pts + x['sockets'] > A['socket_max_points_per_circuit'] and cur:
        flush_sock(cur); cur, pts = [], 0
    cur.append(x); pts += x['sockets']
flush_sock(cur)

# dedicated appliance circuits
for ap in P['appliances']:
    cur_ids = []
    add('مخصص — ' + ap['name_ar'], 'dedicated', 1, ap['va'], 'dedicated')

# ---------- 3. panel demand per the Egyptian table ----------
light_va = sum(c['va'] for c in circuits if c['kind'] == 'lighting')
sock_va = sorted((c['va'] for c in circuits if c['kind'] == 'socket'), reverse=True)
sock_demand = (sock_va[0] + 0.40 * sum(sock_va[1:])) if sock_va else 0
light_demand = 0.66 * light_va

by_type = {}
for ap in P['appliances']:
    by_type.setdefault(ap['type'], []).append(ap)

mot = sorted(by_type.get('motor', []), key=lambda a: -a['va'])
mot_demand = (mot[0]['va'] + 0.50 * sum(a['va'] for a in mot[1:])) if mot else 0

heat = by_type.get('heater_cont', [])
heat_demand = sum(a['va'] for a in heat)

cook = by_type.get('cooking', [])
cook_demand = 0
for a in cook:
    amps = a['va'] / V
    cook_demand += a['va'] if amps <= 10 else 0.30 * a['va']
if cook:
    cook_demand += 5 * V  # extra outlet, per the table's clause

fixed = by_type.get('fixed', [])
fixed_demand = sum(a['va'] for a in fixed if a['va'] / V <= 10) + 0.50 * sum(a['va'] for a in fixed if a['va'] / V > 10)

demand = dict(lighting=light_demand, sockets=sock_demand, motors=mot_demand,
              heaters=heat_demand, cooking=cook_demand, fixed=fixed_demand)
total_demand = sum(demand.values())

# ---------- 3b. load management (interlocks) — brings the load under the supply cap ----------
LM = P.get('load_management', [])
by_id = {a['id']: a for a in P['appliances']}
managed = {}
interlocked_ids = set()
for g in LM:
    ids = g['applies_to']
    if g['id'] == 'LM-AC':
        # at most 2 units running: largest + 50% of the next
        vals = sorted((by_id[i]['va'] for i in ids), reverse=True)
        managed['motors'] = vals[0] + 0.50 * vals[1]
    else:
        # one at a time: demand = the largest single unit
        managed[g['id']] = max(by_id[i]['va'] for i in ids)
        interlocked_ids.update(ids)

demand_lm = dict(demand)
if 'motors' in managed: demand_lm['motors'] = managed['motors']
grp = [g for g in LM if g['id'] != 'LM-AC']
if grp:
    group_va = sum(managed[g['id']] for g in grp)
    # the interlocked group replaces both the heater row and those fixed appliances
    demand_lm['heaters'] = group_va
    removed = sum(a['va'] for a in by_type.get('fixed', []) if a['id'] in interlocked_ids and a['va'] / V <= 10)
    demand_lm['fixed'] = demand_lm['fixed'] - removed
total_demand_lm = sum(demand_lm.values())
connected = light_va + sum(sock_va) + sum(a['va'] for ap in P['appliances'] for a in [ap])
original_ib = total_demand / V
cap = P.get('max_supply_a', 63)
main_ib = total_demand_lm / V
if main_ib > cap:
    raise SystemExit('الحمل المدار %.1f A لسه فوق الحد %d A — محتاج تخفيض زيادة' % (main_ib, cap))
main_breaker = cap
main_cable = size_cable(main_ib, main_breaker, 12, VDL['other'])
supply_flag = ('النسخة الأصلية %.1f A محتاجة 3 أطوار أو تخفيض حمل' % original_ib)

# ---------- 4. BOQ counts ----------
cable_len = {}
for c in circuits:
    cable_len[c['cable']] = cable_len.get(c['cable'], 0) + c['length']
breakers_count = {}
for c in circuits:
    breakers_count[c['breaker']] = breakers_count.get(c['breaker'], 0) + 1

out = dict(
    schema='empire.elec.design/1',
    project=P['id'], title_ar=P['title_ar'],
    computed_at=D['generated_at'], status=D['status'],
    spaces=spaces,
    totals=dict(lights=total_lights, sockets=total_sockets, switches=total_switches,
                circuits=len(circuits), area=round(sum(s['area'] for s in spaces), 2)),
    circuits=circuits,
    demand=dict({k: round(v) for k, v in demand_lm.items()}, total=round(total_demand_lm),
                original_total=round(total_demand), original_ib=round(original_ib, 1),
                load_management=[g['rule_ar'] for g in LM],
                connected=round(connected),
                va_per_m2=round(connected / sum(s['area'] for s in spaces), 1)),
    incoming=dict(ib=round(main_ib, 1), breaker=main_breaker, cable=main_cable,
                  vd=round(vd_pct(main_cable, main_ib, 12), 2), supply_flag=supply_flag),
    boq=dict(cable_m={str(k): round(v, 1) for k, v in sorted(cable_len.items())},
             breakers=breakers_count, panel=1, rcd=len([c for c in circuits if c['kind'] == 'socket'])),
    rate_check=dict(area=round(sum(s['area'] for s in spaces), 2), low=67, high=133,
                    total_low=round(67 * sum(s['area'] for s in spaces)),
                    total_high=round(133 * sum(s['area'] for s in spaces)),
                    source='BOQ_priced r8 · kaydc-eg.com أغسطس 2026'),
)
json.dump(out, open('out/design.json', 'w'), ensure_ascii=False, indent=1)

print('== TOTALS ==')
print(' area %.1f m2 | lights %d | sockets %d | switches %d | circuits %d' % (
    out['totals']['area'], total_lights, total_sockets, total_switches, len(circuits)))
print('\n== CIRCUITS ==')
for i, c in enumerate(circuits, 1):
    print(' C%-2d %-52s pts=%-3d %6.0f VA  Ib=%5.1f A  brk=%2d A  %4.1f mm2  %4.0f m  dU=%.2f%%' % (
        i, c['desc'][:52], c['points'], c['va'], c['ib'], c['breaker'], c['cable'], c['length'], c['vd']))
print('\n== DEMAND (Egyptian table, private apartments) ==')
for k, v in demand_lm.items(): print('  %-10s %8.0f VA' % (k, v))
print('  %-10s %8.0f VA   connected %.0f VA  (%.1f VA/m2)' % ('TOTAL', total_demand_lm, connected, out['demand']['va_per_m2']))
print('  original (no load management): %.0f VA = %.1f A' % (total_demand, original_ib))
for g in LM: print('  LM:', g['rule_ar'])
print('\n== INCOMING ==')
print('  Ib %.1f A -> main breaker %d A, cable %.1f mm2, dU %.2f%%' % (main_ib, main_breaker, main_cable, out['incoming']['vd']))
print('  supply:', supply_flag)
print('\n== BOQ ==')
print('  cable m:', out['boq']['cable_m'])
print('  breakers:', breakers_count, ' RCD(socket circuits):', out['boq']['rcd'])
print('  rate basis 67-133 EGP/m2 x %.1f m2 = %d - %d EGP' % (out['rate_check']['area'], out['rate_check']['total_low'], out['rate_check']['total_high']))
