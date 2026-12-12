/* intake.js — the intake side of the canvas: what each input can and cannot
   do, plus the one path that is fully wired today (coordinates pasted by the
   user). Everything produced here is a DRAFT that must be confirmed before it
   becomes project data. */
(function (global) {
  'use strict';
  var G = global.Geom, M = global.Model, app = global.CanvasApp;

  var FORMATS = [
    { id: 'coords', name: 'إحداثيات (lat, lon)', state: 'ready', can: 'نقطة أو مضلع: نحسب الأطوال والاتجاهات والمساحة الجيوديسية، ونحوّلها لمتر محلي ونرسمها كمسودة.', cannot: 'مش بتقرأ ملف، ولازم تدخل الأرقام بنفسك.', note: 'المساحة بتتحسب من الإحداثيات — المصدر مكتوب مع كل رقم.' },
    { id: 'image', name: 'صورة أو سكرين شوت (كروكي، جوجل إيرث، ورقة)', state: 'todo', can: 'هنقرأ الخطوط والقياسات من الصورة ونعرضها كمسودة على اللوحة.', cannot: 'مش متوصل دلوقتي: محتاج موديل رؤية. الصورة مش بتتحول لأرقام لوحدها.', note: 'أي حدود تتقرأ من صورة تفضل تقدير لحد ما تأكدها — مش حقيقة.' },
    { id: 'map', name: 'لينك خريطة (Google Maps / Earth / أي URL)', state: 'todo', can: 'هنستخرج إحداثيات الحدود من اللينك ونرسمها.', cannot: 'مش متوصل: محتاج خدمة جيوكودينج. لينك لوحده مش بيدي مضلع.', note: 'لينك Google Maps بيحدد نقطة أو مركز، مش حدود قطعة أرض.' },
    { id: 'dxf', name: 'DXF', state: 'ready', can: 'نقرأ LINE / LWPOLYLINE / POLYLINE / CIRCLE / ARC / TEXT وبنحوّل الوحدات للمتر، وبنعرض جدول بكل نوع: اتقرأ ولا لأ.', cannot: 'INSERT (بلوكات) وHATCH وSPLINE مش بتتفك — بتظهر في الجدول كـ«مش مقروء» بسبابها. DWG مش بينفك في المتصفح خالص.', note: 'مفيش عنصر بيتضاف للرسمة قبل ما تشوف الجدول وتقبل.' },
    { id: 'pdf', name: 'PDF', state: 'todo', can: 'PDF فيه طبقة نص: نقرأ الجداول والأبعاد. PDF مرسوم: نستخرج الخطوط.', cannot: 'PDF ممسوح ضوئيًا (صورة) محتاج OCR. لو OCR مش متاح نقول كده ومش نخمّن أرقام.', note: 'أي رقم مقروء من PDF بيتسجل معاه رقم الصفحة.' },
    { id: 'docx', name: 'DOCX', state: 'todo', can: 'نقرأ الجداول والفقرات (برنامج المشروع، النسب البنائية، الاشتراطات).', cannot: 'الصور جوه الملف مش بتتقرأ كأرقام.', note: '' },
    { id: 'xlsx', name: 'XLSX', state: 'todo', can: 'نقرأ الشيتات والجداول: برنامج الفراغات، جدول الكميات.', cannot: 'المعادلات بتتقرأ كنتائجها بس، ومن غير إعادة حساب.', note: '' },
    { id: 'csv', name: 'CSV', state: 'todo', can: 'نقرأ الصفوف والأعمدة ونطابق الأعمدة بحقول المشروع.', cannot: 'مفيش أنواع خلايا — كل حاجة نص.', note: '' }
  ];

  function el(html) { var d = document.createElement('div'); d.innerHTML = html; return d.firstElementChild; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]; }); }

  function renderFormats() {
    var pane = document.getElementById('intakePane');
    if (!pane) return;
    var rows = FORMATS.map(function (f) {
      var cls = f.state === 'ready' ? 'ok' : 'wait';
      var tag = f.state === 'ready' ? 'شغال' : 'لسه';
      return '<div class="fmt ' + cls + '">' +
        '<div class="fmthead"><b>' + esc(f.name) + '</b><span class="tag ' + cls + '">' + tag + '</span></div>' +
        '<div class="fmtline"><span class="k">بيعمل</span><span>' + esc(f.can) + '</span></div>' +
        '<div class="fmtline"><span class="k">مش بيعمل</span><span>' + esc(f.cannot) + '</span></div>' +
        (f.note ? '<div class="fmtnote">' + esc(f.note) + '</div>' : '') +
        '</div>';
    }).join('');
    pane.innerHTML =
      '<p class="hint">المدخلات المقبولة والمصدر بيتسجل مع كل حقل. مفيش حقل بيتكتب من غير ما تأكده.</p>' +
      '<div id="dxfBox" class="card">' +
      '<h4>DXF — اقرأ ملف واعرض اللي اتقرأ</h4>' +
      '<p class="hint">LINE / LWPOLYLINE / POLYLINE / CIRCLE / ARC / TEXT. البلوكات والتظليل بيتقال إنهم مش مقروءين.</p>' +
      '<input id="dxfFile" type="file" accept=".dxf" class="fileinput">' +
      '<div id="dxfResult"></div></div>' +
      '<div id="coordBox" class="card">' +
      '<h4>إحداثيات — نقطة أو مضلع</h4>' +
      '<p class="hint">الصق نقطة أو مضلع: سطر لكل نقطة بصيغة <code dir="ltr">lat, lon</code> (3 نقاط على الأقل للأرض).</p>' +
      '<textarea id="coordText" dir="ltr" rows="5" placeholder="31.200100, 29.918700&#10;31.200400, 29.919300&#10;31.199800, 29.919600"></textarea>' +
      '<div class="row"><button id="coordParse" class="btn">اقرأ الإحداثيات</button><button id="coordClear" class="btn ghost">مسح</button></div>' +
      '<div id="coordResult"></div></div>' +

      '<div class="grid2">' + rows + '</div>';
    document.getElementById('coordParse').addEventListener('click', parseCoords);
    document.getElementById('dxfFile').addEventListener('change', function () {
      var f = this.files[0];
      if (f) readDxf(f);
      this.value = '';
    });
    document.getElementById('coordClear').addEventListener('click', function () {
      document.getElementById('coordText').value = '';
      document.getElementById('coordResult').innerHTML = '';
    });
  }

  function dmsToDec(s) {
    s = String(s == null ? '' : s).trim().replace(/[″”]/g, '"').replace(/[′’]/g, "'");
    if (!s) return null;
    var m = s.match(/^([+-]?\d+(?:\.\d+)?)\s*(?:[°d:]|\s)\s*(?:(\d+(?:\.\d+)?)\s*(?:['m:]|\s)\s*)?(?:(\d+(?:\.\d+)?)\s*(?:"|''|s)?\s*)?([NSEWnsew]?)$/);
    if (!m) { var f = parseFloat(s); return isNaN(f) ? null : f; }
    var d = parseFloat(m[1]) || 0, mi = m[2] ? parseFloat(m[2]) : 0, se = m[3] ? parseFloat(m[3]) : 0;
    var v = Math.abs(d) + mi / 60 + se / 3600;
    if (d < 0) v = -v;
    var h = (m[4] || '').toUpperCase();
    if (h === 'S' || h === 'W') v = -Math.abs(v);
    if (h === 'N' || h === 'E') v = Math.abs(v);
    return v;
  }

  function parseCoords() {
    var ta = document.getElementById('coordText');
    var txt = (ta && ta.value) || '';
    var out = document.getElementById('coordResult');
    var pts = [], bad = [], swapped = 0;
    txt.split(/[\n;]+/).forEach(function (line, i) {
      line = line.trim();
      if (!line) return;
      var raw = line.split(/\s*[,،]\s*/);
      if (raw.length < 2) raw = line.split(/\s+(?=[NSEWnsew]?\s*[+-]?\d|$)/);
      if (raw.length < 2) raw = line.split(/\s+/);
      var lat = dmsToDec(raw[0]), lon = dmsToDec(raw[1]);
      var acc = null;
      if (raw[2] != null) { var a = parseFloat(String(raw[2]).replace(/[^\d.\-]/g, '')); if (!isNaN(a) && a > 0) acc = a; }
      if (lat == null || lon == null || isNaN(lat) || isNaN(lon)) { bad.push(i + 1); return; }
      if (Math.abs(lat) > 90 && Math.abs(lon) <= 90) { var t = lat; lat = lon; lon = t; swapped++; }
      if (Math.abs(lat) > 90 || Math.abs(lon) > 180) { bad.push(i + 1); return; }
      var p = { lat: lat, lon: lon };
      if (acc != null) p.acc_m = acc;
      pts.push(p);
    });
    if (bad.length) { out.innerHTML = '<div class="warn">سطر مش مقروء: ' + bad.join('، ') + ' — الصيغ المقبولة: 31.2, 29.9 · 31 12 34.5 N, 29 55 12 E · أو مع دقة ثالثة: 31.2, 29.9, 8</div>'; return; }
    if (!pts.length) { out.innerHTML = '<div class="warn">مفيش إحداثيات</div>'; return; }
    if (pts.length === 1) {
      out.innerHTML = '<div class="card small"><b>نقطة واحدة</b><div class="kv"><span>الإحداثي</span><span dir="ltr">' + pts[0].lat.toFixed(6) + ', ' + pts[0].lon.toFixed(6) + '</span></div>' +
        '<p class="hint">نقطة لوحدها مش بتحدد أرض. محتاج 3 نقاط على الأقل لمسودة حدود.</p></div>';
      return;
    }
    var ref = { lat: 0, lon: 0 };
    pts.forEach(function (p) { ref.lat += p.lat / pts.length; ref.lon += p.lon / pts.length; });
    var proj = G.geoProject(pts, ref);
    var local = proj.pts;
    var areaEll = G.geoAreaEllipsoidal(pts);
    var areaPlan = Math.abs(G.polygonArea(local));
    var areaSph = G.geoAreaSpherical(pts);
    var sides = pts.map(function (p, i) {
      var q = pts[(i + 1) % pts.length];
      return { n: i + 1, len: G.geoDistance(p, q), brg: G.geoBearing(p, q) };
    });
    app._coordDraft = { pts: local, geo: pts, area: areaEll, area_plan: areaPlan, sides: sides, ref: ref, params: proj.params };
    var rows = sides.map(function (s) {
      return '<tr><td>' + s.n + '</td><td dir="ltr">' + s.len.toFixed(2) + '</td><td dir="ltr">' + s.brg.toFixed(1) + '°</td></tr>';
    }).join('');
    var worst = 0, withAcc = 0;
    pts.forEach(function (p) { if (p.acc_m) { withAcc++; worst = Math.max(worst, p.acc_m); } });
    var diff = areaEll > 0 ? Math.abs(areaPlan - areaEll) / areaEll : 0;
    var warn = '';
    if (diff > 0.001) {
      warn = '<div class="warn" style="margin:6px 0">المساحة الجيوديسية ' + areaEll.toFixed(2) + ' م² والمسوية ' + areaPlan.toFixed(2) +
        ' م² — الفرق ' + (diff * 100).toFixed(2) + '% (أكبر من 0.1%). متقبلهاش قبل ما تراجع النقط.</div>';
    }
    if (withAcc && worst > 10) {
      warn += '<div class="warn" style="margin:6px 0">أسوأ نقطة دقتها ±' + worst.toFixed(1) + ' م — ده أكبر من 10 م، والمساحة ممكن تفرق مئات الأمتار.</div>';
    }
    out.innerHTML =
      '<div class="card small draft">' +
      '<div class="drafttag">مسودة — محتاجة تأكيدك</div>' +
      '<div class="kv"><span>عدد النقاط</span><span>' + pts.length + (swapped ? ' · ' + swapped + ' سطر اتقرأ lon,lat واتصلّح' : '') + '</span></div>' +
      '<div class="kv"><span>المساحة الجيوديسية (الرسمية)</span><span><b>' + areaEll.toFixed(2) + ' م²</b> · ' + (areaEll / 4200.833).toFixed(4) + ' فدان</span></div>' +
      '<div class="kv"><span>المساحة المستوية (الرسمة)</span><span>' + areaPlan.toFixed(2) + ' م² · الفرق ' + (diff * 100).toFixed(3) + '%</span></div>' +
      '<div class="kv"><span>المساحة الكروية (للمقارنة بس)</span><span>' + areaSph.toFixed(2) + ' م²</span></div>' +
      (withAcc ? '<div class="kv"><span>الدقة</span><span>' + withAcc + ' نقطة بدقتها · أسوأها ±' + worst.toFixed(1) + ' م</span></div>' : '<div class="kv"><span>الدقة</span><span>مش مذكورة — مفيش دقة مسجلة</span></div>') +
      warn +
      '<table class="mini"><thead><tr><th>ضلع</th><th>الطول (م)</th><th>الاتجاه</th></tr></thead><tbody>' + rows + '</tbody></table>' +
      '<div class="mut" style="font-size:11px;margin-top:6px">الإسقاط: ' + esc(proj.params.method) + ' · أصل <bdi dir="ltr">' + proj.params.lat0 + ', ' + proj.params.lon0 +
      '</bdi> · تقارب ' + proj.params.convergence_deg_at_farthest_point + '° · أبعد نقطة ' + proj.params.max_distance_from_origin_m + ' م</div>' +
      '<div class="row"><button id="coordAccept" class="btn">اقبلها كحدود أرض</button><button id="coordReject" class="btn ghost">إلغاء</button></div>' +
      '<p class="hint">لو قبلتها، الحدود بتترسم على اللوحة بمقياس متر محلي، وكل حقل في التصدير بيقول إن مصدره الإحداثيات دي.</p>' +
      '</div>';
    document.getElementById('coordAccept').addEventListener('click', acceptCoords);
    document.getElementById('coordReject').addEventListener('click', function () {
      app._coordDraft = null; out.innerHTML = '';
    });
  }

  function acceptCoords() {
    var d = app._coordDraft;
    if (!d) return;
    var e = M.E.polyline(app.doc, d.pts, true, 'plot');
    e.intake = {
      kind: 'coordinates', points: d.geo,
      area_m2_ellipsoidal: +d.area.toFixed(2),
      area_m2_planar: +d.area_plan.toFixed(2),
      area_difference_pct: d.area > 0 ? +(Math.abs(d.area_plan - d.area) / d.area * 100).toFixed(4) : null,
      projection: d.params,
      ref: d.ref, accepted_at: new Date().toISOString(),
      source_note: 'إحداثيات أدخلها المستخدم — المساحة الجيوديسية هي الرقم الرسمي، والمستوية رقم الرسمة'
    };
    var existing = M.plotEntity(app.doc);
    app.commit([e], existing ? { remove: [existing.id] } : null);
    global.Renderer.fit(d.pts, 50);
    app.toggleSheet('sheetMain', false);
    app.toast('حدود الأرض اترسمت من الإحداثيات — راجعها على اللوحة');
    document.getElementById('coordResult').innerHTML = '';
    app._coordDraft = null;
  }

  /* ---------- DXF: parse, report, preview, then accept ---------- */
  function readDxf(file) {
    var out = document.getElementById('dxfResult');
    out.innerHTML = '<div class="hint">بيقرأ الملف…</div>';
    var rd = new FileReader();
    rd.onload = function () {
      var res = global.Dxf.parse(String(rd.result));
      app._dxf = { res: res, file: file.name, usePlot: true };
      renderDxfReport();
    };
    rd.onerror = function () { out.innerHTML = '<div class="warn">الملف مش مقروء</div>'; };
    rd.readAsText(file);
  }

  function renderDxfReport() {
    var out = document.getElementById('dxfResult');
    var d = app._dxf;
    if (!d) return;
    var res = d.res;
    if (!res.ok) {
      out.innerHTML = '<div class="warn">' + res.warnings.map(esc).join('<br>') + '</div>' +
        (res.report.length ? '<table class="mini"><tbody>' + res.report.map(function (r) {
          return '<tr><td dir="ltr">' + esc(r.type) + '</td><td>' + r.count + '</td><td>' + esc(r.note) + '</td></tr>';
        }).join('') + '</tbody></table>' : '');
      return;
    }
    var u = res.units;
    var rows = res.report.map(function (r) {
      var label = r.status === 'read' ? 'اتقرأ' : (r.status === 'partial' ? 'جزئي' : 'مش مقروء');
      var cls = r.status === 'read' ? 'ok' : 'wait';
      return '<tr><td dir="ltr">' + esc(r.type) + '</td><td>' + r.count + '</td>' +
        '<td><span class="tag ' + cls + '">' + label + '</span></td>' +
        '<td class="note">' + esc(r.note) + '</td></tr>';
    }).join('');
    var cand = global.Dxf.plotCandidate(res.entities);
    out.innerHTML =
      '<div class="card small draft">' +
      '<div class="drafttag">مسودة — محتاجة تأكيدك</div>' +
      '<div class="kv"><span>الملف</span><span dir="ltr">' + esc(d.file) + '</span></div>' +
      '<div class="kv"><span>الوحدة</span><span>' + esc(u.name) + ' (1 = ' + u.metres_per_unit + ' م)' + (u.assumed ? ' — <b>افتراض</b>' : '') + '</span></div>' +
      '<div class="kv"><span>عناصر اتقرأت</span><span><b>' + res.entities.length + '</b></span></div>' +
      (cand ? '<div class="kv"><span>أكبر مضلع مقفول</span><span><b>' + cand.area_m2.toFixed(2) + ' م²</b> — مرشح لحدود الأرض</span></div>' : '') +
      (res.warnings.length ? '<div class="warn">' + res.warnings.map(esc).join('<br>') + '</div>' : '') +
      '<table class="mini"><thead><tr><th>النوع</th><th>العدد</th><th>الحالة</th><th>ملاحظة</th></tr></thead><tbody>' + rows + '</tbody></table>' +
      '<div class="row">' + (cand ? '<label class="chk"><input type="checkbox" id="dxfUsePlot" checked> استخدم أكبر مضلع كحدود أرض</label>' : '') + '</div>' +
      '<div class="row"><button id="dxfPreview" class="btn ghost">معاينة على اللوحة</button>' +
      '<button id="dxfAccept" class="btn">أضفها للرسمة</button>' +
      '<button id="dxfCancel" class="btn ghost">إلغاء</button></div>' +
      '<p class="hint">المعاينة بالأزرق = مش متسجلة. مفيش حاجة بتتحفظ غير لما تضغط «أضفها للرسمة».</p>' +
      '</div>';
    var cb = document.getElementById('dxfUsePlot');
    if (cb) cb.addEventListener('change', function () { app._dxf.usePlot = cb.checked; });
    document.getElementById('dxfPreview').addEventListener('click', previewDxf);
    document.getElementById('dxfAccept').addEventListener('click', acceptDxf);
    document.getElementById('dxfCancel').addEventListener('click', function () {
      app.setPreview([]); app._dxf = null; out.innerHTML = '';
    });
  }

  function draftEntities() {
    var d = app._dxf;
    if (!d) return [];
    return d.res.entities.map(function (e, i) {
      var base = { id: 'dxf' + i, layer: e.layer };
      if (e.type === 'line') return Object.assign(base, { type: 'line', p1: e.p1, p2: e.p2 });
      if (e.type === 'polyline') return Object.assign(base, { type: 'polyline', pts: e.pts, closed: e.closed, role: null });
      if (e.type === 'circle') return Object.assign(base, { type: 'circle', c: e.c, r: e.r });
      if (e.type === 'arc') return Object.assign(base, { type: 'arc', c: e.c, r: e.r, a0: e.a0, a1: e.a1 });
      if (e.type === 'text') return Object.assign(base, { type: 'text', p: e.p, text: e.text, height: e.height || 0.35, rot: e.rot || 0, kind: e.kind || 'note', elev: e.elev });
      return null;
    }).filter(Boolean);
  }

  function previewDxf() {
    var list = draftEntities();
    var d = app._dxf;
    if (d && d.usePlot) {
      var cand = global.Dxf.plotCandidate(d.res.entities);
      if (cand) list.forEach(function (x) { if (x.pts === cand.entity.pts) x.role = 'plot'; });
    }
    app.setPreview(list);
    if (d && d.res.bounds) {
      global.Renderer.fit([{ x: d.res.bounds.minX, y: d.res.bounds.minY }, { x: d.res.bounds.maxX, y: d.res.bounds.maxY }], 40);
    }
    app.toggleSheet('sheetMain', false);
    app.toast('معاينة DXF — أزرق = مش متسجل');
  }

  function acceptDxf() {
    var d = app._dxf;
    if (!d) return;
    var M = global.Model;
    var made = [];
    var cand = d.usePlot ? global.Dxf.plotCandidate(d.res.entities) : null;
    var existingPlot = M.plotEntity(app.doc);
    d.res.entities.forEach(function (e) {
      if (e.type === 'line') made.push(M.E.line(app.doc, e.p1, e.p2, e.layer));
      else if (e.type === 'polyline') {
        var isPlot = cand && cand.entity === e;
        made.push(M.E.polyline(app.doc, e.pts, e.closed, isPlot ? 'plot' : null));
      }
      else if (e.type === 'circle') made.push(M.E.circle(app.doc, e.c, e.r));
      else if (e.type === 'arc') made.push(M.E.arc(app.doc, e.c, e.r, e.a0, e.a1));
      else if (e.type === 'text') made.push(M.E.text(app.doc, e.p, e.text, { height: e.height, rot: e.rot, kind: e.kind, elev: e.elev }));
    });
    made.forEach(function (m) {
      if (cand && m.role === 'plot') {
        m.intake = { kind: 'dxf', file: d.file, read_at: new Date().toISOString(), units: d.res.units, source_note: 'مقروء من DXF — الحدود مش مرسومة بالإيد' };
      }
    });
    app.commit(made, existingPlot && cand ? { remove: [existingPlot.id] } : null);
    app.setPreview([]);
    if (d.res.bounds) global.Renderer.fit([{ x: d.res.bounds.minX, y: d.res.bounds.minY }, { x: d.res.bounds.maxX, y: d.res.bounds.maxY }], 40);
    app.toggleSheet('sheetMain', false);
    app.toast('DXF اتضاف: ' + made.length + ' عنصر');
    app._dxf = null;
    var out = document.getElementById('dxfResult');
    if (out) out.innerHTML = '<div class="hint">اتضاف للرسمة: ' + made.length + ' عنصر. راجعها على اللوحة.</div>';
  }

  /* files that arrive from the file picker: reported honestly, never guessed */
  function handleFiles(files) {
    if (!files || !files.length) return;
    var f = files[0];
    var ext = (f.name.split('.').pop() || '').toLowerCase();
    var map = { dxf: 'dxf', dwg: 'dwg', pdf: 'pdf', docx: 'docx', xlsx: 'xlsx', csv: 'csv', png: 'image', jpg: 'image', jpeg: 'image', webp: 'image' };
    var kind = map[ext] || 'unknown';
    var msg;
    if (kind === 'dwg') msg = 'DWG مش بينفك في المتصفح — حوّله DXF من AutoCAD (Save As → DXF) وارفعه تاني. مفيش تخمين.';
    else if (kind === 'dxf') { readDxf(f); return; }
    else if (kind === 'image') { addUnderlay(f); return; }
    else if (kind === 'pdf') msg = 'قراءة PDF لسه مش مبنية. PDF ممسوح ضوئيًا محتاج OCR كمان.';
    else msg = 'قراءة ' + ext.toUpperCase() + ' لسه مش مبنية.';
    app.toast(msg);
    var pane = document.getElementById('intakePane');
    if (pane) {
      var box = document.getElementById('intakeFileLog') || el('<div id="intakeFileLog" class="card small"></div>');
      pane.insertBefore(box, pane.firstChild);
      var row = el('<div class="kv"><span dir="ltr">' + esc(f.name) + ' · ' + Math.round(f.size / 1024) + ' KB</span><span class="tag wait">مقروء كاسم بس</span></div>');
      box.appendChild(row);
    }
  }

  /* ---------- 2.7.0: صورة تحت الرسم + معايرة من نقطتين بمسافة معلومة ---------- */
  var calState = null;

  function downscale(file, cb) {
    var fr = new FileReader();
    fr.onload = function () {
      var img = new Image();
      img.onload = function () {
        var max = 1600;
        var k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
        var w = Math.round(img.naturalWidth * k), h = Math.round(img.naturalHeight * k);
        var cv = document.createElement('canvas');
        cv.width = w; cv.height = h;
        cv.getContext('2d').drawImage(img, 0, 0, w, h);
        var src;
        try { src = cv.toDataURL('image/jpeg', 0.82); } catch (e) { src = fr.result; }
        cb(src, w, h);
      };
      img.onerror = function () { app.toast('الصورة مش مقروءة'); };
      img.src = fr.result;
    };
    fr.onerror = function () { app.toast('الملف مش مقروء'); };
    fr.readAsDataURL(file);
  }

  function addUnderlay(file) {
    if (!file) return;
    downscale(file, function (src, w, h) {
      var doc = app.doc;
      if (!doc.images) doc.images = [];
      var c = global.Renderer.s2w({ x: global.Renderer.size.w / 2, y: global.Renderer.size.h / 2 });
      var wm = 20, hm = wm * h / w;
      var im = {
        id: 'img' + Math.random().toString(36).slice(2, 7), src: src, px_w: w, px_h: h,
        x: c.x - wm / 2, y: c.y - hm / 2, w: wm, h: hm, rot: 0, opacity: 0.55, visible: true,
        source_note: 'صورة أدخلها المستخدم كطبقة تحت الرسم — مش مقروءة كأرقام'
      };
      doc.images.push(im);
      app.commit(null, {});
      global.Renderer.fit([{ x: im.x, y: im.y }, { x: im.x + im.w, y: im.y + im.h }], 40);
      renderUnderList();
      app.toast('الصورة اتحطت تحت الرسم — اضغط «عاير» وحدد نقطتين بمسافة معلومة');
    });
  }

  function renderUnderList() {
    var box = document.getElementById('underList');
    if (!box) return;
    var ims = (app.doc.images || []);
    if (!ims.length) { box.innerHTML = '<p class="hint">مفيش صورة تحت الرسم.</p>'; return; }
    box.innerHTML = ims.map(function (im, i) {
      var cal = im.calibrated ? ' · معايرة: ' + im.calibrated.real_distance_m + ' م' : ' · مش معايرة';
      return '<div class="kv" style="align-items:center;gap:6px;flex-wrap:wrap">' +
        '<span>صورة ' + (i + 1) + ' · <bdi dir="ltr">' + (Math.round(im.w * 100) / 100) + ' × ' + (Math.round(im.h * 100) / 100) + ' م</bdi>' + esc(cal) + '</span>' +
        '<span style="display:flex;gap:6px">' +
        '<button class="btn small" data-undercal="' + im.id + '" type="button">عاير</button>' +
        '<button class="btn small ghost" data-undertog="' + im.id + '" type="button">' + (im.visible === false ? 'إظهار' : 'إخفاء') + '</button>' +
        '<button class="btn small ghost" data-underdel="' + im.id + '" type="button">حذف</button>' +
        '</span></div>' +
        '<input type="range" min="0.1" max="1" step="0.05" value="' + (im.opacity == null ? 0.55 : im.opacity) + '" data-underop="' + im.id + '" style="width:100%">';
    }).join('');
    [].forEach.call(box.querySelectorAll('[data-undercal]'), function (b) {
      b.onclick = function () { startCal(b.getAttribute('data-undercal')); };
    });
    [].forEach.call(box.querySelectorAll('[data-undertog]'), function (b) {
      b.onclick = function () {
        var im = (app.doc.images || []).filter(function (x) { return x.id === b.getAttribute('data-undertog'); })[0];
        if (im) { im.visible = (im.visible === false); app.commit(null, {}); renderUnderList(); }
      };
    });
    [].forEach.call(box.querySelectorAll('[data-underdel]'), function (b) {
      b.onclick = function () {
        var id = b.getAttribute('data-underdel');
        app.doc.images = (app.doc.images || []).filter(function (x) { return x.id !== id; });
        app.commit(null, {}); renderUnderList();
      };
    });
    [].forEach.call(box.querySelectorAll('[data-underop]'), function (b) {
      b.oninput = function () {
        var im = (app.doc.images || []).filter(function (x) { return x.id === b.getAttribute('data-underop'); })[0];
        if (im) { im.opacity = parseFloat(b.value); app.commit(null, {}); }
      };
    });
  }

  function setCalText() {
    var c = document.getElementById('calCount');
    if (c) c.textContent = (calState ? calState.pts.length : 0) + ' / 2';
  }
  function startCal(id) {
    calState = { imgId: id, pts: [] };
    var layer = document.getElementById('calLayer');
    var info = document.getElementById('underCalib');
    if (layer) layer.style.display = 'block';
    if (info) info.style.display = 'block';
    setCalText();
    app.toast('اضغط نقطتين على الصورة — النقطتين اللي تعرف المسافة الحقيقية بينهم');
  }
  function endCal() {
    calState = null;
    var layer = document.getElementById('calLayer');
    var info = document.getElementById('underCalib');
    if (layer) layer.style.display = 'none';
    if (info) info.style.display = 'none';
  }
  function applyCal() {
    if (!calState || calState.pts.length < 2) { app.toast('محتاج نقطتين على الصورة'); return; }
    var inp = document.getElementById('calDist');
    var d = inp ? parseFloat(inp.value) : NaN;
    if (!(d > 0)) { app.toast('اكتب المسافة الحقيقية بالمتر'); return; }
    var im = (app.doc.images || []).filter(function (x) { return x.id === calState.imgId; })[0];
    if (!im) { endCal(); return; }
    var p1 = calState.pts[0], p2 = calState.pts[1];
    var cur = Math.sqrt(Math.pow(p2.x - p1.x, 2) + Math.pow(p2.y - p1.y, 2));
    if (cur < 1e-6) { app.toast('النقطتين فوق بعض — اضغط نقطتين متباعدين'); return; }
    var k = d / cur;
    im.w = im.w * k; im.h = im.h * k;
    im.x = p1.x - (p1.x - im.x) * k;
    im.y = p1.y - (p1.y - im.y) * k;
    im.calibrated = {
      at: new Date().toISOString(), real_distance_m: d, scale_k: +k.toFixed(6),
      drawn_distance_m: +cur.toFixed(3), from: 'two points clicked by the user'
    };
    app.commit(null, {});
    renderUnderList();
    endCal();
    app.toast('الصورة اتعايرت: ' + d + ' م بين النقطتين');
  }

  function wireUnderlay() {
    var layer = document.getElementById('calLayer');
    if (layer) {
      layer.addEventListener('click', function (e) {
        if (!calState) return;
        var cv = document.getElementById('cv');
        var r = cv.getBoundingClientRect();
        calState.pts.push(global.Renderer.s2w({ x: e.clientX - r.left, y: e.clientY - r.top }));
        setCalText();
        if (calState.pts.length >= 2) app.toast('اكتب المسافة الحقيقية واضغط «عاير الصورة»');
      });
    }
    var b = document.getElementById('calApply'); if (b) b.onclick = applyCal;
    var c2 = document.getElementById('calCancel'); if (c2) c2.onclick = endCal;
    var f = document.getElementById('underFile');
    if (f) f.onchange = function () { if (f.files && f.files[0]) addUnderlay(f.files[0]); f.value = ''; };
    renderUnderList();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wireUnderlay);
  else wireUnderlay();

  /* ---------- 2.7.0: صفحة PDF تحت الرسم عبر pdf.js (نفس مسار الصورة) ---------- */
  function pdfMsg(t) { var e = document.getElementById('pdfMsg'); if (e) e.textContent = t || ''; }

  function addPdfPage(file, pageNum) {
    if (!file) { pdfMsg('اختار ملف PDF الأول'); return; }
    if (!global.pdfjsLib) { pdfMsg('مكتبة PDF مش محمّلة — راجع pdfjs/'); return; }
    /* الـworker لازم يتحدد صراحة قبل getDocument، وإلا pdf.js بيرمي من غير ما حد يمسك الاستثناء */
    try {
      if (global.pdfjsLib.GlobalWorkerOptions) {
        global.pdfjsLib.GlobalWorkerOptions.workerSrc = 'pdfjs/pdf.worker.min.js';
      }
    } catch (e) { pdfMsg('مش قادر أحدد worker الـPDF: ' + ((e && e.message) || e)); return; }
    pdfMsg('بيقرأ الملف…');
    var fr = new FileReader();
    fr.onerror = function () { pdfMsg('الملف مش مقروء'); };
    fr.onload = function () {
      var task;
      try {
        task = global.pdfjsLib.getDocument({ data: new Uint8Array(fr.result), workerSrc: 'pdfjs/pdf.worker.min.js' });
      } catch (e) {
        pdfMsg('PDF مش مقروء: ' + ((e && e.message) || e)); return;
      }
      task.promise.then(function (pdf) {
        var n = Math.max(1, Math.min(pdf.numPages, parseInt(pageNum, 10) || 1));
        return pdf.getPage(n).then(function (page) {
          var vp = page.getViewport({ scale: 2 });
          var cv = document.createElement('canvas');
          cv.width = Math.round(vp.width); cv.height = Math.round(vp.height);
          return page.render({ canvasContext: cv.getContext('2d'), viewport: vp }).promise.then(function () {
            return new Promise(function (res) {
              cv.toBlob(function (b) {
                if (!b) { pdfMsg('الصفحة مش قابلة للتحويل لصورة'); res(); return; }
                var f = new File([b], 'pdf-page-' + n + '.png', { type: 'image/png' });
                addUnderlay(f);
                setTimeout(function () {
                  var ims = app.doc.images || [];
                  var im = ims[ims.length - 1];
                  if (im) {
                    im.pdf = { file: file.name, page: n, pages: pdf.numPages, rendered_at: new Date().toISOString() };
                    app.commit(null, {});
                    renderUnderList();
                    pdfMsg('اتضافت صفحة ' + n + ' من ' + pdf.numPages + ' — عاير المقاس من نقطتين.');
                  } else {
                    pdfMsg('الصفحة اترسمت بس الطبقة ما اتضافتش');
                  }
                  res();
                }, 800);
              }, 'image/png');
            });
          });
        });
      }).catch(function (e) {
        pdfMsg('PDF مش مقروء: ' + ((e && e.message) || e));
        try { console.error('pdf', e); } catch (x) { }
      });
    };
    fr.readAsArrayBuffer(file);
  }

  (function wirePdf() {
    var btn = document.getElementById('pdfAdd');
    if (btn) btn.onclick = function () {
      var f = document.getElementById('pdfFile');
      var p = document.getElementById('pdfPage');
      if (!f || !f.files || !f.files[0]) { pdfMsg('اختار ملف PDF الأول'); return; }
      addPdfPage(f.files[0], p ? p.value : 1);
    };
    var inp = document.getElementById('pdfFile');
    if (inp) inp.onchange = function () { pdfMsg(inp.files && inp.files[0] ? ('جاهز: ' + inp.files[0].name) : ''); };
  })();

  /* ---------- 2.7.0: حالة الطبقة الـnative — مفيش فشل صامت ---------- */
  var NATIVE_TEXT = {
    'chooser-opened': 'اتفتح اختيار الملف — اختار صورة أو PDF',
    'chooser-cancelled': 'اختيار الملف اتقفل من غير ما تختار حاجة',
    'geo:asking': 'بيطلب إذن الموقع…',
    'geo:allowed': 'إذن الموقع: مسموح',
    'geo:denied': 'إذن الموقع: مرفوض — من إعدادات التطبيق تقدر تسمحه',
    'geo:unavailable': 'الموقع مش متاح على الجهاز ده'
  };
  function nativeState(msg) {
    var el = document.getElementById('nativeStateText');
    if (!el) return;
    var key = String(msg || '');
    var txt = NATIVE_TEXT[key] || key;
    if (key.indexOf('file:error') === 0) txt = 'خطأ في الملف: ' + key.slice(11).trim();
    if (key.indexOf('geo:error') === 0) txt = 'خطأ في الموقع: ' + key.slice(10).trim();
    el.textContent = txt || '—';
    el.style.color = (key.indexOf('error') >= 0 || key === 'geo:denied') ? '#a01a1a' : '';
  }
  global.cnNative = nativeState;

  global.Intake = { FORMATS: FORMATS, render: renderFormats, handleFiles: handleFiles, parseCoords: parseCoords, readDxf: readDxf, addUnderlay: addUnderlay, renderUnderList: renderUnderList, startCal: startCal, applyCal: applyCal, addPdfPage: addPdfPage };
})(typeof window !== 'undefined' ? window : globalThis);
