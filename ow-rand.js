/* 18 Dec: the channel list used to live in this file. It said «عالم الحيوان بالعربي» months after
   the channel was renamed, because a name written into a script is a name nobody updates. The list
   is read now from the published channel-stats.json, which the YouTube refresh rewrites with the
   channel's current title. If nothing can be read, the label says it is a channel of ours instead of
   naming the wrong one. */
(function () {
  var SOURCES = [
    'data/channel-stats.json',
    'appdata/data/channel-stats.json',
    '/empire-app/data/channel-stats.json'
  ];
  function channels(d) {
    var ch = (d && d.channels) || [];
    return ch.filter(function (c) { return c && c.name && (c.url || c.id || c.handle); });
  }
  function apply(c) {
    var u = c.url || ('https://www.youtube.com/channel/' + c.id);
    var href = u + (u.indexOf('?') >= 0 ? '&' : '?') + 'sub_confirmation=1';
    Array.prototype.forEach.call(document.querySelectorAll('a[data-ow-sub-rand]'), function (a) { a.href = href; });
    Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub-name]'), function (e) { e.textContent = c.name; });
  }
  function fallback() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub-name]'), function (e) {
      if (e.textContent.trim()) e.textContent = 'قناة من قنواتنا';
    });
  }
  function next(i) {
    if (i >= SOURCES.length) { fallback(); return; }
    fetch(SOURCES[i], { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var list = channels(d);
        if (!list.length) { next(i + 1); return; }
        apply(list[Math.floor(Math.random() * list.length)]);
      })
      .catch(function () { next(i + 1); });
  }
  next(0);
})();
