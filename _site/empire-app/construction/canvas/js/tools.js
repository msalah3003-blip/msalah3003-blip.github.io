/* tools.js — drawing tools as small state machines.
   Each tool reads points through app.snap() (which applies snapping and
   ortho), commits finished entities through app.commit(), and publishes a
   preview through app.setPreview(). */
(function (global) {
  'use strict';
  var G = global.Geom, M = global.Model;

  var TOOLS = [
    { id: 'select', name: 'تحديد', icon: '⌖', hint: 'اضغط عنصر لتحديده — Delete يمسحه' },
    { id: 'plot', name: 'حدود الأرض', icon: '▱', hint: 'اضغط رؤوس حدود الأرض بالترتيب، واقفل بالضغط على أول رأس' },
    { id: 'road', name: 'طريق', icon: '⛗', hint: 'ارسم محور الطريق — العرض من اللوحة الجانبية' },
    { id: 'bldg', name: 'مبنى', icon: '⬒', hint: 'ارسم حدود المبنى (مسقط أفقي) واقفل على أول رأس' },
    { id: 'line', name: 'خط', icon: '╱', hint: 'اضغط نقطة البداية والنهاية' },
    { id: 'polyline', name: 'متعدد', icon: '⌇', hint: 'اضغط النقاط، واقفل بالضغط على أول نقطة أو «إنهاء»' },
    { id: 'rect', name: 'مستطيل', icon: '▭', hint: 'اضغط زاويتين متقابلتين' },
    { id: 'circle', name: 'دائرة', icon: '○', hint: 'اضغط المركز ثم نصف القطر' },
    { id: 'arc', name: 'قوس', icon: '◜', hint: 'اضغط البداية، النهاية، ثم نقطة على القوس' },
    { id: 'offset', name: 'إزاحة', icon: '⇉', hint: 'اضغط العنصر، ثم اضغط ناحية الإزاحة — المسافة من الشريط' },
    { id: 'trim', name: 'تشذيب', icon: '✂', hint: 'اضغط الجزء اللي عايز تشيله — بيتقص عند تقاطعه مع العناصر' },
    { id: 'dimlin', name: 'بُعد خطي', icon: '↔', hint: 'اضغط النقطتين ثم مكان خط البُعد' },
    { id: 'dimang', name: 'بُعد زاوي', icon: '∠', hint: 'اضغط الرأس ثم الضلعين' },
    { id: 'text', name: 'نص', icon: 'T', hint: 'اضغط مكان النص واكتب' },
    { id: 'level', name: 'منسوب', icon: '▽', hint: 'اضغط المكان واكتب المنسوب بالمتر (+0.00)' },
    { id: 'hatch', name: 'تظليل', icon: '▨', hint: 'اضغط جوه شكل مقفول' },
    { id: 'north', name: 'سهم الشمال', icon: 'N', hint: 'اضغط مكان السهم — الزاوية من الشريط' },
    { id: 'pan', name: 'تحريك', icon: '✋', hint: 'اسحب لتحريك اللوحة' },
    { id: 'erase', name: 'مسح', icon: '⌫', hint: 'اضغط العنصر لمسحه' }
  ];

  function Tools(app) {
    this.app = app;
    this.id = 'select';
    this.state = null;
  }

  Tools.prototype.list = function () { return TOOLS; };
  Tools.prototype.meta = function () { for (var i = 0; i < TOOLS.length; i++) if (TOOLS[i].id === this.id) return TOOLS[i]; return TOOLS[0]; };

  Tools.prototype.set = function (id) {
    this.cancel();
    this.id = id;
    this.app.setPreview([]);
    this.app.setRubber(null);
    this.app.prompt(this.meta().hint);
    this.app.numeric.hide();
  };

  Tools.prototype.cancel = function () {
    this.state = null;
    this.app.setPreview([]);
    this.app.setRubber(null);
    this.app.numeric.hide();
  };

  /* ---- helpers ---- */
  function closedBoundaryAt(app, w) {
    var hit = null;
    app.doc.entities.forEach(function (e) {
      if (e.type === 'polyline' && e.closed && G.pointInPolygon(w, e.pts)) hit = e;
    });
    return hit;
  }

  /* ---- pointer down ---- */
  Tools.prototype.down = function (w) {
    var app = this.app, doc = app.doc, st = this.state;
    switch (this.id) {
      case 'select': {
        var e = app.hit(w);
        app.select(e ? e.id : null);
        if (e) app.prompt(app.describe(e));
        break;
      }
      case 'erase': {
        var h = app.hit(w);
        if (h) app.removeEntity(h.id);
        break;
      }
      case 'pan': break;
      case 'plot': case 'polyline': case 'road': case 'bldg': {
        if (!st) { this.state = { pts: [w] }; app.setRubber({ from: w, to: w }); }
        else {
          var first = st.pts[0];
          if (this.id !== 'road' && st.pts.length >= (this.id === 'plot' || this.id === 'bldg' ? 3 : 2) && G.dist(w, first) * app.view.s < 14) {
            this.finish(true); break;
          }
          st.pts.push(w);
          app.setRubber({ from: w, to: w });
        }
        app.setPreview([M.E.polyline(doc, this.state.pts, false, null)]);
        this.awaitNumeric(this.state.pts[this.state.pts.length - 1]);
        break;
      }
      case 'line': {
        if (!st) { this.state = { p1: w }; this.awaitNumeric(w); }
        else { app.commit([M.E.line(doc, st.p1, w)]); this.state = null; this.cancel(); }
        break;
      }
      case 'rect': {
        if (!st) { this.state = { p1: w }; this.awaitNumeric(w); }
        else {
          var p1 = st.p1;
          var pts = [p1, { x: w.x, y: p1.y }, w, { x: p1.x, y: w.y }];
          app.commit([M.E.polyline(doc, pts, true, null)]);
          this.state = null; this.cancel();
        }
        break;
      }
      case 'circle': {
        if (!st) { this.state = { c: w }; app.numeric.show({ label: 'نصف القطر', unit: 'm', onApply: function (v) { app.commit([M.E.circle(doc, st.c, v)]); } }); }
        else { var r = G.dist(st.c, w); if (r > 1e-4) app.commit([M.E.circle(doc, st.c, r)]); this.state = null; this.cancel(); }
        break;
      }
      case 'arc': {
        if (!st) this.state = { p: [w] };
        else if (st.p.length === 1) st.p.push(w);
        else {
          var a = G.arcFrom3(st.p[0], w, st.p[1]);
          if (a) app.commit([M.E.arc(doc, a.c, a.r, a.a0, a.a1)]);
          this.state = null; this.cancel();
        }
        break;
      }
      case 'offset': {
        if (!st) {
          var target = app.hit(w);
          if (!target) { app.toast('اضغط على عنصر عشان تزيحه'); break; }
          this.state = { target: target };
          app.prompt('اضغط ناحية الإزاحة');
        } else {
          var d = parseFloat(app.opts.offsetDist);
          if (!(d > 0)) { app.toast('اكتب مسافة الإزاحة في الشريط'); break; }
          var made = this.doOffset(st.target, w, d);
          if (made && made.length) app.commit(made); else app.toast('الإزاحة مش ممكنة على العنصر ده');
          this.state = null; this.cancel();
        }
        break;
      }
      case 'trim': {
        var res = this.doTrim(w);
        if (res) app.commit(res.add, { remove: res.remove });
        break;
      }
      case 'dimlin': {
        if (!st) this.state = { p: [w] };
        else if (st.p.length === 1) st.p.push(w);
        else {
          var p1 = st.p[0], p2 = st.p[1];
          var dir = G.norm(G.sub(p2, p1)), n = G.perp(dir);
          var off = G.dot(G.sub(w, p1), n);
          if (Math.abs(off) < 0.05) off = 0.6;
          app.commit([M.E.dimlin(doc, p1, p2, off)]);
          this.state = null; this.cancel();
        }
        break;
      }
      case 'dimang': {
        if (!st) this.state = { p: [w] };
        else if (st.p.length === 1) st.p.push(w);
        else {
          var v = st.p[0], q1 = st.p[1], q2 = w;
          var r = Math.min(G.dist(v, q1), G.dist(v, q2)) * 0.45;
          app.commit([M.E.dimang(doc, v, q1, q2, r)]);
          this.state = null; this.cancel();
        }
        break;
      }
      case 'text': {
        var self = this;
        app.askText({ title: 'النص', value: '' }, function (txt) {
          if (txt) app.commit([M.E.text(doc, w, txt, { height: app.opts.textHeight })]);
          self.cancel();
        });
        break;
      }
      case 'level': {
        var self2 = this;
        app.askText({ title: 'المنسوب بالمتر (مثال: +0.00)', value: '+0.00', numeric: true }, function (txt) {
          if (txt) {
            var val = parseFloat(txt.replace('+', ''));
            if (!isNaN(val)) app.commit([M.E.text(doc, w, (val >= 0 ? '+' : '') + val.toFixed(2), { kind: 'level', elev: val, height: app.opts.textHeight })]);
            else app.toast('المنسوب لازم رقم');
          }
          self2.cancel();
        });
        break;
      }
      case 'hatch': {
        var b = closedBoundaryAt(app, w);
        if (!b) { app.toast('اضغط جوه شكل مقفول (حدود أرض أو متعدد مقفول)'); break; }
        app.commit([M.E.hatch(doc, b.pts, b.id, { angle: 45, spacing: app.opts.hatchSpacing })]);
        break;
      }
      case 'north': {
        app.commit([M.E.north(doc, w, app.opts.northAngle)]);
        break;
      }
    }
  };

  Tools.prototype.awaitNumeric = function (anchor) {
    var self = this, app = this.app;
    app.numeric.show({
      label: 'الضلع الجاي', unit: 'm', withAngle: true,
      onApply: function (len, brg) {
        var v = G.fromBearing(len, brg, M.effectiveNorth(app.doc));
        var next = G.add(anchor, v);
        self.numericPoint(next);
      }
    });
  };

  Tools.prototype.numericPoint = function (w) {
    var app = this.app, st = this.state;
    if (!st) return;
    if (this.id === 'line') { app.commit([M.E.line(app.doc, st.p1, w)]); this.state = null; this.cancel(); }
    else if (this.id === 'rect') {
      var p1 = st.p1;
      app.commit([M.E.polyline(app.doc, [p1, { x: w.x, y: p1.y }, w, { x: p1.x, y: w.y }], true, null)]);
      this.state = null; this.cancel();
    } else if (this.id === 'plot' || this.id === 'polyline') {
      if (this.id === 'plot' && st.pts.length >= 3 && G.dist(w, st.pts[0]) < 0.05) { this.finish(true); return; }
      st.pts.push(w);
      app.setRubber({ from: w, to: w });
      this.awaitNumeric(w);
    } else if (this.id === 'circle') {
      app.commit([M.E.circle(app.doc, st.c, G.dist(st.c, w))]); this.state = null; this.cancel();
    }
  };

  /* ---- pointer move ---- */
  Tools.prototype.move = function (w) {
    var app = this.app, st = this.state;
    if (this.id === 'pan') return;
    if (!st) { app.setPreview([]); return; }
    var prev = [];
    if (this.id === 'line' && st.p1) prev = [M.E.line(app.doc, st.p1, w)];
    else if (this.id === 'rect' && st.p1) {
      var p1 = st.p1;
      prev = [M.E.polyline(app.doc, [p1, { x: w.x, y: p1.y }, w, { x: p1.x, y: w.y }], true, null)];
    } else if (this.id === 'circle' && st.c) prev = [M.E.circle(app.doc, st.c, G.dist(st.c, w))];
    else if (this.id === 'arc' && st.p && st.p.length === 2) {
      var a = G.arcFrom3(st.p[0], w, st.p[1]);
      if (a) prev = [M.E.arc(app.doc, a.c, a.r, a.a0, a.a1)];
    } else if ((this.id === 'plot' || this.id === 'polyline' || this.id === 'road' || this.id === 'bldg') && st.pts) {
      app.setRubber({ from: st.pts[st.pts.length - 1], to: w });
      prev = [M.E.polyline(app.doc, st.pts.concat([w]), false, null)];
    } else if (this.id === 'dimlin' && st.p && st.p.length === 2) {
      var d1 = G.norm(G.sub(st.p[1], st.p[0])), n1 = G.perp(d1);
      prev = [M.E.dimlin(app.doc, st.p[0], st.p[1], G.dot(G.sub(w, st.p[0]), n1))];
    } else if (this.id === 'dimang' && st.p && st.p.length === 2) {
      var r = Math.min(G.dist(st.p[0], st.p[1]), G.dist(st.p[0], w)) * 0.45;
      prev = [M.E.dimang(app.doc, st.p[0], st.p[1], w, r)];
    } else if (this.id === 'offset' && st.target) {
      var d = parseFloat(app.opts.offsetDist);
      if (d > 0) prev = this.doOffset(st.target, w, d) || [];
    }
    app.setPreview(prev);
  };

  Tools.prototype.up = function () { };

  /* ---- polyline finishing ---- */
  Tools.prototype.finish = function (close) {
    var app = this.app, st = this.state;
    if (!st || !st.pts) return;
    if (this.id === 'plot') {
      if (st.pts.length < 3) { app.toast('حدود الأرض محتاجة 3 رؤوس على الأقل'); return; }
      var existing = M.plotEntity(app.doc);
      app.commit([M.E.polyline(app.doc, st.pts, true, 'plot')], existing ? { remove: [existing.id] } : null);
      if (existing) app.toast('حدود الأرض اتستبدلت — القديمة اتشالت');
    } else if (this.id === 'bldg') {
      if (st.pts.length < 3) { app.toast('المبنى محتاج 3 رؤوس على الأقل'); return; }
      app.commit([M.E.polyline(app.doc, st.pts, true, 'building', { name: app.opts.bldgName || 'مبنى' })]);
    } else if (this.id === 'road') {
      if (st.pts.length < 2) { app.toast('الطريق محتاج نقطتين على الأقل'); return; }
      var rw = parseFloat(app.opts.roadWidth);
      app.commit([M.E.polyline(app.doc, st.pts, false, 'road', {
        width: isNaN(rw) ? null : rw,
        name: app.opts.roadName || null
      })]);
    } else if (st.pts.length >= 2) {
      app.commit([M.E.polyline(app.doc, st.pts, !!close, null)]);
    }
    this.state = null;
    this.cancel();
    app.prompt(this.meta().hint);
  };

  /* ---- offset ---- */
  Tools.prototype.doOffset = function (target, clickW, d) {
    var doc = this.app.doc;
    if (target.type === 'line') {
      var dir = G.norm(G.sub(target.p2, target.p1)), n = G.perp(dir);
      var side = G.dot(G.sub(clickW, target.p1), n) >= 0 ? 1 : -1;
      var off = G.mul(n, d * side);
      return [M.E.line(doc, G.add(target.p1, off), G.add(target.p2, off))];
    }
    if (target.type === 'polyline') {
      var segs = M.polySegments(target), best = null, bestD = Infinity, sign = 1;
      segs.forEach(function (s) {
        var c = G.closestOnSeg(clickW, s.a, s.b);
        var dd = G.dist(clickW, c.pt);
        if (dd < bestD) {
          bestD = dd; best = s;
          var nd = G.norm(G.sub(s.b, s.a)), nn = G.perp(nd);
          sign = G.dot(G.sub(clickW, s.a), nn) >= 0 ? 1 : -1;
        }
      });
      var pts = G.offsetPolyline(target.pts, target.closed, d * sign);
      var e = M.E.polyline(doc, pts, target.closed, target.role === 'plot' ? null : target.role,
        target.role === 'road' ? { width: target.width, name: target.name } : null);
      return [e];
    }
    if (target.type === 'circle') {
      var outward = G.dist(clickW, target.c) >= target.r ? 1 : -1;
      var nr = target.r + d * outward;
      if (nr <= 0.01) return [];
      return [M.E.circle(doc, target.c, nr)];
    }
    if (target.type === 'arc') {
      var outward2 = G.dist(clickW, target.c) >= target.r ? 1 : -1;
      return [M.E.arc(doc, target.c, target.r + d * outward2, target.a0, target.a1)];
    }
    return [];
  };

  /* ---- trim ---- */
  Tools.prototype.doTrim = function (w) {
    var app = this.app, doc = app.doc;
    var target = app.hit(w);
    if (!target) { app.toast('اضغط على خط أو متعدد عشان تقصه'); return null; }

    function intersectionsFor(p1, p2, skipId) {
      var ts = [0, 1];
      doc.entities.forEach(function (e) {
        if (e.id === skipId) return;
        if (e.type === 'line') {
          var r = G.segSeg(p1, p2, e.p1, e.p2); if (r) ts.push(r.t);
        } else if (e.type === 'polyline') {
          M.polySegments(e).forEach(function (s) {
            var r2 = G.segSeg(p1, p2, s.a, s.b); if (r2) ts.push(r2.t);
          });
        } else if (e.type === 'circle') {
          G.segCircle(p1, p2, e.c, e.r).forEach(function (r3) { ts.push(r3.t); });
        } else if (e.type === 'arc') {
          G.segCircle(p1, p2, e.c, e.r).forEach(function (r3) {
            if (G.angInArc(G.angleOf(G.sub(r3.pt, e.c)), e.a0, e.a1)) ts.push(r3.t);
          });
        }
      });
      return ts.filter(function (t) { return t >= -1e-9 && t <= 1 + 1e-9; }).sort(function (a, b) { return a - b; });
    }

    if (target.type === 'line') {
      var ts = intersectionsFor(target.p1, target.p2, target.id);
      var c = G.closestOnSeg(w, target.p1, target.p2);
      var lo = 0, hi = 1;
      for (var i = 0; i < ts.length - 1; i++) {
        if (c.t >= ts[i] - 1e-9 && c.t <= ts[i + 1] + 1e-9) { lo = ts[i]; hi = ts[i + 1]; break; }
      }
      if (hi - lo < 1e-6) { app.toast('مفيش جزء يتقص هنا'); return null; }
      var add = [];
      if (lo > 1e-6) add.push(M.E.line(doc, target.p1, G.lerp(target.p1, target.p2, lo)));
      if (hi < 1 - 1e-6) add.push(M.E.line(doc, G.lerp(target.p1, target.p2, hi), target.p2));
      if (!add.length) { app.toast('القص ده هيشيل الخط كله — استخدم المسح'); return null; }
      return { remove: [target.id], add: add };
    }

    if (target.type === 'polyline') {
      var segs = M.polySegments(target), hitSeg = null, hitT = 0, bestD = Infinity;
      segs.forEach(function (s) {
        var cc = G.closestOnSeg(w, s.a, s.b);
        var dd = G.dist(w, cc.pt);
        if (dd < bestD) { bestD = dd; hitSeg = s; hitT = cc.t; }
      });
      if (!hitSeg) return null;
      var tsi = intersectionsFor(hitSeg.a, hitSeg.b, target.id);
      var lo2 = 0, hi2 = 1;
      for (var k = 0; k < tsi.length - 1; k++) {
        if (hitT >= tsi[k] - 1e-9 && hitT <= tsi[k + 1] + 1e-9) { lo2 = tsi[k]; hi2 = tsi[k + 1]; break; }
      }
      if (hi2 - lo2 < 1e-6) { app.toast('مفيش جزء يتقص هنا'); return null; }
      var pts = target.pts, si = hitSeg.i, n = pts.length;
      var first = pts.slice(0, si + 1).concat([G.lerp(hitSeg.a, hitSeg.b, lo2)]);
      var second = [G.lerp(hitSeg.a, hitSeg.b, hi2)].concat(pts.slice(si + 1));
      var addP = [];
      if (first.length >= 2) addP.push(M.E.polyline(doc, first, false, null));
      if (second.length >= 2) addP.push(M.E.polyline(doc, second, false, null));
      return { remove: [target.id], add: addP };
    }
    app.toast('التشذيب شغال على الخطوط والمتعددات — الدواير والأقواس لسه');
    return null;
  };

  global.Tools = Tools;
  global.TOOLS = TOOLS;
})(typeof window !== 'undefined' ? window : globalThis);
