/* العقيدة بالدليل — حركة وتفاعل */
(function () {
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var root = document.documentElement;

  /* theme */
  var btn = document.querySelector('.theme-btn');
  function setTheme(t) {
    root.setAttribute('data-theme', t);
    try { localStorage.setItem('aq-theme', t); } catch (e) {}
    if (btn) btn.setAttribute('aria-label', t === 'dark' ? 'الوضع النهاري' : 'الوضع الليلي');
  }
  if (btn) {
    btn.addEventListener('click', function () {
      setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
    });
  }

  /* progress + header */
  var bar = document.querySelector('.progress');
  var nav = document.querySelector('.nav');
  var heroImg = document.querySelector('.hero-media img');
  var ticking = false;
  function onScroll() {
    var y = window.scrollY || window.pageYOffset || 0;
    var h = document.documentElement.scrollHeight - window.innerHeight;
    if (bar) bar.style.width = (h > 0 ? Math.min(100, (y / h) * 100) : 0) + '%';
    if (nav) nav.classList.toggle('scrolled', y > 14);
    if (heroImg && !reduce && y < 900) heroImg.style.transform = 'scale(1.02) translateY(' + (y * 0.1) + 'px)';
    ticking = false;
  }
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; window.requestAnimationFrame(onScroll); }
  }, { passive: true });
  onScroll();

  /* reveal — 2027-01-02: الإخفاء بقى مربوط بـhtml.js، وفتيل أمان ١٢٠٠ms */
  document.documentElement.classList.add('js');
  var els = document.querySelectorAll('.rv');
  setTimeout(function () {
    if (document.querySelector('.rv.in')) return;
    els.forEach(function (e) { e.classList.add('in'); });
  }, 1200);
  if (reduce || !('IntersectionObserver' in window)) {
    els.forEach(function (e) { e.classList.add('in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
      });
    }, { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });
    els.forEach(function (e) { io.observe(e); });
  }

  /* counters */
  var counters = document.querySelectorAll('[data-count]');
  if (counters.length && !reduce && 'IntersectionObserver' in window) {
    var co = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var el = en.target, target = parseInt(el.getAttribute('data-count'), 10) || 0, cur = 0;
        var step = Math.max(1, Math.round(target / 24));
        var t = setInterval(function () {
          cur += step;
          if (cur >= target) { cur = target; clearInterval(t); }
          el.textContent = cur.toLocaleString('ar-EG');
        }, 42);
        co.unobserve(el);
      });
    }, { threshold: 0.5 });
    counters.forEach(function (c) { co.observe(c); });
  }

  /* سلوت الإعلان: القياس على السلوت نفسه، والسلوت الفاضي مساحته صفر.
     لو الـiframe اتولد جوه السلوت مينهارش — ده اللي هيشتغل لما يبقى فيه زون banner حقيقي. */
  var ads = document.querySelectorAll('.ad');
  function slotFilled(el) {
    var f = el.querySelector('iframe, ins, img, video, canvas');
    return !!(f && f.offsetHeight >= 12);
  }
  function checkAds() {
    ads.forEach(function (el) {
      if (slotFilled(el)) {
        el.removeAttribute('data-empty');
        el.style.minHeight = '';
        el.style.margin = '';
      } else {
        el.setAttribute('data-empty', '1');
      }
    });
  }
  if (ads.length) {
    window.addEventListener('load', function () { setTimeout(checkAds, 1200); });
    setTimeout(checkAds, 4000);
    setTimeout(checkAds, 9000);
  }

  /* toc highlight */
  var tocLinks = [].slice.call(document.querySelectorAll('.toc a'));
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var heads = tocLinks.map(function (a) { return document.querySelector(a.getAttribute('href')); });
    var ho = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        tocLinks.forEach(function (a) {
          a.style.color = a.getAttribute('href') === '#' + en.target.id ? 'var(--gold-2)' : '';
          a.style.borderColor = a.getAttribute('href') === '#' + en.target.id ? 'var(--gold)' : '';
        });
      });
    }, { rootMargin: '-20% 0px -70% 0px' });
    heads.forEach(function (h) { if (h) ho.observe(h); });
  }
})();
