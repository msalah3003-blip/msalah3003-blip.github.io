/* موسوعة اللغات — ency.js (بدون مكتبات) */
(function () {
  "use strict";

  /* ---------- theme ---------- */
  var root = document.documentElement;
  var saved = null;
  try { saved = localStorage.getItem("ency-theme"); } catch (e) {}
  if (saved === "dark" || (!saved && window.matchMedia("(prefers-color-scheme: dark)").matches)) {
    root.setAttribute("data-theme", "dark");
  }
  function paintThemeBtn() {
    var b = document.getElementById("themeBtn");
    if (b) b.textContent = root.getAttribute("data-theme") === "dark" ? "☀️" : "🌙";
  }
  paintThemeBtn();
  var tb = document.getElementById("themeBtn");
  if (tb) tb.addEventListener("click", function () {
    var dark = root.getAttribute("data-theme") === "dark";
    if (dark) root.removeAttribute("data-theme"); else root.setAttribute("data-theme", "dark");
    try { localStorage.setItem("ency-theme", dark ? "light" : "dark"); } catch (e) {}
    paintThemeBtn();
  });

  /* ---------- reveal ---------- */
  document.documentElement.classList.add("js");
  if (/[?&]static=1/.test(location.search)) document.documentElement.classList.add("static");
  var rvs = [].slice.call(document.querySelectorAll(".rv"));
  if ("IntersectionObserver" in window && rvs.length) {
    var io = new IntersectionObserver(function (ents) {
      ents.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    rvs.forEach(function (el) { io.observe(el); });
  } else { rvs.forEach(function (el) { el.classList.add("in"); }); }
  /* أمان: لو المراقب ما اشتغلش لأي سبب، المحتوى يظهر بعد ١٫٥ ثانية */
  setTimeout(function () {
    rvs.forEach(function (el) { el.classList.add("in"); });
  }, 1500);

  /* ---------- counters ---------- */
  [].forEach.call(document.querySelectorAll("[data-count]"), function (el) {
    var target = parseFloat(el.getAttribute("data-count"));
    var dec = (el.getAttribute("data-dec") || "0") | 0;
    var start = null, dur = 1200;
    function step(ts) {
      if (!start) start = ts;
      var p = Math.min(1, (ts - start) / dur);
      var v = target * (1 - Math.pow(1 - p, 3));
      el.textContent = v.toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });

  /* ---------- search ---------- */
  var sb = document.getElementById("searchbar"), si = document.getElementById("searchInput"), sr = document.getElementById("searchResults");
  var sbtn = document.getElementById("searchBtn");
  var index = null;
  if (sbtn && sb) {
    sbtn.addEventListener("click", function () {
      sb.hidden = !sb.hidden;
      if (!sb.hidden) { si.focus(); if (!index) loadIndex(); }
    });
  }
  function loadIndex() {
    fetch("/lang/assets/search.json").then(function (r) { return r.json(); }).then(function (d) { index = d; }).catch(function () { index = []; });
  }
  function norm(s) { return (s || "").replace(/[\u064B-\u0652\u0640]/g, "").toLowerCase(); }
  if (si && sr) {
    si.addEventListener("input", function () {
      var q = norm(si.value.trim());
      sr.innerHTML = "";
      if (!q || !index) return;
      var hits = index.filter(function (p) { return norm(p.t).indexOf(q) > -1 || norm(p.d).indexOf(q) > -1; }).slice(0, 12);
      if (!hits.length) { sr.innerHTML = '<li><a><b>مفيش نتيجة</b><span>جرّب كلمة تانية: آيلتس، مفردات، HSK، استماع</span></a></li>'; return; }
      hits.forEach(function (p) {
        var li = document.createElement("li");
        li.innerHTML = '<a href="' + p.u + '"><b>' + p.t + "</b><span>" + p.d + "</span></a>";
        sr.appendChild(li);
      });
    });
  }

  /* ---------- quiz engine ---------- */
  var quizBox = document.getElementById("quiz");
  if (quizBox) {
    var dataEl = document.getElementById("quizData");
    var data = dataEl ? JSON.parse(dataEl.textContent) : [];
    var answers = new Array(data.length).fill(null);
    var done = false;
    function renderQuiz() {
      quizBox.innerHTML = "";
      data.forEach(function (q, i) {
        var d = document.createElement("div");
        d.className = "q";
        var opts = q.o.map(function (o, j) {
          return '<label class="opt" data-q="' + i + '" data-o="' + j + '"><input type="radio" name="q' + i + '" value="' + j + '"><span class="ltr">' + o + "</span></label>";
        }).join("");
        d.innerHTML = '<p class="stem" dir="ltr">' + (i + 1) + ". " + q.q + '</p><div class="opts">' + opts + "</div>";
        quizBox.appendChild(d);
      });
      quizBox.addEventListener("change", function (e) {
        var t = e.target;
        if (t && t.name && t.name.charAt(0) === "q") {
          answers[+t.name.slice(1)] = +t.value;
          var bar = document.getElementById("quizProgress");
          var answered = answers.filter(function (a) { return a !== null; }).length;
          if (bar) bar.style.width = (answered / data.length * 100) + "%";
          var lab = document.getElementById("quizCount");
          if (lab) lab.textContent = answered + " / " + data.length;
        }
      });
    }
    renderQuiz();
    var submit = document.getElementById("quizSubmit");
    if (submit) submit.addEventListener("click", function () {
      if (done) { answers = new Array(data.length).fill(null); done = false; submit.textContent = "صحّح إجاباتي"; renderQuiz(); var r = document.getElementById("quizResult"); if (r) r.remove(); return; }
      var score = 0;
      [].forEach.call(quizBox.querySelectorAll(".opt"), function (lab) {
        var qi = +lab.getAttribute("data-q"), oi = +lab.getAttribute("data-o");
        lab.classList.remove("correct", "wrong");
        if (oi === data[qi].a) lab.classList.add("correct");
        else if (answers[qi] === oi) lab.classList.add("wrong");
      });
      answers.forEach(function (a, i) { if (a === data[i].a) score++; });
      var pct = Math.round(score / data.length * 100);
      var level = pct >= 90 ? "C1 وما فوق (متقدم)" : pct >= 75 ? "B2 (فوق المتوسط)" : pct >= 60 ? "B1 (متوسط)" : pct >= 40 ? "A2 (أساسي)" : "A1 (مبتدئ)";
      var out = document.createElement("div");
      out.className = "result";
      out.id = "quizResult";
      out.innerHTML = "<b>" + score + " / " + data.length + " · " + pct + "%</b><p>تقدير تقريبي للمستوى: <strong>" + level + "</strong>. ده تقدير من أسئلة الموسوعة، مش امتحان معتمد — الاختبار الرسمي وحده يعطي درجة.</p>";
      quizBox.parentNode.appendChild(out);
      done = true;
      submit.textContent = "أعد المحاولة";
      out.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }

  /* ---------- word counter ---------- */
  var wcIn = document.getElementById("wcInput");
  if (wcIn) {
    var wcOut = {
      words: document.getElementById("wcWords"),
      chars: document.getElementById("wcChars"),
      sentences: document.getElementById("wcSent"),
      unique: document.getElementById("wcUnique"),
      read: document.getElementById("wcRead"),
      speak: document.getElementById("wcSpeak"),
      latin: document.getElementById("wcLatin")
    };
    var upd = function () {
      var t = wcIn.value;
      var words = t.trim() ? t.trim().split(/\s+/).length : 0;
      var latin = (t.match(/[A-Za-z][A-Za-z'-]*/g) || []).length;
      var chars = t.length;
      var sents = (t.match(/[.!?؟。]+/g) || []).length || (words ? 1 : 0);
      var uniq = {};
      (t.toLowerCase().match(/[a-z\u0600-\u06FF][a-z\u0600-\u06FF'-]*/g) || []).forEach(function (w) { uniq[w] = 1; });
      var readMin = words / 238, speakMin = words / 130;
      if (wcOut.words) wcOut.words.textContent = words;
      if (wcOut.chars) wcOut.chars.textContent = chars;
      if (wcOut.sentences) wcOut.sentences.textContent = sents;
      if (wcOut.unique) wcOut.unique.textContent = Object.keys(uniq).length;
      if (wcOut.latin) wcOut.latin.textContent = latin;
      if (wcOut.read) wcOut.read.textContent = fmtMin(readMin);
      if (wcOut.speak) wcOut.speak.textContent = fmtMin(speakMin);
    };
    function fmtMin(m) {
      if (!m) return "0";
      if (m < 1) return Math.round(m * 60) + " ثانية";
      return m.toFixed(1) + " دقيقة";
    }
    wcIn.addEventListener("input", upd);
    upd();
  }

  /* ---------- dictionary ---------- */
  var dictIn = document.getElementById("dictInput"), dictList = document.getElementById("dictList");
  if (dictIn && dictList) {
    var dEl = document.getElementById("dictData");
    var dict = dEl ? JSON.parse(dEl.textContent) : [];
    function renderDict(q) {
      q = norm(q.trim());
      var rows = dict.filter(function (d) {
        return !q || norm(d.w).indexOf(q) > -1 || norm(d.ar).indexOf(q) > -1;
      }).slice(0, 40);
      dictList.innerHTML = rows.map(function (d) {
        return "<li><b>" + d.w + "</b><span class=\"ar\">" + d.ar + "</span><small>" + d.pos + " · " + d.ex + "</small></li>";
      }).join("") || "<li>مفيش كلمة مطابقة في القاموس المصغّر. جرّب جذرًا أقصر.</li>";
    }
    renderDict("");
    dictIn.addEventListener("input", function () { renderDict(dictIn.value); });
  }

  /* ---------- exam timer ---------- */
  var ring = document.getElementById("ring");
  if (ring) {
    var secs = 0, total = 0, id = null, running = false;
    var disp = document.getElementById("timeLeft"), label = document.getElementById("ringLabel");
    function paint() {
      var m = Math.floor(secs / 60), s = secs % 60;
      disp.textContent = (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
      ring.style.setProperty("--p", total ? (secs / total * 100) : 100);
    }
    function tick() {
      secs--;
      if (secs <= 0) { clearInterval(id); running = false; secs = 0; paint(); label.textContent = "خلص الوقت"; disp.style.color = "var(--bad)"; return; }
      paint();
    }
    function start(mins, name) {
      clearInterval(id);
      total = mins * 60; secs = total; disp.style.color = "";
      label.textContent = name;
      paint();
      id = setInterval(tick, 1000); running = true;
    }
    [].forEach.call(document.querySelectorAll("[data-timer]"), function (b) {
      b.addEventListener("click", function () {
        start(+b.getAttribute("data-timer"), b.getAttribute("data-name"));
      });
    });
    var stop = document.getElementById("timerStop");
    if (stop) stop.addEventListener("click", function () {
      clearInterval(id); running = false; label.textContent = "متوقف";
    });
    paint();
  }

  /* ---------- flashcard flip ---------- */
  [].forEach.call(document.querySelectorAll(".flip"), function (c) {
    c.addEventListener("click", function () { c.classList.toggle("on"); });
    c.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); c.classList.toggle("on"); } });
  });
})();

/* mobile nav: keep 4 primary links, put the rest behind «المزيد» (≤600px) */
(function(){
  var nav=document.querySelector('.nav');
  if(!nav||nav.getAttribute('data-more')==='1')return;
  var links=[].slice.call(nav.children).filter(function(n){return n.tagName==='A';});
  if(links.length<6)return;
  var rest=links.slice(4);
  var box=document.createElement('span');box.className='nav-more-items';
  nav.insertBefore(box,rest[0]);
  rest.forEach(function(a){box.appendChild(a);});
  var btn=document.createElement('button');
  btn.type='button';btn.className='nav-more-btn';btn.setAttribute('aria-expanded','false');
  btn.innerHTML='المزيد <span aria-hidden="true">▾</span>';
  nav.insertBefore(btn,box);
  btn.addEventListener('click',function(){
    var open=nav.classList.toggle('nav-open');
    btn.setAttribute('aria-expanded',open?'true':'false');
  });
  nav.setAttribute('data-more','1');
})();
