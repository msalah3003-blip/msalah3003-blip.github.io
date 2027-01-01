/* Empire Control 2.6.0 - the in-app browser fill.
 *
 * Pushed from BrowserActivity, never pulled: this file is loaded by the native side, the three
 * placeholders are replaced with JSON-quoted values there, and the result is read back once.
 * The page gets no way to call into the app.
 *
 * Returns exactly one of:
 *   ok            username and password filled
 *   nouser        password filled, no username field found
 *   step1         first screen of a two-screen login: the email was filled, the password is his to type
 *   nomatch       the page is not the entry's site. Nothing was touched.
 *   pwhidden      a login page whose password field is hidden right now. Nothing was touched.
 *   go:<url>      no login form here, but the site's own sign-in link is. Follow it once.
 *   notlogin      not a login page and no sign-in link. Nothing was touched.
 *   err           something threw. Nothing was touched.
 */
(function () {
  try {
    var WANT = __WANT__, USER = __USER__, PASS = __PASS__;

    function same(w, h) {
      if (!w || !h) return false;
      if (h === w || h === 'www.' + w || w === 'www.' + h) return true;
      if (h.length > w.length && h.slice(-(w.length + 1)) === '.' + w) return true;
      if (w.length > h.length && w.slice(-(h.length + 1)) === '.' + h) return true;
      return false;
    }

    var have = String(location.hostname || location.host || '').toLowerCase();  /* hostname: no port */
    if (!same(WANT, have)) return 'nomatch';

    function vis(el) {
      if (!el) return false;
      try {
        var r = el.getBoundingClientRect();
        var st = getComputedStyle(el);
        return r.width > 1 && r.height > 1 && st.visibility !== 'hidden' && st.display !== 'none' && st.opacity !== '0';
      } catch (e) { return false; }
    }

    function put(el, v) {
      if (!el) return;
      try {
        var d = Object.getOwnPropertyDescriptor(el.constructor.prototype, 'value');
        if (d && d.set) d.set.call(el, v); else el.value = v;
      } catch (e) { el.value = v; }
      try {
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      } catch (e) {}
      try { el.focus(); el.blur(); } catch (e) {}
    }

    function all(sel) {
      try { return Array.prototype.slice.call(document.querySelectorAll(sel)); } catch (e) { return []; }
    }

    var STRICT_USER = 'input[type=email],input[autocomplete=username],input[name*=user i],input[id*=user i],input[name*=login i],input[id*=login i],input[name*=email i],input[id*=email i]';

    /* --- a real login form: a visible password field --- */
    var pws = all('input[type=password]');
    var pw = null;
    for (var i = 0; i < pws.length; i++) { if (vis(pws[i])) { pw = pws[i]; break; } }

    if (pw) {
      var u = document.querySelector(STRICT_USER + ',input[type=text]');
      if (u) put(u, USER);
      put(pw, PASS);
      return u ? 'ok' : 'nouser';
    }

    /* --- is this page talking about signing in at all? --- */
    var KW = ['sign in', 'signin', 'sign-in', 'log in', 'login', 'تسجيل الدخول', 'الدخول', 'دخول'];
    function kw(s) {
      s = String(s || '').toLowerCase();
      for (var k = 0; k < KW.length; k++) { if (s.indexOf(KW[k]) >= 0) return true; }
      return false;
    }
    var loginish = kw(document.title) || kw(location.href) || kw((document.body && document.body.innerText || '').slice(0, 3000));

    /* --- first screen of a two-screen login: an email box and a submit, on a page about logging in.
           The keyword check is what keeps a newsletter box or a search box from being filled. --- */
    if (loginish) {
      var su = null;
      var cands = all(STRICT_USER);
      for (var c = 0; c < cands.length; c++) { if (vis(cands[c])) { su = cands[c]; break; } }
      if (su) {
        var f = su.form;
        var sub = f ? f.querySelector('button[type=submit],input[type=submit],button') : null;
        if (!f) {
          var near = su.parentNode ? su.parentNode.querySelector('button[type=submit],input[type=submit],button') : null;
          sub = near;
        }
        if (sub) { put(su, USER); return 'step1'; }
      }
    }

    /* --- a login page whose password box is not on screen yet --- */
    if (pws.length > 0) return 'pwhidden';

    /* --- the site's own sign-in link, and only on this entry's own host --- */
    var links = all('a[href]');
    var textHit = null, hrefHit = null;
    var TXT = /(^|\s)(sign\s?in|log\s?in|login|تسجيل\s*الدخول|الدخول|دخول)(\s|$)/i;
    var HREF = /(login|log-in|signin|sign-in|\/auth|session|account)/i;
    for (var l = 0; l < links.length; l++) {
      var a = links[l];
      if (!vis(a)) continue;
      var abs;
      try { abs = new URL(a.getAttribute('href'), location.href); } catch (e) { continue; }
      if (abs.protocol !== 'http:' && abs.protocol !== 'https:') continue;
      if (!same(WANT, String(abs.hostname || '').toLowerCase())) continue;
      if (abs.href === location.href) continue;
      var label = (a.innerText || a.textContent || '') + ' ' + (a.getAttribute('aria-label') || '') + ' ' + (a.getAttribute('title') || '');
      var h = abs.pathname + abs.search;
      if (HREF.test(h) && (TXT.test(label) || /login|log-in|signin|sign-in/i.test(h))) { hrefHit = hrefHit || abs.href; }
      else if (TXT.test(label)) { textHit = textHit || abs.href; }
    }
    var pick = hrefHit || textHit;
    if (pick) return 'go:' + pick;

    return 'notlogin';
  } catch (e) {
    return 'err';
  }
})()
