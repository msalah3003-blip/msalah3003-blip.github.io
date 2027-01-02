/* موسوعة المباني الخضراء — طبقة التفاعل
   مبادئ: تتحسن تدريجيًا (المحتوى يظهر بدون JS)، وتحترم تقليل الحركة. */
(function () {
  var root = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- 1. الوضع الليلي ---------- */
  function applyTheme(t) {
    if (t === 'dark') root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme');
    var b = document.getElementById('themeBtn');
    if (b) b.textContent = t === 'dark' ? '☀︎' : '☾';
  }
  var saved = null;
  try { saved = localStorage.getItem('ge-theme'); } catch (e) {}
  applyTheme(saved === 'dark' ? 'dark' : 'light');
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('#themeBtn');
    if (!b) return;
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('ge-theme', next); } catch (e) {}
    applyTheme(next);
  });

  /* ---------- 2. الظهور عند التمرير ---------- */
  if (!reduce) {
    root.classList.add('js-reveal');
    var els = document.querySelectorAll('[data-reveal], .grid > .card');
    for (var i = 0; i < els.length; i++) {
      els[i].setAttribute('data-reveal', '');
      els[i].style.transitionDelay = Math.min(i % 12, 8) * 35 + 'ms';
    }
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
        });
      }, { rootMargin: '0px 0px -8% 0px', threshold: 0.06 });
      for (var j = 0; j < els.length; j++) io.observe(els[j]);
    } else {
      for (var k = 0; k < els.length; k++) els[k].classList.add('in');
    }
  }

  /* ---------- 3. عدّاد الأرقام في البطاقات ---------- */
  function animate(el) {
    var txt = el.textContent.trim();
    if (!/^\d[\d,]*$/.test(txt)) return;
    var target = parseInt(txt.replace(/,/g, ''), 10);
    if (!target || target > 100000) return;
    var t0 = null, dur = 900;
    function step(ts) {
      if (!t0) t0 = ts;
      var p = Math.min((ts - t0) / dur, 1);
      var v = Math.round(target * (1 - Math.pow(1 - p, 3)));
      el.textContent = v.toLocaleString('en-US');
      if (p < 1) requestAnimationFrame(step);
      else el.textContent = target.toLocaleString('en-US');
    }
    if (!reduce) requestAnimationFrame(step);
  }
  window.addEventListener('load', function () {
    var kp = document.querySelectorAll('.kpi .val');
    for (var i = 0; i < kp.length; i++) animate(kp[i]);
  });

  /* ---------- 4. بحث وفلاتر فهرس المدخلات ---------- */
  function ready() {
    var q = document.getElementById('q');
    if (!q) return;
    var domSel = document.getElementById('fDomain');
    var stSel = document.getElementById('fStatus');
    var cards = Array.prototype.slice.call(document.querySelectorAll('#results .card, #results .srcitem'));
    var groups = Array.prototype.slice.call(document.querySelectorAll('#results .group'));
    var count = document.getElementById('hitCount');
    var empty = document.getElementById('noHits');
    var total = cards.length;
    if (count) count.textContent = total;

    function norm(s) {
      return (s || '').toLowerCase()
        .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
        .replace(/[\u064B-\u0652]/g, '').trim();
    }
    cards.forEach(function (c) {
      c._s = norm(c.getAttribute('data-title') + ' ' + c.getAttribute('data-id') + ' ' + (c.getAttribute('data-keys') || ''));
    });

    function apply() {
      var term = norm(q.value), dom = domSel ? domSel.value : '', st = stSel ? stSel.value : '';
      var shown = 0;
      cards.forEach(function (c) {
        var ok = (!term || c._s.indexOf(term) > -1) &&
                 (!dom || c.getAttribute('data-domain') === dom) &&
                 (!st || c.getAttribute('data-status') === st);
        c.style.display = ok ? '' : 'none';
        if (ok) shown++;
      });
      groups.forEach(function (g) {
        var vis = g.querySelectorAll('.card:not([style*="display: none"])').length;
        g.style.display = vis ? '' : 'none';
      });
      if (count) count.textContent = shown + ' من ' + total;
      var res = document.getElementById('results');
      if (res) res.classList.toggle('narrow', shown > 0 && shown <= 3);
      if (empty) empty.style.display = shown ? 'none' : '';
    }
    ['input', 'change'].forEach(function (ev) {
      q.addEventListener(ev, apply);
      if (domSel) domSel.addEventListener(ev, apply);
      if (stSel) stSel.addEventListener(ev, apply);
    });
    var reset = document.getElementById('fReset');
    if (reset) reset.addEventListener('click', function () {
      q.value = ''; if (domSel) domSel.value = ''; if (stSel) stSel.value = ''; apply();
    });
    apply();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready);
  else ready();
})();
