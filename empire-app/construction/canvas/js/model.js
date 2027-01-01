/* model.js — drawing document, plot derivation, undo history.
   The drawing is the source of truth: everything in the exported project
   inputs is derived here from drawn geometry, and every derived field keeps
   the entity id it came from. */
(function (global) {
  'use strict';
  var G = global.Geom;

  var SCHEMA_DRAWING = 'empire.canvas-drawing/1';
  var SCHEMA_INPUTS = 'empire.project-inputs/1';

  var LAYERS = {
    plot: { name_ar: 'حدود الأرض', color: '#0f6b3a', width: 2.4 },
    roads: { name_ar: 'الطرق', color: '#6b7280', width: 1.6 },
    bldg: { name_ar: 'مبانى', color: '#1d4ed8', width: 1.8 },
    lines: { name_ar: 'خطوط', color: '#1f2937', width: 1.4 },
    dims: { name_ar: 'الأبعاد', color: '#a01a1a', width: 1.1 },
    text: { name_ar: 'نصوص ومناسيب', color: '#1f4d3a', width: 1.1 },
    hatch: { name_ar: 'تظليل', color: '#9aa4ae', width: 0.9 }
  };

  function uid(prefix) {
    return prefix + '-' + Math.random().toString(36).slice(2, 8);
  }

  function newDoc(opts) {
    opts = opts || {};
    var now = new Date().toISOString();
    return {
      schema: SCHEMA_DRAWING,
      id: uid('drw'),
      name: opts.name || 'مشروع بدون اسم',
      created_at: now,
      updated_at: now,
      units: { length: 'm', area: 'm2', angle: 'deg' },
      scale_denom: opts.scale_denom || 100,
      north_deg: opts.north_deg || 0,
      origin_note: opts.origin_note || null,
      entities: [],
      images: [],
      seq: 1
    };
  }

  function nextId(doc, type) {
    var id = type.slice(0, 2) + (doc.seq++);
    return id;
  }

  /* ---------- entity factories (all store metres) ---------- */
  var E = {
    line: function (doc, p1, p2, layer) {
      return { id: nextId(doc, 'line'), type: 'line', layer: layer || 'lines', p1: G.clone(p1), p2: G.clone(p2) };
    },
    polyline: function (doc, pts, closed, role, extra) {
      var e = {
        id: nextId(doc, 'poly'), type: 'polyline', layer: role === 'plot' ? 'plot' : (role === 'road' ? 'roads' : 'lines'),
        pts: pts.map(G.clone), closed: !!closed, role: role || null
      };
      if (extra) Object.keys(extra).forEach(function (k) { e[k] = extra[k]; });
      return e;
    },
    circle: function (doc, c, r) {
      return { id: nextId(doc, 'circ'), type: 'circle', layer: 'lines', c: G.clone(c), r: r };
    },
    arc: function (doc, c, r, a0, a1) {
      return { id: nextId(doc, 'arc'), type: 'arc', layer: 'lines', c: G.clone(c), r: r, a0: a0, a1: a1 };
    },
    text: function (doc, p, text, opts) {
      opts = opts || {};
      return {
        id: nextId(doc, 'text'), type: 'text', layer: 'text', p: G.clone(p), text: text,
        height: opts.height || 0.35, rot: opts.rot || 0, kind: opts.kind || 'note',
        elev: typeof opts.elev === 'number' ? opts.elev : null
      };
    },
    dimlin: function (doc, p1, p2, off) {
      return { id: nextId(doc, 'dim'), type: 'dimlin', layer: 'dims', p1: G.clone(p1), p2: G.clone(p2), off: off };
    },
    dimang: function (doc, v, p1, p2, r) {
      return { id: nextId(doc, 'dima'), type: 'dimang', layer: 'dims', v: G.clone(v), p1: G.clone(p1), p2: G.clone(p2), r: r };
    },
    hatch: function (doc, pts, srcId, pattern) {
      return {
        id: nextId(doc, 'hat'), type: 'hatch', layer: 'hatch', pts: pts.map(G.clone),
        src_id: srcId || null, pattern: pattern || { angle: 45, spacing: 0.6 }
      };
    },
    north: function (doc, p, angle) {
      return { id: nextId(doc, 'north'), type: 'north', layer: 'text', p: G.clone(p), angle: angle || 0, size: 1.2 };
    }
  };

  /* ---------- queries ---------- */
  function plotEntity(doc) {
    for (var i = 0; i < doc.entities.length; i++) {
      var e = doc.entities[i];
      if (e.type === 'polyline' && e.role === 'plot') return e;
    }
    return null;
  }
  function northEntity(doc) {
    for (var i = 0; i < doc.entities.length; i++) if (doc.entities[i].type === 'north') return doc.entities[i];
    return null;
  }
  function effectiveNorth(doc) {
    var n = northEntity(doc);
    return n ? n.angle : (doc.north_deg || 0);
  }
  function roadEntities(doc) {
    return doc.entities.filter(function (e) { return e.type === 'polyline' && e.role === 'road'; });
  }
  function buildingEntities(doc) {
    return doc.entities.filter(function (e) { return e.type === 'polyline' && e.role === 'building'; });
  }
  function levelEntities(doc) {
    return doc.entities.filter(function (e) { return e.type === 'text' && e.kind === 'level'; });
  }

  /* ---------- polyline segmentation helpers ---------- */
  function polySegments(e) {
    var segs = [];
    for (var i = 0; i < e.pts.length - 1; i++) segs.push({ a: e.pts[i], b: e.pts[i + 1], i: i });
    if (e.closed && e.pts.length > 2) segs.push({ a: e.pts[e.pts.length - 1], b: e.pts[0], i: e.pts.length - 1 });
    return segs;
  }

  /** all segments of an entity, for snapping and intersection */
  function entitySegments(e) {
    if (e.type === 'line') return [{ a: e.p1, b: e.p2 }];
    if (e.type === 'polyline') return polySegments(e).map(function (s) { return { a: s.a, b: s.b }; });
    return [];
  }

  /* ---------- plot derivation: the structured output ---------- */
  function f(value, unit, source, status, note) {
    var o = { v: value, source: source, status: status || 'computed' };
    if (unit) o.unit = unit;
    if (note) o.note = note;
    return o;
  }

  function derivePlot(doc) {
    var plot = plotEntity(doc);
    if (!plot || plot.pts.length < 3) return null;
    var pts = plot.pts;
    var n = pts.length;
    var north = effectiveNorth(doc);
    var area = Math.abs(G.polygonArea(pts));
    var orient = G.polygonArea(pts) >= 0 ? 'ccw' : 'cw';

    var sides = [];
    for (var i = 0; i < n; i++) {
      var a = pts[i], b = pts[(i + 1) % n];
      var v = G.sub(b, a);
      sides.push({
        index: i + 1,
        from: { x: +a.x.toFixed(3), y: +a.y.toFixed(3) },
        to: { x: +b.x.toFixed(3), y: +b.y.toFixed(3) },
        length_m: f(+G.dist(a, b).toFixed(3), 'm', 'computed:distance(' + plot.id + '.v' + (i + 1) + ',' + plot.id + '.v' + ((i + 1) % n + 1) + ')'),
        bearing_deg: f(+G.bearing(v, north).toFixed(2), 'deg', 'computed:atan2(' + plot.id + '.v' + (i + 1) + '→v' + ((i + 1) % n + 1) + ') مع شمال ' + (+north).toFixed(1) + '°')
      });
    }

    var angles = [], convex = true, prevSign = 0;
    for (var k = 0; k < n; k++) {
      var p0 = pts[(k - 1 + n) % n], p1 = pts[k], p2 = pts[(k + 1) % n];
      var u = G.norm(G.sub(p0, p1)), w = G.norm(G.sub(p2, p1));
      var ang = G.deg(Math.acos(Math.max(-1, Math.min(1, G.dot(u, w)))));
      angles.push(f(+ang.toFixed(2), 'deg', 'computed:angle(' + plot.id + '.v' + (k + 1) + ')'));
      var s = Math.sign(G.cross(u, w));
      if (prevSign && s && s !== prevSign) convex = false;
      if (s) prevSign = s;
    }
    var sumAngles = angles.reduce(function (t, a) { return t + a.v; }, 0);

    return {
      entity_id: plot.id,
      boundary: f(pts.map(function (p) { return { x: +p.x.toFixed(3), y: +p.y.toFixed(3) }; }), 'm', 'drawn:' + plot.id, 'drawn'),
      vertices_count: f(n, 'count', 'drawn:' + plot.id, 'drawn'),
      sides: sides,
      interior_angles_deg: angles,
      angles_sum_deg: f(+sumAngles.toFixed(2), 'deg', 'computed:sum(' + plot.id + ' angles)', convex ? 'computed' : 'computed',
        convex ? null : 'المضلع غير محدب أو متقاطع — الزوايا الداخلية محسوبة بالزاوية بين الضلعين، راجعها'),
      convex: f(convex, null, 'computed:sign(cross) at each vertex'),
      area_m2: f(+area.toFixed(2), 'm2', 'computed:shoelace(' + plot.id + ')'),
      area_feddan: f(+(area / 4200.833).toFixed(4), 'feddan', 'computed:area_m2/4200.833'),
      area_qirat: f(+(area / 175.035).toFixed(3), 'qirat', 'computed:area_m2/175.035'),
      perimeter_m: f(+G.polygonPerimeter(pts, true).toFixed(3), 'm', 'computed:perimeter(' + plot.id + ')'),
      centroid: f({ x: +G.polygonCentroid(pts).x.toFixed(3), y: +G.polygonCentroid(pts).y.toFixed(3) }, 'm', 'computed:centroid(' + plot.id + ')'),
      orientation: {
        north_deg: f(+north.toFixed(1), 'deg', northEntity(doc) ? 'drawn:' + northEntity(doc).id : 'canvas:doc.north_deg', northEntity(doc) ? 'drawn' : 'inferred',
          northEntity(doc) ? null : 'مفيش سهم شمال مرسوم — الاتجاه صفر افتراضي'),
        winding: f(orient, null, 'computed:signed_area(' + plot.id + ')')
      }
    };
  }

  function deriveRoads(doc) {
    var plot = plotEntity(doc);
    var centroid = plot && plot.pts.length > 2 ? G.polygonCentroid(plot.pts) : null;
    return roadEntities(doc).map(function (e, idx) {
      var segs = polySegments(e);
      var lengths = segs.map(function (s) { return G.dist(s.a, s.b); });
      var total = lengths.reduce(function (t, l) { return t + l; }, 0);
      var mid = segs.length ? G.lerp(segs[Math.floor(segs.length / 2)].a, segs[Math.floor(segs.length / 2)].b, 0.5) : null;
      var minDist = null, nearestSide = null;
      if (plot && mid) {
        plot.pts.forEach(function (p, i) {
          var q = plot.pts[(i + 1) % plot.pts.length];
          var d = G.distPointSeg(mid, p, q);
          if (minDist === null || d < minDist) { minDist = d; nearestSide = i + 1; }
        });
      }
      return {
        entity_id: e.id,
        name: f(e.name || ('طريق ' + (idx + 1)), null, 'drawn:' + e.id, 'drawn'),
        width_m: (typeof e.width === 'number')
          ? f(+e.width.toFixed(2), 'm', 'drawn:' + e.id + '.width', 'drawn')
          : f(null, 'm', 'missing:' + e.id + '.width', 'unread', 'العرض مش متحدد على الطريق'),
        centerline: f(e.pts.map(function (p) { return { x: +p.x.toFixed(3), y: +p.y.toFixed(3) }; }), 'm', 'drawn:' + e.id, 'drawn'),
        length_m: f(+total.toFixed(2), 'm', 'computed:sum(segments ' + e.id + ')'),
        adjacent_plot_side: nearestSide ? f(nearestSide, null, 'computed:min(distance(' + e.id + ' midpoint, side))') : f(null, null, 'computed', 'unread', 'مفيش حدود أرض مرسومة'),
        distance_to_plot_m: minDist === null ? null : f(+minDist.toFixed(2), 'm', 'computed:min(distance(' + e.id + ' midpoint, plot side))')
      };
    });
  }

  function deriveBuildings(doc) {
    return buildingEntities(doc).map(function (e) {
      var area = Math.abs(G.polygonArea(e.pts));
      return {
        entity_id: e.id,
        name: f(e.name || 'مبنى', null, 'drawn:' + e.id, 'drawn'),
        footprint: f(e.pts.map(function (p) { return { x: +p.x.toFixed(3), y: +p.y.toFixed(3) }; }), 'm', 'drawn:' + e.id, 'drawn'),
        area_m2: f(+area.toFixed(2), 'm2', 'computed:shoelace(' + e.id + ')'),
        perimeter_m: f(+G.polygonPerimeter(e.pts, true).toFixed(2), 'm', 'computed:perimeter(' + e.id + ')'),
        floors: f(null, null, 'missing:' + e.id + '.floors', 'unread', 'عدد الأدوار مش متسجل'),
        height_m: f(null, 'm', 'missing:' + e.id + '.height', 'unread', 'ارتفاع المبنى مش متسجل')
      };
    });
  }

  function deriveLevels(doc) {
    return levelEntities(doc).map(function (e) {
      return {
        entity_id: e.id,
        label: f(e.text, null, 'drawn:' + e.id, 'drawn'),
        elevation_m: (typeof e.elev === 'number')
          ? f(+e.elev.toFixed(3), 'm', 'drawn:' + e.id + '.elev', 'drawn')
          : f(null, 'm', 'missing:' + e.id + '.elev', 'unread', 'المنسوب مش متسجل'),
        at: f({ x: +e.p.x.toFixed(3), y: +e.p.y.toFixed(3) }, 'm', 'drawn:' + e.id, 'drawn')
      };
    });
  }

  function deriveEntities(doc) {
    return doc.entities.map(function (e) {
      var out = { id: e.id, type: e.type, layer: e.layer };
      if (e.type === 'line') { out.p1 = e.p1; out.p2 = e.p2; out.length_m = +G.dist(e.p1, e.p2).toFixed(3); }
      else if (e.type === 'polyline') { out.pts = e.pts; out.closed = e.closed; out.role = e.role; if (e.width != null) out.width = e.width; if (e.name) out.name = e.name; }
      else if (e.type === 'circle') { out.c = e.c; out.r = e.r; }
      else if (e.type === 'arc') { out.c = e.c; out.r = e.r; out.a0 = e.a0; out.a1 = e.a1; }
      else if (e.type === 'text') { out.p = e.p; out.text = e.text; out.kind = e.kind; if (e.elev != null) out.elev = e.elev; }
      else if (e.type === 'dimlin') { out.p1 = e.p1; out.p2 = e.p2; out.off = e.off; out.value_m = +G.dist(e.p1, e.p2).toFixed(3); }
      else if (e.type === 'dimang') { out.v = e.v; out.p1 = e.p1; out.p2 = e.p2; out.r = e.r; }
      else if (e.type === 'hatch') { out.pts = e.pts; out.src_id = e.src_id; out.pattern = e.pattern; }
      else if (e.type === 'north') { out.p = e.p; out.angle = e.angle; }
      return out;
    });
  }

  /** the export: project inputs with source + status on every field */
  function projectInputs(doc, opts) {
    opts = opts || {};
    var plot = derivePlot(doc);
    var roads = deriveRoads(doc);
    var levels = deriveLevels(doc);
    var buildings = deriveBuildings(doc);
    var north = northEntity(doc);

    var unresolved = [];
    var confirmations = [];
    if (!plot) {
      unresolved.push({ field: 'plot.boundary', reason: 'مفيش حدود أرض مرسومة على اللوحة', status: 'unread' });
    } else {
      confirmations.push({
        field: 'plot.boundary', why: 'الحدود مرسومة بإيدك على اللوحة — راجع إنها مطابقة لكروكي الأرض أو مستند الملكية',
        evidence: 'drawn:' + plot.id
      });
      confirmations.push({ field: 'plot.area_m2', why: 'المساحة محسوبة من الشكل المرسوم (shoelace) — مش مقروءة من مستند', evidence: 'computed:shoelace(' + plot.id + ')' });
    }
    if (!north) confirmations.push({ field: 'plot.orientation.north_deg', why: 'مفيش سهم شمال مرسوم؛ الاتجاه افتراضي 0° (الشمال لأعلى الشاشة)', evidence: 'inferred' });
    roads.forEach(function (r) {
      if (r.width_m.status === 'unread') unresolved.push({ field: 'roads[' + r.entity_id + '].width_m', reason: 'عرض الطريق مش متحدد', status: 'unread' });
    });
    ['setbacks', 'building_ratio', 'far', 'entrance', 'neighbor', 'main_street', 'traffic_calming', 'project_type', 'building_program']
      .concat(buildings.length ? ['buildings.floors', 'buildings.height_m'] : [])
      .forEach(function (k) {
        unresolved.push({
          field: 'project.' + k, reason: 'مش على اللوحة: محتاج يتقرأ من ملف أو يدخله المستخدم ويأكده', status: 'unread'
        });
      });

    var out = {
      schema: SCHEMA_INPUTS,
      generated_at: new Date().toISOString(),
      project: {
        name: f(doc.name, null, 'canvas:doc.name', 'drawn'),
        id: f(doc.id, null, 'canvas:doc.id', 'drawn'),
        drawing_schema: f(doc.schema, null, 'canvas:doc.schema', 'drawn')
      },
      source: {
        kind: 'canvas',
        canvas_version: 'canvas/1.0',
        scale_denom: f(doc.scale_denom, null, 'canvas:doc.scale_denom', 'drawn'),
        units: doc.units,
        entity_count: doc.entities.length
      },
      plot: plot,
      roads: roads,
      buildings: buildings,
      levels: levels,
      other_entities: deriveEntities(doc).filter(function (e) { return e.type !== 'polyline' || e.role !== 'plot'; }),
      counts: {
        lines: doc.entities.filter(function (e) { return e.type === 'line'; }).length,
        polylines: doc.entities.filter(function (e) { return e.type === 'polyline'; }).length,
        dimensions: doc.entities.filter(function (e) { return e.type === 'dimlin' || e.type === 'dimang'; }).length,
        hatches: doc.entities.filter(function (e) { return e.type === 'hatch'; }).length,
        texts: doc.entities.filter(function (e) { return e.type === 'text'; }).length,
        north_arrows: doc.entities.filter(function (e) { return e.type === 'north'; }).length
      },
      unresolved: unresolved,
      confirmations_required: confirmations,
      notes: opts.notes || []
    };
    return out;
  }


  /* ---------- editing: handles, vertex moves, side values ---------- */
  /** boundary points of a hatch follow its source polyline when it still exists */
  function hatchPts(doc, e) {
    if (e.src_id) {
      var src = doc.entities.filter(function (x) { return x.id === e.src_id; })[0];
      if (src && src.pts) return src.pts;
    }
    return e.pts;
  }

  /** draggable handles for an entity: {pt, kind:'vertex'|'mid'|'radius'|'offset', i} */
  function handles(doc, e) {
    var out = [];
    if (!e) return out;
    if (e.type === 'line') {
      out.push({ pt: e.p1, kind: 'vertex', i: 0 }, { pt: e.p2, kind: 'vertex', i: 1 });
    } else if (e.type === 'polyline') {
      e.pts.forEach(function (p, i) { out.push({ pt: p, kind: 'vertex', i: i }); });
      polySegments(e).forEach(function (s, i) {
        out.push({ pt: G.lerp(s.a, s.b, 0.5), kind: 'mid', i: i });
      });
    } else if (e.type === 'circle' || e.type === 'arc') {
      out.push({ pt: e.c, kind: 'vertex', i: 0 });
      out.push({ pt: { x: e.c.x + e.r, y: e.c.y }, kind: 'radius', i: 1 });
    } else if (e.type === 'text' || e.type === 'north') {
      out.push({ pt: e.p, kind: 'vertex', i: 0 });
    } else if (e.type === 'dimlin') {
      var dir = G.norm(G.sub(e.p2, e.p1)), n = G.perp(dir);
      out.push({ pt: e.p1, kind: 'vertex', i: 0 }, { pt: e.p2, kind: 'vertex', i: 1 });
      out.push({ pt: G.add(G.lerp(e.p1, e.p2, 0.5), G.mul(n, e.off)), kind: 'offset', i: 2 });
    } else if (e.type === 'dimang') {
      out.push({ pt: e.v, kind: 'vertex', i: 0 }, { pt: e.p1, kind: 'vertex', i: 1 }, { pt: e.p2, kind: 'vertex', i: 2 });
    }
    return out;
  }

  /** move one handle; returns true when the entity changed */
  function setHandle(doc, e, h, pt) {
    if (!e) return false;
    if (e.type === 'line') {
      if (h.kind !== 'vertex') return false;
      if (h.i === 0) e.p1 = G.clone(pt); else e.p2 = G.clone(pt);
      return true;
    }
    if (e.type === 'polyline') {
      if (h.kind === 'vertex') { e.pts[h.i] = G.clone(pt); return true; }
      if (h.kind === 'mid') { e.pts.splice(h.i + 1, 0, G.clone(pt)); return true; }
      return false;
    }
    if (e.type === 'circle') {
      if (h.kind === 'vertex') { e.c = G.clone(pt); return true; }
      if (h.kind === 'radius') { e.r = Math.max(0.02, G.dist(e.c, pt)); return true; }
      return false;
    }
    if (e.type === 'arc') {
      if (h.kind === 'vertex') { e.c = G.clone(pt); return true; }
      if (h.kind === 'radius') { e.r = Math.max(0.02, G.dist(e.c, pt)); return true; }
      return false;
    }
    if (e.type === 'text' || e.type === 'north') {
      e.p = G.clone(pt); return true;
    }
    if (e.type === 'dimlin') {
      if (h.kind === 'vertex') { if (h.i === 0) e.p1 = G.clone(pt); else e.p2 = G.clone(pt); return true; }
      if (h.kind === 'offset') {
        var dir2 = G.norm(G.sub(e.p2, e.p1)), n2 = G.perp(dir2);
        e.off = G.dot(G.sub(pt, e.p1), n2);
        return true;
      }
      return false;
    }
    if (e.type === 'dimang') {
      if (h.i === 0) e.v = G.clone(pt); else if (h.i === 1) e.p1 = G.clone(pt); else e.p2 = G.clone(pt);
      return true;
    }
    return false;
  }

  function deleteVertex(doc, e, i) {
    if (!e || e.type !== 'polyline') return false;
    if (e.pts.length <= (e.role === 'plot' ? 3 : 2)) return false;
    e.pts.splice(i, 1);
    return true;
  }

  /** set a side's length and bearing (degrees from north); keeps the first vertex fixed */
  function setSide(doc, e, index, cfg) {
    if (!e) return false;
    var a, b;
    if (e.type === 'line') { a = e.p1; b = e.p2; }
    else if (e.type === 'polyline') {
      var segs = polySegments(e);
      var s = segs[index];
      if (!s) return false;
      a = s.a; b = s.b;
    } else return false;
    var v = G.sub(b, a);
    var length = typeof cfg.length === 'number' && cfg.length > 0 ? cfg.length : G.len(v);
    var brg = typeof cfg.bearing === 'number' ? cfg.bearing : G.bearing(v, effectiveNorth(doc));
    var delta = G.fromBearing(length, brg, effectiveNorth(doc));
    var np = G.add(a, delta);
    if (e.type === 'line') e.p2 = np;
    else {
      var segs2 = polySegments(e);
      var i2 = segs2[index];
      // which endpoint of the segment is the "second" vertex in the ring?
      var n = e.pts.length;
      var target = (i2.i + 1) % n;
      e.pts[target] = np;
    }
    return true;
  }

  /** the side (segment) nearest a point, for selecting a side of a plot */
  function sideAt(doc, e, pt, tolM) {
    if (!e) return null;
    if (e.type === 'line') return { index: 0, dist: G.distPointSeg(pt, e.p1, e.p2) };
    if (e.type !== 'polyline') return null;
    var segs = polySegments(e), best = null;
    segs.forEach(function (s) {
      var d = G.distPointSeg(pt, s.a, s.b);
      if (!best || d < best.dist) best = { index: s.i, dist: d, a: s.a, b: s.b };
    });
    if (best && tolM && best.dist > tolM) return null;
    return best;
  }

  /* ---------- undo history ---------- */
  function History(limit) {
    this.limit = limit || 80;
    this.stack = [];
    this.at = -1;
  }
  History.prototype.push = function (doc) {
    var snap = JSON.stringify(doc);
    if (this.at >= 0 && this.stack[this.at] === snap) return;
    this.stack = this.stack.slice(0, this.at + 1);
    this.stack.push(snap);
    if (this.stack.length > this.limit) this.stack.shift();
    this.at = this.stack.length - 1;
  };
  History.prototype.undo = function () {
    if (this.at <= 0) return null;
    this.at--;
    return JSON.parse(this.stack[this.at]);
  };
  History.prototype.redo = function () {
    if (this.at >= this.stack.length - 1) return null;
    this.at++;
    return JSON.parse(this.stack[this.at]);
  };
  History.prototype.canUndo = function () { return this.at > 0; };
  History.prototype.canRedo = function () { return this.at < this.stack.length - 1; };

  var api = {
    SCHEMA_DRAWING: SCHEMA_DRAWING, SCHEMA_INPUTS: SCHEMA_INPUTS, LAYERS: LAYERS,
    newDoc: newDoc, uid: uid, E: E, plotEntity: plotEntity, northEntity: northEntity,
    effectiveNorth: effectiveNorth, roadEntities: roadEntities, levelEntities: levelEntities,
    polySegments: polySegments, entitySegments: entitySegments,
    derivePlot: derivePlot, deriveRoads: deriveRoads, deriveLevels: deriveLevels,
    deriveEntities: deriveEntities, projectInputs: projectInputs, History: History, f: f,
    hatchPts: hatchPts, handles: handles, buildingEntities: buildingEntities, deriveBuildings: deriveBuildings, setHandle: setHandle, deleteVertex: deleteVertex,
    setSide: setSide, sideAt: sideAt
  };
  global.Model = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
