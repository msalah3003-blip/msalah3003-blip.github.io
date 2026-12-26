/* ONE WORLD language layer - prototype v0.1 (8 Dec 2026)
 * Reads the language versions a page already declares via
 *   <link rel="alternate" hreflang="xx" href="...">
 * and does three things: honours a stored choice, offers/auto-serves the
 * visitor's browser language, and remembers what the reader picked.
 * No dependency, no network call, ~3 KB.
 */
(function (root) {
  'use strict';

  var STORE = 'ow_lang';
  var OPTOUT = 'ow_lang_asked';
  var BOT_RE = /bot|crawl|spider|slurp|googlebot|bingpreview|baidu|yandex|duckduckbot|facebookexternalhit|embedly|pinterest|slackbot|twitterbot|whatsapp|telegrambot|w3c_validator/i;

  function norm(tag) { return String(tag || '').trim().toLowerCase().replace(/_/g, '-'); }
  function base(tag) { return norm(tag).split('-')[0]; }

  /* Chinese needs script, not just region: zh-CN/SG -> zh-hans, zh-TW/HK/MO -> zh-hant */
  function scriptVariant(tag, avail) {
    var parts = norm(tag).split('-');
    if (parts[0] !== 'zh') return null;
    var want = parts.indexOf('hant') >= 0 || ['tw', 'hk', 'mo'].indexOf(parts[1]) >= 0 ? 'zh-hant' : 'zh-hans';
    if (avail.indexOf(want) >= 0) return want;
    var other = want === 'zh-hans' ? 'zh-hant' : 'zh-hans';
    if (avail.indexOf(other) >= 0 && parts.length > 1) return other;
    return null;
  }

  /* pure: pick the best available language for a list of visitor tags */
  function pickLanguage(visitorLangs, available, fallback) {
    var avail = available.map(norm);
    var list = (visitorLangs || []).map(norm);
    for (var i = 0; i < list.length; i++) {
      var v = list[i];
      if (!v) continue;
      if (avail.indexOf(v) >= 0) return { code: v, match: 'exact' };
      var zh = scriptVariant(v, avail);
      if (zh) return { code: zh, match: 'script' };
      var b = base(v);
      if (avail.indexOf(b) >= 0) return { code: b, match: 'base' };
    }
    return { code: norm(fallback), match: 'none' };
  }

  function isBot(nav) {
    if (!nav) return false;
    if (nav.webdriver === true) return true;
    return BOT_RE.test(nav.userAgent || '');
  }

  /* read the hreflang cluster the build step wrote into the page */
  function alternates(doc) {
    var out = {}, nodes = doc.querySelectorAll('link[rel="alternate"][hreflang]');
    for (var i = 0; i < nodes.length; i++) {
      var l = norm(nodes[i].getAttribute('hreflang'));
      if (l && l !== 'x-default') out[l] = nodes[i].getAttribute('href');
    }
    return out;
  }

  function pageLang(doc) { return norm(doc.documentElement.getAttribute('lang')) || 'ar'; }

  function store(key, val) { try { if (val === undefined) return localStorage.getItem(key); localStorage.setItem(key, val); } catch (e) { return null; } }
  function sess(key, val) { try { if (val === undefined) return sessionStorage.getItem(key); sessionStorage.setItem(key, val); } catch (e) { return null; } }

  /* absolute, trailing-slash-insensitive form of a URL, for comparing "am I already there?" */
  function normUrl(u) {
    var s = String(u || '').trim();
    try { s = new URL(s, (root.document && root.document.location && root.document.location.href) || 'https://example.invalid/').href; } catch (e) {}
    return norm(s).replace(/\/+$/, '');
  }

  /* two URLs name the same page when they differ only by a trailing /index.html */
  function samePage(a, b) {
    var x = normUrl(a).replace(/\/index\.html$/, '');
    var y = normUrl(b).replace(/\/index\.html$/, '');
    return !!x && x === y;
  }

  /* the page we are on is the language version we want: nothing to do */
  function alreadyThere(target, doc) {
    var cur = normUrl(doc.location ? doc.location.href : '');
    return !!target && !!cur && normUrl(target) === cur;
  }

  /* hop guard: refuse to bounce to the same URL twice inside a few seconds */
  var HOP = 'ow_hop';
  function hoppingBack(target, now) {
    var raw = sess(HOP);
    if (!raw) return false;
    var parts = String(raw).split('|');
    if (parts[0] !== normUrl(target)) return false;
    var t = parseInt(parts[1], 10) || 0;
    return (now - t) < 5000;
  }
  function markHop(target, now) { sess(HOP, normUrl(target) + '|' + now); }

  function banner(doc, alts, target, labels, onPick, onDismiss) {
    /* a page may already carry its own language bar; never stack a second one on it */
    try {
      if (doc.querySelector && doc.querySelector('.ow-lang, #ow-lang-bar')) return;
    } catch (e) {}
    var bar = doc.createElement('div');
    bar.setAttribute('id', 'ow-lang-bar');
    bar.setAttribute('dir', target === 'ar' ? 'rtl' : 'ltr');
    bar.setAttribute('style', 'position:fixed;left:0;right:0;bottom:0;z-index:99999;background:#0f4c5c;color:#fff;padding:12px 16px;font:15px/1.6 system-ui,sans-serif;display:flex;gap:12px;align-items:center;justify-content:center;flex-wrap:wrap;box-shadow:0 -2px 12px rgba(0,0,0,.25)');
    var msg = doc.createElement('span');
    msg.textContent = labels.prompt;
    var go = doc.createElement('a');
    go.href = alts[target];
    go.textContent = labels.go;
    go.setAttribute('style', 'background:#fff;color:#0f4c5c;padding:6px 14px;border-radius:999px;text-decoration:none;font-weight:600');
    go.addEventListener('click', function () { onPick(target); });
    var no = doc.createElement('button');
    no.type = 'button';
    no.textContent = labels.no;
    no.setAttribute('style', 'background:transparent;border:1px solid rgba(255,255,255,.6);color:#fff;padding:6px 14px;border-radius:999px;cursor:pointer;font:inherit');
    no.addEventListener('click', function () { bar.remove(); onDismiss(); });
    bar.appendChild(msg); bar.appendChild(go); bar.appendChild(no);
    doc.body.appendChild(bar);
  }

  function run(opts) {
    opts = opts || {};
    var mode = opts.mode || 'auto';            /* 'auto' | 'prompt' | 'off' */
    var doc = opts.document || root.document;
    var nav = opts.navigator || root.navigator;
    var here = pageLang(doc);
    var alts = alternates(doc);
    var current = norm(doc.location ? doc.location.pathname : '');
    var now = opts.now || Date.now();

    /* 1. explicit ?lang=xx wins and is remembered */
    var q = null;
    try { q = new URLSearchParams(doc.location.search).get('lang'); } catch (e) {}
    if (q && !alts[norm(q)]) {
      /* asked for a language this page does not have. Staying here is the honest
       * answer: falling through to the browser-language branch would send the
       * reader to a language they did not ask for. */
      return { action: 'none', reason: 'lang-not-available', lang: norm(q) };
    }
    if (q && alts[norm(q)]) {
      store(STORE, norm(q));
      var clean = '';
      try {
        var u = new URL(doc.location.href);
        u.searchParams.delete('lang');
        clean = u.pathname + u.search + u.hash;
        doc.history.replaceState(null, '', clean);
      } catch (e) { clean = ''; }
      /* Some browsers refuse replaceState, or drop it while throttling. The lang
       * parameter must not survive in the address bar: a saved or forwarded link
       * would then keep re-storing that language. If it is still there, ask the
       * bootstrap to navigate once to the clean URL (guarded so it cannot repeat). */
      var still = '';
      try { still = new URLSearchParams(doc.location.search).get('lang') || ''; } catch (e) {}
      if (still && clean && sess('ow_q') !== clean) {
        sess('ow_q', clean);
        return { action: 'follow-param', lang: norm(q), cleanUrl: clean };
      }
      /* the parameter is a request to change language, so change it now: go to the
       * version this page declares. Storing the choice and leaving the reader on
       * the page they were already reading looked like the switch did nothing. */
      if (!alreadyThere(alts[norm(q)], doc)) {
        markHop(alts[norm(q)], now);
        return { action: 'follow-param', lang: norm(q), to: alts[norm(q)] };
      }
      return { action: 'follow-param', lang: norm(q) };
    }

    /* 2. a stored choice is obeyed on every page of every property.
     *    An explicit choice always beats the browser language, and we never move a
     *    reader who is already on that language's URL, nor bounce to a URL we just
     *    sent them to. Those two guards are what keep an explicit choice from
     *    turning into a redirect loop. */
    var stored = norm(store(STORE));
    /* The stored choice applies only where the URL names no language: the property's
     * default page. A link straight to a language page is itself an explicit choice,
     * so a shared /en/ link opens in English even for a reader who picked Arabic. */
    var path = (doc.location && doc.location.pathname) || '';
    var onDefault = !/(^|\/)(en|ar|es|fr|it|de|tr|pt)(\/|$)/i.test(path);
    if (stored && onDefault && alts[stored] && stored !== here && !alreadyThere(alts[stored], doc) && !hoppingBack(alts[stored], now)) {
      markHop(alts[stored], now);
      return { action: 'redirect-stored', lang: stored, to: alts[stored] };
    }

    /* 2b. an explicit choice is final: once the reader has picked a language, the
     *     browser language never moves them again. This is the line that stops the
     *     loop where ow_lang says ar and the browser says en-US. */
    if (stored) return { action: 'none', reason: 'stored-choice', lang: stored };

    /* 3. never move a crawler */
    if (isBot(nav)) return { action: 'none', reason: 'bot' };
    if (mode === 'off') return { action: 'none', reason: 'off' };

    /* 4. first visit: browser language */
    var visitor = (nav && (nav.languages && nav.languages.length ? nav.languages : [nav.language])) || [];
    var best = pickLanguage(visitor, Object.keys(alts), here);
    if (!best.code || best.code === here) return { action: 'none', reason: 'same-language' };

    if (store(OPTOUT) === '1') return { action: 'none', reason: 'asked-before' };

    if (mode === 'auto') {
      if (alreadyThere(alts[best.code], doc) || hoppingBack(alts[best.code], now)) return { action: 'none', reason: 'already-there' };
      markHop(alts[best.code], now);
      return { action: 'redirect-detected', lang: best.code, to: alts[best.code] };
    }

    banner(doc, alts, best.code, opts.labels || {}, function (l) { store(STORE, l); },
           function () { store(OPTOUT, '1'); });
    return { action: 'prompt', lang: best.code };
  }


  /* a click on any language switcher link is an explicit choice: remember it, so the
   * page we land on does not send the reader back to the language they just left. */
  function wireSwitchers(doc) {
    if (!doc || !doc.addEventListener) return;
    doc.addEventListener('click', function (ev) {
      var a = ev.target;
      while (a && a.tagName !== 'A') a = a.parentNode;
      if (!a || !a.getAttribute) return;
      var hl = norm(a.getAttribute('hreflang'));
      if (!hl) return;
      var known = alternates(doc);
      if (known[hl]) { store(STORE, hl); sess(HOP, ''); }
    }, true);
  }

  /* bootstrap: runs on every page that includes the script */
  var BOOTED = false;
  function boot() {
    if (BOOTED) return;   /* some pages include the script twice; boot once */
    BOOTED = true;
    var mode = 'auto';
    var meta = root.document.querySelector('meta[name="ow-lang-mode"]');
    if (meta) mode = meta.getAttribute('content') || 'auto';
    wireSwitchers(root.document);
    var r = run({ mode: mode });
    if (r && r.cleanUrl) { root.location.replace(r.cleanUrl); return; }
    if (r && r.to) {
      root.location.replace(r.to);
    }
  }
  if (root.document) {
    if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', boot);
    else boot();
  }

  var api = { pickLanguage: pickLanguage, isBot: isBot, alternates: alternates, pageLang: pageLang, run: run, normUrl: normUrl, STORE: STORE, OPTOUT: OPTOUT };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.OW_I18N = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);


/* page counter: first-party call to the ONE WORLD worker, one per page load */
(function(){try{var api=window.OW_I18N||{},p=location.pathname.split("/").filter(Boolean),s=(p[0]||"").toLowerCase();
if((s==="akhbar"||s==="awraq"||s==="shop"||s==="namazij")&&!(api.isBot&&api.isBot(navigator))){
var l=(api.pageLang?api.pageLang(document):(document.documentElement.lang||"ar")).slice(0,2);
fetch("https://one-world.m-salah3003.workers.dev/pv?s="+s+"&p="+encodeURIComponent(location.pathname)+"&l="+l+"&r="+encodeURIComponent(document.referrer),{mode:"no-cors",keepalive:true}).catch(function(){})}}catch(e){}})();

/* ad units for the sections whose pages are published from their own repos.
 * Runs only on the allowed section prefixes and only when the page does not
 * already carry the Adsterra units (no bauval.org anywhere), so a page that was
 * edited by hand can never end up with the units twice. */
(function () {
  try {
    var doc = document;
    var ALLOW = ['mozakra', 'simple-science', 'adawatik', 'thikaa', 'simple-explainers', 'oneworld-explained'];
    var sec = (location.pathname.split('/').filter(Boolean)[0] || '').toLowerCase();
    if (ALLOW.indexOf(sec) < 0) return;
    // legal/utility pages never carry ads
    var leaf = (location.pathname.split('/').filter(Boolean).pop() || '').toLowerCase().replace(/\.html?$/, '');
    if (/^(privacy|terms|contact|404|disclaimer)$/.test(leaf)) return;
    var K7 = '8ea432186d9eb9fa57b73ae557cb0fe2';
    var K3 = '8447dd9fe112fc63f9d6cfebd56a6566';
    var NAT = 'e56e6994556221e1fc2ed70e67644e53';
    function hasAds() {
      if (doc.getElementById('container-' + NAT)) return true;
      return /bauval\.org/.test(doc.documentElement.innerHTML || '');
    }
    function box(maxw) {
      var d = doc.createElement('div');
      d.setAttribute('dir', 'ltr');
      d.setAttribute('data-ow-ad', '1');
      d.style.textAlign = 'center';
      d.style.margin = '14px auto 18px';
      d.style.maxWidth = maxw;
      d.style.overflow = 'hidden';
      return d;
    }
    function iframeAd(el, key, w, h) {
      var s1 = doc.createElement('script');
      s1.type = 'text/javascript';
      s1.text = "atOptions = {'key':'" + key + "','format':'iframe','height':" + h + ",'width':" + w + ",'params':{}};";
      var s2 = doc.createElement('script');
      s2.setAttribute('data-cfasync', 'false');
      s2.src = 'https://bauval.org/22/' + key;
      el.appendChild(s1);
      el.appendChild(s2);
    }
    function nativeAd(el) {
      var s = doc.createElement('script');
      s.async = true;
      s.setAttribute('data-cfasync', 'false');
      s.src = 'https://bauval.org/21/' + NAT;
      var c = doc.createElement('div');
      c.id = 'container-' + NAT;
      el.appendChild(s);
      el.appendChild(c);
    }
    function place() {
      if (hasAds()) return;
      var main = doc.querySelector('main') || doc.body;
      var top = box('728px');
      iframeAd(top, K7, 728, 90);
      var head = doc.querySelector('header') || doc.querySelector('nav');
      if (head && head.parentNode) head.parentNode.insertBefore(top, head.nextSibling);
      else main.insertBefore(top, main.firstChild);
      var mid = box('300px');
      iframeAd(mid, K3, 300, 250);
      var scope = doc.querySelector('article') || main;
      var ps = scope.getElementsByTagName('p');
      if (ps.length >= 3 && ps[2].parentNode) ps[2].parentNode.insertBefore(mid, ps[2].nextSibling);
      else scope.appendChild(mid);
      var last = box('728px');
      nativeAd(last);
      var foot = doc.querySelector('footer');
      if (foot && foot.parentNode) foot.parentNode.insertBefore(last, foot);
      else main.appendChild(last);
    }
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', place);
    else place();
  } catch (e) {}
})();

/* Page counter, one key per page, added 2026-12-13.
 * Until now only /go/yt/ called the counter, so every other number read as
 * "nobody came" when it really meant "nothing is wired". The key comes from the
 * path, so a page that already loads this file is counted without touching the
 * page itself. It counts page opens, nothing else: no identifiers, no cookies. */
(function () {
  try {
    var p = location.pathname.replace(/index\.html$/, '').replace(/\/+$/, '');
    var slug = p.replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 58);
    // The counter service rejects keys shorter than 3 characters, so the home
    // page needs a word, not an empty slug: "/" counts as pv-home.
    var key = 'pv-' + (slug || 'home');
    // A GET, not a beacon: the counter service refuses POST (tested in a real
    // browser on 13 Dec, "Failed to fetch"), and a beacon that fails is silent.
    // The timestamp keeps the browser from serving the ping out of cache.
    var url = 'https://abacus.jasoncameron.dev/hit/oneworld-evo/' + key + '?t=' + Date.now();
    new Image().src = url;
    // Where it came from, when the browser says. A bare count cannot tell a reader from a crawler from
    // an agent's own check, and on 13 Dec twenty-five opens appeared with no way to name the source.
    // The second key is the same page with its referrer host: pv-mozakra--ref-direct, --ref-google, ...
    try {
      var ref = 'direct';
      if (document.referrer) {
        var h = new URL(document.referrer).hostname.replace(/^www\./, '');
        if (h && h !== location.hostname) ref = h.replace(/[^A-Za-z0-9]+/g, '-').slice(0, 40);
      }
      var rurl = 'https://abacus.jasoncameron.dev/hit/oneworld-evo/' + key + '--ref-' + ref + '?t=' + Date.now();
      /* 26 Dec: `new Image()` مش keepalive — الطلب التاني (المصدر) كان بيتقطع لما
       الصفحة تتقفل أو الزائر يتنقل، فالعدّ الأساسي بيلحق والمصدر لأ. fetch بـkeepalive
       هو نفس اللي صفحات /go/sub/ بتستخدمه ومفاتيحها بتتخلق عادي. */
    fetch(rurl, {mode: 'no-cors', keepalive: true}).catch(function () {});
    } catch (e) {}
  } catch (e) {}
})();
