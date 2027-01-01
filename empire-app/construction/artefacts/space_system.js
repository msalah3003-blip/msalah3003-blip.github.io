// space_system.js — نفس نظام التقييم، للاستخدام جوه التطبيق (متصفح).
// بيقرا نفس ملفات المرجع: taxonomy.json · privacy.json · adjacency.json · daylight.json · program.villa-residential.json
// نفس منطق space_system.py — والنتيجة متطابقة (اتأكدنا بالتشغيل على نفس المشروع).

export const CATS = {
  1: "الفراغات العامة", 2: "الفراغات شبه العامة", 3: "الفراغات الخاصة",
  4: "الفراغات الخدمية", 5: "فراغات الحركة والانتقال", 6: "الفراغات الترفيهية",
  7: "الفراغات الثقافية والتعليمية", 8: "الفراغات الصحية والطبية",
  9: "الفراغات التجارية", 10: "الفراغات الإدارية", 11: "الفراغات الدينية والروحانية",
  12: "الفراغات الصناعية والإنتاجية", 13: "الفراغات الخارجية",
};
const VERDICT_AR = { required: "مطلوب", preferred: "مفضّل", neutral: "مسموح", forbidden: "ممنوع", forbidden_door: "ممنوع" };
const TOUCH = 0.30;
const DOOR_MIN = { kitchen: 0.70, bath: 0.70, guest_wc: 0.70, service: 0.70, store: 0.70,
  living: 0.80, dining: 0.80, reception: 0.80, bedroom: 0.80, guest_bed: 0.80, family_hall: 0.80,
  bedroom_ground: 0.80, wardrobe: 0.70 };
const DENS = { living: 4, dining: 1.5, kitchen: 6, guest_wc: 3, bath: 3, guest_bed: 12, bedroom: 12, bedroom_ground: 12, wardrobe: 6,
  hall: 6, entry: 4, corridor: 4, stair: 2, reception: 3, family_hall: 4, service: 6, store: 8 };

export class SaveBlocked extends Error {}

const area = (rects) => rects.reduce((s, r) => s + (r[2] - r[0]) * (r[3] - r[1]), 0);

function centroid(rects) {
  let a = 0, cx = 0, cy = 0;
  for (const r of rects) {
    const w = (r[2] - r[0]) * (r[3] - r[1]);
    a += w; cx += w * (r[0] + r[2]) / 2; cy += w * (r[1] + r[3]) / 2;
  }
  return [cx / a, cy / a];
}

// مسافة بين مستطيلين بيتقابلوا على محور واحد (حائط مشترك). null = مش متجاورين.
function facingGap(ra, rb, tol = TOUCH) {
  let best = null;
  for (const a of ra) for (const b of rb) {
    const dx = Math.max(b[0] - a[2], a[0] - b[2], 0);
    const dy = Math.max(b[1] - a[3], a[1] - b[3], 0);
    if (dx > 0 && dy > 0) continue;
    const g = Math.max(dx, dy);
    if (g <= tol && (best === null || g < best)) best = g;
  }
  return best;
}

function pairGap(ra, rb) {
  let best = Infinity;
  for (const a of ra) for (const b of rb) {
    const dx = Math.max(b[0] - a[2], a[0] - b[2], 0);
    const dy = Math.max(b[1] - a[3], a[1] - b[3], 0);
    best = Math.min(best, Math.hypot(dx, dy));
  }
  return best;
}

// ------------------------------------------------------------------ أسماء الحقول
const WINDOW_ALIASES = {
  side: ["facade", "orientation", "wall_side"],
  sill: ["sill_level", "sill_height", "sill_m", "sill_level_m"],
  shading_depth_m: ["shading_depth", "shade_depth", "shade_depth_m", "overhang_depth",
                    "shading_depth_level", "shading_depth_m2"],
  space: ["room", "space_id", "room_id"],
  h: ["height", "height_m", "h_m"],
  w: ["width", "width_m", "w_m"],
};
const SPACE_ALIASES = {
  roof_opening_m2: ["roof_opening", "roof_opening_area", "roof_opening_m", "roof_opening_area_m2"],
};

function numOf(v) {
  if (v === null || v === undefined || typeof v === "boolean") return [null, false];
  if (typeof v === "number") return [v, true];
  if (typeof v === "string") {
    const t = v.trim();
    if (["", "NOT DRAWN", "N/A", "-", "—", "TBD", "NONE"].includes(t.toUpperCase())) return [null, false];
    const m = t.match(/^[-+]?\d+(?:\.\d+)?/);
    if (m) return [parseFloat(m[0]), true];
  }
  return [null, false];
}

function normalizePlan(project) {
  const proj = JSON.parse(JSON.stringify(project));
  const used = [];
  const fix = (items, aliases, scope) => {
    if (!Array.isArray(items)) return;
    for (const it of items) {
      if (!it || typeof it !== "object") continue;
      for (const canon of Object.keys(aliases)) {
        if (it[canon] !== undefined && it[canon] !== null) continue;
        for (const a of aliases[canon]) {
          if (it[a] !== undefined && it[a] !== null) {
            it[canon] = it[a];
            used.push({ scope, canonical: canon, found_as: a });
            break;
          }
        }
      }
    }
  };
  fix(proj.windows, WINDOW_ALIASES, "windows");
  fix(proj.spaces, SPACE_ALIASES, "spaces");
  for (const f of proj.floors || []) {
    fix(f.windows, WINDOW_ALIASES, "floors[].windows");
    fix(f.spaces, SPACE_ALIASES, "floors[].spaces");
  }
  const env = proj.envelope;
  if (env && typeof env === "object" && !Array.isArray(env)
      && proj.construction === undefined && env.construction !== undefined) {
    proj.construction = env.construction;
    used.push({ scope: "envelope", canonical: "construction", found_as: "envelope.construction" });
  }
  if (proj.height_clear === undefined || proj.height_clear === null) {
    for (const a of ["clear_height", "clear_height_m", "floor_height_clear"]) {
      if (proj[a] !== undefined && proj[a] !== null) {
        proj.height_clear = proj[a];
        used.push({ scope: "project", canonical: "height_clear", found_as: a });
        break;
      }
    }
  }
  const agg = new Map();
  for (const u of used) {
    const k = `${u.scope}|${u.canonical}|${u.found_as}`;
    if (!agg.has(k)) agg.set(k, { ...u, count: 0 });
    agg.get(k).count += 1;
  }
  return { project: proj, aliases: [...agg.values()] };
}

function clearHeight(project) {
  if (project.height_clear) return [Number(project.height_clear), "من المسقط"];
  const lv = project.levels;
  if (Array.isArray(lv) && lv.length >= 2) {
    const diff = Number(lv[1]) - Number(lv[0]);
    if (isFinite(diff) && diff > 2.0) {
      const ts = (project.walls || []).filter((w) => w.kind === "ext").map((w) => Number(w.t || 0));
      const slab = ts.length ? Math.max(...ts) : 0.25;
      const clear = +(diff - slab).toFixed(2);
      return [clear, `محسوب من فرق المنسوبين ${diff.toFixed(2)} م ناقص سماكة السقف ${slab.toFixed(2)} م — الارتفاع الصافي نفسه مش مسجّل`];
    }
  }
  return [3.20, "مفترض 3.20 — لا منسوبين ولا ارتفاع صافي مسجّلين"];
}

function drawnOf(v) {
  if (v === null || v === undefined) return false;
  if (typeof v === "string") return !["", "NOT DRAWN", "N/A", "-", "—", "TBD"].includes(v.trim().toUpperCase());
  if (Array.isArray(v) || typeof v === "object") return Object.keys(v).length > 0;
  return true;
}

function constructionOf(project) {
  const c = project.construction;
  if (c && typeof c === "object" && !Array.isArray(c) && Object.keys(c).length) return c;
  const env = project.envelope;
  if (env && typeof env === "object" && !Array.isArray(env)) {
    const e = env.construction;
    if (e && typeof e === "object" && Object.keys(e).length) return e;
  } else if (Array.isArray(env)) {
    for (const it of env)
      if (it && it.construction && typeof it.construction === "object") return it.construction;
  }
  return {};
}

function uValuesOf(c) {
  const out = {};
  for (const k of ["wall_ext", "wall_int", "roof"]) {
    const part = c[k] || {};
    if (part && typeof part === "object")
      out[k] = { u: drawnOf(part.u_value_w_m2k), layers: drawnOf(part.layers) };
  }
  return out;
}

export class SpaceSystem {
  constructor(ref) {
    this.ref = ref;                        // {taxonomy, privacy, adjacency, daylight, program}
    this.pairs = {};
    for (const p of ref.adjacency.pairs) this.pairs[[p.a, p.b].sort().join("|")] = p;
    for (const p of (ref.adjacency.preferred || []))
      if (!this.pairs[[p.a, p.b].sort().join("|")])
        this.pairs[[p.a, p.b].sort().join("|")] = { ...p, verdict: "preferred" };
  }

  _spaces(project) {
    const out = {};
    for (const s of project.spaces) {
      const t = this.ref.privacy.space_types[s.type] || {};
      out[s.id] = { ...s, net: area(s.rects), centroid: centroid(s.rects), _type: t };
    }
    return out;
  }

  _door(project, a, b) {
    return project.doors.find((d) => (d.a === a && d.b === b) || (d.a === b && d.b === a)) || null;
  }

  _cell(project, A, B) {
    if (A.id === B.id) return { verdict: "—", verdict_ar: "—", contact: "self", gap_m: 0, door: null, violation: false };
    const fg = facingGap(A.rects, B.rects);
    const gap = fg === null ? pairGap(A.rects, B.rects) : fg;
    const door = this._door(project, A.id, B.id);
    const rule = this.pairs[[A.type, B.type].sort().join("|")];
    const verdict = rule ? rule.verdict : "neutral";
    let violation = false;
    if (fg !== null) {
      if (verdict === "forbidden") violation = true;
      else if (verdict === "forbidden_door" && door) violation = true;
    }
    return { verdict, verdict_ar: VERDICT_AR[verdict] || "مسموح",
      contact: door ? "door" : (fg !== null ? "wall" : "none"),
      gap_m: Math.round(gap * 100) / 100, door: door ? door.code : null,
      violation, reason: rule ? rule.reason : "" };
  }

  validate(projectIn, privacyScope = "room") {
    const { project, aliases: fieldAliases } = normalizePlan(projectIn);
    const blockers = [], warnings = [];
    const sp = this._spaces(project);

    for (const s of project.spaces) {
      if (!(s.category in CATS))
        blockers.push({ code: "CLASS_MISSING", space: s.name_ar,
          msg: "الفراغ من غير تصنيف وظيفي (13 فئة). التصنيف حقل إلزامي.", rule: "تصنيف محمد — أولاً" });
      const d = s.privacy;
      if (!Number.isInteger(d) || d < 1 || d > 6)
        blockers.push({ code: "PRIV_MISSING", space: s.name_ar,
          msg: "الفراغ من غير درجة خصوصية رقمية (1–6).", rule: "تصنيف محمد — ثالثاً" });
    }

    const ids = Object.keys(sp).sort();
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
      const A = sp[ids[i]], B = sp[ids[j]];
      const fg = facingGap(A.rects, B.rects);
      if (fg === null) continue;
      if (privacyScope === "room" && A._type.circulation && B._type.circulation) continue;
      const exempt = new Set(this.ref.privacy.exempt_from_step || []);
      if (exempt.size && (exempt.has(A.type) || exempt.has(B.type))) continue;
      if (Number.isInteger(A.privacy) && Number.isInteger(B.privacy) && Math.abs(A.privacy - B.privacy) > 1)
        warnings.push({ code: "PRIV_STEP", a: A.name_ar, b: B.name_ar, degrees: [A.privacy, B.privacy],
          gap_m: Math.round(fg * 100) / 100,
          msg: `${A.name_ar} (درجة ${A.privacy}) و${B.name_ar} (درجة ${B.privacy}) متجاورين بفرق ${Math.abs(A.privacy - B.privacy)} درجات.`,
          rule: "تدرّج الخصوصية — فرق أكثر من درجة" });
    }

    const matrix = { spaces: ids.map((s) => ({ id: s, name: sp[s].name_ar, category: sp[s].category })),
      cells: ids.map((a) => ids.map((b) => this._cell(project, sp[a], sp[b]))) };
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
      const c = matrix.cells[i][j];
      if (c.violation)
        blockers.push({ code: "ADJ_FORBIDDEN", a: sp[ids[i]].name_ar, b: sp[ids[j]].name_ar,
          gap_m: c.gap_m, door: c.door,
          msg: `${sp[ids[i]].name_ar} ↔ ${sp[ids[j]].name_ar} — ${c.verdict_ar} (المسافة ${c.gap_m} م${c.door ? "، باب " + c.door : ""})`,
          reason: c.reason, rule: "مصفوفة التجاور" });
      else if (c.verdict === "required" && c.contact === "none")
        warnings.push({ code: "ADJ_REQUIRED_MISSING", a: sp[ids[i]].name_ar, b: sp[ids[j]].name_ar,
          gap_m: c.gap_m, msg: `${sp[ids[i]].name_ar} و${sp[ids[j]].name_ar} مطلوب يتجاوروا — المسافة ${c.gap_m} م`,
          rule: "مصفوفة التجاور" });
    }

    const perWin = {};
    for (const w of (project.windows || [])) perWin[w.space] = (perWin[w.space] || 0) + w.area;
    const daylight = [];
    for (const sid of ids) {
      const s = sp[sid], t = s.type, D = this.ref.daylight;
      if (D.exempt_types.includes(t)) continue;
      const band = D.habitable_types.includes(t) ? "habitable" : "service";
      const need = Math.max(D.rates[band] * s.net, D.min_area_m2[band]);
      const have = perWin[sid] || 0;
      if (have + 1e-9 < need) {
        const cause = have <= 1e-9 ? "missing" : "undersized";
        daylight.push({ space: s.name_ar, cause, have_m2: +have.toFixed(2), need_m2: +need.toFixed(2) });
        blockers.push({ code: "DAYLIGHT-93", space: s.name_ar,
          msg: `${s.name_ar} — ${cause === "missing" ? "الفتحة مش موجودة" : "الفتحة أصغر من المطلوب"}: ${have.toFixed(2)} م² والمطلوب ${need.toFixed(2)} م²`,
          rule: "قانون البناء الموحد 119/2008 م.93" });
      }
    }
    const doorsBad = [];
    for (const d of project.doors) {
      if (d.a === "OUT" || d.b === "OUT") continue;
      const need = Math.max(DOOR_MIN[sp[d.a].type] || 0, DOOR_MIN[sp[d.b].type] || 0);
      if (need && d.width + 1e-9 < need) {
        doorsBad.push({ door: d.code, width: d.width, need });
        blockers.push({ code: "DOOR-93B", door: d.code,
          msg: `باب ${d.code} عرض ${d.width} م والمطلوب ${need} م`, rule: "قانون البناء الموحد 119/2008 م.93/ب" });
      }
    }

    const haveTypes = new Set(project.spaces.map((s) => s.type));
    for (const item of this.ref.program.required) {
      const alts = [item.type, ...(item.alt || [])];
      if (!alts.some((t) => haveTypes.has(t)))
        warnings.push({ code: "PROG_MISSING", item: item.ar,
          msg: `البرنامج المرجعي بيطلب ${item.ar} — مش موجود`, rule: "البرنامج المرجعي (مقترح، مش معتمد)" });
    }

    const pas = this.passiveChecks(project);
    for (const f of pas.findings)
      (f.severity === "blocker" ? blockers : warnings).push({ code: f.code, space: f.space || "—",
        msg: f.msg, rule: f.rule, metric: f.metric, value: f.value, limit: f.limit,
        alternative: f.alternative || "" });

    const cards = ids.map((sid, idx) => this.card(project, sp[sid], matrix, idx, perWin));
    const missingFields = cards.reduce((n, c) => n + c.fields.filter((f) => f.status === "missing").length, 0);

    return { project_id: project.project_id, project_name: project.name_ar,
      can_save: blockers.length === 0,
      counts: { blockers: blockers.length, warnings: warnings.length, spaces: ids.length,
        cards_missing_fields: missingFields,
        adjacency_violations: blockers.filter((b) => b.code === "ADJ_FORBIDDEN").length,
        privacy_steps: warnings.filter((w) => w.code === "PRIV_STEP").length,
        daylight: daylight.length, doors: doorsBad.length,
        passive_blockers: pas.findings.filter((f) => f.severity === "blocker").length,
        passive_warnings: pas.findings.filter((f) => f.severity === "warning").length,
        passive_not_computed: pas.not_computed.length, site: pas.site.status },
      blockers, warnings, matrix, cards, daylight, doors_bad: doorsBad, passive: pas,
      field_aliases: fieldAliases };
  }

  // ---------------------------------------------------------- الموقع والفحص السلبي
  _sv(path, values) {
    let cur = values;
    for (const p of path.split(".")) {
      if (cur === null || typeof cur !== "object") return null;
      cur = cur[p];
    }
    return cur === undefined ? null : cur;
  }

  siteStatus(site) {
    const v = (site || this.ref.site || {}).values || {};
    const city = this._sv("location.city", v);
    const lat = this._sv("location.lat", v);
    const ok = !!city && lat !== null;
    return { status: ok ? "محدد" : "الموقع مش محدد", location_defined: ok, city, lat };
  }

  passiveChecks(project, site) {
    const sp = this._spaces(project);
    const ids = Object.keys(sp).sort();
    const vals = (site || this.ref.site || {}).values || {};
    const st = this.siteStatus(site);
    const wins = project.windows || [];
    const total = Object.values(sp).reduce((a, x) => a + x.net, 0);
    const findings = [], not_computed = [], metrics = {};
    const rules = {};
    for (const r of this.ref.passive.rules) rules[r.id] = r;

    if (!st.location_defined)
      not_computed.push({ rule: "SITE", code: "PASSIVE-SITE-UNDEFINED",
        msg: "الموقع مش محدد — كل فحص مناخي متوقف لحد ما المدينة وخط العرض يوصلوا",
        missing: "site.location.city · site.location.lat" });

    const per = { N: 0, E: 0, S: 0, W: 0 };
    for (const w of wins) if (w.side in per) per[w.side] += Number(w.area || 0);
    const limits = rules["PASSIVE-WWR"].check.limits_pct;
    metrics.wwr = {};
    for (const k of ["N", "E", "S", "W"]) {
      const pct = total ? +(100 * per[k] / total).toFixed(2) : 0;
      metrics.wwr[k] = { area_m2: +per[k].toFixed(2), pct, limit_pct: limits[k] };
      if (pct > limits[k])
        findings.push({ code: "PASSIVE-WWR", severity: "blocker", space: "—", facade: k,
          msg: `زجاج الواجهة ${k} ${per[k].toFixed(2)} م² = ${pct}% من الأرضية (الحد ${limits[k]}%)`,
          metric: "glazing_ratio_pct", value: pct, limit: limits[k],
          rule: "نسبة الزجاج لكل واجهة", alternative: rules["PASSIVE-WWR"].alternative });
    }

    const west = +per.W.toFixed(2);
    metrics.west_glazing_m2 = west;
    const westWins = wins.filter((w) => w.side === "W");
    const westHave = westWins.filter((w) => w.shading_depth_m !== undefined && w.shading_depth_m !== null);
    const westRead = westWins.filter((w) => numOf(w.shading_depth_m)[1]);
    metrics.west_protection = {
      windows: westWins.length, field_present: westHave.length, readable: westRead.length,
      depths_m: [...new Set(westRead.map((w) => numOf(w.shading_depth_m)[0]))].sort((a, b) => a - b),
      sufficiency: westRead.length ? "مش محسوبة — محتاجة خط العرض"
        : (westHave.length ? "الحقل موجود بس القيمة مش مقروءة" : "مفيش حقل عمق تظليل على الفتحات الغربية") };
    if (west > 0 && westHave.length && !westRead.length)
      not_computed.push({ rule: "PASSIVE-WEST-PROTECT", code: "PASSIVE-WEST-PROTECT-UNREADABLE",
        msg: "تظليل غير مقروء — في حقل عمق تظليل على الفتحات الغربية بس القيمة مش رقم",
        missing: "windows[].shading_depth_m (رقم بالمتر)" });
    else if (west > 0 && !westHave.length)
      findings.push({ code: "PASSIVE-WEST-PROTECT", severity: "blocker", space: "—",
        msg: `زجاج غربي ${west} م² بدون أي تظليل مسجّل في المسقط`,
        metric: "west_glazing_m2", value: west, limit: 0,
        rule: "حماية غربية", alternative: rules["PASSIVE-WEST-PROTECT"].alternative });

    const targets = new Set(rules["PASSIVE-CROSSVENT"].targets);
    const wind = this._sv("climate.dominant_wind_summer_deg", vals);
    metrics.cross_ventilation = [];
    for (const sid of Object.keys(sp)) {
      const x = sp[sid];
      if (!targets.has(x.type)) continue;
      const sides = new Set(wins.filter((w) => w.space === sid && ["N", "E", "S", "W", "LT"].includes(w.side)).map((w) => w.side));
      metrics.cross_ventilation.push({ space: x.name_ar, facades: [...sides].sort(), count: sides.size });
      if (sides.size < 2)
        findings.push({ code: "PASSIVE-CROSSVENT", severity: "warning", space: x.name_ar,
          msg: `${x.name_ar}: فتحات على ${sides.size} واجهة بس — مفيش تهوية متقاطعة ممكنة`,
          metric: "distinct_facades", value: sides.size, limit: 2,
          rule: "تهوية متقاطعة", alternative: rules["PASSIVE-CROSSVENT"].alternative });
    }
    if (wind === null)
      not_computed.push({ rule: "PASSIVE-CROSSVENT", code: "PASSIVE-CROSSVENT-WIND",
        msg: "اتجاه الرياح السائدة مش محسوب — الفحص اتم على عدد الواجهات بس",
        missing: "site.climate.dominant_wind_summer_deg" });

    const roof = wins.filter((w) => w.side === "ROOF");
    metrics.roof_openings = [];
    for (const w of roof) {
      const x = sp[w.space];
      if (!x) continue;
      const ratio = x.net ? +(100 * w.area / x.net).toFixed(2) : 0;
      metrics.roof_openings.push({ space: x.name_ar, area_m2: w.area, pct: ratio });
      if (ratio < 5)
        findings.push({ code: "PASSIVE-LIGHTWELL", severity: "warning", space: x.name_ar,
          msg: `${x.name_ar}: منور ${w.area} م² = ${ratio}% من الأرضية (الحد 5%)`,
          metric: "roof_opening_pct", value: ratio, limit: 5,
          rule: "المنور والفناء", alternative: rules["PASSIVE-LIGHTWELL"].alternative });
    }

    // المطلوب بيتاخد من shading_required_m المسجّل على الفتحة — مفيش تخمين من خط العرض
    const stored = {};
    for (const w of wins) {
      if (w.shading_required_m === undefined || w.shading_required_m === null) continue;
      const [v, ok] = numOf(w.shading_required_m);
      if (ok) stored[w.code || w.id] = v;
    }
    metrics.shade_targets_stored = Object.keys(stored).length;
    const drawn = wins.filter((w) => numOf(w.shading_depth_m)[1]);
    let compared = 0;
    for (const w of wins) {
      const [sdV, sdOk] = numOf(w.shading_depth_m);
      const need = stored[w.code || w.id];
      if (!sdOk || need === undefined) continue;
      compared += 1;
      if (need >= 0.30 && sdV + 1e-9 < need) {
        const x = sp[w.space] || {};
        findings.push({ code: "PASSIVE-SHADE", severity: "blocker", space: x.name_ar || w.space,
          msg: `${x.name_ar || w.space}: بروز مرسوم ${sdV.toFixed(2)} م والمطلوب ${need.toFixed(2)} م لواجهة ${w.side}`,
          metric: "shade_projection_m", value: sdV, limit: need,
          rule: "تظليل حسب زاوية الشمس", alternative: rules["PASSIVE-SHADE"].alternative });
      }
    }
    metrics.shade_compared_windows = compared;

    const hasSill = wins.some((w) => w.sill !== undefined && w.sill !== null);
    const [clear, clearSrc] = clearHeight(project);
    const highMinTop = +(clear - 0.60).toFixed(2);
    metrics.stack = [];
    metrics.stack_criterion = {
      high_opening: `أعلى الفتحة >= ${highMinTop} م (آخر 0.60 م من السقف)`,
      low_opening: "عتبة الفتحة <= 1.20 م",
      tall_opening: `فتحة واحدة: عتبة <= 1.20 وأعلاها >= ${highMinTop} وارتفاعها >= 1.40 م`,
      transfer: `فتحة نقل علوية (sill >= 1.40 · head >= ${highMinTop}) لفراغ عنده مخرج علوي أو منور`,
      clear_height_m: clear,
      clear_height_source: clearSrc };
    const transfers = project.transfers || [];
    const topOf = (w) => {
      const [s, ok1] = numOf(w.sill), [h, ok2] = numOf(w.h);
      return (ok1 && ok2) ? s + h : null;
    };
    const outletsOf = (sid, depth = 0, seen = new Set()) => {
      const out = { high: 0, tall: 0, transfer: 0, well: false };
      if (seen.has(sid)) return out;
      seen.add(sid);
      const x = sp[sid];
      if (x && x.type === "outdoor") { out.well = true; return out; }
      for (const w of wins) {
        if (w.space !== sid) continue;
        const [s, ok1] = numOf(w.sill);
        const t = topOf(w);
        if (!ok1 || t === null) continue;
        if (t >= highMinTop && s >= 1.40) out.high += 1;
        else if (t >= highMinTop && s <= 1.20 && (t - s) >= 1.40) out.tall += 1;
      }
      if (depth < 2) {
        for (const tr of transfers) {
          if (tr.from !== sid && tr.to !== sid) continue;
          const [s, ok1] = numOf(tr.sill), [hd, ok2] = numOf(tr.head);
          if (!ok1 || !ok2 || hd < highMinTop || s < 1.40) continue;
          const other = tr.from === sid ? tr.to : tr.from;
          const o2 = outletsOf(other, depth + 1, new Set(seen));
          if (o2.high || o2.tall || o2.well || o2.transfer) out.transfer += 1;
        }
      }
      return out;
    };
    if (hasSill) {
      for (const sid of ids) {
        const x = sp[sid];
        if (!rules["PASSIVE-STACK"].targets.includes(x.type)) continue;
        const ws = wins.filter((w) => w.space === sid && w.sill !== undefined && w.sill !== null);
        if (!ws.length && !transfers.length) continue;
        const low = ws.filter((w) => { const [s, ok] = numOf(w.sill); return ok && s <= 1.20; });
        for (const tr of transfers)
          if (tr.from === sid || tr.to === sid) {
            const [s, ok] = numOf(tr.sill);
            if (ok && s <= 1.20) low.push(tr);
          }
        const o = outletsOf(sid);
        const mode = (low.length && o.high) ? "pair" : (o.tall ? "tall" : ((low.length && o.transfer) ? "path" : "none"));
        metrics.stack.push({ space: x.name_ar, low: low.length, high: o.high, tall: o.tall,
          transfer: o.transfer, well: o.well, mode });
        if (mode === "none") {
          const miss = [];
          if (!low.length) miss.push("مفيش فتحة سفلية");
          if (!(o.high || o.tall || o.transfer)) miss.push("مفيش مخرج علوي");
          findings.push({ code: "PASSIVE-STACK", severity: "warning", space: x.name_ar,
            msg: `${x.name_ar}: ${miss.join(" و")} — الهروب الحراري مش ممكن بالفتحات الحالية`,
            metric: "high_level_opening", value: o.high + o.tall + o.transfer, limit: 1,
            rule: "فتحات علوية للهروب الحراري", alternative: rules["PASSIVE-STACK"].alternative });
        }
      }
    }
    const wellSpaces = Object.values(sp).filter((s) => s.type === "outdoor");
    const declared = {};
    for (const sid of Object.keys(sp)) {
      const [a, ok] = numOf(sp[sid].roof_opening_m2);
      if (ok) declared[sid] = a;
    }
    metrics.declared_roof_openings = Object.keys(declared).map((sid) => ({
      space: sp[sid].name_ar, opening_m2: declared[sid], space_m2: sp[sid].net,
      pct: sp[sid].net ? +(100 * declared[sid] / sp[sid].net).toFixed(2) : 0 }));
    if (Object.keys(declared).length) metrics.roof_openings = metrics.declared_roof_openings;
    for (const rid of ["PASSIVE-LIGHTWELL", "PASSIVE-SHADE", "PASSIVE-STACK", "PASSIVE-THERMAL-MASS", "PASSIVE-INSULATION"]) {
      const missing = [];
      if (rid === "PASSIVE-LIGHTWELL" && roof.length === 0 && !Object.keys(declared).length)
        missing.push(wellSpaces.length
          ? `geometry.roof_opening — في ${wellSpaces.length} منور في المسقط (${wellSpaces.map((s) => s.name_ar).join("، ")}) بس مفيش مساحة فتحة سقف مسجّلة`
          : "geometry.roof_opening");
      if (rid === "PASSIVE-SHADE") {
        if (!Object.keys(stored).length)
          missing.push("geometry.shading_required_m — مش مسجّل على الفتحات؛ شغّل system/shading_requirements.py");
        else if (!drawn.length) {
          const list = Object.keys(stored).sort()
            .filter((k) => stored[k] > 0).map((k) => `${k} ${stored[k].toFixed(2)} م`).join("، ");
          missing.push(`geometry.shading_depth_m — المطلوب مسجّل على ${Object.keys(stored).length} فتحة (shading_required_m): ${list}`);
        }
      } else if (rid === "PASSIVE-STACK") {
        if (!hasSill) missing.push("geometry.window_sill_m");
      } else if (rid === "PASSIVE-THERMAL-MASS" || rid === "PASSIVE-INSULATION") {
        const c = constructionOf(project);
        if (!Object.keys(c).length) missing.push("geometry.construction");
        else {
          const uv = uValuesOf(c);
          const undrawn = Object.keys(uv).filter((k) => (rid === "PASSIVE-THERMAL-MASS" ? !uv[k].layers : !uv[k].u));
          if (undrawn.length)
            missing.push(rid === "PASSIVE-THERMAL-MASS"
              ? "geometry.construction.layers — التركيب مسجّل بس الطبقات مش مرسومة (NOT DRAWN)"
              : `geometry.construction.u_value (${undrawn.join(" · ")}) — مش مرسوم (NOT DRAWN)`);
        }
      }
      if (missing.length)
        not_computed.push({ rule: rid, code: rid + "-INPUT", msg: `${rules[rid].ar} — مش محسوب`, missing: missing.join(" · ") });
    }
    for (const f of findings) f.severity = (rules[f.code].check.severity || f.severity);
    return { site: st, findings, not_computed, metrics };
  }

  card(project, s, matrix, idx, perWin) {
    const t = s.type, D = this.ref.daylight;
    const bb = [Math.min(...s.rects.map((r) => r[0])), Math.min(...s.rects.map((r) => r[1])),
      Math.max(...s.rects.map((r) => r[2])), Math.max(...s.rects.map((r) => r[3]))];
    const L = +(bb[2] - bb[0]).toFixed(2), W = +(bb[3] - bb[1]).toFixed(2);
    const win = perWin[s.id] || 0;
    const rate = D.exempt_types.includes(t) ? 0 : Math.round((D.habitable_types.includes(t) ? D.rates.habitable : D.rates.service) * 100);
    const row = matrix.cells[idx];
    const neigh = row.map((c, j) => (j === idx || c.contact === "none") ? null
      : { name: matrix.spaces[j].name, space: c.verdict_ar, door: c.door, gap_m: c.gap_m }).filter(Boolean);
    const F = (no, name, value, status, note = "") => ({ no, name, value, status, note });
    const fields = [
      F(1, "اسم الفراغ", s.name_ar, "computed"),
      F(2, "الوظيفة الأساسية", s.primary_function || "—", "default", "من نوع الفراغ"),
      F(3, "الوظائف الثانوية", s.secondary_functions || [], "default"),
      F(4, "المستخدمون", s.users || ["سكان"], "default"),
      F(5, "عدد المستخدمين المتوقع", Math.max(1, Math.round(s.net / (DENS[t] || 6))), "computed",
        `من المساحة ÷ كثافة ${(DENS[t] || 6).toFixed(1)} م²/فرد (الكثافة افتراض مني)`),
      F(6, "المساحة المطلوبة", { net: +s.net.toFixed(2), program_min: this._progMin(t) }, "computed"),
      F(7, "الطول والعرض والارتفاع", { L, W, H: project.height_clear || 3.2 }, "computed"),
      F(8, "الأبعاد والحركة البشرية",
        { doors: project.doors.filter((d) => (d.a === s.id || d.b === s.id) && d.a !== "OUT" && d.b !== "OUT").map((d) => d.width),
          clear: Math.min(L, W), run: Math.max(L, W) }, "computed"),
      F(9, "الأثاث والتجهيزات", "—", "missing", "محتاج إدخال المصمم — مفيش أساس نحسبه منه"),
      F(10, "الإضاءة الطبيعية والصناعية",
        { window_m2: +win.toFixed(2), ratio_pct: s.net ? +(100 * win / s.net).toFixed(1) : 0,
          code_target_pct: rate, points: Math.max(1, Math.ceil(s.net / 8)) }, "computed",
        rate ? "الهدف من م.93" : "مستثنى من م.93 (صالة توزيع/مدخل)"),
      F(11, "التهوية والتكييف", { openable_m2: +(win * 0.5).toFixed(2), ac_kw: +(s.net * 0.12).toFixed(2) },
        "default", "الفتح 50% من الفتحة و120 وات/م² — افتراضات مني"),
      F(12, "المتطلبات الصوتية", "—", "missing", "محتاج دراسة صوت — مفيش بيانات"),
      F(13, "الخصوصية", { degree: s.privacy, name: (this.ref.privacy.levels.find((l) => l.degree === s.privacy) || {}).ar }, "computed"),
      F(14, "السلامة والحريق",
        { travel_to_exit_m: this._travel(project, s), exit_width_m: Math.max(0, ...project.doors.filter((d) => d.a === "OUT" || d.b === "OUT").map((d) => d.width)) },
        "computed", "مسافة خط مباشر لباب خارجي، مش مسار هروب معتمد"),
      F(15, "الإتاحة لذوي الإعاقة", { clear_door_m: this._minDoor(project, s), turning_m: 1.5 }, "computed", "دوران 1.50 م افتراض مني"),
      F(16, "التشطيبات والخامات", "—", "missing", "اختيار المصمم — مش من الهندسة"),
      F(17, "الأنظمة الكهربائية والميكانيكية",
        { light_points: Math.max(1, Math.ceil(s.net / 8)), sockets: Math.max(2, Math.ceil(s.net / 6)) },
        "default", "نقطة لكل 8 م² ومخرج لكل 6 م² — افتراضات مني"),
      F(18, "العلاقة بالفراغات المجاورة", neigh, "computed"),
      F(19, "التشغيل والصيانة", "—", "missing", "محتاج مدخلات إدارة المرافق"),
      F(20, "قابلية التغيير", { grid_boundary: bb.some((e) => [0, 5, 10, 15, 6, 12].some((g) => Math.abs(e - g) < 0.05)) }, "computed",
        "قرب الحد من محاور الشبكة (0/5/10/15 و0/6/12)"),
    ];
    return { space_id: s.id, name: s.name_ar, category: s.category,
      category_name: CATS[s.category] || "بدون تصنيف", fields, missing: fields.filter((f) => f.status === "missing").map((f) => f.no) };
  }

  _travel(project, s) {
    const ext = project.doors.filter((d) => d.a === "OUT" || d.b === "OUT");
    return ext.length ? +Math.min(...ext.map((d) => Math.hypot(s.centroid[0] - d.x, s.centroid[1] - d.y))).toFixed(2) : 0;
  }

  _minDoor(project, s) {
    const w = project.doors.filter((d) => (d.a === s.id || d.b === s.id) && d.a !== "OUT" && d.b !== "OUT").map((d) => d.width);
    return w.length ? Math.min(...w) : null;
  }

  _progMin(t) {
    for (const band of ["required", "recommended"])
      for (const i of this.ref.program[band]) if (i.type === t) return i.min_area;
    return null;
  }

  // الحارس: بيرفض الحفظ لو فيه مانع واحد
  saveProject(project, writer) {
    const r = this.validate(project);
    if (!r.can_save) throw new SaveBlocked(`مشروع مخالف: ${r.counts.blockers} مانع — ${r.blockers.slice(0, 3).map((b) => b.msg).join("؛ ")}`);
    return writer(project);
  }
}
