/* Blogger page counter: host-derived blog key, readable path slug, and referring host. */
(function () {
  try {
    var host = String(location.hostname || '').toLowerCase();
    var path = String(location.pathname || '/');
    if (!host) return;
    var refHost = 'direct';
    try {
      if (document.referrer) refHost = new URL(document.referrer).hostname.toLowerCase() || 'direct';
    } catch (e) {}

    function hexPrefix(buffer, count) {
      return Array.prototype.slice.call(new Uint8Array(buffer), 0, count)
        .map(function (b) { return b.toString(16).padStart(2, '0'); }).join('');
    }
    function slug(value, limit) {
      return String(value).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, limit) || 'home';
    }
    function send(key) {
      var url = 'https://abacus.jasoncameron.dev/hit/oneworld-evo/' + key + '?t=' + Date.now();
      fetch(url, {
        method: 'GET',
        mode: 'no-cors',
        credentials: 'omit',
        referrerPolicy: 'no-referrer',
        keepalive: true
      }).catch(function () {});
    }
    if (!(window.crypto && window.crypto.subtle && window.TextEncoder)) return;
    var enc = new window.TextEncoder();
    Promise.all([
      window.crypto.subtle.digest('SHA-256', enc.encode(host)),
      window.crypto.subtle.digest('SHA-256', enc.encode(path))
    ]).then(function (digests) {
      var hostHash = hexPrefix(digests[0], 4);
      var pathHash = hexPrefix(digests[1], 4);
      var pathSlug = slug(path, 44);
      var pageKey = 'pv-' + hostHash + '-' + pathSlug;
      var refKey = 'pr-' + hostHash + '-' + slug(path, 20) + '-' + pathHash + '-' + slug(refHost, 20);
      send(pageKey);
      send(refKey);
    }).catch(function () {});
  } catch (e) {}
})();
