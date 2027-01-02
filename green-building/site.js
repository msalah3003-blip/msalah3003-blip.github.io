/* حركة الموقع: شريط تقدّم · ظهور تدريجي · عدّادات تتحرك. بلا مكتبات. */
(function(){
  document.documentElement.classList.add('js');
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* شريط تقدّم القراءة */
  if(!reduce){
    var bar = document.createElement('div');
    bar.id = 'gbprog';
    bar.setAttribute('aria-hidden','true');
    document.body.appendChild(bar);
    var tick = function(){
      var h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = (h > 0 ? Math.min(100, (window.scrollY / h) * 100) : 0) + '%';
    };
    window.addEventListener('scroll', tick, {passive:true});
    window.addEventListener('resize', tick);
    tick();
  }

  /* الظهور التدريجي */
  var targets = document.querySelectorAll('section > .wrap > *, .e-card, .s-card, .c-card, .photo, .vid, .dash .d');
  var reveal = [];
  targets.forEach(function(el, i){
    if(el.classList.contains('reveal')) return;
    el.classList.add('reveal');
    reveal.push(el);
  });
  if(reduce || !('IntersectionObserver' in window)){
    reveal.forEach(function(el){ el.classList.add('in'); });
  } else {
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(en){
        if(en.isIntersecting){
          en.target.classList.add('in');
          io.unobserve(en.target);
        }
      });
    }, {rootMargin:'0px 0px -8% 0px', threshold:.05});
    reveal.forEach(function(el){ io.observe(el); });
  }

  /* فتيل أمان: لو الأوبزرفر ما اشتغلش لأي سبب، كل حاجة تظهر بعد ١.٢ ثانية */
  setTimeout(function(){
    reveal.forEach(function(el){ el.classList.add('in'); });
  }, 1200);

  /* العدّادات */
  var nums = document.querySelectorAll('.dash .d .n');
  var fmt = function(n, dec){ return n.toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
  var run = function(el){
    var raw = (el.textContent || '').trim();
    if(!/^[0-9][0-9.,]*$/.test(raw)) return;
    var dec = raw.indexOf('.') >= 0 ? (raw.split('.')[1] || '').length : 0;
    var end = parseFloat(raw.replace(/,/g,''));
    if(!isFinite(end) || reduce){ return; }
    var t0 = null, dur = 900;
    var step = function(ts){
      if(!t0) t0 = ts;
      var p = Math.min(1, (ts - t0) / dur);
      var e = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(end * e, dec);
      if(p < 1) requestAnimationFrame(step); else el.textContent = raw;
    };
    requestAnimationFrame(step);
  };
  if('IntersectionObserver' in window){
    var io2 = new IntersectionObserver(function(entries){
      entries.forEach(function(en){ if(en.isIntersecting){ run(en.target); io2.unobserve(en.target); } });
    }, {threshold:.4});
    nums.forEach(function(el){ io2.observe(el); });
  }
})();
