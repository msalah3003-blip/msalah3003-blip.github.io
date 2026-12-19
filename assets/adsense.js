/* Fills every .ad-slot with a responsive AdSense unit.
 * The units stay empty until AdSense approves the site; nothing else on the page changes.
 * To pin a specific unit later, set SLOT to its data-ad-slot value. */
(function () {
  var CLIENT = 'ca-pub-3196295792867801';
  var SLOT = '';
  var slots = [].slice.call(document.querySelectorAll('.ad-slot'));
  if (!slots.length) return;
  if (!document.querySelector('script[src*="adsbygoogle.js"]')) {
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + CLIENT;
    s.crossOrigin = 'anonymous';
    document.head.appendChild(s);
  }
  slots.forEach(function (slot) {
    if (slot.querySelector('ins.adsbygoogle')) return;
    var ins = document.createElement('ins');
    ins.className = 'adsbygoogle';
    ins.style.display = 'block';
    ins.setAttribute('data-ad-client', CLIENT);
    if (SLOT) ins.setAttribute('data-ad-slot', SLOT);
    ins.setAttribute('data-ad-format', 'auto');
    ins.setAttribute('data-full-width-responsive', 'true');
    slot.appendChild(ins);
    (window.adsbygoogle = window.adsbygoogle || []).push({});
  });
})();


/* deploy nudge 18:07 */
