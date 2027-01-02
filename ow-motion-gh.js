/* عالم واحد — حركة صفحات جيت هاب: كشف عند التمرير + عدادات + شريط قراءة.
   بلا أي مكتبة خارجية، حلقة rAF واحدة، وتقف تمامًا مع prefers-reduced-motion. */
(function () {
  'use strict';
  var d = document, w = window;
  if (w.__owMotionGH) return; w.__owMotionGH = 1;
  if (w.matchMedia && w.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  if (!('IntersectionObserver' in w)) return;
  function init() {
    var st = d.createElement('style');
    st.textContent =
      '.ow-r{opacity:0;transform:translate3d(0,12px,0);transition:opacity .5s ease,transform .5s ease}' +
      '.ow-r.ow-in{opacity:1;transform:none}' +
      '#ow-bar{position:fixed;top:0;right:0;left:0;height:3px;transform:scaleX(0);transform-origin:0 50%;' +
      'background:#0a8f6f;z-index:2147483000;pointer-events:none}' +
      '@media (prefers-reduced-motion:reduce){.ow-r{opacity:1!important;transform:none!important}#ow-bar{display:none}}';
    (d.head || d.documentElement).appendChild(st);
    var t = [].slice.call(d.querySelectorAll('.ow-hero, main h2, main .card')).slice(0, 40);
    t.forEach(function (el, i) { el.classList.add('ow-r'); el.style.transitionDelay = Math.min(i % 4, 3) * 60 + 'ms'; });
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('ow-in'); io.unobserve(e.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    t.forEach(function (el) { io.observe(el); });
    function run(el) {
      var to = parseFloat(el.getAttribute('data-count')); if (!isFinite(to)) return;
      var dur = 900, t0 = 0;
      function step(ts) {
        if (!t0) t0 = ts;
        var p = Math.min((ts - t0) / dur, 1);
        el.textContent = Math.round(to * (p < 1 ? 1 - Math.pow(1 - p, 3) : 1)).toLocaleString('ar-EG');
        if (p < 1) w.requestAnimationFrame(step);
      }
      w.requestAnimationFrame(step);
    }
    var c = [].slice.call(d.querySelectorAll('[data-count]'));
    var cio = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (!e.isIntersecting) return; cio.unobserve(e.target); run(e.target); });
    }, { threshold: 0.4 });
    c.forEach(function (el) { cio.observe(el); });
    var bar = d.createElement('div'); bar.id = 'ow-bar';
    (d.body || d.documentElement).appendChild(bar);
    var docH = 1;
    function m() { docH = Math.max(1, (d.documentElement.scrollHeight || 1) - (w.innerHeight || 0)); }
    m(); w.addEventListener('resize', m, { passive: true }); w.addEventListener('load', m, { passive: true });
    var y = -1, tick = false;
    function up() { var yy = w.pageYOffset || 0; if (yy !== y) { y = yy; bar.style.transform = 'scaleX(' + Math.min(yy / docH, 1) + ')'; } tick = false; }
    w.addEventListener('scroll', function () { if (!tick) { tick = true; w.requestAnimationFrame(up); } }, { passive: true });
  }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', init); else init();
})();
