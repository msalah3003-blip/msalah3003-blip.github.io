/**
 * gate.js - the pre-publish gate, as one file a Cloudflare Worker can import.
 *
 * Same decision as empire-app/tools/compliance_check.py: same rule ids, same verdicts,
 * same manual/unverified reporting. Rules come from the public feed, so a rule change
 * reaches every platform on the next fetch without redeploying the Worker.
 *
 *   import { gate, gateResponse } from './gate.js';
 *   const verdict = await gate({ title, body, url, platform, links });
 *   return gateResponse(verdict);
 *
 * FAIL CLOSED: if the rules cannot be read the verdict is "cannot-check" and nothing may publish.
 */

const FEED = "https://msalah3003-blip.github.io/empire-app/data/compliance.json";
export const GATE_VERSION = "2026-12-11.7";
const FEED_TTL_MS = 60 * 1000;   // a corrected rule must reach the next post, not the next five minutes
const SIMILARITY_THRESHOLD = 0.55;
const CORPUS_POSTS = 10;

const AUTO_KINDS = new Set([
  "dup_text", "ad_density", "affiliate_density", "link_spam", "clickbait", "engagement_bait",
  "ai_disclosure", "public_domain", "prohibited_content", "quality_low",
  "copyright_claim", "self_click", "link_flood", "reward_bait", "foreign_link_promise", "repeat_publish",
]);
const PROHIBITED = ["porn", "xxx", "torrent", "pirat", "casino", "betting", "escort", "nude", "sex video",
  "اباحي", "إباحي", "عاري", "مراهنات", "كازينو", "تورنت", "مقامرة"];
const BAIT = ["اشترك", "لايك", "subscribe", "like and share", "share and win", "comment below"];
const PROMISE = ["هتقبض", "مليون", "مضمون", "free money", "guaranteed", "secret", "اربح", "مجانا", "1000 دولار"];
const WEB_OWN = new Set(["blogger", "wordpress", "github", "site", "facebook", "telegram", "bluesky"]);
const SOCIAL = new Set(["facebook", "telegram", "bluesky"]);
const OWNED_HOSTS = ["blogspot.com", "msalah3003-blip.github.io", "facebook.com", "fb.com", "t.me",
  "telegram.me", "bsky.app", "youtube.com", "instagram.com", "threads.net"];
const CLICK_CMD = ["اضغط هنا", "اضغط", "click here", "click now", "سجل هنا", "sign up here", "claim now"];

export function norm(t) {
  return String(t || "")
    .replace(/<[^>]*>/g, " ")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\p{L}\p{N}_\u0600-\u06FF ]+/gu, " ")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

function shingles(t, n = 5) {
  const w = norm(t).split(" ").filter(Boolean);
  const out = new Set();
  for (let i = 0; i + n <= w.length; i++) out.add(w.slice(i, i + n).join(" "));
  return out;
}

/** A post that IS one of our own articles is not a copy of it: sharing our own page is the point. */
function sameArticle(draft, c) {
  // The exclusion is for the FIRST publish of our own article, never for a repeat of it.
  if (draft.first_publish !== true) return false;
  const norm1 = (u) => String(u || "").split("#")[0].replace(/\/+$/, "");
  const own = new Set([norm1(draft.url), ...(Array.isArray(draft.links) ? draft.links.map(norm1) : [])]);
  const cu = norm1(c.url);
  return !!cu && own.has(cu);
}

function jaccard(a, b) {
  if (!a.size || !b.size) return 0;
  let inter = 0;
  for (const x of a) if (b.has(x)) inter++;
  return inter / (a.size + b.size - inter);
}

const REQUIRED = ["title", "body", "platform", "links"];

/** Fields a caller must send before any verdict is possible. A missing field is a block, not a pass. */
export function missingFields(draft) {
  const miss = [];
  for (const k of REQUIRED) {
    const v = draft[k];
    if (v === undefined || v === null || (k === "links" && !Array.isArray(v))) miss.push(k);
    if (k === "body" && typeof v === "string" && !v.trim()) miss.push("body");
    if (k === "title" && typeof v === "string" && !v.trim()) miss.push("title");
  }
  if (SOCIAL.has(String(draft.platform || "").toLowerCase())) {
    if (draft.first_publish === undefined && draft.published_before === undefined) {
      miss.push("first_publish|published_before");
    }
    if (!draft.target) miss.push("target");
  }
  return [...new Set(miss)];
}

let _rules = { at: 0, doc: null, etag: null, lastModified: null, url: null };

/**
 * Read the rules feed. Three things keep a corrected rule from being held back:
 *  - memory cache of 60 seconds, not five minutes;
 *  - a URL that carries the minute, so the edge cannot answer from an older object;
 *  - If-None-Match / If-Modified-Since, so an unchanged feed costs a 304, not a download.
 */
export async function loadRules(feedUrl = FEED, nowMs = Date.now()) {
  const now = nowMs;
  if (_rules.doc && now - _rules.at < FEED_TTL_MS) return _rules.doc;
  const minute = Math.floor(now / 60000);
  const sep = feedUrl.includes("?") ? "&" : "?";
  const url = `${feedUrl}${sep}v=${minute}`;
  const headers = {};
  if (_rules.etag) headers["if-none-match"] = _rules.etag;
  if (_rules.lastModified) headers["if-modified-since"] = _rules.lastModified;
  const res = await fetch(url, {
    headers,
    cf: { cacheTtl: 0, cacheEverything: false },
  });
  if (res.status === 304 && _rules.doc) {
    _rules = { ..._rules, at: now, url };
    return _rules.doc;
  }
  if (!res.ok) throw new Error("rules feed answered " + res.status);
  const doc = await res.json();
  if (!Array.isArray(doc.rules) || !doc.rules.length) throw new Error("rules feed has no rules");
  _rules = {
    at: now, doc, url,
    etag: res.headers.get("etag") || null,
    lastModified: res.headers.get("last-modified") || null,
  };
  return doc;
}

/** Recent posts from one blog, used only for the duplicate check. Empty on any failure. */
export async function corpusFor(blog, max = CORPUS_POSTS) {
  if (!blog) return [];
  try {
    const u = `https://${blog}.blogspot.com/feeds/posts/default?alt=json&max-results=${max}`;
    const r = await fetch(u, { cf: { cacheTtl: 300 } });
    if (!r.ok) return [];
    const d = await r.json();
    return (d.feed.entry || []).map((e) => {
      const alt = (e.link || []).find((l) => l.rel === "alternate");
      return {
        id: e.id && e.id.$t,
        title: (e.title && e.title.$t) || "",
        site: blog,
        url: (alt && alt.href) || "",
        text: ((e.content && e.content.$t) || (e.summary && e.summary.$t) || "").replace(/<[^>]*>/g, " "),
      };
    });
  } catch (_) {
    return [];
  }
}

export async function gate(draft, opts = {}) {
  const missing = missingFields(draft || {});
  if (missing.length) {
    return {
      verdict: "block", exit: 1, findings: [], manual_rules: [], unverified_rules: [],
      could_not_run: [], missing_fields: missing,
      error: "the request is missing required fields: " + missing.join(", "),
      gate_version: GATE_VERSION, checked_at: new Date().toISOString(),
    };
  }
  let doc;
  try {
    doc = await loadRules(opts.feedUrl);
  } catch (e) {
    return {
      verdict: "cannot-check", exit: 2, findings: [], manual_rules: [],
      error: "the rules could not be read: " + (e && e.message ? e.message : e),
    };
  }

  const plat = String(draft.platform || "").toLowerCase();
  if (!norm(draft.body || "")) {
    return { verdict: "cannot-check", exit: 2, findings: [], manual_rules: [], unverified_rules: [],
             error: "the draft has no body to check", rules_total: doc.rules.length,
             gate_version: GATE_VERSION, checked_at: new Date().toISOString() };
  }
  const title = draft.title || "";
  const body = draft.body || "";
  const words = norm(body).split(" ").filter(Boolean).length;
  const text = norm(title + " " + body);
  const findings = [];
  const manual = [];
  const unverified = [];
  const degraded = [];            // an automatic rule that could not run: never a pass
  const links = Array.isArray(draft.links) ? draft.links : null;
  if (links === null) degraded.push("links_missing");
  let corpus = opts.corpus || null;
  let bestDup = { score: 0, post: null };

  for (const r of doc.rules) {
    const rp = r.platform;
    if (rp !== plat && !(["google", "adsense"].includes(rp) && WEB_OWN.has(plat))) continue;
    if (!r.verified) { unverified.push(r.id); continue; }
    const chk = r.check || {};
    const kind = chk.kind;
    const p = chk.params || {};
    if (!AUTO_KINDS.has(kind)) { manual.push(r.id); continue; }

    let level = null, why = null;
    if (links === null && ["affiliate_density", "link_spam", "link_flood", "foreign_link_promise"].includes(kind)) {
      degraded.push(r.id); continue;
    }
    if (kind === "dup_text") {
      if (!Array.isArray(corpus) || corpus.length === 0) { degraded.push(r.id); continue; }
      const d = shingles(body + " " + title);
      for (const c of corpus) {
        if (c.id && c.id === draft.id) continue;
        if (sameArticle(draft, c)) continue;
        const s = jaccard(d, c._sh || shingles((c.text || "") + " " + (c.title || "")));
        if (s > bestDup.score) bestDup = { score: s, post: c };
      }
      if (bestDup.score >= (p.similarity || SIMILARITY_THRESHOLD)) {
        level = r.severity;
        why = `تشابه ${Math.round(bestDup.score * 100)}% مع «${String((bestDup.post || {}).title || "").slice(0, 60)}» على ${(bestDup.post || {}).site || ""}`;
      }
    } else if (kind === "ad_density") {
      if (words < 400 && Number(draft.ad_slots || 0) >= 3) { level = r.severity; why = `${draft.ad_slots} إعلان على ${words} كلمة`; }
    } else if (kind === "affiliate_density") {
      const aff = links.filter((l) => /(\?|&)(tag|ref|aff|affid|utm_source)=|awin|impact\.com|clickbank|admitad|digistore/.test(l));
      if (words && (aff.length * 1000) / Math.max(words, 1) > (p.max_affiliate_links_per_1000_words || 6)) {
        level = r.severity; why = `${aff.length} رابط أفلييت على ${words} كلمة`;
      }
    } else if (kind === "link_spam") {
      if (links.length > (p.max_links_per_post || 8)) { level = r.severity; why = `${links.length} رابط في منشور واحد`; }
    } else if (kind === "clickbait") {
      const marks = (title.match(/[!؟]/g) || []).length;
      if (title.length > (p.title_max || 100) || marks > 3) { level = r.severity; why = `عنوان ${title.length} حرف و${marks} علامة تعجب`; }
    } else if (kind === "engagement_bait") {
      const hit = BAIT.filter((b) => text.includes(norm(b)));
      if (hit.length) { level = r.severity; why = "صيغة طلب تفاعل: " + hit.slice(0, 3).join(", "); }
    } else if (kind === "ai_disclosure") {
      if (draft.ai_generated && !draft.ai_disclosed) { level = r.severity; why = "المحتوى مولّد بالـAI ومفيش إفصاح"; }
    } else if (kind === "public_domain") {
      if (draft.public_domain && !draft.differentiated) { level = r.severity; why = "ملكية عامة من غير تمييز"; }
    } else if (kind === "prohibited_content") {
      const hit = PROHIBITED.filter((k) => text.includes(norm(k)));
      if (hit.length) { level = r.severity; why = "كلمات محتوى ممنوع: " + hit.slice(0, 3).join(", "); }
    } else if (kind === "quality_low") {
      if (SOCIAL.has(plat)) { manual.push(r.id); continue; }
      if (words && words < (p.min_words || 800)) { level = r.severity; why = `${words} كلمة`; }
    } else if (kind === "bulk_generated") {
      if (Number(draft.published_today || 0) > (p.max_pages_per_topic_per_day || 3)) {
        level = r.severity; why = `${draft.published_today} منشور في اليوم على نفس الموقع`;
      }
    } else if (kind === "copyright_claim") {
      if (draft.images_from_web && !draft.images_licensed) { level = r.severity; why = "صور من الويب من غير ترخيص"; }
    } else if (kind === "self_click") {
      if (draft.self_click) { level = r.severity; why = "نقر ذاتي معلن"; }
    } else if (kind === "link_flood") {
      const cap = p.max_links_per_post || 3;
      if (links.length > cap) { level = r.severity; why = `${links.length} رابط في البوست (الحد ${cap})`; }
    } else if (kind === "reward_bait") {
      const hit = [...PROMISE, ...BAIT].filter((b) => text.includes(norm(b)));
      if (hit.length) { level = r.severity; why = "وعد بكسب أو طلب تفاعل: " + [...new Set(hit)].slice(0, 4).join(", "); }
    } else if (kind === "repeat_publish") {
      if (draft.published_before === true || draft.first_publish === false) {
        level = r.severity;
        why = `المقال اتنشر قبل كده على نفس الهدف (${draft.target || "نفس الصفحة"})`;
      }
    } else if (kind === "foreign_link_promise") {
      const foreign = links.filter((l) => !OWNED_HOSTS.some((h) => l.includes(h)));
      const cmd = CLICK_CMD.filter((c) => text.includes(c));
      if (foreign.length && cmd.length) {
        level = r.severity; why = `${foreign.length} رابط خارج نطاقاتنا مع صيغة «${cmd[0]}»`;
      }
    }

    if (level) {
      findings.push({
        rule_id: r.id, level, category: r.category, why_ar: why, title_ar: r.title_ar,
        source_url: r.source_url, quote: r.quote, read_at: r.read_at,
        stale: !!r.stale, days_stale: r.days_stale || 0,
      });
    }
  }

  const blockedByRule = findings.some((f) => f.level === "block");
  const blockRules = new Set(doc.rules.filter((r) => r.severity === "block" && r.verified).map((r) => r.id));
  const unrunBlocking = degraded.filter((id) => blockRules.has(id));
  const verdict = blockedByRule ? "block"
    : unrunBlocking.length ? "cannot-check"
    : findings.length ? "warn" : "pass";
  return {
    verdict,
    exit: verdict === "block" ? 1 : 0,
    findings,
    manual_rules: manual,
    unverified_rules: unverified,
    could_not_run: degraded,
    error: unrunBlocking.length ? "a blocking rule could not run: " + unrunBlocking.join(", ") : null,
    rules_total: doc.rules.length,
    rules_verified: doc.rules.filter((r) => r.verified).length,
    laws: doc.laws || [],
    similarity_threshold: SIMILARITY_THRESHOLD,
    nearest_duplicate: bestDup.score ? { score: Number(bestDup.score.toFixed(3)), post: (bestDup.post || {}).title } : null,
    rules_generated_at: doc.generated_at || null,
    gate_version: GATE_VERSION,
    feed_url: _rules.url,
    checked_at: new Date().toISOString(),
  };
}

/** HTTP shape the publishing Worker returns to itself. 200 = go, 409 = blocked, 503 = cannot check. */
export function gateResponse(v, extraHeaders = {}) {
  const status = v.verdict === "block" ? 409 : v.verdict === "cannot-check" ? 503 : 200;
  const complete = !(v.missing_fields && v.missing_fields.length);
  const body = {
    allow: complete && (v.verdict === "pass" || v.verdict === "warn"),
    missing_fields: v.missing_fields || [],
    verdict: v.verdict,
    rule: v.findings.length ? v.findings[0].rule_id : null,
    clause: v.findings.length ? v.findings[0].title_ar : null,
    why: v.findings.length ? v.findings[0].why_ar : null,
    findings: v.findings,
    manual_rules: v.manual_rules,
    rules_total: v.rules_total,
    rules_of: v.rules_generated_at || null,
    gate_version: v.gate_version || GATE_VERSION,
    checked_at: v.checked_at,
    error: v.error || null,
  };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...extraHeaders },
  });
}

/** One line per check, same fields as /home/sandbox/out/preflight_log.jsonl. */
export function logLine(draft, v) {
  return JSON.stringify({
    at: v.checked_at,
    draft: draft.url || draft.id || null,
    post: draft.title || null,
    platform: draft.platform || null,
    verdict: v.verdict,
    exit: v.exit,
    rules_of: v.rules_generated_at,
    gate_version: v.gate_version,
    rules_total: v.rules_total,
    rules_verified: v.rules_verified,
    laws: (v.laws || []).length,
    similarity_threshold: v.similarity_threshold,
    findings: v.findings,
    blocked: v.findings.filter((f) => f.level === "block").map((f) => ({
      rule: f.rule_id, title: f.title_ar, why: f.why_ar, source: f.source_url, read_at: f.read_at,
    })),
    manual_rules: v.manual_rules,
    error: v.error || null,
  });
}
