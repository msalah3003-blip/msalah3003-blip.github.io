/* reveal-guard v1 · 2027-01-02
   فيوز أمان: لو الـIntersectionObserver مااشتغلش (WebView، متصفح موفّر بيانات، سكريبت اتقطع)
   كل المحتوى بيظهر بعد ١.٢ ثانية بدل ما الصفحة تفضل بيضاء. */
(function () {
  var r = document.documentElement;
  if (!('IntersectionObserver' in window)) return;   /* بدون IO: كل حاجة ظاهرة، مفيش إخفاء */
  r.classList.add('js-reveal');
  function anyRevealed() {
    return document.querySelectorAll('[data-reveal].in,.reveal.in').length > 0;
  }
  function failsafe() {
    if (anyRevealed()) return;
    var els = document.querySelectorAll('[data-reveal],.reveal');
    for (var i = 0; i < els.length; i++) els[i].classList.add('in');
  }
  setTimeout(failsafe, 1200);
  window.addEventListener('load', function () { setTimeout(failsafe, 800); });
})();
