/* Fills .ad-slot with a responsive AdSense unit, and adds a few in-content units on long
 * pages so ad density stays around one per screen. A slot that already carries a third-party
 * unit (Adsterra) is left alone: AdSense is the fallback for slots that hold nothing of their
 * own, and it fills the day the account is approved. The pop-up is not touched.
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

  // A slot that already carries a third-party unit (Adsterra today) is not ours to fill.
  // Before this check the loop treated every .ad-slot as empty, put an AdSense unit inside the
  // Adsterra one, and then collapsed the whole host when AdSense came back unfilled, which it
  // always does while the account is unapproved. That hid four live units on the front door.
  // AdSense stays the fallback for slots that hold nothing of their own.
  function holdsThirdPartyAd(slot) {
    if (slot.querySelector('iframe')) return true;
    var scripts = slot.querySelectorAll('script[src]');
    for (var i = 0; i < scripts.length; i++) {
      var src = scripts[i].getAttribute('src') || '';
      if (/bauval\.org|adsterra|highperformanceformat|profitablecpmgate|monetag/i.test(src)) return true;
    }
    return false;
  }

  var slots = [].slice.call(document.querySelectorAll('.ad-slot'));
  var count = 0;
  slots.forEach(function (slot) {
    var existing = slot.querySelector('ins.adsbygoogle');
    if (existing) { watch(slot, existing); count += 1; return; }
    if (holdsThirdPartyAd(slot)) {
      slot.setAttribute('data-ow-third-party', '1');
      return;
    }
    if (count >= MAX_UNITS) return;
    watch(slot, makeUnit(slot));
    count += 1;
  });

  // Move Monetag's in-page cards to bottom-centre and shrink them to half size,
  // so they cover far less of the page. Their own tag sets position/top inline
  // with !important, so we rewrite the same inline properties with equal
  // priority. Each card also gets our own close button: one tap hides every
  // card for the rest of the session, so it does not return on the next page.
  var CLOSE_KEY = 'ow_card_closed';

  function closedAlready() {
    try { return sessionStorage.getItem(CLOSE_KEY) === '1'; } catch (e) { return false; }
  }

  function hideCard(f) {
    f.style.setProperty('display', 'none', 'important');
    if (f.__owBtn && f.__owBtn.parentNode) f.__owBtn.parentNode.removeChild(f.__owBtn);
    f.__owBtn = null;
  }

  function makeClose(f) {
    var b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('aria-label', 'Close ad');
    b.setAttribute('data-ow-close', '1');
    b.textContent = '\u00d7';
    var s = b.style;
    s.position = 'fixed';
    s.zIndex = '2147483647';
    s.width = '34px';
    s.height = '34px';
    s.borderRadius = '50%';
    s.border = '1px solid rgba(0,0,0,.3)';
    s.background = '#ffffff';
    s.color = '#111111';
    s.fontSize = '22px';
    s.lineHeight = '30px';
    s.fontFamily = 'system-ui, -apple-system, sans-serif';
    s.cursor = 'pointer';
    s.boxShadow = '0 1px 4px rgba(0,0,0,.4)';
    s.padding = '0';
    s.margin = '0';
    b.addEventListener('click', function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      try { sessionStorage.setItem(CLOSE_KEY, '1'); } catch (e) {}
      var all = document.querySelectorAll('iframe[data-ow-moved="1"]');
      for (var i = 0; i < all.length; i++) hideCard(all[i]);
    });
    document.body.appendChild(b);
    return b;
  }

  function placeButton(f, b) {
    var r = f.getBoundingClientRect();
    if (!r.width || !r.height) { b.style.display = 'none'; return; }
    var x = Math.round(r.right - 17);
    var y = Math.round(r.top - 17);
    // Cards often stack in the same corner; one button for the stack is enough.
    var others = document.querySelectorAll('[data-ow-close]');
    for (var i = 0; i < others.length; i++) {
      var o = others[i];
      if (o === b || o.style.display === 'none') continue;
      if (Math.abs(parseFloat(o.style.left) - x) < 8 && Math.abs(parseFloat(o.style.top) - y) < 8) {
        b.style.display = 'none';
        return;
      }
    }
    b.style.display = 'block';
    b.style.left = x + 'px';
    b.style.top = y + 'px';
  }

  function handleCards() {
    var frames = document.querySelectorAll('iframe');
    for (var i = 0; i < frames.length; i++) {
      var f = frames[i];
      var st = f.getAttribute('style') || '';
      if (st.indexOf('position: fixed') === -1) continue;
      if (st.indexOf('2147483647') === -1) continue;
      if (closedAlready()) { hideCard(f); continue; }
      if (f.getAttribute('data-ow-moved') !== '1') {
        f.style.setProperty('inset', 'auto auto 12px auto', 'important');
        f.style.setProperty('top', 'auto', 'important');
        f.style.setProperty('right', 'auto', 'important');
        f.style.setProperty('left', '50%', 'important');
        f.style.setProperty('bottom', '12px', 'important');
        f.style.setProperty('transform', 'translateX(-50%) scale(0.5)', 'important');
        f.style.setProperty('transform-origin', 'bottom center', 'important');
        // Keep the card one step below our close button so the button wins clicks.
        f.style.setProperty('z-index', '2147483646', 'important');
        f.setAttribute('data-ow-moved', '1');
      }
      if (!f.__owBtn || !f.__owBtn.parentNode) f.__owBtn = makeClose(f);
      placeButton(f, f.__owBtn);
    }
  }
  handleCards();
  var ticks = 0;
  var timer = setInterval(function () { handleCards(); if (++ticks > 40) clearInterval(timer); }, 1500);
  document.addEventListener('DOMContentLoaded', handleCards);
  window.addEventListener('resize', handleCards);
  window.addEventListener('scroll', handleCards, { passive: true });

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

/* Extra ad networks: Adcash (pop / banner / in-page push, three separate zones)
 * and the HilltopAds popunder. Additions only: nothing above changes. */
(function () {
  try {
    if (window.__owAdExtra) return;
    window.__owAdExtra = 1;
    var h = document.head || document.getElementsByTagName('head')[0];
    if (!h) return;

    var POP = '12579022';      /* one impression per visitor per day, 15s delay */
    var BANNER = '12579038';
    var PUSH = '12579030';
    var placed = false;

    function call(fn, opts) {
      try {
        if (window.aclib && typeof window.aclib[fn] === 'function') {
          window.aclib[fn](opts);
          return true;
        }
      } catch (e) {}
      return false;
    }

    /* Banner and in-page push go in the ad-slot positions, called from a script
     * element inside each slot so the network renders where the slot is. */
    function placeSlots() {
      if (placed) return;
      var slots = [].slice.call(document.querySelectorAll('.ad-slot'));
      if (!slots.length) return;
      placed = true;
      function inline(host, code) {
        var s = document.createElement('script');
        s.type = 'text/javascript';
        s.text = code;
        host.appendChild(s);
      }
      inline(slots[0], "try{aclib.runBanner({zoneId:'" + BANNER + "'})}catch(e){}");
      inline(slots[1] || slots[0], "try{aclib.runInPagePush({zoneId:'" + PUSH + "',maxAds:1})}catch(e){}");
    }

    /* 1. Adcash library, once, in the head. */
    var ac = document.createElement('script');
    ac.id = 'aclib';
    ac.type = 'text/javascript';
    ac.src = '//acscdn.com/script/aclib.js';
    ac.onload = function () {
      call('runPop', { zoneId: POP });
      placeSlots();
    };
    h.appendChild(ac);

    /* 2. HilltopAds popunder and its referrer meta were removed on 20 Dec: it intercepted every
     * click on the page, sending the reader to an ad before their destination. The Adcash pop
     * (zone 12579022, once per visitor per day) stays and does not touch clicks. */

    /* 4. If the page was already parsed when this runs, place the slots now. */
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', placeSlots);
    } else {
      placeSlots();
    }
  } catch (e) {}
})();
