/* على رأس كل دقيقة — محرّك الحركة: حلقة واحدة، قراءة ثم كتابة، ولا شيء يتجاوز الإطار */
(function () {
  'use strict';
  var doc = document.documentElement;
  if (!doc.classList.contains('mo')) return;              /* تقليل الحركة: مفيش سكربت */

  var $$ = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var clamp = function (v, a, b) { return v < a ? a : v > b ? b : v; };
  var lerp = function (a, b, t) { return a + (b - a) * t; };
  var fine = matchMedia('(hover:hover) and (pointer:fine)').matches;
  var lowTier = (navigator.deviceMemory && navigator.deviceMemory <= 4) ||
                (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4);
  var vh = innerHeight, scenes = [], raf = 0, last = 0, quiet = 0;
  if (fine) doc.classList.add('fine');

  /* ---------- السجل: كل مشهد يعرف يقيس نفسه ويكتب نفسه ---------- */
  function add(el, run, opts) {
    if (!el) return null;
    var s = { el: el, run: run, on: false, p: 0, tp: 0, r: null, o: opts || {} };
    scenes.push(s);
    return s;
  }

  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      var s = e.target.__scene;
      if (s) { s.on = e.isIntersecting; if (s.on) kick(); }
    });
  }, { rootMargin: '120% 0px 120% 0px' }) : null;

  function watch(s) { if (s && io) { s.el.__scene = s; io.observe(s.el); } return s; }

  function kick() {
    if (raf || doc.hidden) return;
    last = 0; quiet = 0;
    raf = requestAnimationFrame(tick);
  }

  function tick(t) {
    raf = 0;
    var dt = last ? Math.min(48, t - last) : 16; last = t;
    var k = 1 - Math.pow(0.001, dt / 1000);               /* تنعيم مستقل عن معدل الإطارات */
    var moving = false, live = 0;

    /* قراءة: كل المستطيلات قبل أي كتابة، عشان ما نكسرش الـlayout مرتين */
    for (var i = 0; i < scenes.length; i++) {
      var s = scenes[i];
      if (s.on) { s.r = s.el.getBoundingClientRect(); live++; }
    }
    for (var j = 0; j < scenes.length; j++) {
      var q = scenes[j];
      if (!q.on || !q.r) continue;
      if (q.run(q.r, k, dt) !== false) moving = true;
    }
    quiet = (moving || live) ? 0 : quiet + 1;
    if (quiet < 8) raf = requestAnimationFrame(tick);
  }

  addEventListener('scroll', kick, { passive: true });
  addEventListener('resize', function () { vh = innerHeight; kick(); });
  addEventListener('pointerdown', kick, { passive: true });

  /* ---------- ١. الغلاف: التثبيت وفصل الطبقات ---------- */
  var cscene = $('[data-scene="cover"]');
  var cmedia = $('.cover-media'), ctxt = $('.cover-txt'), ctop = $('.cover .top-line'),
      cshade = $('.cover-shade'), ccover = $('.cover');

  if (cscene && ccover && !matchMedia('(pointer:coarse)').matches && vh > 560) {
    cscene.classList.add('pin');
  }
  var coverOff = ccover ? (ccover.getBoundingClientRect().top + (scrollY || 0)) : 0;
  addEventListener('resize', function () {
    if (ccover) coverOff = ccover.getBoundingClientRect().top + (scrollY || 0);
  });
  if (cscene && ccover && cscene.classList.contains('pin')) {
    watch(add(cscene, function (r, k) {
      var span = Math.max(1, r.height - vh);
      var target = clamp(-r.top / span, 0, 1);
      var s = this; s.p = lerp(s.p, target, k * 0.9);
      var p = s.p;
      /* الغلاف أطول من الشاشة عند أول تحميل: النص بيتثبت على حدّ الشاشة لحد ما يقفل */
      var corr = Math.min(scrollY || doc.scrollTop, coverOff) - coverOff;
      if (cmedia) cmedia.style.transform = 'translate3d(0,' + (-p * vh * 0.10).toFixed(1) +
        'px,0) scale(' + (1 + p * 0.16).toFixed(3) + ')';
      if (ctxt) {
        ctxt.style.transform = 'translate3d(0,' + (corr - p * 96).toFixed(1) + 'px,0)';
        ctxt.style.opacity = (1 - p * 1.15).toFixed(3);
      }
      if (ctop) ctop.style.opacity = (1 - p * 2.4).toFixed(3);
      if (cshade) cshade.style.opacity = (p * 0.55).toFixed(3);
      return Math.abs(s.p - target) > 0.001;
    }));
  } else if (cmedia) {
    /* من غير تثبيت: انزياح خفيف بس */
    watch(add(ccover, function (r, k) {
      var s = this, target = clamp((vh - r.top) / (vh + r.height), 0, 1);
      s.p = lerp(s.p, target, k * 0.8);
      cmedia.style.transform = 'translate3d(0,' + (-s.p * 40).toFixed(1) + 'px,0)';
      return Math.abs(s.p - target) > 0.002;
    }));
  }

  /* ---------- ٢. سطور الغلاف: بتطلع أسرع من التمرير ---------- */
  var lines = $('[data-scene="lines"]');
  if (lines) {
    watch(add(lines, function (r, k) {
      var s = this, target = clamp((vh - r.top) / (vh * 0.72), 0, 1);
      s.p = lerp(s.p, target, k * 0.9);
      lines.style.transform = 'translate3d(0,' + ((1 - s.p) * 62).toFixed(1) + 'px,0)';
      return Math.abs(s.p - target) > 0.002;
    }));
  }

  /* ---------- ٣. عناوين الأقسام: القاعدة بتترسم مع التمرير ---------- */
  $$('.sechead').forEach(function (el) {
    watch(add(el, function (r, k) {
      var s = this, target = clamp((vh * 0.94 - r.top) / (vh * 0.42), 0, 1);
      s.p = lerp(s.p, target, k * 1.1);
      el.style.setProperty('--sx', s.p.toFixed(3));
      return Math.abs(s.p - target) > 0.004;
    }));
  });

  /* ---------- ٤. لوحة الرقم: العدّ ---------- */
  var pv = $('.pv'), plate = $('.plate');
  if (pv && plate) {
    var goal = parseInt(pv.getAttribute('data-count'), 10) || 0, done = false;
    var run = function () {
      if (done) return; done = true;
      var t0 = 0;
      var step = function (t) {
        if (!t0) t0 = t;
        var p = clamp((t - t0) / 1150, 0, 1);
        var e = 1 - Math.pow(1 - p, 3);
        pv.textContent = Math.round(goal * e);
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };
    if ('IntersectionObserver' in window) {
      var pio = new IntersectionObserver(function (es) {
        es.forEach(function (e) { if (e.isIntersecting) { run(); pio.disconnect(); } });
      }, { rootMargin: '0px 0px -18% 0px' });
      pio.observe(plate);
    } else run();
  }

  /* ---------- ٥. السجل: أعمدة بسرعات مختلفة ---------- */
  var log = $('.log');
  if (log) {
    var cols = $$('.logcol', log);
    watch(add(log, function (r, k) {
      var s = this, target = clamp((vh - r.top) / (vh + r.height), 0, 1);
      s.p = lerp(s.p, target, k * 0.8);
      var d = s.p - 0.5;
      for (var i = 0; i < cols.length; i++) {
        var dep = (i - 1) * -1 * 30;                     /* ‎-30 / 0 / +30 */
        cols[i].style.transform = 'translate3d(0,' + (d * dep).toFixed(1) + 'px,0)';
      }
      return Math.abs(s.p - target) > 0.003;
    }));
  }

  /* ---------- ٦. صورة المقالة: داخل إطارها ---------- */
  var heroImg = $('.hero .shot img');
  if (heroImg) {
    watch(add(heroImg, function (r, k) {
      var s = this, target = clamp((vh - r.top) / (vh + r.height), 0, 1);
      s.p = lerp(s.p, target, k * 0.9);
      heroImg.style.setProperty('--py', ((s.p - 0.5) * -54).toFixed(1) + 'px');
      return Math.abs(s.p - target) > 0.003;
    }));
  }

  /* ---------- ٧. شريط التمرير الجانبي في المقالة ---------- */
  var edge = $('#edgeprog');
  if (edge) {
    var paintEdge = function () {
      var h = doc.scrollHeight - innerHeight;
      edge.style.transform = 'scaleY(' + (h > 0 ? clamp((scrollY || doc.scrollTop) / h, 0, 1) : 0).toFixed(4) + ')';
    };
    addEventListener('scroll', paintEdge, { passive: true });
    addEventListener('resize', paintEdge);
    paintEdge();
  }

  /* ---------- ٨. عنوان الترويسة بيتبدّل بعد ما العنوان الكبير يطلع ---------- */
  var nt = $('#navtitle'), h1 = $('.ahead h1');
  if (nt && h1) {
    var navEl = $('.nav');
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          if (navEl) navEl.classList.toggle('deep', !e.isIntersecting && e.boundingClientRect.top < 0);
        });
      }, { rootMargin: '-56px 0px 0px 0px', threshold: 0 }).observe(h1);
    }
  }

  /* ---------- ٩. الشريط المتحرك: حركة مستمرة + إزاحة مربوطة بالتمرير ---------- */
  var tape = $('.tape'), tshift = $('.tape-shift'), tin = $('.tape-in'), half = 1, tOn = false;
  if (tape && tin) {
    half = Math.max(1, tin.scrollWidth / 2);
    addEventListener('resize', function () { half = Math.max(1, tin.scrollWidth / 2); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { half = Math.max(1, tin.scrollWidth / 2); });
    var tscene = add(tape, function (r, k) {
      if (!half) half = Math.max(1, tin.scrollWidth / 2);
      var x = -(((scrollY || doc.scrollTop) * 0.32) % half);
      tshift.style.transform = 'translate3d(' + x.toFixed(1) + 'px,0,0)';
      return false;
    });
    watch(tscene);
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (es) {
        es.forEach(function (e) { tape.classList.toggle('run', e.isIntersecting); });
      }, { rootMargin: '80px' }).observe(tape);
    } else tape.classList.add('run');
  }

  /* ---------- ١٠. المؤشر: ضوء الغلاف، مغناطيس التنقل، تحريك الصور ---------- */
  if (fine && !lowTier) {
    var light = $('.cover-light');
    if (light && ccover) {
      var lx = 0.5, ly = 0.35, tx = lx, ty = ly, lOn = false;
      ccover.addEventListener('pointermove', function (e) {
        var r = ccover.getBoundingClientRect();
        tx = (e.clientX - r.left) / r.width; ty = (e.clientY - r.top) / r.height;
        if (!lOn) { lOn = true; light.style.opacity = '.5'; }
        kick();
      });
      ccover.addEventListener('pointerleave', function () { lOn = false; light.style.opacity = '0'; });
      watch(add(ccover, function (r, k) {
        if (!lOn) return false;
        lx = lerp(lx, tx, k * 0.7); ly = lerp(ly, ty, k * 0.7);
        light.style.transform = 'translate3d(' + ((lx - 0.5) * r.width).toFixed(1) + 'px,' +
          ((ly - 0.5) * r.height).toFixed(1) + 'px,0)';
        return Math.abs(lx - tx) > 0.001 || Math.abs(ly - ty) > 0.001;
      }));
    }

    $$('.nav a.s, .brand').forEach(function (a) {
      a.addEventListener('pointermove', function (e) {
        var r = a.getBoundingClientRect();
        var dx = (e.clientX - (r.left + r.width / 2)) / r.width;
        var dy = (e.clientY - (r.top + r.height / 2)) / r.height;
        a.style.transform = 'translate3d(' + (dx * 5).toFixed(1) + 'px,' + (dy * 3).toFixed(1) + 'px,0)';
      });
      a.addEventListener('pointerleave', function () { a.style.transform = ''; });
    });

    $$('.card .shot, .secblk .shot, .sec-lead .shot').forEach(function (f) {
      var img = f.querySelector('img');
      if (!img) return;
      f.addEventListener('pointermove', function (e) {
        var r = f.getBoundingClientRect();
        var dx = (e.clientX - (r.left + r.width / 2)) / r.width;
        var dy = (e.clientY - (r.top + r.height / 2)) / r.height;
        img.style.setProperty('--hx', (dx * -10).toFixed(1) + 'px');
        img.style.setProperty('--hy', (dy * -10).toFixed(1) + 'px');
      });
      f.addEventListener('pointerleave', function () {
        img.style.setProperty('--hx', '0px'); img.style.setProperty('--hy', '0px');
      });
    });
  }

  doc.classList.add('ready');
})();
