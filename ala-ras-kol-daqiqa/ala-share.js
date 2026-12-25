/* على رأس كل دقيقة — مشاركة حقيقية.
   بيركّب على الـ sharebar اللي البناء بيطلّعه (أزرار data-share) وما بيغيّرش الماركب.
   واتساب الأول: لو المتصفح بيدعم مشاركة ملف (navigator.canShare({files})) بيتبعت الكارت
   نفسه مع العنوان واللينك؛ لو لأ بيروح wa.me بالنص واللينك، وواتساب بيسحب صورة og:image
   من الصفحة في المعاينة. مفيش أي اعتماد على مكتبة خارجية. */
(function () {
  'use strict';
  var bar = document.querySelector('.sharebar');
  if (!bar) return;

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var meta = function (p) {
    var e = document.querySelector('meta[property="' + p + '"]') || document.querySelector('meta[name="' + p + '"]');
    return e ? (e.getAttribute('content') || '').trim() : '';
  };

  var canonical = ($('link[rel="canonical"]') || {}).href || location.href;
  var url = canonical.split('#')[0];
  var title = meta('og:title') || (($('h1') || {}).textContent || document.title || '').trim();
  var desc = meta('og:description') || meta('description');
  var ogImage = meta('og:image') || meta('twitter:image');

  /* كارت المشاركة: <link rel="share-card"> لو البناء بيحطه، وإلا نفس مسار og:image
     في مجلد img/share — الاتفاقية اللي مولد الكروت بيكتب بيه. */
  var cardLink = ($('link[rel="share-card"]') || {}).href;
  var card = cardLink || (ogImage ? ogImage.replace('/img/og/', '/img/share/').replace(/\.jpe?g$/i, '.jpg') : '');

  var waText = title + '\n' + url;
  var urls = {
    wa: 'https://wa.me/?text=' + encodeURIComponent(waText),
    tg: 'https://t.me/share/url?url=' + encodeURIComponent(url) + '&text=' + encodeURIComponent(title),
    x: 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(title) + '&url=' + encodeURIComponent(url),
    fb: 'https://www.facebook.com/sharer/sharer.php?u=' + encodeURIComponent(url)
  };

  var toast = $('#toast');
  var tTimer;
  function say(msg) {
    if (toast) {
      toast.textContent = msg;
      toast.classList.add('on');
      clearTimeout(tTimer);
      tTimer = setTimeout(function () { toast.classList.remove('on'); }, 2600);
      return;
    }
    var d = document.createElement('div');
    d.className = 'ashare-toast';
    d.setAttribute('role', 'status');
    d.textContent = msg;
    d.style.cssText = 'position:fixed;inset-inline:0;bottom:18px;margin:auto;width:max-content;max-width:90vw;' +
      'background:var(--ink);color:var(--paper);font:600 12.5px/1.4 var(--ui);padding:10px 16px;z-index:130';
    document.body.appendChild(d);
    setTimeout(function () { d.remove(); }, 2600);
  }

  function cardFile() {
    if (!card || !navigator.canShare) return Promise.resolve(null);
    return fetch(card, { mode: 'cors' })
      .then(function (r) { return r.ok ? r.blob() : null; })
      .then(function (b) {
        if (!b) return null;
        var f = new File([b], 'share-card.jpg', { type: b.type || 'image/jpeg' });
        return navigator.canShare({ files: [f] }) ? f : null;
      })
      .catch(function () { return null; });
  }

  /* مشاركة أصلية بالكارت نفسه. بترجع false لو المتصفح ما بيدعمش، عشان نروح للبديل. */
  function nativeShare(kind) {
    if (!navigator.share) return Promise.resolve(false);
    return cardFile().then(function (file) {
      var data = { title: title, text: title, url: url };
      if (file) { data.files = [file]; delete data.text; }
      return navigator.share(data).then(function () { return true; }, function (e) {
        return e && e.name === 'AbortError' ? true : false;
      });
    });
  }

  function openWa() {
    nativeShare('wa').then(function (ok) {
      if (!ok) window.open(urls.wa, '_blank', 'noopener');
    });
  }

  function copyLink() {
    var done = function () { say('اتنسخ اللينك'); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(done, function () { say('انسخ اللينك من شريط العنوان'); });
    } else { say('انسخ اللينك من شريط العنوان'); }
  }

  function downloadCard() {
    if (!card) { say('مفيش كارت للصفحة دي'); return; }
    var a = document.createElement('a');
    a.href = card;
    a.download = (location.pathname.replace(/\/$/, '').split('/').pop() || 'share') + '-card.jpg';
    a.rel = 'noopener';
    document.body.appendChild(a); a.click(); a.remove();
    say('الكارت بينزل');
  }

  /* ---------- الشيت (موبايل) ---------- */
  var sheet = null;
  function buildSheet() {
    if (sheet) return sheet;
    var d = document.createElement('div');
    d.className = 'ashare';
    d.innerHTML =
      '<div class="scrim" data-close></div>' +
      '<div class="sheet" role="dialog" aria-modal="true" aria-label="مشاركة الصفحة">' +
        '<div class="h"><span class="k">مشاركة</span>' +
          '<button class="x" type="button" data-close>إغلاق</button></div>' +
        '<div class="prev">' + (card ? '<img src="' + card + '" alt="" loading="lazy">' : '') +
          '<p>' + title.replace(/</g, '&lt;') + '</p></div>' +
        '<div class="row">' +
          '<button type="button" data-share="wa"><span class="ic">◉</span>واتساب بالكارت والصورة</button>' +
          '<a data-share="tg" href="' + urls.tg + '" target="_blank" rel="noopener"><span class="ic">➤</span>تيليجرام</a>' +
          '<a data-share="x" href="' + urls.x + '" target="_blank" rel="noopener"><span class="ic">✕</span>إكس</a>' +
          '<a data-share="fb" href="' + urls.fb + '" target="_blank" rel="noopener"><span class="ic">f</span>فيسبوك</a>' +
          '<button type="button" data-share="copy"><span class="ic">⧉</span>نسخ الرابط</button>' +
          '<button type="button" data-share="card"><span class="ic">↓</span>تنزيل الكارت</button>' +
        '</div>' +
        '<p class="tip">واتساب بيفتح بالمشاركة الأصلية للموبايل: الصورة والعنوان واللينك مرة واحدة.</p>' +
      '</div>';
    document.body.appendChild(d);
    sheet = d;
    $$('[data-close]', d).forEach(function (b) { b.addEventListener('click', close); });
    d.addEventListener('click', function (e) {
      var b = e.target.closest('[data-share]');
      if (!b) return;
      var k = b.getAttribute('data-share');
      if (k === 'wa') { close(); openWa(); }
      else if (k === 'copy') { copyLink(); }
      else if (k === 'card') { downloadCard(); }
      else { /* روابط مباشرة */ }
    });
    addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    return d;
  }
  function open() {
    var d = buildSheet();
    d.classList.add('on');
    document.documentElement.style.overflow = 'hidden';
    var box = $('.sheet', d);
    if (box) { box.setAttribute('tabindex', '-1'); box.focus({ preventScroll: true }); }
  }
  function close() {
    if (!sheet) return;
    sheet.classList.remove('on');
    document.documentElement.style.overflow = '';
  }

  var isPhone = function () { return matchMedia('(max-width:720px)').matches; };

  /* ---------- تركيب الأزرار ---------- */
  $$('[data-share]', bar).forEach(function (b) {
    var k = b.getAttribute('data-share');
    if (urls[k]) { b.setAttribute('href', urls[k]); b.setAttribute('target', '_blank'); b.setAttribute('rel', 'noopener'); }
    if (b.tagName === 'BUTTON') b.setAttribute('type', 'button');
    b.addEventListener('click', function (e) {
      e.preventDefault();
      if (k === 'wa') {
        if (isPhone() && navigator.share) return openWa();
        window.open(urls.wa, '_blank', 'noopener');
      } else if (k === 'copy') copyLink();
      else if (k === 'card') downloadCard();
      else if (k === 'save') { close(); open(); }   /* الزر القديم «حفظ» بقى يفتح الشيت */
      else if (isPhone()) open();
      /* على الديسكتوب روابط إكس/فيسبوك بتفتح من href نفسه */
    });
  });

  /* زرار «مشاركة» واحد إضافي في الشيت مش لازم على الديسكتوب. */
  var more = document.createElement('button');
  more.type = 'button';
  more.className = 'sbtn';
  more.setAttribute('data-share', 'sheet');
  more.textContent = 'كل الطرق';
  more.addEventListener('click', open);
  bar.appendChild(more);

  window.ALAShare = { open: open, close: close, url: url, card: card, title: title };
})();
