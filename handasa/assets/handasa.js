/* هندسة — طبقة تفاعل صغيرة: الوضع الليلي، عدّاد الأرقام، وظهور تدريجي.
   على صفحات الموسوعة فيه site.js بيعمل الوضع الليلي، فبنسيبه هو. */
(function () {
  var root = document.documentElement;
  var hasSiteJs = !!document.querySelector('script[src*="site.js"]');
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* الوضع الليلي */
  function paint(t) {
    if (t === 'dark') root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme');
    var b = document.getElementById('themeBtn');
    if (b) b.textContent = t === 'dark' ? '☀' : '☾';
  }
  if (!hasSiteJs) {
    var saved = null;
    try { saved = localStorage.getItem('hs-theme'); } catch (e) {}
    paint(saved === 'dark' ? 'dark' : 'light');
    document.addEventListener('click', function (ev) {
      var b = ev.target.closest && ev.target.closest('#themeBtn');
      if (!b) return;
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      paint(next);
      try { localStorage.setItem('hs-theme', next); } catch (e) {}
    });
  }

  /* عدّاد الأرقام في شريط الأرقام */
  function countUp(el) {
    var target = parseInt(el.getAttribute('data-count'), 10);
    if (isNaN(target)) return;
    if (reduce) { el.textContent = String(target); return; }
    var start = performance.now(), dur = 900;
    function step(now) {
      var p = Math.min(1, (now - start) / dur);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = String(Math.round(target * eased));
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
  var nums = document.querySelectorAll('[data-count]');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { countUp(en.target); io.unobserve(en.target); }
      });
    }, { threshold: 0.4 });
    nums.forEach(function (n) { io.observe(n); });
  } else {
    nums.forEach(countUp);
  }

})();

/* تلميح السكرول: بيبان بس لو الرسم فيه سكرول فعلاً، وبيختفي أول ما المستخدم يسحب */
document.querySelectorAll('figure.chart,figure.diagram').forEach(function (f) {
  var hint = f.nextElementSibling;
  if (!hint || !hint.classList || !hint.classList.contains('hs-swipe')) return;
  function upd() { hint.hidden = !(f.scrollWidth - f.clientWidth > 4); }
  upd();
  f.addEventListener('scroll', function () { if (Math.abs(f.scrollLeft) > 8) hint.hidden = true; }, { passive: true });
  window.addEventListener('resize', upd);
});
