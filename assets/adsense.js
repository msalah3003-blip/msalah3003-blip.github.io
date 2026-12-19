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


  // Collapse an unfilled unit's host so it leaves no blank gap, and restore it
  // if the unit fills later (AdSense can fill asynchronously).
  function watch(host, ins) {
    if (!host || host.getAttribute('data-ow-watch') === '1') return;
    host.setAttribute('data-ow-watch', '1');
    if (!host.getAttribute('data-ow-display')) host.setAttribute('data-ow-display', host.style.display || '');
    var checks = 0;
    var timer = setInterval(function () {
      checks += 1;
      var st = ins.getAttribute('data-ad-status') || '';
      if (st === 'filled') {
        host.style.display = host.getAttribute('data-ow-display') || '';
        host.style.margin = '';
        host.style.minHeight = '';
        host.removeAttribute('data-ow-collapsed');
        clearInterval(timer);
        return;
      }
      if (st === 'unfilled' || checks >= 7) {
        host.style.display = 'none';
        host.style.margin = '0';
        host.style.padding = '0';
        host.style.border = '0';
        host.style.minHeight = '0';
        host.setAttribute('data-ow-collapsed', '1');
      }
      if (checks > 50) clearInterval(timer);
    }, 1200);
  }
  loadClient();

  var slots = [].slice.call(document.querySelectorAll('.ad-slot'));
  var count = 0;
  slots.forEach(function (slot) {
    var existing = slot.querySelector('ins.adsbygoogle');
    if (existing) { watch(slot, existing); count += 1; return; }
    if (count >= MAX_UNITS) return;
    watch(slot, makeUnit(slot));
    count += 1;
  });

  // Move Monetag's in-page cards from the top-right corner to bottom-centre.
  // Their own tag sets position/top inline with !important, so we rewrite the
  // same inline properties with the same priority; the tag keeps its own size.
  function moveMonetag() {
    var frames = document.querySelectorAll('iframe');
    for (var i = 0; i < frames.length; i++) {
      var f = frames[i];
      var st = f.getAttribute('style') || '';
      if (st.indexOf('position: fixed') === -1) continue;
      if (st.indexOf('2147483647') === -1) continue;
      if (f.getAttribute('data-ow-moved') === '1') continue;
      f.style.setProperty('inset', 'auto auto 12px auto', 'important');
      f.style.setProperty('top', 'auto', 'important');
      f.style.setProperty('right', 'auto', 'important');
      f.style.setProperty('left', '50%', 'important');
      f.style.setProperty('bottom', '12px', 'important');
      f.style.setProperty('transform', 'translateX(-50%)', 'important');
      f.setAttribute('data-ow-moved', '1');
    }
  }
  moveMonetag();
  var ticks = 0;
  var timer = setInterval(function () { moveMonetag(); if (++ticks > 40) clearInterval(timer); }, 1500);
  document.addEventListener('DOMContentLoaded', moveMonetag);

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
    watch(host, makeUnit(host));
    count += 1;
  });

})();
