/* Contact channels for the portfolio pages. This file is the only place they are set.
 * Add, remove or reorder an entry and both pages follow: the buttons are built from
 * this list. The icons are inline SVG, so the page makes no request to any icon host.
 *
 *   { kind: "whatsapp", href: "https://wa.me/201227409274" }
 *   { kind: "telegram", href: "https://t.me/+201227409274" }
 *   { kind: "email",    href: "mailto:m.salah3003@gmail.com" }
 *
 * The phone number is never printed as text, only carried inside the link.
 */
window.OW_CONTACT = [
  { kind: "whatsapp", href: "https://wa.me/201227409274" },
  { kind: "telegram", href: "https://t.me/+201227409274" },
  { kind: "email", href: "mailto:m.salah3003@gmail.com" }
];

(function () {
  var list = window.OW_CONTACT || [];
  var box = document.querySelector("[data-contact]");
  if (!box) return;
  var ar = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
  var labels = {
    whatsapp: ar ? "واتساب" : "WhatsApp",
    telegram: ar ? "تيليجرام" : "Telegram",
    email: ar ? "إيميل" : "Email"
  };
  var icons = {
    whatsapp: '<path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm0 2a8 8 0 0 1 0 16 8 8 0 0 1-4.1-1.1l-.4-.2-2.8.7.7-2.7-.2-.4A8 8 0 0 1 12 4Zm-3.2 3.9c-.2 0-.5.1-.7.3-.3.3-.9.9-.9 2s.9 2.3 1 2.5c.1.2 1.7 2.7 4.2 3.7 2 .8 2.5.7 2.9.6.5-.1 1.5-.6 1.7-1.2.2-.6.2-1.1.2-1.2-.1-.1-.2-.2-.5-.3l-1.6-.8c-.2-.1-.4-.1-.6.1l-.7.9c-.1.2-.3.2-.5.1-.2-.1-1-.4-1.9-1.2-.7-.6-1.1-1.3-1.2-1.6-.1-.2 0-.4.1-.5l.4-.5c.1-.2.2-.3.3-.5.1-.2 0-.4 0-.5l-.7-1.7c-.2-.4-.4-.4-.6-.4Z"/>',
    telegram: '<path d="M21.9 4.3 19 19.4c-.2 1-.8 1.2-1.6.8l-4.4-3.3-2.1 2c-.2.3-.4.4-.9.4l.3-4.5 8.2-7.4c.4-.3-.1-.5-.5-.2L7.8 13.6 3.4 12.2c-1-.3-1-1 .2-1.4l17-6.6c.8-.3 1.5.2 1.3 1.1Z"/>',
    email: '<path d="M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Zm1.2 2L12 12.5 19.8 7H4.2Zm15.8 2.1-7.1 5a1.5 1.5 0 0 1-1.8 0L4 9.1V17h16V9.1Z"/>'
  };
  var made = 0;
  for (var i = 0; i < list.length; i++) {
    var c = list[i];
    if (!c || !c.kind || !c.href) continue;
    var a = document.createElement("a");
    a.className = "cbtn primary";
    a.href = c.href;
    a.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor">' +
      (icons[c.kind] || "") + '</svg><span>' + (labels[c.kind] || c.kind) + '</span>';
    box.appendChild(a);
    made++;
  }
  if (!made) return;
  box.hidden = false;
  var note = document.querySelector("[data-contact-note]");
  if (note) note.hidden = true;
})();
