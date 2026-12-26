/* ONE WORLD block - one shared file for every page on the network.
   Loaded with a single deferred <script> tag placed just before </body>.
   It adds one line and one link inside the page footer, so it reads as part of
   the page: no popup, no overlay, no interstitial, no prices, no earnings claims.
   Change the words or the link here and every page follows. */

(function () {
  'use strict';

  var URL_ = 'https://one-world.m-salah3003.workers.dev';
  // The line inside an article explains the arrangement rather than selling,
  // so it points at the how-it-works page; the footer line points at the site.
  var URL_HOW = 'https://one-world.m-salah3003.workers.dev/how';
  var ID = 'ow-oneworld-block';

  if (!URL_) return;

  var COPY = {
    ar: 'عالم واحد ONE WORLD — كل منتج بنعرضه بنقول جاي من فين ومين بيبيعه، والسعر بنقراه من صفحة المتجر نفسها. ولما تشتري من لينك عندنا ممكن ناخد عمولة من المتجر، مش منك.',
    en: "ONE WORLD — every product we show says where it comes from and who sells it, and we read the price from the store's own page. When you buy through a link here, the store may pay us a commission, not you.",
    de: "ONE WORLD — Bei jedem Produkt, das wir zeigen, steht dabei, woher es kommt und wer es verkauft; den Preis lesen wir auf der Seite des Händlers selbst ab. Wenn du über einen Link hier kaufst, kann der Händler uns eine Provision zahlen, nicht du.",
    fr: "ONE WORLD — Pour chaque produit que nous présentons, nous disons d'où il vient et qui le vend, et nous lisons le prix sur la page du marchand lui-même. Si vous achetez par un lien ici, le marchand peut nous verser une commission, pas vous.",
    pt: "ONE WORLD — Em cada produto que mostramos, dizemos de onde ele vem e quem o vende, e lemos o preço na própria página da loja. Quando você compra por um link aqui, a loja pode nos pagar uma comissão, não você.",
    es: "ONE WORLD — En cada producto que mostramos decimos de dónde viene y quién lo vende, y el precio lo leemos en la propia página de la tienda. Cuando compras por un enlace de aquí, la tienda puede pagarnos una comisión, no tú.",
    ja: "ONE WORLD — 紹介する商品はどれも、どこから来たものか、誰が売っているかを添えています。価格は販売店のページからそのまま読んでいます。このページのリンクから購入された場合、販売店から私たちに手数料が入ることがあります。あなたからいただくものではありません。",
    tr: "ONE WORLD — Gösterdiğimiz her ürünün nereden geldiğini ve kimin sattığını yazıyoruz; fiyatı da mağazanın kendi sayfasından okuyoruz. Buradaki bir bağlantıdan satın alırsanız, mağaza bize komisyon ödeyebilir, size değil.",
    it: "ONE WORLD — Per ogni prodotto che mostriamo diciamo da dove viene e chi lo vende, e il prezzo lo leggiamo dalla pagina del negozio stesso. Se compri tramite un link qui, il negozio può pagarci una commissione, non tu."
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

  // On a single-post page the line belongs inside the article, at its end and
  // before the related links, where a reader who finished reading still is.
  // Elsewhere it stays in the footer. One line per page either way.
  function articleEnd() {
    var b = document.body;
    if (!b || !/\bitem-view\b/.test(b.className || '')) return null;
    var pb = document.querySelector('.post-body');
    if (!pb || !shown(pb)) return null;
    var rel = document.getElementById('ow-related');
    return { host: pb, before: (rel && rel.parentElement === pb) ? rel : null };
  }

  function mount() {
    if (!document.body || document.getElementById(ID)) return;
    var lang = (document.documentElement.getAttribute('lang') || 'ar').slice(0, 2).toLowerCase();
    var text = COPY[lang] || COPY.en;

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
    a.href = articleEnd() ? URL_HOW : URL_;
    a.textContent = text;
    a.setAttribute('rel', 'noopener');
    a.setAttribute('style', 'color:inherit;text-decoration:underline;text-underline-offset:2px');

    box.appendChild(a);

    var slot = articleEnd();
    if (slot) {
      box.setAttribute('style', box.getAttribute('style').replace('margin:14px auto 6px', 'margin:22px 0 10px').replace('padding:10px 16px 2px', 'padding:0'));
      box.style.textAlign = (lang === 'ar') ? 'right' : 'left';
      slot.host.insertBefore(box, slot.before);
    } else {
      host().appendChild(box);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
