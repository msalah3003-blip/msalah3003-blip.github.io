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
  /* The contact route is the form below: it delivers to the owner's inbox
   * without printing a phone number or an email address anywhere on the page.
   * An entry here would put a button back in the row, and the href would carry
   * the number or the address again, so this list stays empty on purpose. */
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





/* Contact form.
 * Posts to Web3Forms, which forwards the message to the owner's inbox. The key
 * below is a public form id, not an address, so no email appears in this file.
 * A submit that gets no answer in ten seconds says so plainly instead of leaving
 * the visitor waiting on a spinner that never ends.
 */
(function () {
  var host = document.querySelector(".contact .wrap");
  if (!host) return;
  var ar = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
  var L = ar ? {
    legend: "أو ابعت رسالة من هنا",
    name: "الاسم",
    email: "إيميلك",
    msg: "الرسالة",
    send: "ابعت",
    sending: "بيتبعت…",
    ok: "وصلت الرسالة. هرد عليك في أقرب وقت.",
    slow: "مش متأكد إن رسالتك وصلت. لو محتاج رد سريع، ابعت واتساب أو تيليجرام من الأزرار اللي فوق.",
    err: "الفورم مش شغال دلوقتي. استخدم واتساب أو تيليجرام من الأزرار اللي فوق.",
    fast: "محتاج رد سريع؟ ابعت واتساب أو تيليجرام من الأزرار اللي فوق."
  } : {
    legend: "Or send a message here",
    name: "Name",
    email: "Your email",
    msg: "Message",
    send: "Send",
    sending: "Sending…",
    ok: "Got it. I will reply as soon as I can.",
    slow: "Not sure your message arrived. If you need a quick reply, use WhatsApp or Telegram from the buttons above.",
    err: "The form is not working right now. Use WhatsApp or Telegram from the buttons above.",
    fast: "Need a quick reply? Use WhatsApp or Telegram from the buttons above."
  };

  var css = document.createElement("style");
  css.textContent =
    ".cform{margin:22px 0 0;max-width:560px;text-align:start}" +
    ".cform fieldset{border:0;padding:0;margin:0}" +
    ".cform legend{font-size:.95rem;opacity:.75;margin-bottom:10px;padding:0}" +
    ".cform label{display:block;font-size:.9rem;margin:10px 0 4px;opacity:.85}" +
    ".cform input,.cform textarea{width:100%;box-sizing:border-box;padding:10px 12px;border-radius:10px;" +
    "border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.06);color:inherit;" +
    "font:inherit;font-size:.95rem}" +
    ".cform textarea{min-height:110px;resize:vertical}" +
    ".cform input:focus,.cform textarea:focus{outline:2px solid rgba(255,255,255,.45);outline-offset:1px}" +
    ".cform button{margin-top:14px;padding:10px 20px;border-radius:999px;border:0;cursor:pointer;" +
    "font:inherit;font-size:.95rem;font-weight:600;background:#fff;color:#111}" +
    ".cform button[disabled]{opacity:.6;cursor:default}" +
    ".cform .cmsg{margin:10px 0 0;font-size:.9rem;min-height:1.2em}" +
    ".cform .cmsg.ok{color:#7fd6a0}.cform .cmsg.err{color:#ffb4a2}" +
    ".cform .cfast{margin:10px 0 0;font-size:.85rem;opacity:.7}" +
    ".cform .hp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}";
  document.head.appendChild(css);

  var form = document.createElement("form");
  form.className = "cform";
  form.innerHTML =
    '<fieldset><legend>' + L.legend + '</legend>' +
    '<label for="cf-name">' + L.name + '</label>' +
    '<input id="cf-name" name="name" type="text" required autocomplete="name">' +
    '<label for="cf-email">' + L.email + '</label>' +
    '<input id="cf-email" name="email" type="email" required autocomplete="email">' +
    '<label for="cf-msg">' + L.msg + '</label>' +
    '<textarea id="cf-msg" name="message" required></textarea>' +
    '<input class="hp" type="text" name="botcheck" tabindex="-1" autocomplete="off" aria-hidden="true">' +
    '<button type="submit">' + L.send + '</button>' +
    '<p class="cfast">' + L.fast + '</p>' +
    '<p class="cmsg" role="status" aria-live="polite"></p></fieldset>';
  host.appendChild(form);

  var out = form.querySelector(".cmsg");
  var btn = form.querySelector("button");

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (form.querySelector('[name="botcheck"]').value) return;
    out.className = "cmsg";
    out.textContent = L.sending;
    btn.disabled = true;
    var ctl = window.AbortController ? new AbortController() : null;
    var slowTimer = setTimeout(function () {
      out.className = "cmsg err";
      out.textContent = L.slow;
      btn.disabled = false;
      if (ctl) ctl.abort();
    }, 10000);
    fetch("https://api.web3forms.com/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify({
        access_key: "2a01869f-306a-48ac-be54-0918e0648393",
        name: form.name.value.trim(),
        email: form.email.value.trim(),
        message: form.message.value.trim(),
        subject: "Portfolio contact form"
      }),
      signal: ctl ? ctl.signal : undefined
    }).then(function (r) { clearTimeout(slowTimer); return r.json(); }).then(function (d) {
      clearTimeout(slowTimer);
      if (d && d.success) {
        form.reset();
        out.className = "cmsg ok";
        out.textContent = L.ok;
      } else {
        out.className = "cmsg err";
        out.textContent = L.err;
      }
      btn.disabled = false;
    }).catch(function () {
      clearTimeout(slowTimer);
      btn.disabled = false;
    });
  });
})();

/* Contact form.
 * Posts to FormSubmit, which forwards the message to the owner's inbox.
 * The address never appears in this file: the endpoint below is FormSubmit's
 * random string for this site, not an email address.
 * If the service is unreachable the visitor is told to use the buttons above,
 * so a dead endpoint costs a reply route, never a silent lost message.
 */
(function () {
  var host = document.querySelector(".contact .wrap");
  if (!host) return;
  var ar = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
  var L = ar ? {
    legend: "ابعت رسالة",
    name: "الاسم",
    email: "إيميلك",
    msg: "الرسالة",
    send: "ابعت",
    sending: "بيتبعت…",
    ok: "وصلت الرسالة. هرد عليك في أقرب وقت.",
    err: "الفورم مش شغال دلوقتي. جرّب من GitHub أو من صفحة الخدمات."
  } : {
    legend: "Send a message",
    name: "Name",
    email: "Your email",
    msg: "Message",
    send: "Send",
    sending: "Sending…",
    ok: "Got it. I will reply as soon as I can.",
    err: "The form is not working right now. Try GitHub or the services page."
  };

  var css = document.createElement("style");
  css.textContent =
    ".cform{margin:22px 0 0;max-width:560px;text-align:start}" +
    ".cform fieldset{border:0;padding:0;margin:0}" +
    ".cform legend{font-size:.95rem;opacity:.75;margin-bottom:10px;padding:0}" +
    ".cform label{display:block;font-size:.9rem;margin:10px 0 4px;opacity:.85}" +
    ".cform input,.cform textarea{width:100%;box-sizing:border-box;padding:10px 12px;border-radius:10px;" +
    "border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.06);color:inherit;" +
    "font:inherit;font-size:.95rem}" +
    ".cform textarea{min-height:110px;resize:vertical}" +
    ".cform input:focus,.cform textarea:focus{outline:2px solid rgba(255,255,255,.45);outline-offset:1px}" +
    ".cform button{margin-top:14px;padding:10px 20px;border-radius:999px;border:0;cursor:pointer;" +
    "font:inherit;font-size:.95rem;font-weight:600;background:#fff;color:#111}" +
    ".cform button[disabled]{opacity:.6;cursor:default}" +
    ".cform .cmsg{margin:10px 0 0;font-size:.9rem;min-height:1.2em}" +
    ".cform .cmsg.ok{color:#7fd6a0}.cform .cmsg.err{color:#ffb4a2}" +
    ".cform .hp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}";
  document.head.appendChild(css);

  var form = document.createElement("form");
  form.className = "cform";
  form.noValidate = false;
  form.innerHTML =
    '<fieldset><legend>' + L.legend + '</legend>' +
    '<label for="cf-name">' + L.name + '</label>' +
    '<input id="cf-name" name="name" type="text" required autocomplete="name">' +
    '<label for="cf-email">' + L.email + '</label>' +
    '<input id="cf-email" name="email" type="email" required autocomplete="email">' +
    '<label for="cf-msg">' + L.msg + '</label>' +
    '<textarea id="cf-msg" name="message" required></textarea>' +
    '<input class="hp" type="text" name="_honey" tabindex="-1" autocomplete="off" aria-hidden="true">' +
    '<button type="submit">' + L.send + '</button>' +
    '<p class="cmsg" role="status" aria-live="polite"></p></fieldset>';
  var note = host.querySelector("[data-contact-note]");
  if (note) { host.insertBefore(form, note); } else { host.appendChild(form); }

  var out = form.querySelector(".cmsg");
  var btn = form.querySelector("button");

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (form.querySelector('[name="_honey"]').value) return;
    out.className = "cmsg";
    out.textContent = L.sending;
    btn.disabled = true;
    var body = {
      name: form.name.value.trim(),
      email: form.email.value.trim(),
      message: form.message.value.trim(),
      _subject: "Portfolio contact form"
    };
    fetch("https://formsubmit.co/ajax/d0d279a58adb52c1e56b42588cf633df", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(body)
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && String(d.success) === "true") {
        form.reset();
        out.className = "cmsg ok";
        out.textContent = L.ok;
      } else {
        out.className = "cmsg err";
        out.textContent = L.err;
      }
      btn.disabled = false;
    }).catch(function () {
      out.className = "cmsg err";
      out.textContent = L.err;
      btn.disabled = false;
    });
  });
})();
