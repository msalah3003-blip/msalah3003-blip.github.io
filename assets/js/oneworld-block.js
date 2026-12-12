/* ONE WORLD block - one shared file for every page on the network.
   Loaded with a single deferred <script> tag placed just before </body>.
   It adds one line and one link inside the page footer, so it reads as part of
   the page: no popup, no overlay, no interstitial, no prices, no earnings claims.
   Change the words or the link here and every page follows. */

(function () {
  'use strict';

  var URL_ = 'https://msalah3003-blip.github.io/market/';
  var ID = 'ow-oneworld-block';

  if (!URL_) return;

  var COPY = {
    ar: 'ONE WORLD — منتجات رقمية مختارة: كل منتج بصفحة وسعره، والشراء بيتم عند المتجر، والموقع بياخد عمولة من المتجر مش منك.',
    en: 'ONE WORLD — selected digital products: each one has its own page and price, you buy at the seller\'s store, and the site earns a commission from the store, not from you.'
  };

  // The footer of the page, or the best stand-in for it.
  function host() {
    var sel = ['footer', '[role="contentinfo"]', '#footer', '.site-footer',
               '.blog-footer', '.footer', '#page-footer'];
    for (var i = 0; i < sel.length; i++) {
      var found = document.querySelectorAll(sel[i]);
      if (found.length) {
        var f = found[found.length - 1];
        var inner = f.querySelector('.wrap, .container, .inner, .footer-inner, .footer-wrap, .row');
        return inner || f;
      }
    }
    return null;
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

    var target = host();
    if (target) {
      target.appendChild(box);
    } else {
      // No footer at all: keep it in the flow, at the end of the page content,
      // rather than hanging off the body after the last section.
      var main = document.querySelector('main, [role="main"], #content, .post, article');
      (main || document.body).appendChild(box);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
