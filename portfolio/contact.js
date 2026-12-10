/* The contact route for the portfolio pages lives here and nowhere else.
 *
 * To switch it: set `route` to one of the keys below and fill that key's value.
 * Both portfolio pages (Arabic and English) pick it up on their own; no page
 * markup has to change. While `route` is null the pages show a short note that
 * the route is not decided yet, and no contact button appears.
 *
 *   route: "telegram"  ->  telegram: "https://t.me/<username>"
 *   route: "whatsapp"  ->  whatsapp: "https://wa.me/<countrycode and number>"   (only if he agrees to publish the number)
 *   route: "form"      ->  form:     "https://..."                              (any form service)
 *   route: "email"     ->  email:    "mailto:<address>"                         (a public address, only if he wants one)
 */
window.OW_CONTACT = {
  route: null,
  telegram: "",
  whatsapp: "",
  form: "",
  email: ""
};

(function () {
  var c = window.OW_CONTACT || {};
  var href = c.route ? String(c[c.route] || "").trim() : "";
  if (!href) return; // not decided: the button stays hidden and the note stays visible
  var btn = document.querySelector("[data-contact]");
  if (!btn) return;
  var ar = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
  var labels = {
    telegram: ar ? "تواصل على تيليجرام" : "Message on Telegram",
    whatsapp: ar ? "تواصل على واتساب" : "Message on WhatsApp",
    form: ar ? "ابعت طلبك" : "Send a request",
    email: ar ? "ابعت إيميل" : "Send an email"
  };
  btn.href = href;
  btn.textContent = labels[c.route] || (ar ? "تواصل" : "Contact");
  btn.hidden = false;
  var note = document.querySelector("[data-contact-note]");
  if (note) note.hidden = true;
})();
