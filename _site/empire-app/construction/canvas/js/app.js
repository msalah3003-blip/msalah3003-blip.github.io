/* app.js — wires the canvas, tools, panels and exports together. */
(function (global) {
  'use strict';
  var G = global.Geom, M = global.Model, R = global.Renderer;

  var STORE_KEY = 'empire.canvas.drawing.v1';

  var app = {
    doc: null,
    history: null,
    selectedId: null,
    preview: [],
    rubber: null,
    snap: null,
    showGrid: true,
    snapGeom: true,
    ortho: false,
    opts: {
      offsetDist: '1.00',
      textHeight: 0.35,
      hatchSpacing: 0.6,
      northAngle: 0,
      roadWidth: 6,
      roadName: 'الشارع الرئيسي'
    },
    pointers: {},
    pinch: null,
    drag: null,
    selectedSide: null,
    selectedVertex: null,
    hiddenLayers: [],
    view: R.view
  };
  global.CanvasApp = app;

  var $ = function (id) { return document.getElementById(id); };
  var canvas;

  /* ---------------- boot ---------------- */
  function boot() {
    canvas = $('cv');
    R.init(canvas);
    var saved = null;
    try { saved = localStorage.getItem(STORE_KEY); } catch (e) { }
    if (saved) {
      try { app.doc = JSON.parse(saved); } catch (e) { app.doc = null; }
    }
    if (!app.doc) app.doc = seedDoc();
    if (app.doc.ui && app.doc.ui.hidden) app.hiddenLayers = app.doc.ui.hidden.slice();
    app.history = new M.History(100);
    app.history.push(app.doc);

    buildToolbar();
    bindPointer();
    bindKeys();
    bindChrome();
    var pts0 = allPoints();
    if (pts0.length) R.fit(pts0, 40);
    else { R.view.s = 18; R.view.ox = R.size.w / 2; R.view.oy = R.size.h * 0.6; }
    draw();
    app.prompt('ابدأ برسم حدود الأرض: أداة «حدود الأرض» ثم اضغط الرؤوس بالترتيب.');
    updateHud();
    app.tools = new global.Tools(app);
    app.tools.set('plot');
    markTool('plot');
    refreshExportPreview();
    if (global.Intake) global.Intake.render();
    renderLayers();
  }

  function seedDoc() {
    var d = M.newDoc({ name: 'قطعة أرض — مشروع جديد' });
    return d;
  }

  function allPoints() {
    var pts = [];
    app.doc.entities.forEach(function (e) {
      if (e.type === 'line') pts.push(e.p1, e.p2);
      else if (e.type === 'polyline' || e.type === 'hatch') pts = pts.concat(e.pts);
      else if (e.type === 'circle' || e.type === 'arc') pts.push({ x: e.c.x - e.r, y: e.c.y - e.r }, { x: e.c.x + e.r, y: e.c.y + e.r });
      else if (e.p) pts.push(e.p);
    });
    return pts;
  }

  /* ---------------- drawing loop ---------------- */
  function draw() {
    R.render({
      doc: app.doc, preview: app.preview, rubber: app.rubber, snap: app.snap,
      selectedId: app.selectedId, showGrid: app.showGrid,
      handles: (app.tools && app.tools.id === 'select') ? app.currentHandles() : [],
      selectedSide: app.selectedSide, hiddenLayers: app.hiddenLayers
    });
  }

  /* ---------------- snapping ---------------- */
  function candidates() {
    var out = [];
    app.doc.entities.forEach(function (e) {
      if (e.type === 'line') { out.push({ p: e.p1, k: 'end' }, { p: e.p2, k: 'end' }, { p: G.lerp(e.p1, e.p2, 0.5), k: 'mid' }); }
      else if (e.type === 'polyline') {
        e.pts.forEach(function (p) { out.push({ p: p, k: 'end' }); });
        M.polySegments(e).forEach(function (s) { out.push({ p: G.lerp(s.a, s.b, 0.5), k: 'mid' }); });
      } else if (e.type === 'circle') { out.push({ p: e.c, k: 'center' }); }
      else if (e.type === 'arc') { out.push({ p: e.c, k: 'center' }); }
      else if (e.type === 'north' || e.type === 'text') { out.push({ p: e.p, k: 'end' }); }
    });
    // intersections between segments (capped so the phone stays responsive)
    var segs = [];
    app.doc.entities.forEach(function (e) {
      if (e.type === 'line') segs.push({ a: e.p1, b: e.p2 });
      else if (e.type === 'polyline') M.polySegments(e).forEach(function (s) { segs.push({ a: s.a, b: s.b }); });
    });
    if (segs.length <= 60) {
      for (var i = 0; i < segs.length; i++) {
        for (var j = i + 1; j < segs.length; j++) {
          var r = G.segSeg(segs[i].a, segs[i].b, segs[j].a, segs[j].b);
          if (r && r.t > 1e-6 && r.t < 1 - 1e-6 && r.u > 1e-6 && r.u < 1 - 1e-6) out.push({ p: r.pt, k: 'int' });
        }
      }
    }
    return out;
  }

  app.anchor = function () {
    var st = app.tools && app.tools.state;
    if (!st) return null;
    if (st.p1) return st.p1;
    if (st.c) return st.c;
    if (st.pts && st.pts.length) return st.pts[st.pts.length - 1];
    if (st.p && st.p.length) return st.p[st.p.length - 1];
    return null;
  };

  app.snapPoint = function (raw) {
    var tolPx = 15, best = null, bestD = Infinity;
    if (app.snapGeom) {
      candidates().forEach(function (c) {
        var s = R.w2s(c.p);
        var rs = R.w2s(raw);
        var d = Math.hypot(s.x - rs.x, s.y - rs.y);
        if (d < bestD) { bestD = d; best = c; }
      });
    }
    if (best && bestD <= tolPx) {
      app.snap = { screen: R.w2s(best.p), kind: best.k };
      return G.clone(best.p);
    }
    var anchor = app.anchor();
    if (app.ortho && anchor) {
      var d2 = G.sub(raw, anchor);
      if (Math.abs(d2.x) >= Math.abs(d2.y)) raw = { x: raw.x, y: anchor.y };
      else raw = { x: anchor.x, y: raw.y };
    }
    if (app.showGrid) {
      var step = gridStepM();
      var g = { x: Math.round(raw.x / step) * step, y: Math.round(raw.y / step) * step };
      if (Math.hypot(R.px(g.x - raw.x), R.px(g.y - raw.y)) < 9) {
        app.snap = { screen: R.w2s(g), kind: 'grid' };
        return g;
      }
    }
    app.snap = null;
    return raw;
  };

  function gridStepM() {
    var target = 26 / R.view.s;
    var steps = [0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 500];
    for (var i = 0; i < steps.length; i++) if (steps[i] >= target) return steps[i];
    return 1000;
  }

  /* ---------------- pointer ---------------- */
  function localPt(ev) {
    var r = canvas.getBoundingClientRect();
    return { x: ev.clientX - r.left, y: ev.clientY - r.top };
  }

  function bindPointer() {
    canvas.style.touchAction = 'none';
    canvas.addEventListener('pointerdown', function (ev) {
      canvas.setPointerCapture && canvas.setPointerCapture(ev.pointerId);
      var firstDown = Object.keys(app.pointers).length === 0;
      app.pointers[ev.pointerId] = localPt(ev);
      var ids = Object.keys(app.pointers);
      if (ids.length === 2) {
        var p1 = app.pointers[ids[0]], p2 = app.pointers[ids[1]];
        app.pinch = { dist: Math.hypot(p1.x - p2.x, p1.y - p2.y), mid: { x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2 } };
        // the first finger of a pinch should not leave a stray point behind
        if (app._gestureHadNoState) { app.tools.cancel(); app._gestureHadNoState = false; }
        return;
      }
      if (ids.length > 2) return;
      if (firstDown) app._gestureHadNoState = !app.tools.state;
      if (app.tools.id === 'pan' || ev.button === 1 || ev.button === 2 || app.spaceDown) {
        app.panning = { last: localPt(ev) };
        return;
      }
      if (app.tools.id === 'select') { pressSelect(localPt(ev)); return; }
      var w = app.snapPoint(R.s2w(localPt(ev)));
      app.tools.down(w);
      draw();
    });

    canvas.addEventListener('pointermove', function (ev) {
      if (!app.pointers[ev.pointerId]) {
        // hover (mouse) — preview + snap marker only
        var hw = app.snapPoint(R.s2w(localPt(ev)));
        app.tools.move(hw);
        draw();
        updateCoord(localPt(ev));
        return;
      }
      app.pointers[ev.pointerId] = localPt(ev);
      var ids = Object.keys(app.pointers);
      if (ids.length >= 2 && app.pinch) {
        var p1 = app.pointers[ids[0]], p2 = app.pointers[ids[1]];
        var d = Math.hypot(p1.x - p2.x, p1.y - p2.y);
        var mid = { x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2 };
        if (app.pinch.dist > 4) {
          R.zoomAt(mid, d / app.pinch.dist);
          R.panBy(mid.x - app.pinch.mid.x, mid.y - app.pinch.mid.y);
        }
        app.pinch = { dist: d, mid: mid };
        draw(); updateHud();
        return;
      }
      if (app.pending && movePending(localPt(ev), app.snapPoint(R.s2w(localPt(ev))))) return;
      if (app.drag) {
        moveHandle(app.snapPoint(R.s2w(localPt(ev))));
        return;
      }
      if (app.panning) {
        var p = localPt(ev);
        R.panBy(p.x - app.panning.last.x, p.y - app.panning.last.y);
        app.panning.last = p;
        draw(); updateHud();
        return;
      }
      var w = app.snapPoint(R.s2w(localPt(ev)));
      app.tools.move(w);
      draw();
      updateCoord(localPt(ev));
    });

    function end(ev) {
      delete app.pointers[ev.pointerId];
      if (Object.keys(app.pointers).length < 2) app.pinch = null;
      if (Object.keys(app.pointers).length === 0) {
        app.panning = null;
        if (!releasePending()) endDrag();
      }
      app.tools.up();
    }
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('pointerleave', function (ev) {
      if (!app.pointers[ev.pointerId]) { app.snap = null; draw(); }
    });

    canvas.addEventListener('wheel', function (ev) {
      ev.preventDefault();
      R.zoomAt(localPt(ev), ev.deltaY < 0 ? 1.12 : 1 / 1.12);
      draw(); updateHud();
    }, { passive: false });

    canvas.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
  }

  /* ---------------- keyboard ---------------- */
  function bindKeys() {
    document.addEventListener('keydown', function (ev) {
      if (ev.target && /input|textarea|select/i.test(ev.target.tagName)) {
        if (ev.key === 'Escape') ev.target.blur();
        return;
      }
      if (ev.key === ' ') app.spaceDown = true;
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z') {
        ev.preventDefault();
        ev.shiftKey ? redo() : undo();
      }
      if (ev.key === 'Delete' || ev.key === 'Backspace') {
        if (app.selectedId) { app.removeEntity(app.selectedId); ev.preventDefault(); }
      }
      if (ev.key === 'Escape') { app.tools.cancel(); app.tools.set(app.tools.id); draw(); }
      if (ev.key === 'Enter') { app.tools.finish(true); draw(); }
    });
    document.addEventListener('keyup', function (ev) { if (ev.key === ' ') app.spaceDown = false; });
  }

  /* ---------------- editing the selected entity ---------------- */
  function entityById(id) {
    return app.doc.entities.filter(function (e) { return e.id === id; })[0] || null;
  }
  app.entityById = entityById;

  app.currentHandles = function () {
    var e = entityById(app.selectedId);
    return e ? M.handles(app.doc, e) : [];
  };

  function handleAt(screenPt) {
    var hs = app.currentHandles(), best = null, bestD = 17;
    hs.forEach(function (h) {
      var p = R.w2s(h.pt);
      var d = Math.hypot(p.x - screenPt.x, p.y - screenPt.y);
      if (d < bestD) { bestD = d; best = h; }
    });
    return best;
  }

  /** pick the entity under a point and, if the point is on one of its sides, that side */
  function selectAt(w) {
    var e = app.hit(w);
    app.selectedId = e ? e.id : null;
    app.selectedVertex = null;
    app.selectedSide = null;
    if (e) {
      var side = M.sideAt(app.doc, e, w, 10 / R.view.s);
      if (side) { app.selectedSide = { entityId: e.id, index: side.index }; openSideEditor(); }
      else closeSideEditor();
      app.prompt(app.describe(e));
    } else closeSideEditor();
    refreshSelectionPanel();
    draw();
  }

  function pressSelect(screenPt) {
    var h = handleAt(screenPt);
    if (h && h.kind === 'mid') {
      // a midpoint only becomes a new vertex when it is actually dragged,
      // so a plain tap on a side still selects that side
      app.pending = { h: h, screen: screenPt };
      return true;
    }
    if (h) {
      app.drag = { id: app.selectedId, h: h, moved: false };
      if (h.kind === 'vertex') app.selectedVertex = h.i;
      app.prompt('اسحب الرأس لتعديل الشكل');
      draw();
      return true;
    }
    selectAt(R.s2w(screenPt));
    return true;
  }

  function movePending(screenPt, w) {
    if (!app.pending) return false;
    var d = Math.hypot(screenPt.x - app.pending.screen.x, screenPt.y - app.pending.screen.y);
    if (d < 7) return true;
    var e = entityById(app.selectedId);
    var h = app.pending.h;
    if (e && M.setHandle(app.doc, e, h, w)) {
      app.drag = { id: app.selectedId, h: { kind: 'vertex', i: h.i + 1 }, moved: true };
      app.selectedVertex = h.i + 1;
      app.pending = null;
      app.prompt('رأس جديد — اسحبه لمكانه');
      draw(); updateHud();
    }
    return true;
  }

  function moveHandle(w) {
    var e = entityById(app.drag.id);
    if (!e) return;
    if (M.setHandle(app.doc, e, app.drag.h, w)) {
      app.drag.moved = true;
      draw(); updateHud();
    }
  }

  function releasePending() {
    if (!app.pending) return false;
    var screen = app.pending.screen;
    app.pending = null;
    selectAt(R.s2w(screen));
    return true;
  }

  function endDrag() {
    if (app.drag && app.drag.moved) {
      app.doc.updated_at = new Date().toISOString();
      app.history.push(app.doc);
      persist(); refreshExportPreview(); updateHud(); refreshSelectionPanel();
      var se = entityById(app.selectedId); if (se) app.prompt(app.describe(se));
      if (app.selectedSide) openSideEditor();
    }
    app.drag = null;
  }
  app.endDrag = endDrag;

  function openSideEditor() {
    var ss = app.selectedSide;
    if (!ss) return;
    var e = entityById(ss.entityId);
    if (!e) return;
    var a, b;
    if (e.type === 'line') { a = e.p1; b = e.p2; }
    else {
      var seg = M.polySegments(e).filter(function (x) { return x.i === ss.index; })[0];
      if (!seg) return;
      a = seg.a; b = seg.b;
    }
    var el = $('sideSheet');
    if (!el) return;
    $('sideTitle').textContent = 'ضلع ' + (ss.index + 1) + ' · ' + (e.role === 'plot' ? 'حدود الأرض' : (e.type === 'line' ? 'خط' : 'متعدد'));
    $('sideLen').value = G.dist(a, b).toFixed(2);
    $('sideAngle').value = G.bearing(G.sub(b, a), M.effectiveNorth(app.doc)).toFixed(1);
    el.classList.add('show');
  }
  function closeSideEditor() {
    var el = $('sideSheet');
    if (el) el.classList.remove('show');
  }
  app.openSideEditor = openSideEditor;
  app.closeSideEditor = closeSideEditor;

  app.applySide = function () {
    var ss = app.selectedSide;
    if (!ss) return;
    var e = entityById(ss.entityId);
    var len = parseFloat($('sideLen').value);
    var brg = parseFloat($('sideAngle').value);
    if (!(len > 0) || isNaN(brg)) { app.toast('اكتب طول واتجاه صحيحين'); return; }
    if (M.setSide(app.doc, e, ss.index, { length: len, bearing: brg })) {
      app.doc.updated_at = new Date().toISOString();
      app.history.push(app.doc); persist(); refreshExportPreview(); updateHud(); draw();
      refreshSelectionPanel();
      var se2 = entityById(app.selectedId); if (se2) app.prompt(app.describe(se2));
      openSideEditor();
      app.toast('الضلع اتظبط: ' + len.toFixed(2) + ' م · ' + brg.toFixed(1) + '°');
    }
  };

  app.deleteSelectedVertex = function () {
    var e = entityById(app.selectedId);
    if (!e || app.selectedVertex == null) { app.toast('اختار رأس الأول'); return; }
    if (!M.deleteVertex(app.doc, e, app.selectedVertex)) { app.toast('مينفعش نحذف الرأس ده'); return; }
    app.selectedVertex = null;
    app.doc.updated_at = new Date().toISOString();
    app.history.push(app.doc); persist(); refreshExportPreview(); updateHud(); draw();
    refreshSelectionPanel();
    var se3 = entityById(app.selectedId); if (se3) app.prompt(app.describe(se3));
    app.toast('الرأس اتمسح');
  };

  /* ---------------- layers ---------------- */
  app.toggleLayer = function (layer, on) {
    var i = app.hiddenLayers.indexOf(layer);
    if (on && i >= 0) app.hiddenLayers.splice(i, 1);
    if (!on && i < 0) app.hiddenLayers.push(layer);
    app.doc.ui = app.doc.ui || {};
    app.doc.ui.hidden = app.hiddenLayers.slice();
    persist(); draw(); renderLayers();
  };

  function renderLayers() {
    var pane = $('layersPane');
    if (!pane) return;
    var counts = {};
    app.doc.entities.forEach(function (e) { counts[e.layer || 'lines'] = (counts[e.layer || 'lines'] || 0) + 1; });
    var rows = Object.keys(M.LAYERS).map(function (k) {
      var L = M.LAYERS[k];
      var visible = app.hiddenLayers.indexOf(k) < 0;
      return '<label class="layerRow"><input type="checkbox" data-layer="' + k + '"' + (visible ? ' checked' : '') + '>' +
        '<span class="dot" style="background:' + L.color + '"></span>' +
        '<span class="lname">' + L.name_ar + '</span>' +
        '<span class="lcount">' + (counts[k] || 0) + '</span></label>';
    }).join('');
    pane.innerHTML = '<p class="hint">الطبقات بتتحكم في الإظهار. العناصر المخفية بتفضل محفوظة وبتتصدّر.</p>' +
      '<div class="layers">' + rows + '</div>' +
      '<h4>العنصر المحدد</h4>' +
      '<div class="card small"><div id="selInfo" class="hint">مفيش عنصر محدد</div>' +
      '<label class="field"><span>الطبقة</span><select id="selLayer">' +
      Object.keys(M.LAYERS).map(function (k) { return '<option value="' + k + '">' + M.LAYERS[k].name_ar + '</option>'; }).join('') +
      '</select></label>' +
      '<div class="row"><button id="btnDelVertex" class="btn ghost small">احذف الرأس المحدد</button>' +
      '<button id="btnDelEntity" class="btn ghost small">احذف العنصر</button></div></div>';
    Array.prototype.forEach.call(pane.querySelectorAll('input[data-layer]'), function (cb) {
      cb.addEventListener('change', function () { app.toggleLayer(cb.dataset.layer, cb.checked); });
    });
    $('selLayer').addEventListener('change', function () {
      var e = entityById(app.selectedId);
      if (!e) { app.toast('اختار عنصر الأول'); return; }
      e.layer = $('selLayer').value;
      app.doc.updated_at = new Date().toISOString();
      app.history.push(app.doc); persist(); draw(); renderLayers();
    });
    $('btnDelVertex').addEventListener('click', app.deleteSelectedVertex);
    $('btnDelEntity').addEventListener('click', function () { if (app.selectedId) app.removeEntity(app.selectedId); });
    refreshSelectionPanel();
  }
  app.renderLayers = renderLayers;

  function refreshSelectionPanel() {
    var info = $('selInfo'), sel = $('selLayer');
    if (!info) return;
    var e = entityById(app.selectedId);
    if (!e) { info.textContent = 'مفيش عنصر محدد — اضغط على أي عنصر على اللوحة.'; return; }
    info.textContent = app.describe(e) + ' · ' + e.id;
    if (sel) sel.value = e.layer || 'lines';
  }
  app.refreshSelectionPanel = refreshSelectionPanel;

  /* ---------------- commits / history ---------------- */
  app.commit = function (add, opts) {
    opts = opts || {};
    if (opts.remove) {
      var rm = opts.remove;
      app.doc.entities = app.doc.entities.filter(function (e) { return rm.indexOf(e.id) < 0; });
    }
    if (add) add.forEach(function (e) { app.doc.entities.push(e); });
    app.doc.updated_at = new Date().toISOString();
    app.history.push(app.doc);
    persist();
    draw(); updateHud(); refreshExportPreview(); refreshSelectionPanel();
    if (app.renderLayers) app.renderLayers();
  };

  app.removeEntity = function (id) {
    var e = app.doc.entities.filter(function (x) { return x.id === id; })[0];
    if (!e) return;
    app.commit(null, { remove: [id] });
    if (app.selectedId === id) app.selectedId = null;
    app.toast('اتمسح: ' + (e.type === 'polyline' && e.role === 'plot' ? 'حدود الأرض' : e.type));
  };

  function undo() {
    var d = app.history.undo();
    if (!d) { app.toast('مفيش خطوة للتراجع'); return; }
    app.doc = d; app.tools.cancel(); persist(); draw(); updateHud(); refreshExportPreview();
    if (app.renderLayers) app.renderLayers();
  }
  function redo() {
    var d = app.history.redo();
    if (!d) { app.toast('مفيش خطوة للإعادة'); return; }
    app.doc = d; app.tools.cancel(); persist(); draw(); updateHud(); refreshExportPreview();
    if (app.renderLayers) app.renderLayers();
  }
  app.undo = undo; app.redo = redo;

  function persist() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(app.doc)); } catch (e) { }
    notifyParent();
  }

  /* 2.6.259: ربط مباشر بالـparent (تطبيق المنشآت) عبر postMessage — بيشتغل cross-origin من غير سيرفر.
     الرسالة بتحمل معطيات المشروع كاملة؛ الـparent مسؤول إنه يتحقق من origin قبل ما يثق فيها. */
  function notifyParent() {
    try {
      if (!window.parent || window.parent === window) return;
      var payload = JSON.parse(global.Exporters.projectInputsJSON(app.doc));
      window.parent.postMessage({ type: 'project-inputs', payload: payload }, '*');
    } catch (e) { }
  }
  app.notifyParent = notifyParent;

  /* ---------------- small UI helpers ---------------- */
  app.setPreview = function (list) { app.preview = list || []; draw(); };
  app.setRubber = function (r) { app.rubber = r; };
  app.select = function (id) {
    app.selectedId = id; app.selectedVertex = null; app.selectedSide = null;
    refreshSelectionPanel(); draw();
  };
  app.hit = function (w) { return R.hitTest(app.doc, w, 10); };

  app.prompt = function (txt) { var el = $('prompt'); if (el) el.textContent = txt || ''; };
  app.toast = function (txt) {
    var el = $('toast');
    if (!el) return;
    el.textContent = txt;
    el.classList.add('show');
    clearTimeout(app._toastT);
    app._toastT = setTimeout(function () { el.classList.remove('show'); }, 2600);
  };

  app.describe = function (e) {
    if (e.type === 'polyline' && e.role === 'plot') {
      var p = M.derivePlot(app.doc);
      return 'حدود الأرض: ' + (p ? p.vertices_count.v + ' رأس · ' + p.area_m2.v.toFixed(2) + ' م²' : '');
    }
    if (e.type === 'polyline') return (e.role === 'road' ? 'طريق' : 'متعدد') + ': ' + e.pts.length + ' نقطة';
    if (e.type === 'line') return 'خط: ' + G.dist(e.p1, e.p2).toFixed(2) + ' م';
    if (e.type === 'circle') return 'دائرة: نصف قطر ' + e.r.toFixed(2) + ' م';
    if (e.type === 'text') return 'نص: ' + e.text;
    if (e.type === 'dimlin') return 'بُعد: ' + G.dist(e.p1, e.p2).toFixed(2) + ' م';
    if (e.type === 'north') return 'سهم شمال: ' + e.angle.toFixed(1) + '°';
    return e.type;
  };

  /* numeric entry bar */
  app.numeric = {
    show: function (cfg) {
      var bar = $('numeric');
      if (!bar) return;
      bar.classList.add('show');
      $('numLabel').textContent = cfg.label || '';
      $('numLen').parentNode.style.display = cfg.unit ? '' : 'none';
      $('numAngleWrap').style.display = cfg.withAngle ? '' : 'none';
      $('numLen').value = '';
      $('numAngle').value = '';
      $('numLen').placeholder = cfg.unit === 'm' ? 'م' : (cfg.unit || '');
      app._numApply = cfg.onApply;
      app._numUnit = cfg.unit;
      if (!cfg.withAngle) { try { $('numLen').focus({ preventScroll: true }); } catch (e) { } }
    },
    hide: function () {
      var bar = $('numeric');
      if (bar) bar.classList.remove('show');
      app._numApply = null;
    },
    apply: function () {
      var cb = app._numApply;
      if (!cb) return;
      var len = parseFloat($('numLen').value);
      var ang = parseFloat($('numAngle').value);
      if (isNaN(len)) { app.toast('اكتب رقم'); return; }
      cb(len, isNaN(ang) ? 0 : ang);
      // the tool may have re-armed the bar for the next segment; only hide if it did not
      if (app._numApply === cb) app.numeric.hide();
      draw(); updateHud();
    }
  };

  /* text prompt sheet */
  app.askText = function (cfg, cb) {
    var sheet = $('textSheet');
    $('textTitle').textContent = cfg.title || 'نص';
    $('textInput').value = cfg.value || '';
    $('textInput').inputMode = cfg.numeric ? 'text' : 'text';
    sheet.classList.add('show');
    setTimeout(function () { try { $('textInput').focus(); } catch (e) { } }, 30);
    app._textCb = cb;
  };
  function closeTextSheet(ok) {
    var sheet = $('textSheet');
    sheet.classList.remove('show');
    var v = $('textInput').value.trim();
    var cb = app._textCb; app._textCb = null;
    if (cb) cb(ok ? v : null);
    draw();
  }

  /* ---------------- HUD ---------------- */
  function updateCoord(screenPt) {
    var w = R.s2w(screenPt);
    var el = $('coord');
    if (el) el.textContent = w.x.toFixed(2) + ' , ' + w.y.toFixed(2) + ' م';
  }
  function updateHud() {
    var z = $('zoom');
    if (z) z.textContent = '1:' + Math.max(1, Math.round(1000 / R.view.s));
    var p = M.derivePlot(app.doc);
    var chip = $('areaChip');
    if (chip) {
      if (p) {
        chip.innerHTML = '<b dir="ltr">' + p.area_m2.v.toFixed(2) + '</b> م² · ' + p.vertices_count.v + ' رؤوس';
        chip.style.display = '';
      } else chip.style.display = 'none';
    }
  }

  /* ---------------- toolbar + chrome ---------------- */
  function buildToolbar() {
    var bar = $('tools');
    bar.innerHTML = '';
    global.TOOLS.forEach(function (t) {
      var b = document.createElement('button');
      b.className = 'tool';
      b.dataset.tool = t.id;
      b.innerHTML = '<span class="ic">' + t.icon + '</span><span class="lb">' + t.name + '</span>';
      b.addEventListener('click', function () {
        app.tools.set(t.id);
        markTool(t.id);
        draw();
      });
      bar.appendChild(b);
    });
  }
  function markTool(id) {
    Array.prototype.forEach.call(document.querySelectorAll('.tool'), function (b) {
      b.classList.toggle('on', b.dataset.tool === id);
    });
    var f = $('btnFinish');
    if (f) f.style.display = (id === 'plot' || id === 'polyline' || id === 'road') ? '' : 'none';
  }

  function bindChrome() {
    $('btnUndo').addEventListener('click', undo);
    $('btnRedo').addEventListener('click', redo);
    $('btnFinish').addEventListener('click', function () { app.tools.finish(true); markTool(app.tools.id); draw(); });
    $('btnZoomFit').addEventListener('click', function () { R.fit(allPoints(), 40); draw(); updateHud(); });
    $('btnZoomIn').addEventListener('click', function () { R.zoomAt({ x: R.size.w / 2, y: R.size.h / 2 }, 1.25); draw(); updateHud(); });
    $('btnZoomOut').addEventListener('click', function () { R.zoomAt({ x: R.size.w / 2, y: R.size.h / 2 }, 0.8); draw(); updateHud(); });
    $('btnMenu').addEventListener('click', function () { toggleSheet('sheetMain', true); });
    $('btnSheetClose').addEventListener('click', function () { toggleSheet('sheetMain', false); });

    ['snapToggle', 'orthoToggle', 'gridToggle'].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      el.addEventListener('click', function () {
        if (id === 'snapToggle') app.snapGeom = !app.snapGeom;
        if (id === 'orthoToggle') app.ortho = !app.ortho;
        if (id === 'gridToggle') app.showGrid = !app.showGrid;
        syncToggles(); draw();
      });
    });

    $('numApply').addEventListener('click', function () { app.numeric.apply(); });
    if ($('sideApply')) $('sideApply').addEventListener('click', function () { app.applySide(); });
    if ($('sideClose')) $('sideClose').addEventListener('click', function () { app.selectedSide = null; closeSideEditor(); draw(); });
    if ($('sideLen')) $('sideLen').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') app.applySide(); });
    if ($('sideAngle')) $('sideAngle').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') app.applySide(); });
    $('numLen').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') app.numeric.apply(); });
    $('numAngle').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') app.numeric.apply(); });
    $('textOk').addEventListener('click', function () { closeTextSheet(true); });
    $('textCancel').addEventListener('click', function () { closeTextSheet(false); });
    $('textInput').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') closeTextSheet(true); });

    // tabs
    Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (t) {
      t.addEventListener('click', function () {
        Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (x) { x.classList.remove('on'); });
        t.classList.add('on');
        Array.prototype.forEach.call(document.querySelectorAll('.tabpane'), function (p) {
          p.classList.toggle('on', p.dataset.pane === t.dataset.tab);
        });
      });
    });

    bindField('fName', function (v) { app.doc.name = v; persist(); refreshExportPreview(); });
    bindField('fScale', function (v) { app.doc.scale_denom = parseFloat(v) || 100; persist(); refreshExportPreview(); });
    bindField('fNorth', function (v) {
      app.opts.northAngle = parseFloat(v) || 0;
      var n = M.northEntity(app.doc);
      if (n) { n.angle = app.opts.northAngle; app.history.push(app.doc); persist(); }
      draw(); refreshExportPreview();
    });
    bindField('fRoadWidth', function (v) { app.opts.roadWidth = parseFloat(v) || 6; });
    bindField('fOffset', function (v) { app.opts.offsetDist = v; });
    bindField('fTextH', function (v) { app.opts.textHeight = parseFloat(v) || 0.35; });
    bindField('fHatch', function (v) { app.opts.hatchSpacing = parseFloat(v) || 0.6; });

    $('btnExportInputs').addEventListener('click', function () {
      var name = (app.doc.name || 'project').replace(/[^\w\u0600-\u06FF-]+/g, '-');
      saveFile(name + '.project-inputs.json', global.Exporters.projectInputsJSON(app.doc), 'application/json');
      notifyParent();
    });
    $('btnExportDrawing').addEventListener('click', function () {
      var name = (app.doc.name || 'drawing').replace(/[^\w\u0600-\u06FF-]+/g, '-');
      saveFile(name + '.drawing.json', global.Exporters.drawingJSON(app.doc), 'application/json');
    });
    $('btnExportDxf').addEventListener('click', function () {
      var name = (app.doc.name || 'drawing').replace(/[^\w\u0600-\u06FF-]+/g, '-');
      saveFile(name + '.dxf', global.Exporters.dxf(app.doc), 'application/dxf');
    });
    $('btnCopyInputs').addEventListener('click', function () {
      var txt = global.Exporters.projectInputsJSON(app.doc);
      if (navigator.clipboard) navigator.clipboard.writeText(txt).then(function () { app.toast('اتنسخ'); }, function () { app.toast('النسخ مش متاح'); });
    });
    $('btnNewDoc').addEventListener('click', function () {
      if (!confirm('ابدأ رسمة جديدة؟ الرسمة الحالية هتتمسح من الجهاز (صدّرها الأول لو محتاجها).')) return;
      app.doc = M.newDoc({ name: 'قطعة أرض — مشروع جديد' });
      app.history = new M.History(100); app.history.push(app.doc);
      app.tools.cancel(); app.tools.set('plot'); markTool('plot');
      R.fit(allPoints(), 40); persist(); draw(); updateHud(); refreshExportPreview();
    });
    var importInput = $('fileImport');
    importInput.addEventListener('change', function () {
      var f = importInput.files[0];
      if (!f) return;
      var rd = new FileReader();
      rd.onload = function () {
        try {
          var d = JSON.parse(rd.result);
          if (d.schema !== M.SCHEMA_DRAWING) { app.toast('الملف مش رسمة لوحة'); return; }
          app.doc = d; app.history = new M.History(100); app.history.push(app.doc);
          R.fit(allPoints(), 40); persist(); draw(); updateHud(); refreshExportPreview();
          app.toast('الرسمة اتفتحت');
        } catch (e) { app.toast('الملف مش JSON صالح'); }
      };
      rd.readAsText(f);
      importInput.value = '';
    });
    var intakeInput = $('intakeFile');
    if (intakeInput) intakeInput.addEventListener('change', function () {
      global.Intake.handleFiles(intakeInput.files);
      intakeInput.value = '';
    });
  }

  function bindField(id, cb) {
    var el = $(id);
    if (!el) return;
    el.addEventListener('change', function () { cb(el.value); });
  }

  function syncToggles() {
    var s = $('snapToggle'), o = $('orthoToggle'), g = $('gridToggle');
    if (s) s.classList.toggle('on', app.snapGeom);
    if (o) o.classList.toggle('on', app.ortho);
    if (g) g.classList.toggle('on', app.showGrid);
  }

  function toggleSheet(id, show) {
    var el = $(id);
    if (!el) return;
    el.classList.toggle('show', show);
    if (show) {
      $('fName').value = app.doc.name || '';
      $('fScale').value = app.doc.scale_denom || 100;
      var n = M.northEntity(app.doc);
      $('fNorth').value = n ? n.angle : (app.doc.north_deg || 0);
      $('fRoadWidth').value = app.opts.roadWidth;
      $('fOffset').value = app.opts.offsetDist;
      $('fTextH').value = app.opts.textHeight;
      $('fHatch').value = app.opts.hatchSpacing;
      refreshExportPreview();
    }
  }
  app.toggleSheet = toggleSheet;

  /* ---------------- export preview ---------------- */
  function refreshExportPreview() {
    var pre = $('exportPreview');
    if (!pre) return;
    var p = M.derivePlot(app.doc);
    var summary = {
      schema: M.SCHEMA_INPUTS,
      project: app.doc.name,
      plot: p ? {
        vertices: p.vertices_count.v,
        area_m2: p.area_m2.v,
        perimeter_m: p.perimeter_m.v,
        sides_m: p.sides.map(function (s) { return s.length_m.v; }),
        bearings_deg: p.sides.map(function (s) { return s.bearing_deg.v; }),
        north_deg: p.orientation.north_deg.v
      } : null,
      roads: M.deriveRoads(app.doc).map(function (r) { return { name: r.name.v, width_m: r.width_m.v }; }),
      counts: M.projectInputs(app.doc).counts
    };
    pre.textContent = JSON.stringify(summary, null, 2);
  }

  function saveFile(name, text, mime) {
    if (global.Android && typeof global.Android.saveFile === 'function') {
      try { global.Android.saveFile(name, text); app.toast('اتحفظ: ' + name); return; } catch (e) { }
    }
    var blob = new Blob([text], { type: mime || 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click();
    setTimeout(function () { document.body.removeChild(a); URL.revokeObjectURL(url); }, 400);
    app.toast('اتصدّر: ' + name);
  }
  app.saveFile = saveFile;

  /* ---------------- start ---------------- */
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})(typeof window !== 'undefined' ? window : globalThis);
