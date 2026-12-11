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

  function parseCoords() {
    var txt = document.getElementById('coordText').value || '';
    var out = document.getElementById('coordResult');
    var pts = [], bad = [];
    txt.split(/[\n;]+/).forEach(function (line, i) {
      line = line.trim();
      if (!line) return;
      var m = line.match(/^\s*(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)\s*$/);
      if (!m) { bad.push(i + 1); return; }
      var lat = parseFloat(m[1]), lon = parseFloat(m[2]);
      if (Math.abs(lat) > 90 || Math.abs(lon) > 180) { bad.push(i + 1); return; }
      pts.push({ lat: lat, lon: lon });
    });
    if (bad.length) { out.innerHTML = '<div class="warn">سطر مش مقروء: ' + bad.join('، ') + ' — الصيغة lat, lon</div>'; return; }
    if (!pts.length) { out.innerHTML = '<div class="warn">مفيش إحداثيات</div>'; return; }
    if (pts.length === 1) {
      out.innerHTML = '<div class="card small"><b>نقطة واحدة</b><div class="kv"><span>الإحداثي</span><span dir="ltr">' + pts[0].lat.toFixed(6) + ', ' + pts[0].lon.toFixed(6) + '</span></div>' +
        '<p class="hint">نقطة لوحدها مش بتحدد أرض. محتاج 3 نقاط على الأقل لمسودة حدود.</p></div>';
      return;
    }
    var ref = { lat: 0, lon: 0 };
    pts.forEach(function (p) { ref.lat += p.lat / pts.length; ref.lon += p.lon / pts.length; });
    var local = G.geoToLocal(pts, ref);
    var area = G.geoArea(pts);
    var sides = pts.map(function (p, i) {
      var q = pts[(i + 1) % pts.length];
      return { n: i + 1, len: G.geoDistance(p, q), brg: G.geoBearing(p, q) };
    });
    app._coordDraft = { pts: local, geo: pts, area: area, sides: sides, ref: ref };
    var rows = sides.map(function (s) {
      return '<tr><td>' + s.n + '</td><td dir="ltr">' + s.len.toFixed(2) + '</td><td dir="ltr">' + s.brg.toFixed(1) + '°</td></tr>';
    }).join('');
    out.innerHTML =
      '<div class="card small draft">' +
      '<div class="drafttag">مسودة — محتاجة تأكيدك</div>' +
      '<div class="kv"><span>عدد النقاط</span><span>' + pts.length + '</span></div>' +
      '<div class="kv"><span>المساحة (جيوديسية)</span><span><b>' + area.toFixed(2) + ' م²</b> · ' + (area / 4200.833).toFixed(4) + ' فدان</span></div>' +
      '<div class="kv"><span>المصدر</span><span>إحداثيات أدخلتها بنفسك (lat/lon) — محسوبة من الأرقام دي</span></div>' +
      '<table class="mini"><thead><tr><th>ضلع</th><th>الطول (م)</th><th>الاتجاه</th></tr></thead><tbody>' + rows + '</tbody></table>' +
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
    // rotate so that north (bearing 0 in lat/lon terms) points up on the canvas
    var e = M.E.polyline(app.doc, d.pts, true, 'plot');
    e.intake = {
      kind: 'coordinates', points: d.geo, area_m2: +d.area.toFixed(2),
      ref: d.ref, accepted_at: new Date().toISOString(),
      source_note: 'إحداثيات أدخلها المستخدم — المساحة والأطوال محسوبة جيوديسيًا'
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
    else if (kind === 'image') msg = 'قراءة الصور محتاجة موديل رؤية — لسه مش متوصل. مفيش حدود هتتخمن من الصورة.';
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

  global.Intake = { FORMATS: FORMATS, render: renderFormats, handleFiles: handleFiles, parseCoords: parseCoords, readDxf: readDxf };
})(typeof window !== 'undefined' ? window : globalThis);
