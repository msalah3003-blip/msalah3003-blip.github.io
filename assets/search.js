/* ONE WORLD site search — self-contained, no backend, no external service.
 * Loads /search-index.json only when the visitor focuses the box.
 * Injects its own markup and styles, so pages need only the script tag. */
(function () {
  var loaded = false, loading = false, idx = null, box, input, panel, active = -1;
  var CSS = '.owsearch{position:relative;flex:0 1 240px;margin-inline-start:10px;z-index:2147483000}' +
    '.owsearch input{width:100%;padding:9px 14px;border-radius:999px;border:1px solid rgba(255,255,255,.18);background:rgba(255,255,255,.08);color:inherit;font-family:inherit;font-size:14px;outline:none}' +
    '.owsearch input::placeholder{opacity:.7}' +
    '.owsearch .owsearch-panel{position:absolute;top:calc(100% + 88px);inset-inline-start:0;width:min(420px,86vw);max-height:60vh;overflow:auto;background:#0d1522;color:#F6F4F1;border:1px solid rgba(255,255,255,.14);border-radius:14px;box-shadow:0 18px 40px rgba(0,0,0,.45);padding:6px}' +
    '.owsearch .owsearch-panel[hidden]{display:none}' +
    '.owsearch .sr-item{display:block;padding:10px 12px;border-radius:10px;text-decoration:none;color:inherit}' +
    '.owsearch .sr-item:hover,.owsearch .sr-item.on{background:rgba(90,209,200,.14)}' +
    '.owsearch .sr-t{display:block;font-weight:700;font-size:14px;line-height:1.5}' +
    '.owsearch .sr-d{display:block;opacity:.72;font-size:12.5px;line-height:1.6;margin-top:2px}' +
    '.owsearch .sr-empty{padding:12px;opacity:.72;font-size:13px}';
  function norm(s) {
    return (s || "").toLowerCase()
      .replace(/[\u064B-\u0652\u0670\u0640]/g, "")
      .replace(/[\u0623\u0625\u0622\u0671]/g, "\u0627")
      .replace(/\u0649/g, "\u064A")
      .replace(/\u0629/g, "\u0647")
      .replace(/[^\w\u0600-\u06FF\s]/g, " ")
      .replace(/\s+/g, " ").trim();
  }
  var waiters = [];
  function flush() {
    var w = waiters; waiters = [];
    for (var i = 0; i < w.length; i++) { try { w[i](); } catch (e) {} }
  }
  function load(cb) {
    if (idx) return cb();
    waiters.push(cb);
    if (loading) return;
    loading = true;
    fetch("/search-index.json", { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (list) {
        idx = list.map(function (e) { return { u: e.u, t: e.t, d: e.d, n: norm(e.t + " " + e.d + " " + e.u) }; });
        loading = false; flush();
      })
      .catch(function () { loading = false; waiters = []; });
  }
  function esc(s) {
    return (s || "").replace(/[&<>"]/g, function (c) {
      return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c];
    });
  }
  function search(q) {
    var n = norm(q); if (!n) return [];
    var terms = n.split(" "), out = [];
    for (var i = 0; i < idx.length; i++) {
      var e = idx[i], score = 0, ok = true;
      for (var k = 0; k < terms.length; k++) {
        var at = e.n.indexOf(terms[k]);
        if (at < 0) { ok = false; break; }
        score += (at === 0 ? 3 : 1);
      }
      if (ok) out.push({ e: e, s: score });
    }
    out.sort(function (a, b) { return b.s - a.s; });
    return out.slice(0, 8).map(function (o) { return o.e; });
  }
  function render(list, q) {
    if (!list.length) {
      panel.innerHTML = '<div class="sr-empty">لا نتائج لـ «' + esc(q) + '»</div>';
    } else {
      panel.innerHTML = list.map(function (e) {
        return '<a class="sr-item" href="' + esc(e.u) + '"><span class="sr-t">' + esc(e.t) +
          '</span><span class="sr-d">' + esc((e.d || "").slice(0, 120)) + '</span></a>';
      }).join("");
    }
    panel.hidden = false; active = -1;
  }
  function run() {
    var q = input.value.trim();
    if (!q) { panel.hidden = true; return; }
    load(function () {
      var now = input.value.trim();
      if (!now) { panel.hidden = true; return; }
      render(search(now), now);
    });
  }
  function build() {
    var host = document.querySelector("header.top .wrap") || document.querySelector("header .wrap") || document.querySelector("header");
    if (!host) return null;
    var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
    box = document.createElement("div");
    box.className = "owsearch"; box.id = "siteSearch"; box.setAttribute("role", "search");
    box.innerHTML = '<input type="search" placeholder="ابحث في الموقع…" aria-label="ابحث في الموقع" autocomplete="off"><div class="owsearch-panel" hidden></div>';
    var nav = host.querySelector("nav");
    if (nav && nav.nextSibling) host.insertBefore(box, nav.nextSibling); else host.appendChild(box);
    input = box.querySelector("input"); panel = box.querySelector(".owsearch-panel");
    input.addEventListener("focus", function () { load(function () {}); });
    input.addEventListener("input", run);
    input.addEventListener("keydown", function (ev) {
      var items = panel.querySelectorAll(".sr-item");
      if (ev.key === "Escape") { panel.hidden = true; input.blur(); return; }
      if (!items.length) return;
      if (ev.key === "ArrowDown") { ev.preventDefault(); active = Math.min(active + 1, items.length - 1); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); active = Math.max(active - 1, 0); }
      else if (ev.key === "Enter") { ev.preventDefault(); items[active < 0 ? 0 : active].click(); return; }
      else return;
      for (var i = 0; i < items.length; i++) items[i].classList.toggle("on", i === active);
    });
    document.addEventListener("click", function (ev) { if (!box.contains(ev.target)) panel.hidden = true; });
    return box;
  }
  function init() { if (!document.getElementById("siteSearch")) build(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
