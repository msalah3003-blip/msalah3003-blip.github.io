/* 18 Dec: the channel list used to live in this file. It said «عالم الحيوان بالعربي» months after
   the channel was renamed, because a name written into a script is a name nobody updates. The list
   is read now from the published channel-stats.json, which the YouTube refresh rewrites with the
   channel's current title. If nothing can be read, the label says it is a channel of ours instead of
   naming the wrong one. */
(function () {
  var script = document.currentScript;
  var SITE_BASE = (script && script.getAttribute('data-site-base')) ||
    (script && script.src ? new URL(script.src, location.href).origin : location.origin);
  SITE_BASE = String(SITE_BASE).replace(/\/$/, '');
  // 26/12 (main): اسم القناة في مفتاح إعداد واحد، مش جوه السكريبت.
  // الملف ده هو المصدر الوحيد: channel_id مظبوط = كل زر اشتراك في الموقع بيروح للقناة دي
  // (سطر واحد يقلب السلوك). channel_id فاضي = السلوك القديم (اختيار عشوائي) زي ما هو.
  var SITE_CHANNEL_SRC = SITE_BASE + '/go/sub/site-channel.js';
  var SOURCES = [
    SITE_BASE + '/data/channel-stats.json',
    SITE_BASE + '/appdata/data/channel-stats.json',
    SITE_BASE + '/empire-app/data/channel-stats.json'
  ];
  function channels(d) {
    var ch = (d && d.channels) || [];
    return ch.filter(function (c) { return c && c.name && (c.url || c.id || c.handle); });
  }
  /* 26 Dec: الضغطة كانت بتضيع — اللينك كان رايح يوتيوب مباشرة من غير ما تتعدّ.
     القناة اللي ليها صفحة /go/sub/<slug>/ بتتحوّل عليها (بتعدّ الضغطة وتودّي يوتيوب
     في نفس اللحظة)؛ اللي ملهاش صفحة بيفضل على اللينك المباشر. */
  var SUB_SLUG = {"UCGavIILx-JwoBVChQlQ4MtA":"ulumbasitascience","UCg4XKiWq6ejDjoOROp4GXEA":"el-mundo-del-futuro","UCKvRK5kjgwOeOmotrvCTLWg":"le-monde-du-futur","UC8IczfO4iR8ExdMYZdBfz2A":"die-welt-der-zukunft","UCho-X62KTMBjgv2keEHR2yg":"gelecegin-dunyasi","UCLhKW7lh5FMIum6b0m42J3g":"cairo-online","UC9N-Y8PuoMHx-WWiqXTM_OQ":"alaamaqar","UCDGHOxXXxwI5JV9GCOWjd4Q":"atlaswaterar","UCAyeLRExaX0own-DoW4llLw":"lemazanansa","UC-IX8wHjWiMW32Fi5Qklj7Q":"sharhbebasata","UCUljN7NrnkK9OjHUHhxjj5Q":"architectureengineer","UCcz4HpFQbDJs8GY3yHzL-xw":"tarikhhikaya","UCu8KZUiwuY6AJrmKolysF7w":"ghumoodwaloghz","UCXpSGa-aMtJcBcqUthHWm2w":"hekayatalnojoom","UCU4RDytMW1I-sW8hX7B9zNg":"alamalhayawanbilarabi","UCR31my52W1u6EO8yaQu4o6g":"englishbelarabiyy","UC9tRFSF5RYQRNxKRxhn0xTQ":"mostaqbal3alam","UC2NlKF0lTfjAIiQt0AsDnPQ":"alamalquloob"};
  function apply(c) {
    var u = c.url || ('https://www.youtube.com/channel/' + c.id);
    var slug = SUB_SLUG[c.id];
    var href = slug ? (SITE_BASE + '/go/sub/' + slug + '/') : (u + (u.indexOf('?') >= 0 ? '&' : '?') + 'sub_confirmation=1');
    Array.prototype.forEach.call(document.querySelectorAll('a[data-ow-sub-rand]'), function (a) { a.href = href; });
    Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub-name]'), function (e) { e.textContent = c.name; });
      Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub-box]'), function (e) { e.hidden = false; });
  }

  function fallback() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub-name]'), function (e) {
      if (e.textContent.trim()) e.textContent = 'قناة من قنواتنا';
    });
  }
  function readConfig(cb) {
    var sc = document.createElement('script');
    sc.src = SITE_CHANNEL_SRC;
    sc.onload = function () { cb(window.SITE_CHANNEL || null); };
    sc.onerror = function () { cb(null); };
    document.head.appendChild(sc);
  }

  function pin() {
    readConfig(function (cfg) {
      (function () {
        var want = cfg && (cfg.channel_id || '');
        if (!want) { hideCta(); return; }
        var found = null;
        var idx = 0;
        (function scan() {
          if (idx >= SOURCES.length) { if (found) { apply(found); } else { hideCta(); } return; }
          fetch(SOURCES[idx], { cache: 'no-store' })
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (d) {
              var list = channels(d);
              found = list.filter(function (c) { return c.id === want; })[0] || null;
              idx += 1;
              if (found) { apply(found); } else { scan(); }
            })
            .catch(function () { idx += 1; scan(); });
        })();
      })();
    });
  }

  // 26/12 (main): مفيش قناة محددة = مفيش تحويل. الزر بيتخفي، والقارئ ما بيتحوّلش لقناة عشوائية.
  function hideCta() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-ow-sub], [data-ow-sub-box], .ow-subscribe'), function (e) {
      e.hidden = true;
      e.style.display = 'none';
    });
    Array.prototype.forEach.call(document.querySelectorAll('a[data-ow-sub-rand]'), function (a) {
      a.removeAttribute('href');
      a.style.display = 'none';
    });
    fallback();
  }

  function next(i) {
    if (i >= SOURCES.length) { fallback(); return; }
    fetch(SOURCES[i], { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var list = channels(d);
        if (!list.length) { next(i + 1); return; }
        hideCta();  // 26/12 (main): مفيش اختيار عشوائي — القناة تتحدد من المفتاح بس
      })
      .catch(function () { next(i + 1); });
  }
  pin();
})();
