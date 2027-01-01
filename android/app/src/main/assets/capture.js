/* One World 2.6.119 - what the in-app browser reads from a sign-in page, pulled by the native side only.
 * It writes nothing into the page and the page gets no way to call into the app. The reply goes straight
 * back to the native caller. It is bundled with the app: nothing from a site or a server is ever run here.
 * Returns a JSON string: {pwField, pw, user, otp}. */
(function () {
  try {
    function vis(e) {
      var r = e.getBoundingClientRect(), s = getComputedStyle(e);
      return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
    }
    function all(q, root) { return [].slice.call((root || document).querySelectorAll(q)); }
    var pws = all('input[type=password]').filter(vis);
    var USERQ = 'input[type=email],input[autocomplete="username"],input[autocomplete="email"],input[name*="user" i],input[name*="email" i],input[name*="login" i],input[name*="mail" i],input[id*="user" i],input[id*="email" i],input[id*="login" i],input[id*="mail" i]';
    function userOf(scope, before) {
      var c = all(USERQ, scope).filter(function (e) { return vis(e) && e.type !== 'password' && e.type !== 'hidden' && e.value; });
      if (before) c = c.filter(function (e) { return (e.compareDocumentPosition(before) & 4) !== 0; });
      return c.length ? c[c.length - 1].value : '';
    }
    var pw = '', user = '';
    for (var i = 0; i < pws.length; i++) {
      if (pws[i].value) { pw = pws[i].value; user = userOf(pws[i].form || document, pws[i]) || userOf(document, pws[i]); break; }
    }
    if (!pws.length) user = userOf(document, null);
    var otp = !!document.querySelector('input[autocomplete="one-time-code"],input[name*="otp" i],input[id*="otp" i],input[name*="totp" i],input[name*="2fa" i],input[name*="verification" i],input[id*="verification" i],input[inputmode=numeric][maxlength="6"]');
    return JSON.stringify({ pwField: pws.length > 0, pw: pw, user: user, otp: otp && pws.length === 0 });
  } catch (e) { return JSON.stringify({ err: 1 }); }
})()
