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
    { id: 'dxf', name: 'DXF', state: 'todo', can: 'نقرأ LINE / LWPOLYLINE / CIRCLE / ARC / TEXT ونبني منها مسودة.', cannot: 'قارئ DXF لسه مش مبني. DWG مش بينفك في المتصفح خالص — حوّله DXF من AutoCAD أو ODA.', note: 'الملف الواحد ممكن يكون فيه طبقات كتير — هنعرضها قبل ما نأكد.' },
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
      '<div id="coordBox" class="card">' +
      '<h4>إحداثيات — الطريق الوحيد الشغال دلوقتي</h4>' +
      '<p class="hint">الصق نقطة أو مضلع: سطر لكل نقطة بصيغة <code dir="ltr">lat, lon</code> (3 نقاط على الأقل للأرض).</p>' +
      '<textarea id="coordText" dir="ltr" rows="5" placeholder="31.200100, 29.918700&#10;31.200400, 29.919300&#10;31.199800, 29.919600"></textarea>' +
      '<div class="row"><button id="coordParse" class="btn">اقرأ الإحداثيات</button><button id="coordClear" class="btn ghost">مسح</button></div>' +
      '<div id="coordResult"></div></div>' +
      '<div class="grid2">' + rows + '</div>';
    document.getElementById('coordParse').addEventListener('click', parseCoords);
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

  /* files that arrive from the file picker: reported honestly, never guessed */
  function handleFiles(files) {
    if (!files || !files.length) return;
    var f = files[0];
    var ext = (f.name.split('.').pop() || '').toLowerCase();
    var map = { dxf: 'dxf', dwg: 'dwg', pdf: 'pdf', docx: 'docx', xlsx: 'xlsx', csv: 'csv', png: 'image', jpg: 'image', jpeg: 'image', webp: 'image' };
    var kind = map[ext] || 'unknown';
    var msg;
    if (kind === 'dwg') msg = 'DWG مش بينفك في المتصفح — حوّله DXF من AutoCAD (Save As → DXF) وارفعه تاني. مفيش تخمين.';
    else if (kind === 'dxf') msg = 'قارئ DXF لسه مش مبني — الملف اتقرأ كاسم بس. الخطوة الجاية: قراءة LINE / LWPOLYLINE / TEXT كمسودة.';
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

  global.Intake = { FORMATS: FORMATS, render: renderFormats, handleFiles: handleFiles, parseCoords: parseCoords };
})(typeof window !== 'undefined' ? window : globalThis);
