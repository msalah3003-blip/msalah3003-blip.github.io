// Electrical discipline engine — JS twin of elec_engine.py.
// Same inputs, same rules, same numbers. Reads electrical.json + a project JSON.
const fs = require('fs');
const D = JSON.parse(fs.readFileSync('electrical.json', 'utf8'));
const ROUTES = fs.existsSync('out/routes.json') ? JSON.parse(fs.readFileSync('out/routes.json', 'utf8')) : null;
const P = JSON.parse(fs.readFileSync(process.argv[2] || 'demo-apartment.json', 'utf8'));
const A = D.assumptions, LUM = A.luminaire, SOCK = A.sockets_per_space;
const AMP = Object.entries(D.ampacity_b52_2_pvc_b2).map(([k, v]) => [parseFloat(k), v]).sort((a, b) => a[0] - b[0]);
const BRK = D.breakers_a, VDL = D.vd_limit_pct, RHO = A.cu_resistivity_ohm_mm2_per_m_70c, RUN = A.run_length_m, V = P.voltage_v;
const MIN_BRK = { lighting: 10, socket: 16, dedicated: 16 };
const MIN_CABLE = { lighting: 1.5, socket: 2.5, dedicated: 2.5 };
const pickBreaker = ib => BRK.find(b => b >= ib) || BRK[BRK.length - 1];
const pickCable = (ib, brk) => (AMP.find(([s, iz]) => iz >= brk) || AMP[AMP.length - 1])[0];
const vdPct = (size, ib, len) => (2 * 1000 * RHO / size) * ib * len / 1000 / V * 100;
function sizeCable(ib, brk, len, limit) {
  let size = pickCable(ib, brk);
  while (vdPct(size, ib, len) > limit && size < AMP[AMP.length - 1][0]) {
    size = AMP.find(([s]) => s > size)[0];
  }
  return size;
}
const spaces = P.spaces.map(s => {
  const lux = D.illuminance[s.type].lux;
  return { id: s.id, name: s.name_ar, type: s.type, area: s.area, lux,
    lights: Math.max(1, Math.ceil(lux * s.area / (LUM.lm * LUM.uf * LUM.mf))),
    sockets: SOCK[s.type] ?? 2, switches: 1 + (s.area > 15 ? 1 : 0) };
});
const circuits = [];
let curIds = [];
function add(desc, kind, points, va, runKey) {
  const ib = va / V;
  const brk = Math.max(pickBreaker(ib), MIN_BRK[kind]);
  let len = RUN[runKey];
  if (ROUTES && curIds.length) {
    len = Math.round((curIds.reduce((a, id) => a + ROUTES.routes[id].length, 0) + 2.0) * 10) / 10;
  }
  const limit = kind === 'lighting' ? VDL.lighting : VDL.other;
  const cable = Math.max(sizeCable(ib, brk, len, limit), MIN_CABLE[kind]);
  circuits.push({ desc, kind, points, va: +va.toFixed(1), ib: +ib.toFixed(2), breaker: brk,
    cable, length: len, vd: +vdPct(cable, ib, len).toFixed(2) });
}
let cur = [], pts = 0;
const flushLight = () => { if (!cur.length) return; curIds = cur.map(x => x.id);
  add('إنارة — ' + cur.map(x => x.name).join(' · '), 'lighting', cur.reduce((a, x) => a + x.lights, 0),
    cur.reduce((a, x) => a + x.lights * LUM.w / A.power_factor_lighting, 0), 'lighting'); };
for (const x of spaces) {
  if (pts + x.lights > A.lighting_max_points_per_circuit && cur.length) { flushLight(); cur = []; pts = 0; }
  cur.push(x); pts += x.lights;
}
flushLight();
cur = []; pts = 0;
const flushSock = () => { if (!cur.length) return; curIds = cur.map(x => x.id);
  const n = cur.reduce((a, x) => a + x.sockets, 0);
  add('برايز — ' + cur.map(x => x.name).join(' · '), 'socket', n, n * A.socket_va_per_point, 'socket'); };
for (const x of spaces) {
  if (pts + x.sockets > A.socket_max_points_per_circuit && cur.length) { flushSock(); cur = []; pts = 0; }
  cur.push(x); pts += x.sockets;
}
flushSock();
for (const ap of P.appliances) { curIds = []; add('مخصص — ' + ap.name_ar, 'dedicated', 1, ap.va, 'dedicated'); }

const lightVA = circuits.filter(c => c.kind === 'lighting').reduce((a, c) => a + c.va, 0);
const sockVA = circuits.filter(c => c.kind === 'socket').map(c => c.va).sort((a, b) => b - a);
const sockDemand = sockVA.length ? sockVA[0] + 0.40 * sockVA.slice(1).reduce((a, b) => a + b, 0) : 0;
const byType = {};
for (const ap of P.appliances) (byType[ap.type] = byType[ap.type] || []).push(ap);
const mot = (byType.motor || []).slice().sort((a, b) => b.va - a.va);
const motDemand = mot.length ? mot[0].va + 0.50 * mot.slice(1).reduce((a, x) => a + x.va, 0) : 0;
const heatDemand = (byType.heater_cont || []).reduce((a, x) => a + x.va, 0);
let cookDemand = 0;
for (const a of (byType.cooking || [])) cookDemand += a.va / V <= 10 ? a.va : 0.30 * a.va;
if ((byType.cooking || []).length) cookDemand += 5 * V;
const fixed = byType.fixed || [];
const fixedDemand = fixed.filter(a => a.va / V <= 10).reduce((a, x) => a + x.va, 0)
  + 0.50 * fixed.filter(a => a.va / V > 10).reduce((a, x) => a + x.va, 0);
const demand = { lighting: lightVA * 0.66, sockets: sockDemand, motors: motDemand, heaters: heatDemand, cooking: cookDemand, fixed: fixedDemand };
const totalDemand = Object.values(demand).reduce((a, b) => a + b, 0);
const byId = Object.fromEntries(P.appliances.map(a => [a.id, a]));
const LM = P.load_management || [];
const demandLM = { ...demand };
const interlocked = new Set();
for (const g of LM) {
  const vals = g.applies_to.map(i => byId[i].va).sort((a, b) => b - a);
  if (g.id === 'LM-AC') demandLM.motors = vals[0] + 0.50 * vals[1];
  else { demandLM.heaters = Math.max(...vals); g.applies_to.forEach(i => interlocked.add(i)); }
}
if (LM.some(g => g.id !== 'LM-AC')) {
  const removed = (byType.fixed || []).filter(a => interlocked.has(a.id) && a.va / V <= 10).reduce((a, x) => a + x.va, 0);
  demandLM.fixed = demandLM.fixed - removed;
}
const totalDemandLM = Object.values(demandLM).reduce((a, b) => a + b, 0);
const originalIb = totalDemand / V;
const connected = lightVA + sockVA.reduce((a, b) => a + b, 0) + P.appliances.reduce((a, x) => a + x.va, 0);
const mainIb = totalDemandLM / V, cap = P.max_supply_a || 63;
if (mainIb > cap) throw new Error('load over cap');
const mainBreaker = cap, mainCable = sizeCable(mainIb, mainBreaker, 12, VDL.other);
const cableLen = {}, brkCount = {};
for (const c of circuits) { cableLen[c.cable] = (cableLen[c.cable] || 0) + c.length; brkCount[c.breaker] = (brkCount[c.breaker] || 0) + 1; }
const out = { schema: 'empire.elec.design/1', project: P.id, computed_at: D.generated_at,
  totals: { lights: spaces.reduce((a, x) => a + x.lights, 0), sockets: spaces.reduce((a, x) => a + x.sockets, 0),
    switches: spaces.reduce((a, x) => a + x.switches, 0), circuits: circuits.length,
    area: +spaces.reduce((a, x) => a + x.area, 0).toFixed(2) },
  demand: { ...Object.fromEntries(Object.entries(demandLM).map(([k, v]) => [k, Math.round(v)])), total: Math.round(totalDemandLM),
    connected: Math.round(connected), original_total: Math.round(totalDemand), original_ib: +originalIb.toFixed(1),
    load_management: LM.map(g => g.rule_ar), va_per_m2: +(connected / spaces.reduce((a, x) => a + x.area, 0)).toFixed(1) },
  incoming: { ib: +mainIb.toFixed(1), breaker: mainBreaker, cable: mainCable, vd: +vdPct(mainCable, mainIb, 12).toFixed(2),
    supply_flag: 'النسخة الأصلية ' + originalIb.toFixed(1) + ' A محتاجة 3 أطوار أو تخفيض حمل' },
  boq: { cable_m: Object.fromEntries(Object.entries(cableLen).sort((a, b) => a[0] - b[0]).map(([k, v]) => [k, +v.toFixed(1)])), breakers: brkCount, panel: 1, rcd: circuits.filter(c => c.kind === 'socket').length },
  circuits };
console.log(JSON.stringify(out));
