/* ONE WORLD language layer - prototype v0.1 (8 Dec 2026)
 * Reads the language versions a page already declares via
 *   <link rel="alternate" hreflang="xx" href="...">
 * and does three things: honours a stored choice, offers/auto-serves the
 * visitor's browser language, and remembers what the reader picked.
 * No dependency, no network call, ~3 KB.
 */
(function (root) {
  'use strict';

  var STORE = 'ow_lang';
  var OPTOUT = 'ow_lang_asked';
  var BOT_RE = /bot|crawl|spider|slurp|googlebot|bingpreview|baidu|yandex|duckduckbot|facebookexternalhit|embedly|pinterest|slackbot|twitterbot|whatsapp|telegrambot|w3c_validator/i;

  function norm(tag) { return String(tag || '').trim().toLowerCase().replace(/_/g, '-'); }
  function base(tag) { return norm(tag).split('-')[0]; }

  /* Chinese needs script, not just region: zh-CN/SG -> zh-hans, zh-TW/HK/MO -> zh-hant */
  function scriptVariant(tag, avail) {
    var parts = norm(tag).split('-');
    if (parts[0] !== 'zh') return null;
    var want = parts.indexOf('hant') >= 0 || ['tw', 'hk', 'mo'].indexOf(parts[1]) >= 0 ? 'zh-hant' : 'zh-hans';
    if (avail.indexOf(want) >= 0) return want;
    var other = want === 'zh-hans' ? 'zh-hant' : 'zh-hans';
    if (avail.indexOf(other) >= 0 && parts.length > 1) return other;
    return null;
  }

  /* pure: pick the best available language for a list of visitor tags */
  function pickLanguage(visitorLangs, available, fallback) {
    var avail = available.map(norm);
    var list = (visitorLangs || []).map(norm);
    for (var i = 0; i < list.length; i++) {
      var v = list[i];
      if (!v) continue;
      if (avail.indexOf(v) >= 0) return { code: v, match: 'exact' };
      var zh = scriptVariant(v, avail);
      if (zh) return { code: zh, match: 'script' };
      var b = base(v);
      if (avail.indexOf(b) >= 0) return { code: b, match: 'base' };
    }
    return { code: norm(fallback), match: 'none' };
  }

  function isBot(nav) {
    if (!nav) return false;
    if (nav.webdriver === true) return true;
    return BOT_RE.test(nav.userAgent || '');
  }

  /* read the hreflang cluster the build step wrote into the page */
  function alternates(doc) {
    var out = {}, nodes = doc.querySelectorAll('link[rel="alternate"][hreflang]');
    for (var i = 0; i < nodes.length; i++) {
      var l = norm(nodes[i].getAttribute('hreflang'));
      if (l && l !== 'x-default') out[l] = nodes[i].getAttribute('href');
    }
    return out;
  }

  function pageLang(doc) { return norm(doc.documentElement.getAttribute('lang')) || 'ar'; }

  function store(key, val) { try { if (val === undefined) return localStorage.getItem(key); localStorage.setItem(key, val); } catch (e) { return null; } }

  function banner(doc, alts, target, labels, onPick, onDismiss) {
    var bar = doc.createElement('div');
    bar.setAttribute('id', 'ow-lang-bar');
    bar.setAttribute('dir', target === 'ar' ? 'rtl' : 'ltr');
    bar.setAttribute('style', 'position:fixed;left:0;right:0;bottom:0;z-index:99999;background:#0f4c5c;color:#fff;padding:12px 16px;font:15px/1.6 system-ui,sans-serif;display:flex;gap:12px;align-items:center;justify-content:center;flex-wrap:wrap;box-shadow:0 -2px 12px rgba(0,0,0,.25)');
    var msg = doc.createElement('span');
    msg.textContent = labels.prompt;
    var go = doc.createElement('a');
    go.href = alts[target];
    go.textContent = labels.go;
    go.setAttribute('style', 'background:#fff;color:#0f4c5c;padding:6px 14px;border-radius:999px;text-decoration:none;font-weight:600');
    go.addEventListener('click', function () { onPick(target); });
    var no = doc.createElement('button');
    no.type = 'button';
    no.textContent = labels.no;
    no.setAttribute('style', 'background:transparent;border:1px solid rgba(255,255,255,.6);color:#fff;padding:6px 14px;border-radius:999px;cursor:pointer;font:inherit');
    no.addEventListener('click', function () { bar.remove(); onDismiss(); });
    bar.appendChild(msg); bar.appendChild(go); bar.appendChild(no);
    doc.body.appendChild(bar);
  }

  function run(opts) {
    opts = opts || {};
    var mode = opts.mode || 'auto';            /* 'auto' | 'prompt' | 'off' */
    var doc = opts.document || root.document;
    var nav = opts.navigator || root.navigator;
    var here = pageLang(doc);
    var alts = alternates(doc);
    var current = norm(doc.location ? doc.location.pathname : '');

    /* 1. explicit ?lang=xx wins and is remembered */
    var q = null;
    try { q = new URLSearchParams(doc.location.search).get('lang'); } catch (e) {}
    if (q && alts[norm(q)]) {
      store(STORE, norm(q));
      try {
        var u = new URL(doc.location.href);
        u.searchParams.delete('lang');
        doc.history.replaceState(null, '', u.pathname + u.search + u.hash);
      } catch (e) {}
      return { action: 'follow-param', lang: norm(q) };
    }

    /* 2. a stored choice is obeyed on every page of every property */
    var stored = norm(store(STORE));
    if (stored && alts[stored] && stored !== here) return { action: 'redirect-stored', lang: stored, to: alts[stored] };

    /* 3. never move a crawler */
    if (isBot(nav)) return { action: 'none', reason: 'bot' };
    if (mode === 'off') return { action: 'none', reason: 'off' };

    /* 4. first visit: browser language */
    var visitor = (nav && (nav.languages && nav.languages.length ? nav.languages : [nav.language])) || [];
    var best = pickLanguage(visitor, Object.keys(alts), here);
    if (!best.code || best.code === here) return { action: 'none', reason: 'same-language' };

    if (store(OPTOUT) === '1') return { action: 'none', reason: 'asked-before' };

    if (mode === 'auto') return { action: 'redirect-detected', lang: best.code, to: alts[best.code] };

    banner(doc, alts, best.code, opts.labels || {}, function (l) { store(STORE, l); },
           function () { store(OPTOUT, '1'); });
    return { action: 'prompt', lang: best.code };
  }


  /* bootstrap: runs on every page that includes the script */
  function boot() {
    var mode = 'auto';
    var meta = root.document.querySelector('meta[name="ow-lang-mode"]');
    if (meta) mode = meta.getAttribute('content') || 'auto';
    var r = run({ mode: mode });
    if (r && (r.action === 'redirect-stored' || r.action === 'redirect-detected') && r.to) {
      root.location.replace(r.to);
    }
  }
  if (root.document) {
    if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', boot);
    else boot();
  }

  var api = { pickLanguage: pickLanguage, isBot: isBot, alternates: alternates, pageLang: pageLang, run: run, STORE: STORE, OPTOUT: OPTOUT };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.OW_I18N = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
