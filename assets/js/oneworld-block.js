/* ONE WORLD block - one shared file for every page on the network.
   Loaded with a single deferred <script> tag placed just before </body>.
   It adds one line and one link inside the page footer, so it reads as part of
   the page: no popup, no overlay, no interstitial, no prices, no earnings claims.
   Change the words or the link here and every page follows. */

(function () {
  'use strict';

  var URL_ = 'https://one-world.m-salah3003.workers.dev';
  var ID = 'ow-oneworld-block';

  if (!URL_) return;

  var COPY = {
    ar: 'عالم واحد — كل منتج بنعرضه بنقول جاي من فين ومين بيبيعه، والسعر بنقراه من صفحة المتجر نفسها. ولما تشتري من لينك عندنا ممكن ناخد عمولة من المتجر، مش منك.',
    en: 'ONE WORLD — every product we show says where it comes from and who sells it, and we read the price from the store\'s own page. When you buy through a link here, the store may pay us a commission, not you.'
  };

  function shown(el) {
    if (!el || !el.getBoundingClientRect) return false;
    var r = el.getBoundingClientRect();
    var cs = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
  }

  // Where the block belongs: the visible footer of the page, else the last
  // visible block at the end of the page, so it stays inside the page's own
  // flow and picks up that section's background and width.
  function host() {
    var sels = ['footer', '[role="contentinfo"]', '.site-footer', '.blog-footer',
                '.footer', '#footer', '#page-footer'];
    for (var i = 0; i < sels.length; i++) {
      var found = document.querySelectorAll(sels[i]);
      for (var j = found.length - 1; j >= 0; j--) {
        var f = found[j];
        if (!shown(f)) continue;
        var inner = f.querySelector('.wrap, .container, .inner, .footer-inner, .footer-wrap');
        return (inner && shown(inner)) ? inner : f;
      }
    }
    var kids = document.body.children;
    for (var k = kids.length - 1; k >= 0; k--) {
      var el = kids[k];
      var tag = el.tagName;
      if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'LINK' || el.id === ID) continue;
      if (shown(el) && el.getBoundingClientRect().height > 60) return el;
    }
    return document.body;
  }

  function mount() {
    if (!document.body || document.getElementById(ID)) return;
    var lang = (document.documentElement.getAttribute('lang') || 'ar').slice(0, 2).toLowerCase();
    var text = lang === 'ar' ? COPY.ar : COPY.en;

    var box = document.createElement('div');
    box.id = ID;
    box.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
    box.setAttribute('lang', lang === 'ar' ? 'ar' : 'en');
    box.setAttribute('style', [
      'display:block',
      'width:100%',
      'max-width:900px',
      'margin:14px auto 6px',
      'padding:10px 16px 2px',
      'box-sizing:border-box',
      'font:400 13px/1.7 system-ui,-apple-system,Segoe UI,Roboto,sans-serif',
      'color:inherit',
      'text-align:center'
    ].join(';'));

    var a = document.createElement('a');
    a.href = URL_;
    a.textContent = text;
    a.setAttribute('rel', 'noopener');
    a.setAttribute('style', 'color:inherit;text-decoration:underline;text-underline-offset:2px');

    box.appendChild(a);
    host().appendChild(box);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
