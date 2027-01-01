/* مشاركة — share behaviour for على رأس كل دقيقة
   The share links are already real hrefs in the HTML (they work without JS).
   This file adds: the phone share sheet, the bottom sheet, copy-with-confirmation,
   and attaching the article's share card as an image when the device allows it. */
(function () {
  "use strict";

  var root = document.querySelector("[data-share]");
  if (!root) return;

  var cfg = {
    url: root.getAttribute("data-url") || location.href,
    title: root.getAttribute("data-title") || document.title,
    text: root.getAttribute("data-text") || "",
    img: root.getAttribute("data-img") || "",
    card: root.getAttribute("data-card") || "",
    cardStory: root.getAttribute("data-card-story") || ""
  };

  /* ---------- toast ---------- */
  var toast = document.createElement("div");
  toast.className = "sh-toast";
  toast.setAttribute("role", "status");
  toast.setAttribute("aria-live", "polite");
  document.body.appendChild(toast);
  var toastT;
  function say(msg) {
    toast.textContent = msg;
    toast.classList.add("on");
    clearTimeout(toastT);
    toastT = setTimeout(function () { toast.classList.remove("on"); }, 2200);
  }

  /* ---------- copy ---------- */
  function copy() {
    var done = function () { say("اتنسخ اللينك — جاهز تلزقه في أي حتة"); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(cfg.url).then(done, fallback);
    } else { fallback(); }
    function fallback() {
      var t = document.createElement("textarea");
      t.value = cfg.url;
      t.setAttribute("readonly", "");
      t.style.position = "fixed"; t.style.top = "-1000px";
      document.body.appendChild(t);
      t.select();
      try { document.execCommand("copy"); done(); }
      catch (e) { say("انسخ اللينك من العنوان فوق"); }
      document.body.removeChild(t);
    }
  }

  /* ---------- native share, with the card as a file when possible ---------- */
  function canShareFiles(file) {
    return !!(navigator.canShare && navigator.share && window.File && file && navigator.canShare({ files: [file] }));
  }

  function nativeShare() {
    var payload = { title: cfg.title, text: cfg.text || cfg.title, url: cfg.url };
    if (navigator.share) {
      navigator.share(payload).catch(function () { /* user cancelled */ });
      return;
    }
    copy();
  }

  /* long-press-free "send the picture" path: share the card file itself */
  function shareCard() {
    if (!cfg.card) { nativeShare(); return; }
    fetch(cfg.card).then(function (r) { return r.blob(); }).then(function (blob) {
      var name = cfg.card.split("/").pop();
      var file = new File([blob], name, { type: blob.type || "image/png" });
      if (canShareFiles(file)) {
        return navigator.share({ files: [file], text: cfg.title + "\n" + cfg.url });
      }
      var a = document.createElement("a");
      a.href = cfg.card; a.download = name; a.click();
      say("نزّلنا الكارت — ابعته في واتساب");
    }).catch(function () { window.open(cfg.card, "_blank"); });
  }

  /* ---------- bottom sheet (phones) ---------- */
  var wrap = document.querySelector(".sh-sheet-wrap");
  function openSheet() {
    if (!wrap) { nativeShare(); return; }
    wrap.classList.add("open");
    document.documentElement.style.overflow = "hidden";
    var first = wrap.querySelector(".sh-btn");
    if (first) first.focus();
  }
  function closeSheet() {
    if (!wrap) return;
    wrap.classList.remove("open");
    document.documentElement.style.overflow = "";
  }
  if (wrap) {
    wrap.addEventListener("click", function (e) {
      if (e.target.closest("[data-sh-close]")) closeSheet();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") closeSheet();
    });
  }

  /* ---------- wiring ---------- */
  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-sh]");
    if (!el) return;
    var act = el.getAttribute("data-sh");
    if (act === "copy") { e.preventDefault(); copy(); }
    else if (act === "native") { e.preventDefault(); nativeShare(); }
    else if (act === "card") { e.preventDefault(); shareCard(); }
    else if (act === "sheet") { e.preventDefault(); openSheet(); }
    else if (act === "close") { e.preventDefault(); closeSheet(); }
  });

  /* deep link: .../article/#share opens the sheet (also how the shots are taken) */
  if (location.hash === "#share" && wrap) setTimeout(openSheet, 60);

  /* the sheet's WhatsApp entry should use the sheet's own copy of the link */
  var sheet = document.querySelector(".sh-sheet");
  if (sheet) {
    sheet.addEventListener("click", function (e) {
      if (e.target.closest("a[data-sh]")) closeSheet();
    });
  }
})();
