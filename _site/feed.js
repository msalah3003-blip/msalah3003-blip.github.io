/* قائمة المقالات في صفحة القناة: مصدر واحد بيجمع الاتنين.
   1) فيد بلوجر الحي (JSONP).
   2) سجل المقالات على GitHub Pages: empire-app/data/articles.json
   القائمة الثابتة المكتوبة في الصفحة بتفضل كـfallback لو المصدرين ما ردّوش. */
(function () {
  var box = document.getElementById('feed-arts');
  if (!box) return;
  var blog = box.getAttribute('data-blog') || '';
  if (blog === 'none') blog = '';
  var mode = box.getAttribute('data-mode') || 'arts';
  var LIMIT = parseInt(box.getAttribute('data-limit') || '10', 10) || 10;
  /* موقع من غير مدونة: نطابق صفوف السجل باسم الموقع من المسار أو من data-site */
  var site = box.getAttribute('data-site') || blog ||
             (location.pathname.split('/').filter(Boolean)[0] || '');
  var REGISTRY = 'https://msalah3003-blip.github.io/empire-app/data/articles.json';
  var months = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];

  var esc = function (s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  };
  var iso = function (s) {
    return s.replace(/[A-Za-z][A-Za-z0-9]*(?:[ .'\-][A-Za-z0-9]+)*/g, function (m) {
      return '<bdi dir="ltr">' + m + '</bdi>';
    });
  };
  var fmt = function (d) {
    if (!d) return '';
    var p = String(d).slice(0, 10).split('-');
    return p.length === 3 ? (+p[2]) + ' ' + months[(+p[1]) - 1] + ' ' + p[0] : '';
  };
  var ts = function (d) {
    var t = Date.parse(String(d || '').slice(0, 10) + 'T00:00:00Z');
    return isNaN(t) ? 0 : t;
  };

  var items = [];
  var waiting = blog ? 2 : 1;

  function render() {
    if (!items.length) return; // keep the fallback list already in the page
    items.sort(function (a, b) { return (b.ts || 0) - (a.ts || 0); });
    var seen = {}, out = '', n = 0;
    for (var i = 0; i < items.length && n < LIMIT; i++) {
      var it = items[i];
      if (!it.link || !it.title || seen[it.link]) continue;
      seen[it.link] = 1;
      n++;
      if (mode === 'list') {
        out += '<li><a href="' + esc(it.link) + '">' + iso(esc(it.title)) + '</a> <span class="note">' + it.date + '</span></li>';
      } else {
        out += '<a href="' + esc(it.link) + '"' + (it.ext ? ' target="_blank" rel="noopener"' : '') +
               '><strong>' + iso(esc(it.title)) + '</strong><span>' + it.date + '</span></a>';
      }
    }
    if (out) box.innerHTML = out;
  }

  function done() {
    waiting--;
    if (waiting <= 0) render();
  }

  /* ---- 1) فيد بلوجر ---- */
  var cb = 'owFeed' + Math.floor(Math.random() * 1e9);
  var el = document.createElement('script');
  var fired = false;
  var finish = function () { if (!fired) { fired = true; done(); } };
  var timer = setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); finish(); }, 7000);
  window[cb] = function (data) {
    clearTimeout(timer);
    if (el.parentNode) el.parentNode.removeChild(el);
    try {
      var entries = (data && data.feed && data.feed.entry) || [];
      for (var i = 0; i < entries.length && i < 10; i++) {
        var e = entries[i], link = '', L = e.link || [];
        for (var j = 0; j < L.length; j++) { if (L[j].rel === 'alternate') { link = L[j].href; break; } }
        var title = e.title && e.title.$t;
        if (!link || !title) continue;
        var pub = (e.published && e.published.$t) || '';
        items.push({ title: title, link: link, date: fmt(pub), ts: ts(pub), ext: true });
      }
    } catch (err) { /* ignore, registry still renders */ }
    finish();
  };
  el.onerror = function () { clearTimeout(timer); if (el.parentNode) el.parentNode.removeChild(el); finish(); };
  if (!blog) {
    finish();
  } else {
    el.src = 'https://' + blog + '.blogspot.com/feeds/posts/default?alt=json-in-script&max-results=10&callback=' + cb;
    document.body.appendChild(el);
  }

  /* ---- 2) سجل المقالات على Pages ---- */
  var gotRegistry = false;
  var registryDone = function () { if (!gotRegistry) { gotRegistry = true; done(); } };
  try {
    fetch(REGISTRY, { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var list = (d && d.articles) || [];
        for (var i = 0; i < list.length; i++) {
          var a = list[i];
          if (!a || !a.title || !a.link) continue;
          if (site && a.site !== site && a.blog !== site) continue;
          items.push({ title: a.title, link: a.link, date: fmt(a.published_at), ts: ts(a.published_at), ext: false });
        }
        registryDone();
      })
      .catch(registryDone);
  } catch (err) { registryDone(); }
})();
