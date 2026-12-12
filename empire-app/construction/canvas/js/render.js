/* render.js — canvas renderer. World is metres with y up; screen is pixels
   with y down. Everything visual lives here, no tool logic. */
(function (global) {
  'use strict';
  var G = global.Geom, M = global.Model;

  var R = {
    canvas: null, ctx: null, dpr: 1,
    view: { s: 20, ox: 0, oy: 0 },   // screen = (x*s + ox, -y*s + oy)
    theme: {
      paper: '#ffffff', gridMinor: '#eef1ec', gridMajor: '#dde2db', axis: '#c9d1c7',
      ink: '#1f2937', dim: '#a01a1a', plot: '#0f6b3a', plotFill: 'rgba(15,107,58,0.07)',
      road: '#6b7280', roadFill: 'rgba(107,114,128,0.16)', hatch: '#9aa4ae',
      snap: '#0f6b3a', preview: '#1f6feb', select: '#0b6bcb', text: '#1f4d3a'
    }
  };

  R.init = function (canvas) {
    R.canvas = canvas;
    R.ctx = canvas.getContext('2d');
    R.resize();
    if (global.ResizeObserver) new ResizeObserver(function () { R.resize(); }).observe(canvas.parentElement || canvas);
    else global.addEventListener('resize', function () { R.resize(); });
  };

  R.resize = function () {
    var c = R.canvas;
    if (!c) return;
    var r = c.getBoundingClientRect();
    var prev = R.size;
    R.dpr = global.devicePixelRatio || 1;
    c.width = Math.max(1, Math.round(r.width * R.dpr));
    c.height = Math.max(1, Math.round(r.height * R.dpr));
    R.size = { w: r.width, h: r.height };
    // keep the world point that was at the centre of the viewport there
    if (prev && prev.w && prev.h) {
      R.view.ox += (R.size.w - prev.w) / 2;
      R.view.oy += (R.size.h - prev.h) / 2;
    }
  };

  R.w2s = function (p) { return { x: p.x * R.view.s + R.view.ox, y: -p.y * R.view.s + R.view.oy }; };
  R.s2w = function (p) { return { x: (p.x - R.view.ox) / R.view.s, y: -(p.y - R.view.oy) / R.view.s }; };
  R.px = function (metres) { return metres * R.view.s; };

  R.fit = function (pts, pad) {
    pad = pad == null ? 48 : pad;
    if (!pts || !pts.length) return;
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    pts.forEach(function (p) {
      minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
      minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
    });
    var w = Math.max(0.5, maxX - minX), h = Math.max(0.5, maxY - minY);
    var s = Math.min((R.size.w - pad * 2) / w, (R.size.h - pad * 2) / h);
    s = Math.max(0.05, Math.min(4000, s));
    R.view.s = s;
    R.view.ox = R.size.w / 2 - ((minX + maxX) / 2) * s;
    R.view.oy = R.size.h / 2 + ((minY + maxY) / 2) * s;
  };

  R.zoomAt = function (screenPt, factor) {
    var before = R.s2w(screenPt);
    R.view.s = Math.max(0.05, Math.min(4000, R.view.s * factor));
    var after = R.s2w(screenPt);
    R.view.ox += (after.x - before.x) * R.view.s * -1 * -1;
    R.view.oy += (after.y - before.y) * R.view.s;
    // recompute cleanly to avoid drift
    R.view.ox = screenPt.x - before.x * R.view.s;
    R.view.oy = screenPt.y + before.y * R.view.s;
  };

  R.panBy = function (dx, dy) { R.view.ox += dx; R.view.oy += dy; };

  function gridStep() {
    var target = 26 / R.view.s; // metres for ~26px
    var steps = [0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 500];
    for (var i = 0; i < steps.length; i++) if (steps[i] >= target) return steps[i];
    return 1000;
  }

  R.drawGrid = function () {
    var ctx = R.ctx, sz = R.size, step = gridStep(), major = step * 5;
    ctx.save();
    ctx.lineWidth = 1;
    var w0 = R.s2w({ x: 0, y: sz.h }), w1 = R.s2w({ x: sz.w, y: 0 });
    // minor
    ctx.strokeStyle = R.theme.gridMinor;
    ctx.beginPath();
    for (var x = Math.ceil(w0.x / step) * step; x <= w1.x; x += step) {
      var sx = Math.round(R.w2s({ x: x, y: 0 }).x) + 0.5;
      ctx.moveTo(sx, 0); ctx.lineTo(sx, sz.h);
    }
    for (var y = Math.ceil(w0.y / step) * step; y <= w1.y; y += step) {
      var sy = Math.round(R.w2s({ x: 0, y: y }).y) + 0.5;
      ctx.moveTo(0, sy); ctx.lineTo(sz.w, sy);
    }
    ctx.stroke();
    // major
    ctx.strokeStyle = R.theme.gridMajor;
    ctx.beginPath();
    for (var x2 = Math.ceil(w0.x / major) * major; x2 <= w1.x; x2 += major) {
      var sx2 = Math.round(R.w2s({ x: x2, y: 0 }).x) + 0.5;
      ctx.moveTo(sx2, 0); ctx.lineTo(sx2, sz.h);
    }
    for (var y2 = Math.ceil(w0.y / major) * major; y2 <= w1.y; y2 += major) {
      var sy2 = Math.round(R.w2s({ x: 0, y: y2 }).y) + 0.5;
      ctx.moveTo(0, sy2); ctx.lineTo(sz.w, sy2);
    }
    ctx.stroke();
    // origin cross
    var o = R.w2s({ x: 0, y: 0 });
    ctx.strokeStyle = R.theme.axis; ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(o.x - 9, o.y); ctx.lineTo(o.x + 9, o.y);
    ctx.moveTo(o.x, o.y - 9); ctx.lineTo(o.x, o.y + 9);
    ctx.stroke();
    ctx.restore();
  };

  function layerOf(e) { return M.LAYERS[e.layer] || M.LAYERS.lines; }

  R.drawEntity = function (e, opts) {
    var ctx = R.ctx, T = R.theme;
    opts = opts || {};
    var col = opts.color || (e.type === 'polyline' && e.role === 'plot' ? T.plot :
      (e.type === 'polyline' && e.role === 'road' ? T.road :
        (e.type === 'dimlin' || e.type === 'dimang' ? T.dim :
          (e.type === 'text' || e.type === 'north' ? T.text :
            (e.type === 'hatch' ? T.hatch : T.ink)))));
    var lw = (layerOf(e).width || 1.3) * (opts.bold ? 1.7 : 1);
    ctx.save();
    ctx.strokeStyle = col; ctx.fillStyle = col;
    ctx.lineWidth = lw;
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';

    if (e.type === 'line') {
      var a = R.w2s(e.p1), b = R.w2s(e.p2);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    } else if (e.type === 'polyline') {
      var pts = e.pts.map(R.w2s);
      if (e.role === 'road' && typeof e.width === 'number' && e.width > 0) {
        var off = G.offsetPolyline(e.pts, false, e.width / 2);
        var off2 = G.offsetPolyline(e.pts, false, -e.width / 2);
        ctx.save(); ctx.beginPath();
        off.forEach(function (p, i) { var s = R.w2s(p); i ? ctx.lineTo(s.x, s.y) : ctx.moveTo(s.x, s.y); });
        for (var i2 = off2.length - 1; i2 >= 0; i2--) { var s2 = R.w2s(off2[i2]); ctx.lineTo(s2.x, s2.y); }
        ctx.closePath(); ctx.fillStyle = T.roadFill; ctx.fill(); ctx.restore();
      }
      if (e.role === 'plot' && e.closed) {
        ctx.beginPath();
        pts.forEach(function (p, i) { i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); });
        ctx.closePath(); ctx.fillStyle = T.plotFill; ctx.fill();
      }
      ctx.beginPath();
      pts.forEach(function (p, i) { i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); });
      if (e.closed) ctx.closePath();
      ctx.stroke();
      if (e.closed && e.role === 'plot') {
        // vertex markers
        ctx.fillStyle = T.plot;
        pts.forEach(function (p) { ctx.beginPath(); ctx.arc(p.x, p.y, 3.2, 0, Math.PI * 2); ctx.fill(); });
      }
    } else if (e.type === 'circle') {
      var c = R.w2s(e.c);
      ctx.beginPath(); ctx.arc(c.x, c.y, Math.abs(R.px(e.r)), 0, Math.PI * 2); ctx.stroke();
    } else if (e.type === 'arc') {
      var ca = R.w2s(e.c), rr = Math.abs(R.px(e.r));
      ctx.beginPath();
      // world CCW a0->a1 is screen CW; canvas y is flipped so use -a
      ctx.arc(ca.x, ca.y, rr, -e.a0, -e.a1, true);
      ctx.stroke();
    } else if (e.type === 'text') {
      R.drawText(e, opts);
    } else if (e.type === 'dimlin') {
      R.drawDimLin(e, col, lw);
    } else if (e.type === 'dimang') {
      R.drawDimAng(e, col, lw);
    } else if (e.type === 'hatch') {
      ctx.lineWidth = 0.9; ctx.strokeStyle = T.hatch;
      var hp = (opts.doc && M.hatchPts) ? M.hatchPts(opts.doc, e) : e.pts;
      var segs = G.hatchSegments(hp, e.pattern.angle, e.pattern.spacing);
      ctx.beginPath();
      segs.forEach(function (s) {
        var p1 = R.w2s(s[0]), p2 = R.w2s(s[1]);
        ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y);
      });
      ctx.stroke();
    } else if (e.type === 'north') {
      R.drawNorth(e, col, lw);
    }
    if (opts.selected) {
      ctx.strokeStyle = T.select; ctx.lineWidth = 1;
      ctx.setLineDash([5, 4]);
      var bb = R.bbox(e);
      if (bb) { ctx.strokeRect(bb.x - 4, bb.y - 4, bb.w + 8, bb.h + 8); }
      ctx.setLineDash([]);
    }
    ctx.restore();
  };

  R.drawText = function (e, opts) {
    var ctx = R.ctx, T = R.theme;
    var s = R.w2s(e.p);
    var size = Math.max(9, Math.min(64, R.px(e.height)));
    ctx.save();
    ctx.translate(s.x, s.y);
    if (e.rot) ctx.rotate(-e.rot);
    ctx.font = (e.kind === 'level' ? '600 ' : '') + size + 'px "Segoe UI",system-ui,sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = opts && opts.color ? opts.color : T.text;
    ctx.direction = 'ltr';
    if (e.kind === 'level') {
      // level marker: small triangle under the text
      ctx.beginPath();
      ctx.moveTo(0, size * 0.62); ctx.lineTo(-size * 0.34, size * 0.62 + size * 0.5); ctx.lineTo(size * 0.34, size * 0.62 + size * 0.5);
      ctx.closePath(); ctx.fill();
    }
    ctx.fillText(e.text, 0, 0);
    ctx.restore();
  };

  function arrowHead(ctx, p, dir, size) {
    var n = G.perp(dir);
    ctx.beginPath();
    ctx.moveTo(p.x, p.y);
    ctx.lineTo(p.x - dir.x * size + n.x * size * 0.36, p.y - dir.y * size + n.y * size * 0.36);
    ctx.lineTo(p.x - dir.x * size - n.x * size * 0.36, p.y - dir.y * size - n.y * size * 0.36);
    ctx.closePath(); ctx.fill();
  }

  R.drawDimLin = function (e, col, lw) {
    var ctx = R.ctx;
    var dir = G.norm(G.sub(e.p2, e.p1)), n = G.perp(dir);
    var q1 = G.add(e.p1, G.mul(n, e.off)), q2 = G.add(e.p2, G.mul(n, e.off));
    var s1 = R.w2s(e.p1), s2 = R.w2s(e.p2), t1 = R.w2s(q1), t2 = R.w2s(q2);
    ctx.save();
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = lw * 0.9;
    ctx.beginPath();
    ctx.moveTo(s1.x, s1.y); ctx.lineTo(t1.x + (t1.x - s1.x) * 0.08, t1.y + (t1.y - s1.y) * 0.08);
    ctx.moveTo(s2.x, s2.y); ctx.lineTo(t2.x + (t2.x - s2.x) * 0.08, t2.y + (t2.y - s2.y) * 0.08);
    ctx.moveTo(t1.x, t1.y); ctx.lineTo(t2.x, t2.y);
    ctx.stroke();
    var sdir = G.norm(G.sub(t2, t1));
    arrowHead(ctx, t1, G.mul(sdir, -1), 9);
    arrowHead(ctx, t2, sdir, 9);
    var mid = { x: (t1.x + t2.x) / 2, y: (t1.y + t2.y) / 2 };
    var val = G.dist(e.p1, e.p2);
    var label = (val >= 10 ? val.toFixed(2) : val.toFixed(3)).replace(/0+$/, '').replace(/\.$/, '') + ' m';
    var ang = Math.atan2(sdir.y, sdir.x);
    if (ang > Math.PI / 2 || ang < -Math.PI / 2) ang += Math.PI;
    ctx.translate(mid.x, mid.y);
    ctx.rotate(ang);
    ctx.font = '600 12px "Segoe UI",system-ui,sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
    ctx.direction = 'ltr';
    var w = ctx.measureText(label).width + 8;
    ctx.save();
    ctx.fillStyle = 'rgba(255,255,255,0.9)';
    ctx.fillRect(-w / 2, -16, w, 14);
    ctx.restore();
    ctx.fillStyle = col;
    ctx.fillText(label, 0, -3);
    ctx.restore();
  };

  R.drawDimAng = function (e, col, lw) {
    var ctx = R.ctx;
    var v = R.w2s(e.v);
    var a1 = Math.atan2(R.w2s(e.p1).y - v.y, R.w2s(e.p1).x - v.x);
    var a2 = Math.atan2(R.w2s(e.p2).y - v.y, R.w2s(e.p2).x - v.x);
    var r = Math.abs(R.px(e.r));
    var diff = a2 - a1;
    while (diff <= -Math.PI) diff += Math.PI * 2;
    while (diff > Math.PI) diff -= Math.PI * 2;
    ctx.save();
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = lw * 0.9;
    ctx.beginPath(); ctx.arc(v.x, v.y, r, a1, a1 + diff, diff < 0); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(v.x, v.y); ctx.lineTo(v.x + Math.cos(a1) * r * 1.1, v.y + Math.sin(a1) * r * 1.1); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(v.x, v.y); ctx.lineTo(v.x + Math.cos(a2) * r * 1.1, v.y + Math.sin(a2) * r * 1.1); ctx.stroke();
    var ang = Math.abs(G.deg(diff));
    var lx = v.x + Math.cos(a1 + diff / 2) * (r + 14);
    var ly = v.y + Math.sin(a1 + diff / 2) * (r + 14);
    ctx.font = '600 12px "Segoe UI",system-ui,sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.direction = 'ltr';
    var label = ang.toFixed(1) + '°';
    var w = ctx.measureText(label).width + 8;
    ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.fillRect(lx - w / 2, ly - 8, w, 16);
    ctx.fillStyle = col; ctx.fillText(label, lx, ly);
    ctx.restore();
  };

  R.drawNorth = function (e, col, lw) {
    var ctx = R.ctx, p = R.w2s(e.p), r = Math.abs(R.px(e.size));
    ctx.save();
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = lw;
    ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.stroke();
    ctx.translate(p.x, p.y);
    ctx.rotate(-e.angle * Math.PI / 180);
    ctx.beginPath();
    ctx.moveTo(0, -r * 0.82);
    ctx.lineTo(r * 0.28, r * 0.42);
    ctx.lineTo(0, r * 0.2);
    ctx.lineTo(-r * 0.28, r * 0.42);
    ctx.closePath(); ctx.fill();
    ctx.restore();
    ctx.save();
    ctx.fillStyle = col; ctx.font = '700 ' + Math.max(10, r * 0.5) + 'px "Segoe UI",system-ui,sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.direction = 'ltr';
    ctx.fillText('N', p.x + Math.sin(e.angle * Math.PI / 180) * r * 1.25,
      p.y - Math.cos(e.angle * Math.PI / 180) * r * 1.25);
    ctx.restore();
  };

  R.bbox = function (e) {
    var pts = [];
    if (e.type === 'line') pts = [e.p1, e.p2];
    else if (e.type === 'polyline' || e.type === 'hatch') pts = e.pts;
    else if (e.type === 'circle' || e.type === 'arc') {
      var c = R.w2s(e.c), r = Math.abs(R.px(e.r));
      return { x: c.x - r, y: c.y - r, w: r * 2, h: r * 2 };
    } else if (e.type === 'text' || e.type === 'north') {
      var s = R.w2s(e.p), k = Math.max(10, R.px(e.height || 1));
      return { x: s.x - k * 2, y: s.y - k, w: k * 4, h: k * 2 };
    } else if (e.type === 'dimlin') return null;
    if (!pts.length) return null;
    var sp = pts.map(R.w2s);
    var minX = Math.min.apply(null, sp.map(function (p) { return p.x; }));
    var maxX = Math.max.apply(null, sp.map(function (p) { return p.x; }));
    var minY = Math.min.apply(null, sp.map(function (p) { return p.y; }));
    var maxY = Math.max.apply(null, sp.map(function (p) { return p.y; }));
    return { x: minX, y: minY, w: maxX - minX, h: maxY - minY };
  };

  /** main draw */
  /* 2.7.0: طبقات الصور تحت الرسم — الصورة مرجع للمعايرة، مش مصدر أرقام. */
  R.imgCache = {};
  R.lastState = null;
  R.imageFor = function (im) {
    var c = R.imgCache[im.id];
    if (c && c.src === im.src) return c.el;
    var el = new global.Image();
    el.onload = function () { if (R.lastState) R.render(R.lastState); };
    el.src = im.src;
    R.imgCache[im.id] = { src: im.src, el: el };
    return el;
  };
  R.drawImages = function (state) {
    var ims = (state.doc && state.doc.images) || [];
    if (!ims.length) return;
    var ctx = R.ctx;
    ims.forEach(function (im) {
      if (im.visible === false) return;
      var el = R.imageFor(im);
      if (!el.complete || !el.naturalWidth) return;
      var tl = R.w2s({ x: im.x, y: im.y + im.h });
      var w = im.w * R.view.s, h = im.h * R.view.s;
      ctx.save();
      ctx.globalAlpha = (im.opacity == null ? 0.55 : im.opacity);
      if (im.rot) {
        var cx = tl.x + w / 2, cy = tl.y + h / 2;
        ctx.translate(cx, cy); ctx.rotate(-im.rot); ctx.translate(-cx, -cy);
      }
      try { ctx.drawImage(el, tl.x, tl.y, w, h); } catch (e) { }
      ctx.restore();
    });
  };

  R.render = function (state) {
    R.lastState = state;
    var ctx = R.ctx, sz = R.size, T = R.theme;
    ctx.setTransform(R.dpr, 0, 0, R.dpr, 0, 0);
    ctx.clearRect(0, 0, sz.w, sz.h);
    ctx.fillStyle = T.paper; ctx.fillRect(0, 0, sz.w, sz.h);
    if (state.showGrid !== false) R.drawGrid();
    R.drawImages(state);

    var hidden = state.hiddenLayers || [];
    state.doc.entities.forEach(function (e) {
      if (state.hidden && state.hidden.indexOf(e.id) >= 0) return;
      if (e.layer && hidden.indexOf(e.layer) >= 0) return;
      R.drawEntity(e, { selected: state.selectedId === e.id, doc: state.doc });
    });

    if (state.selectedSide) {
      var se = state.doc.entities.filter(function (x) { return x.id === state.selectedSide.entityId; })[0];
      if (se) {
        var sgs = (se.type === 'line') ? [{ a: se.p1, b: se.p2 }] : M.polySegments(se).filter(function (x) { return x.i === state.selectedSide.index; });
        ctx.save();
        ctx.strokeStyle = T.select; ctx.lineWidth = 3; ctx.globalAlpha = 0.55;
        sgs.forEach(function (g) {
          var a = R.w2s(g.a), b = R.w2s(g.b);
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        });
        ctx.restore();
      }
    }

    (state.handles || []).forEach(function (h) {
      var p = R.w2s(h.pt);
      ctx.save();
      if (h.kind === 'mid') {
        ctx.fillStyle = 'rgba(255,255,255,0.95)'; ctx.strokeStyle = 'rgba(11,107,203,0.75)'; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(p.x, p.y, 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = 'rgba(11,107,203,0.9)';
        ctx.fillRect(p.x - 3, p.y - 0.6, 6, 1.2); ctx.fillRect(p.x - 0.6, p.y - 3, 1.2, 6);
      } else {
        ctx.fillStyle = '#fff'; ctx.strokeStyle = T.select; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.rect(p.x - 5, p.y - 5, 10, 10); ctx.fill(); ctx.stroke();
        ctx.fillStyle = T.select;
        ctx.beginPath(); ctx.rect(p.x - 2, p.y - 2, 4, 4); ctx.fill();
      }
      ctx.restore();
    });

    (state.preview || []).forEach(function (e) { R.drawEntity(e, { color: T.preview, bold: true }); });

    // rubber band from last anchor to cursor
    if (state.rubber && state.rubber.from && state.rubber.to) {
      var a = R.w2s(state.rubber.from), b = R.w2s(state.rubber.to);
      ctx.save();
      ctx.strokeStyle = 'rgba(31,111,235,0.85)'; ctx.setLineDash([6, 4]); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      // live length + bearing
      var d = G.dist(state.rubber.from, state.rubber.to);
      if (d > 0.001) {
        var brg = G.bearing(G.sub(state.rubber.to, state.rubber.from), M.effectiveNorth(state.doc));
        var label = d.toFixed(2) + ' m · ' + brg.toFixed(1) + '°';
        ctx.setLineDash([]);
        ctx.font = '600 12px "Segoe UI",system-ui,sans-serif';
        ctx.direction = 'ltr';
        var mid = { x: (a.x + b.x) / 2 + 10, y: (a.y + b.y) / 2 - 10 };
        var w = ctx.measureText(label).width + 10;
        ctx.fillStyle = 'rgba(255,255,255,0.94)'; ctx.fillRect(mid.x, mid.y - 13, w, 17);
        ctx.strokeStyle = 'rgba(31,111,235,0.4)'; ctx.strokeRect(mid.x, mid.y - 13, w, 17);
        ctx.fillStyle = '#1f4d3a'; ctx.fillText(label, mid.x + 5, mid.y);
      }
      ctx.restore();
    }

    if (state.snap && state.snap.screen) {
      var sp = state.snap.screen;
      ctx.save();
      ctx.strokeStyle = T.snap; ctx.fillStyle = 'rgba(15,107,58,0.12)'; ctx.lineWidth = 1.6;
      var k = state.snap.kind === 'mid' ? 5 : 6;
      if (state.snap.kind === 'end') { ctx.beginPath(); ctx.rect(sp.x - k, sp.y - k, k * 2, k * 2); }
      else if (state.snap.kind === 'mid') { ctx.beginPath(); ctx.moveTo(sp.x, sp.y - k); ctx.lineTo(sp.x + k, sp.y + k); ctx.lineTo(sp.x - k, sp.y + k); ctx.closePath(); }
      else { ctx.beginPath(); ctx.arc(sp.x, sp.y, k, 0, Math.PI * 2); }
      ctx.fill(); ctx.stroke();
      ctx.restore();
    }
  };

  R.hitTest = function (doc, worldPt, tolPx) {
    var tol = (tolPx || 9) / R.view.s;
    var best = null, bestD = Infinity;
    doc.entities.forEach(function (e) {
      var d = Infinity;
      if (e.type === 'line') d = G.distPointSeg(worldPt, e.p1, e.p2);
      else if (e.type === 'polyline' || e.type === 'hatch') {
        var pts = e.pts, n = pts.length, closed = e.closed || e.type === 'hatch';
        for (var i = 0; i < (closed ? n : n - 1); i++) {
          d = Math.min(d, G.distPointSeg(worldPt, pts[i], pts[(i + 1) % n]));
        }
        if (d > tol && e.type === 'hatch' && G.pointInPolygon(worldPt, e.pts)) d = tol * 0.9;
      } else if (e.type === 'circle') d = Math.abs(G.dist(worldPt, e.c) - e.r);
      else if (e.type === 'arc') {
        var a = G.angleOf(G.sub(worldPt, e.c));
        if (G.angInArc(a, e.a0, e.a1)) d = Math.abs(G.dist(worldPt, e.c) - e.r);
      } else if (e.type === 'text' || e.type === 'north') {
        d = G.dist(worldPt, e.p);
        if (d < Math.max(tol, (e.height || 1))) d = Math.min(d, tol * 0.5);
      } else if (e.type === 'dimlin') {
        var dir = G.norm(G.sub(e.p2, e.p1)), n2 = G.perp(dir);
        var q1 = G.add(e.p1, G.mul(n2, e.off)), q2 = G.add(e.p2, G.mul(n2, e.off));
        d = Math.min(G.distPointSeg(worldPt, q1, q2), G.distPointSeg(worldPt, e.p1, e.p2));
      }
      if (d < bestD && d <= Math.max(tol, 0.02)) { bestD = d; best = e; }
    });
    return best;
  };

  global.Renderer = R;
})(typeof window !== 'undefined' ? window : globalThis);
