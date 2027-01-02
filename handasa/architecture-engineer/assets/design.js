
(function(){
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  /* 2027-01-02: الإخفاء مربوط بـhtml.js، وفتيل أمان ١٢٠٠ms لو الـobserver ماشتغلش */
  document.documentElement.classList.add('js');
  var els = document.querySelectorAll('.rv');
  setTimeout(function () {
    els.forEach(function (e) { e.classList.add('in'); });
  }, 1200);
  if (reduce || !('IntersectionObserver' in window)) { els.forEach(function(e){e.classList.add('in')}); }
  else {
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(en){ if(en.isIntersecting){ en.target.classList.add('in'); io.unobserve(en.target); } });
    }, {rootMargin:'0px 0px -8% 0px', threshold:0.08});
    els.forEach(function(e){ io.observe(e); });
  }
  var nav = document.querySelector('.nav');
  var media = document.querySelector('.hero-media img');
  function onScroll(){
    var y = window.scrollY || 0;
    if (nav) nav.classList.toggle('scrolled', y > 8);
    if (media && !reduce && y < 900) media.style.transform = 'scale(1.04) translateY(' + (y * 0.12) + 'px)';
  }
  window.addEventListener('scroll', onScroll, {passive:true}); onScroll();
})();
