/* ONE WORLD block - one shared file for every page on the network.
   Loaded with a single deferred <script> tag placed just before </body>.
   It appends one line and one link to the end of the page: no popup, no overlay,
   no interstitial, no prices, no earnings claims.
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

  function mount() {
    if (!document.body || document.getElementById(ID)) return;
    var lang = (document.documentElement.getAttribute('lang') || 'ar').slice(0, 2).toLowerCase();
    var text = lang === 'ar' ? COPY.ar : COPY.en;

    var box = document.createElement('div');
    box.id = ID;
    box.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
    box.setAttribute('lang', lang === 'ar' ? 'ar' : 'en');
    box.setAttribute('style', [
      'margin:28px auto 18px',
      'padding:10px 16px',
      'max-width:900px',
      'box-sizing:border-box',
      'font:400 13px/1.7 system-ui,-apple-system,Segoe UI,Roboto,sans-serif',
      'color:#33414a',
      'text-align:center',
      'border-top:1px solid rgba(0,0,0,.12)'
    ].join(';'));

    var a = document.createElement('a');
    a.href = URL_;
    a.textContent = text;
    a.setAttribute('rel', 'noopener');
    a.setAttribute('style', 'color:#0f4c5c;text-decoration:underline;text-underline-offset:2px');

    box.appendChild(a);
    document.body.appendChild(box);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
