/* Live strip for the estate properties.
   Reads the trend engine feed at runtime, renders the run numbers and any
   topic the engine has routed to this property. If the feed cannot be read,
   the whole section stays hidden and the page is untouched. */
(function () {
  var root = document.getElementById('live');
  if (!root) return;

  var FEED = root.getAttribute('data-feed') || 'https://msalah3003-blip.github.io/data/trends/latest.json';
  /* One feed, no fallback. The trend-engine copy was retired on 2026-12-09: a second address that can
     go stale without anyone noticing is how a live strip shows last night's run to a real visitor. If
     this feed cannot be read the section stays hidden, which is what it did when the fallback failed. */
  var LANG = root.getAttribute('data-lang') || 'en';
  var PROPERTY = root.getAttribute('data-property') || '';
  var FIELDS = (root.getAttribute('data-fields') || '').split(',').filter(Boolean);
  var MAX = 3;
  /* a desk whose strip is a single line of topics can drop the rank and the field label */
  var BARE = root.getAttribute('data-bare') === '1';

  var TEXT = {
    en: {
      locale: 'en-GB',
      time: 'Last engine run {time} Cairo',
      measured: 'topics measured',
      candidates: 'candidates seen',
      sources: 'sources read',
      failing: 'sources failing',
      note: 'No topic in this run belongs to this desk. The list appears here when one does.',
      fieldNames: { money: 'Money', business: 'Business', ai: 'AI', politics: 'Politics', science: 'Science', tech: 'Tech' }
    },
    ar: {
      locale: 'ar-EG-u-nu-latn',
      time: 'آخر تشغيل للمحرك {time} بتوقيت القاهرة',
      measured: 'موضوع اتقاس',
      candidates: 'مرشح اتشاف',
      sources: 'مصدر اتقرأ',
      failing: 'مصادر فشلت',
      note: 'مفيش موضوع في التشغيل ده يخص الدليل. القائمة بتظهر هنا أول ما يبقى فيه.',
      fieldNames: { money: 'فلوس', business: 'شركات', ai: 'ذكاء اصطناعي', politics: 'سياسة', science: 'علم', tech: 'تقنية' }
    }
  };
  var t = TEXT[LANG] || TEXT.en;

  function norm(s) {
    return String(s || '')
      .toLowerCase()
      .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
      .replace(/[أإآ]/g, 'ا')
      .replace(/ى/g, 'ي')
      .replace(/ة/g, 'ه')
      .trim();
  }

  var TERMS = (root.getAttribute('data-terms') || '').split('|').map(norm).filter(Boolean);

  function fmtTime(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    try {
      return new Intl.DateTimeFormat(t.locale, {
        timeZone: 'Africa/Cairo', day: 'numeric', month: 'short', year: 'numeric',
        hour: '2-digit', minute: '2-digit', hour12: false
      }).format(d);
    } catch (e) {
      return d.toISOString().slice(0, 16).replace('T', ' ');
    }
  }

  function num(n) {
    try { return Number(n).toLocaleString(t.locale); } catch (e) { return String(n); }
  }

  function node(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }

  function routedTo(it) {
    if (!PROPERTY) return false;
    return it.route_to === PROPERTY || it.suggested_property === PROPERTY || it.property === PROPERTY;
  }

  var ACRONYM = { ipo: 'IPO', gmp: 'GMP', ai: 'AI', us: 'US', uk: 'UK', eu: 'EU', fda: 'FDA', sec: 'SEC', sme: 'SME', hni: 'HNI', qib: 'QIB', ceo: 'CEO', gdp: 'GDP', nvidia: 'NVIDIA', openai: 'OpenAI', spacex: 'SpaceX', anthropic: 'Anthropic' };

  /* the engine emits lowercase slugs as titles; a desk page should not print them raw */
  function prettyTitle(it) {
    if (LANG === 'ar') return it.title_ar || it.title;
    return String(it.title || '').split(/\s+/).map(function (w) {
      var key = w.toLowerCase().replace(/[^a-z0-9]/g, '');
      if (ACRONYM[key]) return w.replace(new RegExp(key, 'i'), ACRONYM[key]);
      return w.charAt(0).toUpperCase() + w.slice(1);
    }).join(' ');
  }

  function fieldOf(it) {
    var f = it.fields && it.fields.length ? it.fields : (it.field ? [it.field] : []);
    return f.filter(function (x) { return FIELDS.length === 0 || FIELDS.indexOf(x) > -1; })[0] || '';
  }

  function topics(data) {
    var items = (data && data.items) || [];
    var out = [];
    for (var i = 0; i < items.length && out.length < MAX; i++) {
      var it = items[i];
      if (!it || !it.title) continue;
      var f = fieldOf(it);
      if (!f) continue;
      var title = norm(it.title);
      var termHit = TERMS.some(function (x) { return title.indexOf(x) > -1; });
      if (routedTo(it) || termHit) out.push({ title: it.title, pretty: prettyTitle(it), field: f, rank: out.length + 1 });
    }
    return out;
  }

  function render(data) {
    var run = (data && data.run) || {};
    var time = data && data.generated_at ? fmtTime(data.generated_at) : '';

    var meta = root.querySelector('[data-live="time"]');
    if (meta) meta.textContent = time;

    var stats = root.querySelector('[data-live="stats"]');
    if (stats) {
      stats.textContent = '';
      var pairs = [
        [run.topics_measured, t.measured],
        [run.candidates_seen, t.candidates],
        [(data.sources || []).length, t.sources]
      ];
      var failing = (data.failures || []).length;
      if (failing) pairs.push([failing, t.failing]);
      pairs.forEach(function (p) {
        if (p[0] === undefined || p[0] === null) return;
        var box = node('div', 'live-stat');
        box.appendChild(node('b', null, num(p[0])));
        box.appendChild(node('span', null, p[1]));
        stats.appendChild(box);
      });
    }

    var list = root.querySelector('[data-live="list"]');
    var note = root.querySelector('[data-live="note"]');
    var found = topics(data);
    if (list) {
      list.textContent = '';
      found.forEach(function (topic) {
        var li = node('li', null);
        if (!BARE) li.appendChild(node('span', 'live-rank', topic.rank));
        var body = node('div');
        body.appendChild(node('p', 'live-topic', topic.pretty));
        if (!BARE) body.appendChild(node('p', 'live-field', t.fieldNames[topic.field] || topic.field));
        li.appendChild(body);
        list.appendChild(li);
      });
    }
    if (note) note.hidden = found.length > 0;

    root.hidden = false;
  }

  function hide() {
    root.hidden = true;
  }

  function load() { tryFeed(FEED); }

  function tryFeed(base) {
    hide();
    var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 8000);
    var url = base + (base.indexOf('?') > -1 ? '&' : '?') + 'run=' + Date.now();
    fetch(url, { cache: 'no-store', signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) {
        if (!r.ok) throw new Error('feed status ' + r.status);
        return r.json();
      })
      .then(function (data) {
        clearTimeout(timer);
        render(data);
      })
      .catch(function () {
        clearTimeout(timer);
        hide();
      });
  }

  /* exposed so the failure path can be exercised in a browser without editing the page */
  window.__estateLive = { load: load };

  load();
})();
