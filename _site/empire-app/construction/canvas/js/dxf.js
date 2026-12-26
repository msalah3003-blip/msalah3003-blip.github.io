/* dxf.js — reads an ASCII DXF into canvas entities, and reports exactly what
   was read and what was not. No guessing: anything the reader does not
   understand is listed as unread with the reason. */
(function (global) {
  'use strict';
  var G = global.Geom;

  // $INSUNITS code -> metres per unit
  var UNITS = {
    1: { name: 'بوصة', m: 0.0254 }, 2: { name: 'قدم', m: 0.3048 },
    4: { name: 'مم', m: 0.001 }, 5: { name: 'سم', m: 0.01 },
    6: { name: 'متر', m: 1 }, 7: { name: 'كم', m: 1000 }
  };

  function tagStream(text) {
    var lines = text.split(/\r\n|\r|\n/);
    var out = [];
    for (var i = 0; i + 1 < lines.length; i += 2) {
      var code = parseInt(lines[i].trim(), 10);
      if (isNaN(code)) continue;
      out.push({ code: code, value: lines[i + 1] });
    }
    return out;
  }

  function num(tags, code, fallback) {
    for (var i = 0; i < tags.length; i++) if (tags[i].code === code) return parseFloat(tags[i].value);
    return fallback;
  }
  function str(tags, code) {
    for (var i = 0; i < tags.length; i++) if (tags[i].code === code) return tags[i].value;
    return null;
  }

  /** layer name -> canvas layer */
  function layerFor(name) {
    var n = (name || '').toLowerCase();
    if (/plot|boundary|site|أرض|حدود/.test(n)) return 'plot';
    if (/road|street|طريق|شارع/.test(n)) return 'roads';
    if (/bldg|building|مبنى|مبانى/.test(n)) return 'bldg';
    if (/dim|بعد|أبعاد/.test(n)) return 'dims';
    if (/text|note|نص|منسوب/.test(n)) return 'text';
    if (/hatch|تظليل/.test(n)) return 'hatch';
    return 'lines';
  }

  function parse(text) {
    var result = {
      ok: false, entities: [], report: [], warnings: [], units: null, bounds: null,
      counts: {}, file_kind: 'ascii'
    };
    if (/^AutoCAD Binary DXF/.test(text.slice(0, 40))) {
      result.warnings.push('الملف DXF ثنائي (Binary) — لازم تتحول لـASCII من أوتوكاد (Save As → DXF → ASCII).');
      return result;
    }
    var tags = tagStream(text);
    if (!tags.length) { result.warnings.push('الملف فاضي أو مش DXF.'); return result; }
    if (!tags.some(function (t) { return t.code === 0 && t.value.trim() === 'SECTION'; })) {
      result.warnings.push('مفيش SECTION في الملف — ده مش DXF صالح.');
      return result;
    }

    // header: units
    var insunits = null;
    for (var i = 0; i < tags.length - 1; i++) {
      if (tags[i].code === 9 && tags[i].value.trim() === '$INSUNITS') {
        for (var j = i + 1; j < Math.min(i + 4, tags.length); j++) {
          if (tags[j].code === 70) { insunits = parseInt(tags[j].value, 10); break; }
        }
      }
    }
    var unit = UNITS[insunits];
    if (!unit) {
      unit = { name: 'غير معلن', m: 1 };
      result.warnings.push('الملف مش بيعلن الوحدة ($INSUNITS = ' + (insunits == null ? 'مفيش' : insunits) +
        ') — افترضنا المتر. راجع المقاسات، ولو غلط اكتب الوحدة قبل القراءة.');
    }
    result.units = { code: insunits, name: unit.name, metres_per_unit: unit.m, assumed: !UNITS[insunits] };
    var k = unit.m;

    // layers table (names only, for the report)
    var layerNames = {};
    for (var t = 0; t < tags.length; t++) {
      if (tags[t].code === 0 && tags[t].value.trim() === 'LAYER') {
        var nm = null;
        for (var u = t + 1; u < Math.min(t + 12, tags.length); u++) {
          if (tags[u].code === 0) break;
          if (tags[u].code === 2) { nm = tags[u].value.trim(); break; }
        }
        if (nm) layerNames[nm] = true;
      }
    }

    // entities section
    var start = -1, end = -1;
    for (var s = 0; s < tags.length - 1; s++) {
      if (tags[s].code === 0 && tags[s].value.trim() === 'SECTION' &&
          tags[s + 1].code === 2 && tags[s + 1].value.trim() === 'ENTITIES') { start = s + 2; break; }
    }
    if (start < 0) { result.warnings.push('مفيش قسم ENTITIES — الملف مفهوش عناصر.'); return result; }
    for (var e2 = start; e2 < tags.length; e2++) {
      if (tags[e2].code === 0 && tags[e2].value.trim() === 'ENDSEC') { end = e2; break; }
    }
    if (end < 0) end = tags.length;

    // group tags into entities
    var chunks = [], cur = null;
    for (var c = start; c < end; c++) {
      var tg = tags[c];
      if (tg.code === 0) {
        if (cur) chunks.push(cur);
        cur = { type: tg.value.trim().toUpperCase(), tags: [] };
      } else if (cur) cur.tags.push(tg);
    }
    if (cur) chunks.push(cur);

    var seen = {};
    function note(type, status, count, msg) {
      seen[type] = seen[type] || { type: type, status: status, count: 0, note: msg || '' };
      seen[type].count += count;
    }

    var pendingPoly = null;
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    function grow(p) {
      minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
      minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
    }

    chunks.forEach(function (ch) {
      var layerName = str(ch.tags, 8) || '0';
      var layer = layerFor(layerName);
      var p;
      switch (ch.type) {
        case 'LINE':
          p = [{ x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k },
               { x: num(ch.tags, 11, 0) * k, y: num(ch.tags, 21, 0) * k }];
          p.forEach(grow);
          result.entities.push({ type: 'line', layer: layer, p1: p[0], p2: p[1], src_layer: layerName });
          note('LINE', 'read', 1);
          break;
        case 'LWPOLYLINE': {
          var xs = [], ys = [];
          ch.tags.forEach(function (tg) {
            if (tg.code === 10) xs.push(parseFloat(tg.value) * k);
            if (tg.code === 20) ys.push(parseFloat(tg.value) * k);
          });
          var pts = xs.map(function (x, i) { return { x: x, y: ys[i] || 0 }; });
          var flags = num(ch.tags, 70, 0) || 0;
          pts.forEach(grow);
          if (pts.length >= 2) {
            result.entities.push({ type: 'polyline', layer: layer, pts: pts, closed: !!(flags & 1), src_layer: layerName });
            note('LWPOLYLINE', 'read', 1);
          } else note('LWPOLYLINE', 'unread', 1, 'أقل من نقطتين');
          break;
        }
        case 'POLYLINE':
          pendingPoly = { layer: layer, layerName: layerName, pts: [], closed: !!(num(ch.tags, 70, 0) & 1) };
          note('POLYLINE', 'read', 0);
          break;
        case 'VERTEX':
          if (pendingPoly) {
            pendingPoly.pts.push({ x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k });
          }
          break;
        case 'SEQEND':
          if (pendingPoly) {
            pendingPoly.pts.forEach(grow);
            if (pendingPoly.pts.length >= 2) {
              result.entities.push({
                type: 'polyline', layer: pendingPoly.layer, pts: pendingPoly.pts,
                closed: pendingPoly.closed, src_layer: pendingPoly.layerName
              });
              note('POLYLINE', 'read', 1);
            } else note('POLYLINE', 'unread', 1, 'أقل من نقطتين');
            pendingPoly = null;
          }
          break;
        case 'CIRCLE': {
          var cc = { x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k };
          var rr = num(ch.tags, 40, 0) * k;
          grow({ x: cc.x - rr, y: cc.y - rr }); grow({ x: cc.x + rr, y: cc.y + rr });
          result.entities.push({ type: 'circle', layer: layer, c: cc, r: rr, src_layer: layerName });
          note('CIRCLE', 'read', 1);
          break;
        }
        case 'ARC': {
          var ac = { x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k };
          var ar = num(ch.tags, 40, 0) * k;
          var a0 = G.rad(num(ch.tags, 50, 0)), a1 = G.rad(num(ch.tags, 51, 0));
          grow({ x: ac.x - ar, y: ac.y - ar }); grow({ x: ac.x + ar, y: ac.y + ar });
          result.entities.push({ type: 'arc', layer: layer, c: ac, r: ar, a0: a0, a1: a1, src_layer: layerName });
          note('ARC', 'read', 1);
          break;
        }
        case 'TEXT': case 'MTEXT': {
          var txt = str(ch.tags, 1) || '';
          if (!txt) {
            var parts = [];
            ch.tags.forEach(function (tg) { if (tg.code === 3) parts.push(tg.value); });
            txt = parts.join('') || '';
          }
          var tp = { x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k };
          grow(tp);
          result.entities.push({
            type: 'text', layer: 'text', p: tp, text: txt,
            height: (num(ch.tags, 40, 2.5) || 2.5) * k, rot: G.rad(num(ch.tags, 50, 0)),
            kind: /^[+-]?\d+(\.\d+)?$/.test(txt.trim()) ? 'level' : 'note',
            elev: /^[+-]?\d+(\.\d+)?$/.test(txt.trim()) ? parseFloat(txt) : null,
            src_layer: layerName
          });
          note(ch.type, 'read', 1);
          break;
        }
        case 'POINT': {
          var pp = { x: num(ch.tags, 10, 0) * k, y: num(ch.tags, 20, 0) * k };
          grow(pp);
          result.entities.push({ type: 'point', layer: layer, p: pp, src_layer: layerName });
          note('POINT', 'read', 1);
          break;
        }
        case 'INSERT':
          note('INSERT', 'unread', 1, 'بلوك (INSERT) — مش بينفك هنا: العناصر جوه البلوك مش موجودة في الملف، محتاج EXPLODE في أوتوكاد');
          break;
        case 'DIMENSION':
          note('DIMENSION', 'partial', 1, 'البُعد اتقرأ كسطر واحد بس: القيمة مش مقروءة من الكتلة');
          break;
        case 'HATCH':
          note('HATCH', 'unread', 1, 'التظليل مش بيتقرأ');
          break;
        case 'SPLINE': case 'ELLIPSE':
          note(ch.type, 'unread', 1, 'النوع ده مش مدعوم — العنصر مش هيتحول');
          break;
        case 'ENDSEC': case 'SECTION': case 'EOF':
          break;
        default:
          if (ch.type !== 'BLOCK' && ch.type !== 'ENDBLK') note(ch.type, 'unread', 1, 'نوع مش معروف');
      }
    });

    result.report = Object.keys(seen).map(function (key) { return seen[key]; });
    result.ok = result.entities.length > 0;
    result.counts = { total: result.entities.length };
    if (isFinite(minX)) result.bounds = { minX: minX, minY: minY, maxX: maxX, maxY: maxY };
    if (Object.keys(layerNames).length) result.layers = Object.keys(layerNames);
    return result;
  }

  /** the biggest closed polyline is offered as the plot boundary candidate */
  function plotCandidate(entities) {
    var best = null, bestArea = 0;
    entities.forEach(function (e) {
      if (e.type === 'polyline' && e.closed && e.pts.length >= 3) {
        var a = Math.abs(G.polygonArea(e.pts));
        if (a > bestArea) { bestArea = a; best = e; }
      }
    });
    return best ? { entity: best, area_m2: bestArea } : null;
  }

  global.Dxf = { parse: parse, plotCandidate: plotCandidate, layerFor: layerFor, UNITS: UNITS };
})(typeof window !== 'undefined' ? window : globalThis);
