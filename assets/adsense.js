/* Fills every .ad-slot with a responsive AdSense unit, and adds a few
 * in-content units on long pages so ad density stays around one per screen.
 * Units stay empty until AdSense approves the site; the pop-up is not touched.
 * To pin a specific unit later, set SLOT to its data-ad-slot value. */
(function () {
  var CLIENT = 'ca-pub-3196295792867801';
  var SLOT = '';
  var MAX_UNITS = 5;
  var MIN_GAP = 850;

  function loadClient() {
    if (document.querySelector('script[src*="adsbygoogle.js"]')) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + CLIENT;
    s.crossOrigin = 'anonymous';
    document.head.appendChild(s);
  }

  function makeUnit(host) {
    var ins = document.createElement('ins');
    ins.className = 'adsbygoogle';
    ins.style.display = 'block';
    ins.style.margin = '18px auto';
    ins.setAttribute('data-ad-client', CLIENT);
    if (SLOT) ins.setAttribute('data-ad-slot', SLOT);
    ins.setAttribute('data-ad-format', 'auto');
    ins.setAttribute('data-full-width-responsive', 'true');
    host.appendChild(ins);
    (window.adsbygoogle = window.adsbygoogle || []).push({});
    return ins;
  }

  function adTops() {
    return [].slice.call(document.querySelectorAll('ins.adsbygoogle, .ad-slot, .ow-inline-ad'))
      .map(function (e) { return e.getBoundingClientRect().top + window.pageYOffset; });
  }

  function farEnough(y, tops) {
    for (var i = 0; i < tops.length; i++) { if (Math.abs(tops[i] - y) < MIN_GAP) return false; }
    return true;
  }

  loadClient();

  var slots = [].slice.call(document.querySelectorAll('.ad-slot'));
  var count = 0;
  slots.forEach(function (slot) {
    if (slot.querySelector('ins.adsbygoogle') || count >= MAX_UNITS) return;
    makeUnit(slot);
    count += 1;
  });

  // In-content units on long articles: after the 4th and 8th paragraph,
  // only when the content is tall enough and nothing else is close by.
  var main = document.querySelector('main') || document.querySelector('article');
  if (!main || count >= MAX_UNITS) return;
  var ps = [].slice.call(main.querySelectorAll('p')).filter(function (p) {
    return (p.textContent || '').trim().length > 80;
  });
  if (ps.length < 8) return;
  if (main.getBoundingClientRect().height < 1600) return;

  [3, 7].forEach(function (idx) {
    var p = ps[idx];
    if (!p || !p.parentNode || count >= MAX_UNITS) return;
    var y = p.getBoundingClientRect().bottom + window.pageYOffset;
    if (!farEnough(y, adTops())) return;
    var host = document.createElement('div');
    host.className = 'ow-inline-ad';
    host.style.margin = '22px auto';
    host.style.maxWidth = '970px';
    p.parentNode.insertBefore(host, p.nextSibling);
    makeUnit(host);
    count += 1;
  });
})();
