/* على رأس كل دقيقة — سكربت واحد صغير: تقدّم القراءة، مشاركة، حفظ، وبحث */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- theme ---------- */
  var tb = $('#themebtn'), rootEl = document.documentElement;
  var paintTheme = function () {
    var dark = rootEl.dataset.theme === 'dark';
    if (tb) { tb.setAttribute('aria-pressed', dark ? 'true' : 'false'); }
  };
  paintTheme();
  if (tb) {
    tb.addEventListener('click', function () {
      var dark = rootEl.dataset.theme === 'dark';
      rootEl.dataset.theme = dark ? 'light' : 'dark';
      try { localStorage.setItem('ard.theme', rootEl.dataset.theme); } catch (e) {}
      paintTheme();
    });
  }

  /* ---------- reveal ---------- */
  var revealables = $$('[data-reveal]');
  if (revealables.length) {
    if (reduce || !('IntersectionObserver' in window)) {
      revealables.forEach(function (el) { el.classList.add('in'); });
    } else {
      var io = new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
        });
      }, { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });
      revealables.forEach(function (el) { io.observe(el); });
    }
  }

  /* ---------- nav shrink (الحركة في motion.js) ---------- */
  var navEl = $('.nav'), ticking = false;
  if (navEl && !reduce) {
    var frame = function () {
      var y = window.pageYOffset || document.documentElement.scrollTop;
      navEl.classList.toggle('small', y > 40);
      ticking = false;
    };
    addEventListener('scroll', function () {
      if (!ticking) { ticking = true; requestAnimationFrame(frame); }
    }, { passive: true });
    frame();
  }

  /* ---------- toast ---------- */
  var toast = $('#toast'), tTimer;
  function say(msg) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add('on');
    clearTimeout(tTimer);
    tTimer = setTimeout(function () { toast.classList.remove('on'); }, 2400);
  }

  /* ---------- progress ---------- */
  var prog = $('#prog');
  if (prog) {
    var tick = function () {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      var p = max > 0 ? (h.scrollTop || document.body.scrollTop) / max : 0;
      prog.style.width = Math.min(100, Math.max(0, p * 100)) + '%';
    };
    tick();
    addEventListener('scroll', tick, { passive: true });
    addEventListener('resize', tick);
  }

  /* ---------- copy link ---------- */
  $$('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      var v = b.getAttribute('data-copy');
      var done = function () { say('اتنسخ اللينك'); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(v).then(done, function () { say('انسخ اللينك من شريط العنوان'); });
      } else { say('انسخ اللينك من شريط العنوان'); }
    });
  });

  /* ---------- save ---------- */
  var KEY = 'ard.saved.v1';
  var saved = [];
  try { saved = JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { saved = []; }
  $$('[data-save]').forEach(function (b) {
    var id = b.getAttribute('data-save');
    var label = b.querySelector('span');
    var paint = function (on) {
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      if (label) label.textContent = on ? 'محفوظة' : 'حفظ للقراءة';
    };
    paint(saved.indexOf(id) > -1);
    b.addEventListener('click', function () {
      var i = saved.indexOf(id);
      if (i > -1) { saved.splice(i, 1); paint(false); say('اتشالت من المحفوظات'); }
      else { saved.push(id); paint(true); say('اتحفظت في المتصفح'); }
      try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {}
    });
  });

  /* ---------- search ---------- */
  var idxEl = $('#idx'), q = $('#q');
  if (!idxEl || !q) return;
  var idx = [];
  try { idx = JSON.parse(idxEl.textContent); } catch (e) { idx = []; }
  var list = $('#results'), count = $('#count'), empty = $('#empty'),
      clearBtn = $('#clear'), emptyH = $('#empty-h'), emptyP = $('#empty-p');

  var norm = function (s) {
    return (s || '')
      .replace(/[\u064B-\u0652\u0670\u0640]/g, '')
      .replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
      .replace(/[ؤئ]/g, 'ء').toLowerCase();
  };
  var esc = function (s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  };
  var mark = function (text, terms) {
    var out = esc(text);
    terms.forEach(function (t) {
      if (t.length < 2) return;
      var re = new RegExp('(' + t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
      out = out.replace(re, '<mark>$1</mark>');
    });
    return out;
  };
  var num = function (n) { return String(n); };

  var render = function (items, terms, query) {
    list.innerHTML = items.map(function (r) {
      return '<li><a href="' + r.u + '"><div><span class="kick">' + esc(r.s) +
        '</span><h3>' + mark(r.t, terms) + '</h3><p class="d">' + mark(r.d, terms) +
        '</p></div><p class="m">' + esc(r.dt) + '</p></a></li>';
    }).join('');
  };

  var run = function () {
    var query = q.value.trim();
    var terms = norm(query).split(/\s+/).filter(Boolean);
    clearBtn.hidden = !query;
    if (!terms.length) {
      render(idx, [], '');
      count.textContent = num(idx.length) + ' صفحة منشورة — مرتبة من الأحدث';
      empty.hidden = true; list.hidden = false;
      return;
    }
    var rawWords = query.split(/\s+/).filter(Boolean);
    var hits = idx.filter(function (r) {
      var hay = norm(r.t + ' ' + r.d + ' ' + r.s + ' ' + r.x);
      return terms.every(function (t) { return hay.indexOf(t) > -1; });
    });
    if (!hits.length) {
      list.innerHTML = ''; list.hidden = true; empty.hidden = false;
      emptyH.textContent = 'مفيش صفحة فيها «' + query + '»';
      emptyP.textContent = 'جرّب كلمة أقصر أو اسم قسم، أو ابدأ من الأقسام دي:';
      count.textContent = 'صفر نتيجة';
      return;
    }
    empty.hidden = true; list.hidden = false;
    render(hits, rawWords, query);
    count.textContent = (hits.length === 1 ? 'صفحة واحدة' : num(hits.length) + ' صفحات') +
      ' فيها «' + query + '»';
  };

  var t;
  q.addEventListener('input', function () { clearTimeout(t); t = setTimeout(run, 110); });
  clearBtn.addEventListener('click', function () { q.value = ''; q.focus(); run(); });
  var m = location.search.match(/[?&]q=([^&]*)/);
  if (m) { q.value = decodeURIComponent(m[1].replace(/\+/g, ' ')); }
  run();
})();

/* ala-listen: JS مشغّل الصوت (حزمة الخط الصوتي) */
قبل </body>.
     بيشتغل على أي عدد من المشغّلات في نفس الصفحة.
     ====================================================================== -->
<script>
(function(){
  'use strict';
  function fmt(s){
    if(!isFinite(s)||s<0) s=0;
    var m=Math.floor(s/60), x=Math.floor(s%60);
    return m+':'+(x<10?'0':'')+x;
  }
  document.querySelectorAll('.ala-listen').forEach(function(root){
    var audio=root.querySelector('audio');
    var play=root.querySelector('.ala-listen__play');
    var seek=root.querySelector('.ala-listen__seek');
    var timeEl=root.querySelector('[data-time]');
    var dl=root.querySelector('.ala-listen__dl');
    var rates=root.querySelectorAll('.ala-listen__sp');
    if(!audio||!play||!seek) return;
    var known=parseFloat(root.getAttribute('data-duration')||'0');

    function total(){ return isFinite(audio.duration)&&audio.duration>0 ? audio.duration : known; }
    function paint(){
      var t=total(), c=audio.currentTime||0;
      var pct=t?Math.min(100,(c/t)*100):0;
      root.style.setProperty('--ala-p',pct+'%');
      if(document.activeElement!==seek) seek.value=pct;
      seek.setAttribute('aria-valuetext',fmt(c));
      if(timeEl) timeEl.textContent=fmt(c)+' / '+fmt(t);
    }
    function setPlaying(on){
      root.setAttribute('data-playing',on?'true':'false');
      play.setAttribute('aria-label',on?'إيقاف مؤقت':'تشغيل الصوت');
    }
    play.addEventListener('click',function(){
      if(audio.paused){
        var pr=audio.play();
        if(pr&&pr.catch) pr.catch(function(){ setPlaying(false); });
      } else { audio.pause(); }
    });
    audio.addEventListener('play',function(){ setPlaying(true); });
    audio.addEventListener('pause',function(){ setPlaying(false); });
    audio.addEventListener('ended',function(){ setPlaying(false); seek.value=0; root.style.setProperty('--ala-p','0%'); paint(); });
    audio.addEventListener('timeupdate',paint);
    audio.addEventListener('loadedmetadata',paint);
    audio.addEventListener('durationchange',paint);
    seek.addEventListener('input',function(){
      var t=total();
      if(t) audio.currentTime=(parseFloat(seek.value)/100)*t;
      root.style.setProperty('--ala-p',seek.value+'%');
    });
    rates.forEach(function(b){
      b.addEventListener('click',function(){
        var r=parseFloat(b.getAttribute('data-rate'))||1;
        audio.playbackRate=r;
        rates.forEach(function(o){ o.setAttribute('aria-pressed',o===b?'true':'false'); });
      });
    });
    if(dl){
      var name=root.getAttribute('data-download');
      if(name) dl.setAttribute('download',name);
      var src=audio.getAttribute('src');
      if(src) dl.setAttribute('href',src);
    }
    paint();
  });
})();

/* عدّاد الصفحات — نفس مفتاح /i18n.js: pv-<slug> على abacus.jasoncameron.dev */
(function () {
  try {
    var seg = location.pathname.split('/').filter(Boolean)[0] || 'home';
    var key = 'pv-' + seg.replace(/[^a-z0-9_-]/gi, '').toLowerCase();
    fetch('https://abacus.jasoncameron.dev/hit/oneworld-evo/' + key + '?t=' + Date.now(),
          {mode: 'no-cors', keepalive: true}).catch(function () {});
  } catch (e) {}
})();
