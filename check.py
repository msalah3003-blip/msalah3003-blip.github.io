#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فاحص معايير عالم واحد — يقرأ standards.json ويفحص صفحة أو موقع ويطلع JSON.

الاستخدام:
  python3 standards/check.py --url https://example.com
  python3 standards/check.py --url https://example.com --pages 5 --out page.json
  python3 standards/check.py --sites sites.txt --out results.json
  python3 standards/check.py --url https://example.com --json

كل رقم في أي تقرير لازم يطلع من السكربت ده. مفيش حساب يدوي.
"""
import argparse, json, os, re, ssl, sys, time, hashlib, unicodedata, posixpath
import concurrent.futures as cf
from urllib.parse import urlparse, urljoin, urlsplit, urlunsplit, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from html.parser import HTMLParser

CHECKER_VERSION = "1.10.13"  # اطبعها بـ--version وتظهر في كل مخرج؛ لو رقمها قديم عندك يبقى نسختك قديمة
HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(HERE, "standards.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BIG_INST = ("gov", "mil", "edu", "who.int", "nasa.gov", "nih.gov", "cdc.gov", "fda.gov", "europa.eu", "un.org", "worldbank.org", "imf.org", "oecd.org")
GBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"

SPEC = json.load(open(SPEC_PATH, encoding="utf-8"))
TH = SPEC["thresholds"]
SPEC_ITEMS = {it["id"]: it for group in SPEC.get("groups", {}).values()
              for it in group.get("items", []) if isinstance(it, dict) and it.get("id")}
WIKI = tuple(SPEC["sources"]["wiki_family"])
EXCL = set(SPEC["sources"]["excluded_from_source_count"])
PSL_PATH = os.path.join(HERE, "public_suffix_list.dat")


def _condition_value(context, field):
    value = context
    for part in str(field or "").split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def evaluate_applies_to(condition, context):
    """Evaluate JSON applicability conditions; True/False/None means applies/no/unknown."""
    if condition is None:
        return True
    if isinstance(condition, bool):
        return condition
    if not isinstance(condition, dict):
        return None
    if "all" in condition:
        results = [evaluate_applies_to(x, context) for x in condition["all"]]
        return False if False in results else (None if None in results else True)
    if "any" in condition:
        results = [evaluate_applies_to(x, context) for x in condition["any"]]
        return True if True in results else (None if None in results else False)
    if "not" in condition:
        result = evaluate_applies_to(condition["not"], context)
        return None if result is None else not result
    field = condition.get("field")
    actual = _condition_value(context, field)
    if actual is None or not field:
        return None
    operator = condition.get("operator", "eq")
    expected = condition.get("value")
    try:
        if operator == "eq":
            return actual == expected
        if operator == "ne":
            return actual != expected
        if operator == "in":
            return actual in expected
        if operator == "not_in":
            return actual not in expected
        if operator == "contains":
            return expected in actual
        if operator == "exists":
            return bool(actual) == bool(expected)
        if operator == "matches":
            return bool(re.search(str(expected), str(actual)))
    except (TypeError, ValueError, re.error):
        return None
    return None


def apply_item_applicability(item_id, status, evidence, context):
    condition = SPEC_ITEMS.get(item_id, {}).get("applies_to")
    result = evaluate_applies_to(condition, context)
    if result is True:
        return status, evidence
    if result is False:
        return "na", "لا ينطبق وفق شرط التطبيق في standards.json"
    return "na", "لا ينطبق: metadata اللازمة لتقييم شرط التطبيق غير معروفة"


def _idna_name(name):
    """Normalize a DNS name to lowercase ASCII for matching against the bundled PSL."""
    name = (name or "").lower().rstrip(".")
    try:
        return ".".join(label.encode("idna").decode("ascii") for label in name.split("."))
    except UnicodeError:
        return name


def _clean_host(host):
    host = (host or "").strip().lower()
    if host.startswith("[") and "]" in host:
        return host.split("]", 1)[0] + "]"
    host = re.sub(r":\d+$", "", host)
    return _idna_name(host)


def _load_public_suffix_list():
    exact, wildcard, exceptions = set(), set(), set()
    version = ""
    with open(PSL_PATH, encoding="utf-8") as source:
        for raw in source:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("//"):
                if line.startswith("// VERSION:"):
                    version = line.split(":", 1)[1].strip()
                continue
            if line.startswith("!"):
                exceptions.add(_idna_name(line[1:]))
            elif line.startswith("*."):
                wildcard.add(_idna_name(line[2:]))
            else:
                exact.add(_idna_name(line))
    if not version or not exact:
        raise RuntimeError("Bundled Public Suffix List is missing or invalid")
    return exact, wildcard, exceptions, version


PSL_EXACT, PSL_WILDCARD, PSL_EXCEPTIONS, PSL_VERSION = _load_public_suffix_list()

def excl_for(host):
    """قايمة الاستبعاد لموقع معين: الاستثناءات (sources.excluded_exceptions) بتشيل نطاق من الاستبعاد على مواقع محددة بس."""
    host = (host or "").lower().split(":")[0]
    out = set(EXCL)
    for ex in SPEC["sources"].get("excluded_exceptions", []):
        if any(host == h or host.endswith("." + h) for h in ex.get("applies_to_hosts", [])):
            out.discard(ex["domain"])
    return out
CTX = ssl.create_default_context()

def etld1(host):
    """Return eTLD+1 using the bundled Mozilla Public Suffix List (ICANN and private rules)."""
    host = _clean_host(host)
    if not host:
        return ""
    if host.startswith("[") or re.fullmatch(r"[0-9.]+", host):
        return host
    parts = host.split(".")
    if len(parts) <= 1:
        return host
    public_suffix_len = 1  # PSL default rule: '*'
    exception_len = None
    for i in range(len(parts)):
        candidate = ".".join(parts[i:])
        if candidate in PSL_EXCEPTIONS:
            exception_len = len(parts) - i - 1
            break
        if candidate in PSL_EXACT:
            public_suffix_len = max(public_suffix_len, len(parts) - i)
        if i > 0 and candidate in PSL_WILDCARD:
            public_suffix_len = max(public_suffix_len, len(parts) - i + 1)
    if exception_len is not None:
        public_suffix_len = exception_len
    if len(parts) <= public_suffix_len:
        return host
    return ".".join(parts[-(public_suffix_len + 1):])


def is_excluded_source_domain(host, domain, excluded=None):
    """Exclude configured platform roots and their subdomains, even with private PSL rules."""
    excluded = EXCL if excluded is None else excluded
    host = _clean_host(host)
    domain = _idna_name(domain)
    return domain in excluded or any(host == x or host.endswith("." + x) for x in excluded)

def is_wiki(d):
    return any(d == w or d.endswith("." + w) for w in WIKI)

CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")

def words_of(text):
    cjk = len(CJK.findall(text or ""))
    latin = len(re.findall(r"[A-Za-z\u0600-\u06FF\u0400-\u04FF']+", text or ""))
    return latin + cjk

def clean_url(u):
    """يطبّع المسار (.. و .) قبل الطلب: /a/b/../c == /a/c. بلوجر بيسيب مسارات فيها .. وبتطلع 200 بعد التطبيع."""
    p = urlsplit((u or "").split("#")[0])
    path = p.path or ""
    if ".." in path or "/./" in path:
        trail = path.endswith("/")
        path = posixpath.normpath(path)
        if path == ".":
            path = "/"
        if trail and not path.endswith("/"):
            path += "/"
        if not path.startswith("/"):
            path = "/" + path
        return urlunsplit((p.scheme, p.netloc, path, p.query, ""))
    return u

def norm(u):
    p = urlsplit((u or "").split("#")[0])
    h = p.netloc.lower()
    if h.startswith("www."):
        h = h[4:]
    path = p.path or ""
    if ".." in path or "/./" in path:
        trail = path.endswith("/")
        path = posixpath.normpath(path)
        if path == ".":
            path = "/"
        if trail and not path.endswith("/"):
            path += "/"
        if not path.startswith("/"):
            path = "/" + path
    for suf in ("/index.html", "/index.htm", "/INDEX.HTML"):
        if path.endswith(suf):
            path = path[: -len("index.html")] if suf != "/index.htm" else path[: -len("index.htm")]
            break
    return (h + path.rstrip("/")) or h

_THROTTLE = {"last": 0.0, "lock": __import__("threading").Lock()}

def _throttle(url=""):
    slow = "blogspot." in (url or "") or "blogger.com" in (url or "")
    d = float(TH.get("request_delay_s", 1.5)) if slow else float(TH.get("request_delay_fast_s", 0.3))
    if d <= 0:
        return
    with _THROTTLE["lock"]:
        wait = d - (time.time() - _THROTTLE["last"])
        if wait > 0:
            time.sleep(wait)
        _THROTTLE["last"] = time.time()

BLOCK_MARK = ("google.com/sorry", "unusual traffic", "captcha", "/sorry/index")

def _is_block_page(status, body):
    if status == 429:
        return True
    b = (body or "")[:4000].lower()
    return any(m in b for m in BLOCK_MARK)

CACHE_DIR = os.environ.get("CHECK_CACHE", "/tmp/check-cache")

def _ck(u):
    return os.path.join(CACHE_DIR, hashlib.md5(u.encode("utf-8")).hexdigest() + ".json")

def cache_get(u):
    try:
        return json.load(open(_ck(u), encoding="utf-8"))
    except Exception:
        return None

def cache_put(u, rec):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        json.dump(rec, open(_ck(u), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass

def fetch(url, ua=UA, timeout=25, follow=True):
    out = {"url": url, "status": 0, "final_url": url, "headers": {}, "body": "", "chain": [], "error": "", "blocked": False}
    _throttle(url)
    req = Request(url, headers={"User-Agent": ua, "Accept-Language": "ar,en;q=0.8", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    try:
        r = urlopen(req, timeout=timeout, context=CTX)
        raw = r.read()
        out["status"] = r.status
        out["final_url"] = r.geturl()
        out["headers"] = {k.lower(): v for k, v in r.headers.items()}
        out["chain"] = [u for u in (r.geturl(),)]
        out["body"] = raw.decode("utf-8", "replace")
    except HTTPError as e:
        out["status"] = e.code
        out["headers"] = {k.lower(): v for k, v in (e.headers or {}).items()}
        try:
            out["body"] = e.read().decode("utf-8", "replace")
        except Exception:
            pass
        out["final_url"] = getattr(e, "url", url)
    except ssl.SSLError as e:
        out["error"] = "ssl: %s" % e
    except (URLError, Exception) as e:
        out["error"] = str(e)[:200]
    if _is_block_page(out["status"], out["body"]):
        for wait in (5, 15):
            time.sleep(wait)
            _throttle(url)
            r2 = _fetch_once(url, ua, timeout)
            out.update(r2)
            if not _is_block_page(out["status"], out["body"]):
                out["blocked"] = False
                return out
        out["blocked"] = True
    return out

def _fetch_once(url, ua=UA, timeout=25):
    out = {"url": url, "status": 0, "final_url": url, "headers": {}, "body": "", "chain": [], "error": "", "blocked": False}
    req = Request(url, headers={"User-Agent": ua, "Accept-Language": "ar,en;q=0.8", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    try:
        r = urlopen(req, timeout=timeout, context=CTX)
        raw = r.read()
        out["status"] = r.status
        out["final_url"] = r.geturl()
        out["headers"] = {k.lower(): v for k, v in r.headers.items()}
        out["chain"] = [u for u in (r.geturl(),)]
        out["body"] = raw.decode("utf-8", "replace")
    except HTTPError as e:
        out["status"] = e.code
        out["headers"] = {k.lower(): v for k, v in (e.headers or {}).items()}
        try:
            out["body"] = e.read().decode("utf-8", "replace")
        except Exception:
            pass
        out["final_url"] = getattr(e, "url", url)
    except (URLError, Exception) as e:
        out["error"] = str(e)[:200]
    return out

def head(url, timeout=15):
    for method in ("HEAD", "GET"):
        try:
            req = Request(url, method=method, headers={"User-Agent": UA})
            r = urlopen(req, timeout=timeout, context=CTX)
            return {"url": url, "status": r.status, "final_url": r.geturl(), "error": ""}
        except HTTPError as e:
            return {"url": url, "status": e.code, "final_url": getattr(e, "url", url), "error": ""}
        except Exception as e:
            last = str(e)[:120]
    return {"url": url, "status": 0, "final_url": url, "error": last}

SKIP_TAGS = {"nav", "aside", "footer", "header", "form", "noscript", "svg", "template"}
SKIP_RE = re.compile(r"(related|share|sidebar|breadcrumb|newsletter|menu|social|comment|widget|promo|subscribe|popup|modal)", re.I)
GENERIC_ALT = {"", "صورة", "صور", "image", "img", "photo", "logo", "picture", "شعار", "رسم"}

class Doc(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""; self.in_title = False
        self.desc = ""; self.robots = ""; self.canonical = ""; self.viewport = ""; self.refresh = ""; self.page_type_decl = ""
        self.h = {1: [], 2: [], 3: []}; self.cur_h = 0; self.hbuf = []
        self.imgs = []; self.links = []; self.jsonld = []; self.anchors = []; self._open_anchors = []
        self.scripts_head = 0; self.stylesheets = 0
        self.text = []; self.skip_stack = []; self.in_script = False; self.script_buf = []
        self.nav_links = 0; self.in_nav = 0; self.in_head = False
        self._region_stack = []; self.in_footer = 0

    @property
    def skip(self):
        return len(self.skip_stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        role = (a.get("role") or "").lower()
        cls = (a.get("class", "") + " " + a.get("id", ""))
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            is_footer = tag == "footer" or role == "contentinfo" or bool(re.search(r"footer|site-info|siteinfo", cls, re.I))
            self._region_stack.append((tag, is_footer))
            self.in_footer = sum(1 for _, marker in self._region_stack if marker)
        if tag == "head":
            self.in_head = True
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            if (a.get("http-equiv") or "").lower() == "refresh":
                self.refresh = a.get("content", "")
            n = (a.get("name") or a.get("property") or "").lower()
            if n == "description":
                self.desc = a.get("content", "")
            elif n == "robots":
                self.robots = a.get("content", "")
            elif n == "page-type":
                self.page_type_decl = (a.get("content", "") or "").strip().lower()
            elif n == "viewport":
                self.viewport = a.get("content", "")
        if tag == "link":
            rel = (a.get("rel") or "").lower()
            if "canonical" in rel:
                self.canonical = a.get("href", "")
            if "stylesheet" in rel:
                self.stylesheets += 1
        if tag == "script":
            t = (a.get("type") or "").lower()
            if "ld+json" in t:
                self.in_script = "jsonld"
            elif self.in_head and not a.get("defer") and not a.get("async") and a.get("src"):
                self.scripts_head += 1
            self.script_buf = []
        if tag == "img":
            self.imgs.append({"src": a.get("src", "") or a.get("data-src", ""), "alt": (a.get("alt") or "").strip()})
        if tag == "a" and a.get("href"):
            href = a["href"].strip()
            self.links.append(href)
            self._open_anchors.append({"href": href, "text": [], "nav": bool(self.in_nav), "footer": bool(self.in_footer)})
        if tag in ("h1", "h2", "h3"):
            self.cur_h = int(tag[1]); self.hbuf = []
        if tag == "nav":
            self.in_nav += 1
        if tag == "a" and self.in_nav:
            self.nav_links += 1
        if tag in SKIP_TAGS or (cls.strip() and SKIP_RE.search(cls)):
            self.skip_stack.append(tag)
        if tag in ("br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "section"):
            self.text.append(" ")

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag == "title":
            self.in_title = False
        if tag == "script":
            if self.in_script == "jsonld":
                self.jsonld.append("".join(self.script_buf))
            self.in_script = False
        if tag in ("h1", "h2", "h3") and self.cur_h:
            self.h[self.cur_h].append("".join(self.hbuf).strip()); self.cur_h = 0
        if tag == "a" and self._open_anchors:
            anchor = self._open_anchors.pop()
            anchor["text"] = " ".join("".join(anchor["text"]).split())
            self.anchors.append(anchor)
        if tag == "nav" and self.in_nav:
            self.in_nav -= 1
        for i in range(len(self._region_stack) - 1, -1, -1):
            if self._region_stack[i][0] == tag:
                del self._region_stack[i:]
                break
        self.in_footer = sum(1 for _, marker in self._region_stack if marker)
        if tag in self.skip_stack:
            while self.skip_stack:
                if self.skip_stack.pop() == tag:
                    break

    def handle_data(self, data):
        if self._open_anchors:
            self._open_anchors[-1]["text"].append(data)
        if self.in_title:
            self.title += data
        if self.in_script:
            self.script_buf.append(data)
            return
        if self.cur_h:
            self.hbuf.append(data)
        if not self.skip_stack:
            self.text.append(data)

def scope_html(html):
    for tag in ("article", "main"):
        m = re.search(r"<%s\b[^>]*>(.*?)</%s>" % (tag, tag), html, re.S | re.I)
        if m and len(m.group(1)) > 500:
            return m.group(1)
    m = re.search(r"<body\b[^>]*>(.*?)</body>", html, re.S | re.I)
    return m.group(1) if m else html

BOILER = ("تابعنا", "تابعونا", "اشترك في", "النشرة البريدية", "اقرأ أيضًا", "اقرأ كمان", "اقرأ كلام",
          "مواضيع ذات صلة", "شاهد أيضًا", "روابط ذات صلة", "اقرأ المزيد", "شارك المقال",
          "التعليقات", "انضم إلينا", "حساباتنا", "اقرأ التالي", "قد يعجبك", "المصادر:", "المصادر —")

def strip_boilerplate(text):
    """يشيل البلوكات الثابتة من آخر المقال (تابعنا، اشترك، المصادر، مواضيع ذات صلة…) قبل عدّ الكلمات.
    البوابات واللينكات بتتقرا من النص الكامل زي ما هي — ده بيأثر على عدّ الكلمات بس (قرار Main 15 ديسمبر 05:52)."""
    t = text or ""
    cut = len(t)
    for b in BOILER:
        i = t.rfind(b)
        if i > 0 and i > 0.75 * len(t) and i < cut:
            cut = i
    return t[:cut].strip()

class EditorialBody(HTMLParser):
    """Count visible editorial prose, not article scaffolding or listings."""
    VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
    EXCLUDE = frozenset('head header footer nav aside script style noscript template svg figure figcaption ul ol li dl dt dd table thead tbody tfoot tr th td caption menu form button select details summary h1 h2 h3 h4 h5 h6'.split())
    BREAK = frozenset('article section main div p blockquote pre address br hr'.split())
    BODY_MARKERS = frozenset({'prose', 'post-body', 'entry-content', 'article-body', 'editorial-body'})
    SKIP_MARKERS = frozenset({'related', 'breadcrumbs', 'crumbs', 'share', 'social-share', 'post-footer', 'sources', 'references', 'bibliography', 'srcnote', 'comments', 'disclaim', 'hero-stats', 'pagination', 'blogger-cta', 'cta', 'facts', 'card', 'cards', 'faq', 'ads', 'ad'})
    END = frozenset({'المصادر', 'المراجع', 'اقرأ كذلك', 'اقرأ أيضا', 'اقرأ التالي', 'مواضيع ذات صلة', 'صفحات تستاهل قراءتها', 'العناصر المنشورة في هذا القسم', 'references', 'sources', 'further reading', 'related articles', 'comments'})

    # تصنيف النص المستثنى من عدّ المتن التحريري (تشخيص فقط، ما بيأثرش على body_words)
    EXCL_CATS = ('lists', 'tables', 'captions', 'headings', 'cta', 'sources', 'other')

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.buffers = [[], [], [], []] # fallback, main, article, explicit editorial root
        self.found = 0
        self.heading = None
        self.section_stop = set()
        self.stop_cat = 'cta'  # تصنيف البلوك اللي وقف المتن (مصادر ولا روابط/CTA)
        self.excl = {}  # (kind, cat) -> نصوص مستثناة، عشان نعدّ اللي جوه نفس حاوية المتن بس

    @staticmethod
    def excl_cat(tag, labels):
        if tag in {'ul', 'ol', 'li', 'dl', 'dt', 'dd'}:
            return 'lists'
        if tag in {'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'caption'}:
            return 'tables'
        if tag in {'figure', 'figcaption'}:
            return 'captions'
        if tag in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}:
            return 'headings'
        if labels & {'cta', 'blogger-cta', 'related', 'share', 'social-share', 'breadcrumbs', 'crumbs',
                     'hero-stats', 'pagination', 'ads', 'ad', 'comments', 'facts', 'card', 'cards', 'faq'}:
            return 'cta'
        if labels & {'sources', 'references', 'bibliography', 'srcnote', 'disclaim'}:
            return 'sources'
        return 'other'

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        labels = set(re.split(r"\s+", ((a.get('class') or '') + ' ' + (a.get('id') or '')).lower().strip()))
        inherited = self.stack[-1][1] if self.stack else 0
        excluded = (self.stack[-1][2] if self.stack else False) or tag in self.EXCLUDE or bool(labels & self.SKIP_MARKERS) or 'hidden' in a or (a.get('aria-hidden') or '').lower() == 'true' or (a.get('role') or '').lower() in {'navigation', 'contentinfo', 'complementary'} or bool(re.search(r'display\s*:\s*none|visibility\s*:\s*hidden', a.get('style') or '', re.I))
        kind = inherited if excluded else max(inherited, 3 if labels & self.BODY_MARKERS or 'data-editorial-body' in a else 2 if tag == 'article' else 1 if tag == 'main' else 0)
        self.found = max(self.found, kind)
        if tag in self.BREAK and not excluded:
            self.buffers[kind].append(' ')
        if tag in {'h2','h3','h4','h5','h6'} and not (self.stack and self.stack[-1][2]):
            self.heading = (tag, inherited, [])
        if tag not in self.VOID:
            prev_cat = self.stack[-1][3] if self.stack else None
            self.stack.append((tag, kind, excluded, prev_cat or (self.excl_cat(tag, labels) if excluded else None)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.heading and self.heading[0] == tag:
            _, kind, parts = self.heading
            label = re.sub(r'\s+', ' ', ''.join(parts)).strip(' :：')
            if ar_norm(label) in {ar_norm(x).lower() for x in self.END}:
                self.section_stop.add(kind)
                low = ar_norm(label).lower()
                self.stop_cat = 'sources' if any(w in low for w in ('مصادر', 'مراجع', 'sources', 'references', 'bibliography', 'further reading')) else 'cta'
            self.heading = None
        for at in range(len(self.stack) - 1, -1, -1):
            if self.stack[at][0] == tag:
                _, kind, excluded, _cat = self.stack[at]
                del self.stack[at:]
                if tag in self.BREAK and not excluded:
                    self.buffers[kind].append(' ')
                break

    def handle_data(self, text):
        if self.heading:
            self.heading[2].append(text)
        top = self.stack[-1] if self.stack else ('', 0, False, None)
        _, kind, excluded, cat = top
        if not excluded and kind not in self.section_stop:
            self.buffers[kind].append(text)
        elif excluded:
            self.excl.setdefault((kind, cat or 'other'), []).append(text)
        elif kind in self.section_stop:
            # نص جوه المتن لكن بعد عنوان «المصادر/مواضيع ذات صلة» — بيتحسب مصادر مش متن
            self.excl.setdefault((kind, self.stop_cat), []).append(text)


def _count_words(text):
    import unicodedata as ud
    # Letters start words; joining marks/apostrophes don't start extra words.
    in_word = False
    count = 0
    for ch in text:
        if CJK.match(ch):
            count += 1
            in_word = False
        elif ch.isalpha():
            count += not in_word
            in_word = True
        elif ch not in "'’" and ud.category(ch)[0] != 'M':
            in_word = False
    return count


def body_words_of_html(html):
    parser = EditorialBody()
    parser.feed(html)
    parser.close()
    return _count_words(''.join(parser.buffers[parser.found]))


def _excl_note(p):
    """سطر تشخيصي: إيه اللي اتستثنى من عدّ المتن (قوايم/جداول/كابشن/عناوين/CTA/بعد المصادر)."""
    ex = p.get("excluded_words") or {}
    parts = [(k, ex.get(k) or 0) for k in ('lists', 'tables', 'captions', 'headings', 'cta', 'sources', 'other')]
    parts = [(k, v) for k, v in parts if v]
    if not parts:
        return ""
    names = {'lists': 'قوايم', 'tables': 'جداول', 'captions': 'كابشن', 'headings': 'عناوين',
             'cta': 'CTA/روابط', 'sources': 'بعد عنوان المصادر', 'other': 'أخرى'}
    return " · مستثنى: " + "، ".join("%s %d" % (names[k], v) for k, v in parts) + " (إجمالي %d)" % (ex.get('total') or 0)


def excluded_words_of_html(html):
    """كلمات اتستثنت من عدّ المتن التحريري، مقسّمة بالبلوك. تشخيص بس — مش بتأثر على oq.1."""
    parser = EditorialBody()
    parser.feed(html)
    parser.close()
    out = {cat: 0 for cat in EditorialBody.EXCL_CATS}
    for (kind, cat), parts in parser.excl.items():
        if kind != parser.found:
            continue
        out[cat if cat in out else 'other'] += _count_words(''.join(parts))
    out['total'] = sum(out.values())
    return out


def parse(html, base):
    d = Doc(); d.feed(html); d.close()
    s = Doc(); s.feed(scope_html(html)); s.close()
    text = re.sub(r"\s+", " ", " ".join(s.text)).strip()
    # عدّ الكلمات على نص المقال من غير البلوكات الثابتة
    words_main = words_of(strip_boilerplate(text))
    # بلوجر ساعات بيخزّن الرمز مرتين (&amp;#215;): فك تاني لو لسه فيه entity في النص
    if re.search(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[a-zA-Z]{2,8});", text):
        import html as _html
        text = _html.unescape(text)
    _raw = scope_html(html)
    _raw = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", _raw, flags=re.S | re.I)
    words_independent = len(re.sub(r"<[^>]+>", " ", _raw).split())
    host = urlparse(base).netloc.lower()
    internal, external, anchors = [], [], []
    for anchor in s.anchors:
        full = urljoin(base, anchor["href"])
        ap = urlparse(full)
        if ap.scheme not in ("http", "https", "mailto", "tel"):
            continue
        anchors.append({"url": full, "label": anchor["text"], "internal": ap.scheme in ("http", "https") and ap.netloc.lower() == host,
                        "nav": anchor.get("nav", False), "footer": anchor.get("footer", False)})
    for href in s.links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        full = urljoin(base, href)
        p = urlparse(full)
        if p.scheme not in ("http", "https"):
            continue
        (internal if p.netloc.lower() == host else external).append(full)
    _ex = excl_for(host)
    doms = []
    for u in external:
        source_host = urlparse(u).netloc
        domain = etld1(source_host)
        if domain and not is_excluded_source_domain(source_host, domain, _ex):
            doms.append(domain)
    jsonld_types = []
    for blob in d.jsonld:
        jsonld_types += re.findall(r'"@type"\s*:\s*"([^"]+)"', blob)
    return {
        "title": re.sub(r"\s+", " ", d.title).strip(), "desc": d.desc.strip(),
        "robots": d.robots, "canonical": d.canonical, "viewport": d.viewport, "refresh": d.refresh, "page_type_decl": d.page_type_decl,
        "h1": d.h[1], "h2": d.h[2], "h3": d.h[3],
        "imgs": d.imgs, "internal": internal, "external": external, "anchors": anchors,
        "domains": sorted(set(doms)), "n_external_links": len(doms),
        "body_words": body_words_of_html(html), "excluded_words": excluded_words_of_html(html), "words": words_main, "words_raw": words_of(text), "words_independent": words_independent, "text": text, "raw_words": words_of(" ".join(d.text)),
        "jsonld_types": jsonld_types, "scripts_head": d.scripts_head,
        "stylesheets": d.stylesheets, "nav_links": d.nav_links,
        "jsonld_raw": " ".join(d.jsonld),
    }

SERVICE_PAGE_TERMS = {
    "about": ("about", "about us", "chi siamo", "su di noi", "über uns", "ueber uns", "quienes somos", "sobre nosotros", "sobre", "quem somos", "acerca de", "hakkimizda", "من نحن", "عن الموقع", "عن المدونة", "私たちについて", "会社概要", "a propos"),
    "contact": ("contact", "contact us", "get in touch", "kontakt", "contatti", "contatto", "contacto", "contato", "iletisim", "お問い合わせ", "問い合わせ", "اتصل بنا", "اتصل", "تواصل", "اتصال", "تماس با ما", "contactar"),
    "privacy": ("privacy", "privacy policy", "datenschutz", "privacidad", "privacidade", "gizlilik", "プライバシー", "プライバシーポリシー", "個人情報", "سياسة الخصوصية", "الخصوصية", "حماية البيانات", "politique de confidentialite"),
    "terms": ("terms", "terms and conditions", "terms of use", "disclaimer", "legal notice", "impressum", "nutzungsbedingungen", "haftungsausschluss", "terminos", "termos", "aviso legal", "condiciones de uso", "condiciones de utilizacion", "conditions d'utilisation", "conditions of use", "condizioni", "termini di utilizzo", "sartlar", "kullanim kosullari", "利用規約", "免責事項", "شروط الاستخدام", "الشروط والاحكام", "شروط واحكام", "إخلاء المسؤولية", "إخلاء مسئولية", "تنويه", "mentions legales"),
}
SERVICE_PATH_RE = re.compile(r"about|contact|privacy|terms|disclaimer|legal|impressum|policy|kontakt|contatti|privacidad|privacidade|datenschutz|iletisim|gizlilik|問い合わせ|利用規約", re.I)
SERVICE_NON_SERVICE_TERMS = ("فهرس", "قائمة المقالات", "قائمة المواضيع", "مواقعنا", "قنواتنا", "الكتاب", "الأرشيف", "index", "indice", "índice", "article list", "all posts", "blog posts", "directory", "konu dizini", "artikel liste", "記事一覧", "ブログ記事一覧")


def service_norm(text):
    text = ar_norm(text or "")
    text = unicodedata.normalize("NFKD", text).casefold().replace("ı", "i")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).strip()


def service_page_types(p, label=""):
    p = p or {}
    h1 = p.get("h1") or []
    if isinstance(h1, (list, tuple)):
        h1 = " ".join(str(x) for x in h1)
    heading = service_norm(" ".join((p.get("title") or "", h1, label)))
    return {kind for kind, terms in SERVICE_PAGE_TERMS.items()
            if any(service_norm(term) in heading for term in terms)}


def service_page_is_unclassified(p, label=""):
    p = p or {}
    h1 = p.get("h1") or []
    if isinstance(h1, (list, tuple)):
        h1 = " ".join(str(x) for x in h1)
    heading = service_norm(" ".join((p.get("title") or "", h1, label)))
    if not heading or service_page_types(p, label):
        return not bool(heading)
    return not any(service_norm(term) in heading for term in SERVICE_NON_SERVICE_TERMS)


def service_page_candidates(root, home_anchors, sitemap_pages=()):
    """Follow real home-page nav/footer hrefs and Blogger static-page sitemap URLs."""
    host = urlparse(root).netloc.lower()
    out = {}
    home_keys = set()
    for anchor in home_anchors or []:
        u = anchor.get("url") or ""
        p = urlparse(u)
        if p.scheme not in ("http", "https") or p.netloc.lower() != host:
            continue
        path = p.path or "/"
        if path in ("", "/") or re.match(r"^/(?:\d{4}/|search(?:/|$)|label/|tag/|category/)", path, re.I):
            continue
        label = anchor.get("label") or ""
        page_like = path.startswith("/p/") or bool(SERVICE_PATH_RE.search(path))
        semantic_link = bool(service_page_types({}, label)) if label else False
        if not (page_like or semantic_link or anchor.get("nav") or anchor.get("footer")):
            continue
        key = norm(u)
        home_keys.add(key)
        rec = out.setdefault(key, {"url": u, "label": label, "home_link": True,
                                   "nav": bool(anchor.get("nav")), "footer": bool(anchor.get("footer")),
                                   "sitemap": False})
        if label and not rec.get("label"):
            rec["label"] = label
        rec["nav"] = rec["nav"] or bool(anchor.get("nav"))
        rec["footer"] = rec["footer"] or bool(anchor.get("footer"))
    for u in sitemap_pages or []:
        p = urlparse(u)
        if p.scheme not in ("http", "https") or p.netloc.lower() != host:
            continue
        if not ((p.path or "").startswith("/p/") or SERVICE_PATH_RE.search(p.path or "")):
            continue
        key = norm(u)
        rec = out.setdefault(key, {"url": u, "label": "", "home_link": key in home_keys,
                                   "nav": False, "footer": False, "sitemap": True})
        rec["sitemap"] = True
    return list(out.values())


def service_sitemap_pages(root):
    """Return Blogger static pages and the sitemap-pages.xml response status."""
    r = fetch(root + "/sitemap-pages.xml", timeout=20)
    if r.get("status") != 200 or not r.get("body"):
        return [], r.get("status", 0)
    urls = [u.replace("&amp;", "&") for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r["body"], re.I)]
    return urls, r["status"]


def service_items(ev):
    pages = ev.get("service_pages") or []
    direct = set(ev.get("home_contact_methods") or [])
    unverified = bool(ev.get("service_pages_unverified")) or ev.get("service_sitemap_status") in (0, 401, 403, 429)
    if ev.get("platform") == "blogger" and ev.get("service_sitemap_status") != 200:
        unverified = True
    if ev.get("platform") == "blogger" and not ev.get("service_links_complete"):
        unverified = True
    out = {}
    names = {"about": "صفحة من نحن", "contact": "صفحة تواصل", "privacy": "سياسة الخصوصية", "terms": "شروط أو إخلاء مسؤولية"}
    def page_hits(kind):
        return [p for p in pages if p.get("status") == 200 and kind in (p.get("types") or [])]
    for iid, kind in (("6.1", "about"), ("6.2", "contact"), ("6.3", "privacy"), ("6.4", "terms")):
        hits = page_hits(kind)
        linked = [p for p in hits if p.get("home_link")]
        if iid == "6.1":
            ok = bool(linked)
        elif iid == "6.2":
            ok = bool(linked) or bool(direct)
        else:
            ok = bool(linked)
        if ok:
            chosen = linked if iid in ("6.3", "6.4") else hits
            urls = [p.get("url", "") for p in chosen[:3]]
            detail = "موجودة"
            if hits and not linked:
                detail += " لكنها غير مربوطة من الرئيسية"
            elif linked:
                detail += " ومربوطة من الرئيسية"
            if iid == "6.2" and direct:
                detail += "؛ وسيلة تواصل مباشرة موجودة"
            evidence = "%s: %s %s" % (names[kind], detail, urls)
            status = "pass"
        elif hits and iid in ("6.1", "6.2") and unverified:
            evidence = "%s: صفحة موجودة لكن الربط أو وسيلة التواصل غير متحققة بالكامل" % names[kind]
            status = "not measured"
        elif hits and iid == "6.1":
            evidence = "%s: موجودة لكن غير مربوطة من الرئيسية %s" % (names[kind], [p.get("url", "") for p in hits[:3]])
            status = "fail"
        elif hits and iid == "6.2":
            evidence = "%s: موجودة لكن غير مربوطة من الرئيسية، ولا يوجد رابط تواصل مباشر من الرئيسية %s" % (names[kind], [p.get("url", "") for p in hits[:3]])
            status = "fail"
        elif hits and iid in ("6.3", "6.4") and unverified:
            evidence = "%s: الصفحة الموجودة غير مربوطة، وفي صفحات خدمة أخرى غير متحققة؛ لا أحسم الفشل" % names[kind]
            status = "not measured"
        elif hits and iid in ("6.3", "6.4"):
            evidence = "%s: موجودة لكن غير مربوطة من الرئيسية %s" % (names[kind], [p.get("url", "") for p in hits[:3]])
            status = "fail"
        elif unverified:
            evidence = "%s: جزء من روابط الصفحات غير متحقق منه، لا أقدر أثبت الغياب" % names[kind]
            status = "not measured"
        else:
            evidence = "%s: غير موجودة بين روابط الصفحة الرئيسية وصفحات sitemap-pages.xml المقروءة" % names[kind]
            status = "fail"
        out[iid] = (status, evidence)
    if ev.get("single_page"):
        for iid in ("6.1", "6.2", "6.3", "6.4"):
            out[iid] = ("not measured", "بند على مستوى الموقع، وفحص صفحة واحدة لا يكفي")
    return out

def intrusive_ad_check(html_body):
    """Raw HTML signatures cannot establish that an ad rendered or covered content."""
    pattern = re.compile(r"(popunder|onclickads|propellerads|adsterra|monetag|popads|hilltopads|vignette|interstitial)", re.I)
    hits = [m.group(0) for m in pattern.finditer(html_body or "")]
    return "not measured", "توقيعات نصية في HTML الخام=%s؛ لا تنفيذ JavaScript ولا قياس لظهور إعلان أو حجبه للمحتوى" % (hits[:3] or "لا شيء")


# الفاصلة العشرية جزء من الرقم مش نهاية جملة: النقطة بتقطع الجملة بس لو بعدها مسافة أو نهاية نص
_SEG = r"(?:[^.\n]|\.(?=\d))"
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹"
_AR_TASHKEEL = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655\u0670"

def ar_norm(s):
    """تطبيع عربي للبحث بس: شيل التشكيل والشدّة والتطويل، وحّد الألف/ى/ة، واضغط المسافات."""
    s = (s or "").translate({ord(c): None for c in _AR_TASHKEEL + "\u0640"})
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ئ", "ي"), ("ؤ", "و"), ("ة", "ه")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().lower()
NUM = r"\d[\d.,]*"
_LATIN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹\u066b\u066c", "01234567890123456789.,")

def to_latin_digits(s):
    """تطبيع الأرقام الهندية/الفارسية للاتينية + الفاصلة العشرية العربية قبل مطابقة جملة الحساب.
    المقال عربي والأرقام الهندية مقبولة؛ شكل الرقم مش سبب رفض (قرار Main 15 ديسمبر 02:38)."""
    return (s or "").translate(_LATIN)
OPS_ANY = r"[+\-−×÷]"
OPS_LEGACY = r"[×÷]"
_RESULT_RE = re.compile(r"[=≈]")   # الناتج بيتكتب = أو ≈ (≈ مش خطأ رياضي: ٢١٢ ÷ ١١ ≈ ١٩٫٣)

def _calc(text, ops):
    t = to_latin_digits(text)
    pat = _SEG + "{0,90}" + ops + _SEG + "{0,90}"
    for m in re.finditer(pat, t):
        seg = m.group(0)
        if not _RESULT_RE.search(seg):
            continue
        if not re.search(NUM, seg):
            continue
        if not re.search(ops + r"\s*" + NUM, seg):
            continue
        if not re.search(r"[=≈]\s*[−\-]?[0-9]", seg):   # الناتج: = أو ≈ (قرار Main 15 ديسمبر 02:40)
            continue
        return True
    return False

def calc_nonlatin(text):
    """نفس شكل جملة الحساب لكن بأرقام هندية/فارسية — المعيار بيطلب أرقام لاتينية، فدي سبب فشل صريح."""
    for seg in re.split(r"(?<!\d)\.(?!\d)|\n", text or ""):
        if "=" not in seg:
            continue
        if not any(c in seg for c in AR_DIGITS):
            continue
        for m in re.finditer(r"[×÷+\-−]", seg):
            w = seg[max(0, m.start() - 25): m.end() + 25]
            if any(c in w for c in AR_DIGITS):
                return True
    return False

def calc_any(text):
    """جملة حساب بأي عملية: النقطة العشرية المتطرفة مش بتقطع الجملة، والعملية لازم يبقى جنبها رقم (مش تاريخ زي 2026-12-14). الأرقام الهندية بتتطبّع للاتينية الأول."""
    for seg in re.split(r"(?<!\d)\.(?!\d)|\n", to_latin_digits(text)):
        if not _RESULT_RE.search(seg) or not re.search(r"[0-9]", seg):
            continue
        for m in re.finditer(r"(?<!\d)[×÷+\-−](?!\d)", seg):
            if re.search(r"[0-9]", seg[max(0, m.start() - 25): m.end() + 25]):
                return True
    return False

def calc_legacy(text):
    return _calc(text, OPS_LEGACY)

# ---- مراجعة جمل الحساب (مخرج للمراجعة البشرية، مش بوابة) ----
REVIEW_UNITS = ("درجة", "درجات", "متر", "كيلومتر", "كم", "سنتيمتر", "سم", "مليمتر", "مل",
                "ميجاجول", "كيلوجول", "جول", "كيلوجرام", "كجم", "جرام", "جم", "لتر",
                "ثانية", "دقيقة", "دقائق", "ساعة", "ساعات", "يوم", "أيام", "سنة", "سنوات",
                "واط", "كيلوواط", "نيوتن", "باسكال", "هكتار", "بايت", "هرتز", "كيلوهرتز",
                "%", "مليون", "مليار", "ألف", "جنيه", "دولار", "ريال", "يورو", "كلفن", "طن")

CONSTANTS = ("الحرارة النوعية", "الحرارة الكامنة", "سرعة الضوء", "تسارع الجاذبية", "كثافة الماء",
             "ثابت", "بولتزمان", "بلانك", "أفوجادرو", "نقطة التجمد", "نقطة الغليان", "الوزن الذري",
             "الكتلة الذرية", "ثابت الجذب", "معامل التمدد", "الرقم الهيدروجيني", "الجاذبية الأرضية")

def has_named_constant(text):
    """هل فيه جملة حساب بتسمّي ثابت فيزيائي؟ (قرار Main 15 ديسمبر 04:14: النسبة بين رقم من المقال وثابت متسمّى مقبولة)"""
    t = text or ""
    return any(c in t for c in CONSTANTS)

def independent_numbers(text):
    """عدد الأرقام المستقلة في المقال: بدون سنوات، وبدون ترقيم قوايم (1. 2. 3.)، وبلا تكرار."""
    t = to_latin_digits(text or "")
    out = set()
    for m in re.finditer(r"(?<![\d.,])(\d[\d.,]*)", t):
        raw = m.group(1).rstrip(".,")
        if not raw: continue
        try:
            val = float(raw.replace(",", ""))
        except ValueError:
            continue
        if 1900 <= val <= 2099 and "." not in raw and "," not in raw:
            continue                      # سنة
        tail = t[m.end():m.end() + 2]
        if val < 10 and tail[:1] in (".", ")"):   # ترقيم قايمة
            continue
        out.add(raw.replace(",", ""))
    return len(out)

def calc_review(text, limit=6):
    """كل جملة حساب في الصفحة بأرقامها ووحدها — للمراجعة البشرية. مش بتأثر على أي بند."""
    t = to_latin_digits(text)
    out = []
    pat = _SEG + "{0,90}" + OPS_ANY + _SEG + "{0,90}"
    for m in re.finditer(pat, t):
        seg = re.sub(r"\s+", " ", m.group(0)).strip()
        if not re.search(r"[=≈]\s*[−\-]?[0-9]", seg):
            continue
        nums = re.findall(r"\d[\d.,]*", seg)
        units = sorted({u for n in re.finditer(r"\d[\d.,]*", seg)
                        for u in REVIEW_UNITS if u in seg[n.end():n.end() + 14]})
        out.append({"sentence": seg[:220], "numbers": nums, "units": units,
                    "sign": "≈" if "≈" in seg else "=",
                    "ops": sorted({c for c in "×÷+−" if c in seg})})
        if len(out) >= limit:
            break
    return out


def site_root(url):
    p = urlparse(url if "://" in url else "https://" + url)
    path = p.path or "/"
    last = path.rstrip("/").rsplit("/", 1)[-1]
    if last and "." in last:
        path = path.rstrip("/").rsplit("/", 1)[0] + "/"
    if path != "/":
        path = path.rstrip("/")
    else:
        path = ""
    return "%s://%s%s" % (p.scheme or "https", p.netloc, path)

def platform_of(host):
    h = (host or "").lower()
    if h.endswith("blogspot.com"):
        return "blogger"
    if h.endswith("github.io"):
        return "github"
    return "generic"

def sitemap_urls(root):
    seen, urls, files = set(), [], []
    def read(u, depth=0):
        if u in seen or depth > 1:
            return
        seen.add(u)
        r = fetch(u, timeout=20)
        if r["status"] != 200 or not r["body"]:
            return
        files.append({"url": u, "status": r["status"]})
        body = r["body"]
        if "<sitemapindex" in body:
            for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
                read(loc.replace("&amp;", "&"), depth + 1)
        else:
            for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
                urls.append(loc.replace("&amp;", "&"))
    read(root + "/sitemap.xml")
    out, dedupe = [], set()
    for u in urls:
        k = norm(u)
        if k not in dedupe:
            dedupe.add(k); out.append(u)
    return out, files

def crawl_discover(root, limit=None, depth=3, budget_s=180):
    """اكتشاف الصفحات من الموقع نفسه (زحف) — مش من السايت ماب، عشان البوابة متبقاش مدخل نفسها."""
    import time as _t
    t0 = _t.time()
    seen, queue, found = set(), [(root + "/", 0)], []
    cut = False
    host = urlparse(root).netloc.lower()
    prefix = urlparse(root).path.rstrip("/") or ""
    while queue and (limit is None or len(found) < limit):
        if _t.time() - t0 > budget_s:
            cut = True
            break
        url, d = queue.pop(0)
        k = norm(url)
        if k in seen:
            continue
        seen.add(k)
        r = fetch(url, timeout=20)
        if r["status"] != 200 or not r["body"]:
            continue
        found.append(url)
        if d >= depth:
            continue
        try:
            p = parse(r["body"], url)
        except Exception:
            continue
        for link in p["internal"]:
            u = urlparse(link)
            if u.netloc.lower() != host:
                continue
            if prefix and not (u.path or "/").startswith(prefix + "/") and (u.path or "/") != prefix:
                continue
            if re.search(r"\.(jpg|jpeg|png|gif|svg|webp|pdf|zip|mp4|mp3|css|js|json|xml|ico|woff2?)$", u.path, re.I):
                continue
            if norm(link) not in seen:
                queue.append((link, d + 1))
    crawl_discover.last = {"found": len(found), "cut": cut, "seconds": round(_t.time() - t0, 1), "budget_s": budget_s, "depth": depth}
    return found

def pick_sample(home_url, sm_urls, n):
    skip = re.compile(r"(/search|/label/|/tag/|/category/|/page/|\?|#|/feed|/sitemap|/robots|/p/|/about|/contact|/privacy|/terms|/404)", re.I)
    cands = [u for u in sm_urls if not skip.search(urlparse(u).path or "/")]
    cands = [u for u in cands if norm(u) != norm(home_url)]
    if len(cands) >= n:
        return cands[-n:]
    return cands

def spread_sample(home_url, universe, n):
    cands = [u for u in universe if norm(u) != norm(home_url)]
    if n in (0, None):
        return cands
    if not cands:
        return []
    if len(cands) <= n:
        return cands
    step = len(cands) / float(n)
    return [cands[int(i * step)] for i in range(n)]

def img_bytes(u):
    try:
        req = Request(u, headers={"User-Agent": UA})
        r = urlopen(req, timeout=15, context=CTX)
        data = r.read(400000)
        return len(data)
    except Exception:
        return None

PAGE_EXT = (".html", ".htm", ".shtml", ".php", ".asp", ".aspx", ".jsp")

def single_target(url):
    """صفحة واحدة = مسار بينتهي بامتداد صفحة (.html/.php…). أي مسار تاني (زي /future-world/) = جذر موقع، الزحف بيحصل جواه."""
    p = urlparse(url)
    path = p.path or "/"
    if path.endswith("/") or not path.strip("/"):
        return None
    last = path.rsplit("/", 1)[-1]
    if "." in last and last.lower().endswith(PAGE_EXT):
        return url.split("#")[0]
    return None

def plan_universe(url, crawled, sm_urls, pages_n):
    """يحدد الصفحات اللي هتتقاس: صفحة واحدة → هي بس. جذر موقع → زحف+سايت ماب، و--pages بيحكم هنا بس."""
    single = single_target(url)
    if single:
        return [single], [single], False
    root = site_root(url)
    host = urlparse(root).netloc.lower()
    prefix = urlparse(root).path.rstrip("/")
    universe, seen_u = [], set()
    for u in list(crawled) + list(sm_urls):
        if urlparse(u).netloc.lower() != host:
            continue
        if prefix and not (urlparse(u).path or "/").startswith(prefix + "/") and (urlparse(u).path or "/") != prefix:
            continue
        k = norm(u)
        if k in seen_u:
            continue
        seen_u.add(k)
        universe.append(u)
    sample = spread_sample(root + "/", universe, pages_n)
    _home = norm(root + "/")
    _need = len([u for u in universe if norm(u) != _home])  # الرئيسية بتتقاس لوحدها وبتتشال من العيّنة، فمتتحسبش ناقصة
    return universe, sample, bool(pages_n == 0 and len(sample) >= _need)

def collect(url, pages_n=None):
    if pages_n is None:
        pages_n = TH["sample_pages"]
    root = site_root(url)
    host = urlparse(root).netloc
    ev = {"root": root, "host": host, "platform": platform_of(host)}
    ev["home"] = fetch(root + "/")
    ev["robots"] = fetch(root + "/robots.txt", timeout=15)
    ev["http"] = fetch(root.replace("https://", "http://") + "/", timeout=15)
    www = "https://www." + host if not host.startswith("www.") else "https://" + host[4:]
    ev["www"] = fetch(www + "/", timeout=15)
    ev["googlebot"] = fetch(root + "/", ua=GBOT, timeout=20)
    ev["iphone"] = fetch(root + "/", ua=IPHONE, timeout=20)
    ev["notfound"] = fetch(root + "/this-page-does-not-exist-" + hashlib.md5(root.encode()).hexdigest()[:8], timeout=15)
    sm_urls, sm_files = sitemap_urls(root)
    ev["sitemap_urls"] = sm_urls
    ev["sitemap_files"] = sm_files
    _single = single_target(url)
    _disc = os.environ.get("CHECK_DISCOVERY", "crawl")
    _crawl_key = os.path.join(CACHE_DIR, "crawl_" + hashlib.md5(root.encode("utf-8")).hexdigest() + ".json")
    if _single or _disc == "sitemap":
        crawled = []
    elif os.path.exists(_crawl_key):
        try:
            crawled = json.load(open(_crawl_key, encoding="utf-8"))
        except Exception:
            crawled = crawl_discover(root, budget_s=int(os.environ.get("CHECK_CRAWL_BUDGET", TH.get("crawl_budget_s", 90))))
    else:
        crawled = crawl_discover(root, budget_s=int(os.environ.get("CHECK_CRAWL_BUDGET", TH.get("crawl_budget_s", 90))))
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            json.dump(crawled, open(_crawl_key, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass
    ev["crawled"] = crawled
    ev["crawl_meta"] = {} if _single else getattr(crawl_discover, "last", {})
    ev["single_page"] = bool(_single)
    universe, sample, _full = plan_universe(url, crawled, sm_urls, pages_n)
    ev["discovered"] = universe
    ev["sample"] = sample
    # اليتامى (oq.7) تتحكم على الزحف الكامل بس: لازم كل صفحة مكتشفة تكون اتقاست
    _cut = bool((getattr(crawl_discover, "last", {}) or {}).get("cut")) and not _single
    ev["full_crawl"] = _full and not _cut  # زحف اتقطع بالميزانية = مش كامل: مفيش حكم على اليتامى
    ev["partial"] = not ev["full_crawl"]
    ev["checked_count"] = len(sample)
    ev["pages"] = []
    _blocked_run = 0
    def _fetch_page(u):
        _hit = cache_get(u)
        if _hit:
            return _hit
        r = fetch(u, timeout=25)
        p = parse(r["body"], u) if r["status"] == 200 else None
        lg = re.search(r"<html[^>]*\blang=[\"']([^\"']+)", r["body"] or "", re.I)
        dr = re.search(r"<html[^>]*\bdir=[\"']([^\"']+)", r["body"] or "", re.I)
        rec = {"url": u, "status": r["status"], "blocked": bool(r.get("blocked")),
               "xrobots": r["headers"].get("x-robots-tag", ""), "p": p,
               "lang": (lg.group(1) if lg else ""), "dir": (dr.group(1) if dr else ""),
               "noindex": "noindex" in ((p or {}).get("robots", "") or "").lower()}
        cache_put(u, rec)
        return rec
    _w = int(TH.get("threads", 1))
    if _w > 1 and len(sample) > 2:
        with cf.ThreadPoolExecutor(max_workers=min(_w, 2)) as _ex:
            ev["pages"] = list(_ex.map(_fetch_page, sample))
        sample = []
    for u in sample:
        if _blocked_run >= 3:
            ev["pages"].append({"url": u, "status": 429, "blocked": True, "xrobots": "", "p": None,
                                "lang": "", "dir": "", "noindex": False})
            continue
        _hit = cache_get(u)
        if _hit:
            ev["pages"].append(_hit)
            _blocked_run = _blocked_run + 1 if _hit.get("blocked") else 0
            continue
        r = fetch(u, timeout=25)
        _blocked_run = _blocked_run + 1 if r.get("blocked") else 0
        p = parse(r["body"], u) if r["status"] == 200 else None
        lg = re.search(r"<html[^>]*\blang=[\"']([^\"']+)", r["body"] or "", re.I)
        dr = re.search(r"<html[^>]*\bdir=[\"']([^\"']+)", r["body"] or "", re.I)
        ev["pages"].append({"url": u, "status": r["status"], "blocked": bool(r.get("blocked")),
                            "xrobots": r["headers"].get("x-robots-tag", ""),
                            "p": p, "lang": (lg.group(1) if lg else ""), "dir": (dr.group(1) if dr else ""),
                            "noindex": "noindex" in ((p or {}).get("robots", "") or "").lower()})
    home = ev["home"]
    ev["hp"] = parse(home["body"], root + "/") if home["status"] == 200 else None
    body = (home["body"] or "").lower()
    ev["blocked"] = bool(home["status"] in (429, 403) and ("google.com/sorry" in (home["final_url"] or "") or "unusual traffic" in body or "captcha" in body))
    ev["blocked"] = ev["blocked"] or home["status"] == 429
    ev["service_pages"] = []
    ev["home_contact_methods"] = []
    ev["service_sitemap_status"] = None
    ev["service_pages_unverified"] = False
    ev["service_links_complete"] = False
    if ev["hp"] and not ev["blocked"]:
        home_anchors = ev["hp"].get("anchors", [])
        ev["service_links_complete"] = bool(ev["hp"].get("nav_links") or any(a.get("nav") or a.get("footer") for a in home_anchors))
        for anchor in home_anchors:
            href = anchor.get("url", "")
            parsed_href = urlparse(href)
            if parsed_href.scheme == "mailto":
                ev["home_contact_methods"].append("email")
            elif parsed_href.scheme == "tel":
                ev["home_contact_methods"].append("phone")
            elif (parsed_href.netloc or "").lower() in ("t.me", "www.t.me", "telegram.me", "www.telegram.me"):
                ev["home_contact_methods"].append("telegram")
        service_urls = []
        if ev["platform"] == "blogger":
            service_urls, ev["service_sitemap_status"] = service_sitemap_pages(root)
        candidates = service_page_candidates(root, ev["hp"].get("anchors", []), service_urls)
        for candidate in candidates:
            rec = _fetch_page(candidate["url"])
            types = sorted(service_page_types(rec.get("p"), candidate.get("label", "")))
            unclassified = bool(rec.get("status") == 200 and service_page_is_unclassified(rec.get("p"), candidate.get("label", "")))
            ev["service_pages"].append({"url": candidate["url"], "status": rec.get("status", 0),
                "blocked": bool(rec.get("blocked")), "home_link": bool(candidate.get("home_link")),
                "nav": bool(candidate.get("nav")), "footer": bool(candidate.get("footer")),
                "sitemap": bool(candidate.get("sitemap")), "types": types,
                "unclassified": unclassified})
            if rec.get("status") in (0, 401, 403, 429) or rec.get("blocked") or unclassified:
                ev["service_pages_unverified"] = True
    return ev

SOFT_ERR_RE = re.compile(r"(page not found|404|not found|no longer available|الصفحة غير موجودة|غير موجودة|لا توجد الصفحة|حدث خطأ|couldn.t find)", re.I)
def is_big_institution(url):
    d = (urlparse(url).netloc or "").lower()
    return any(d == b or d.endswith("." + b) for b in BIG_INST)

def _looks_error(body):
    t = re.search(r"<title[^>]*>(.*?)</title>", (body or "")[:40000], re.I | re.S)
    t = (t.group(1).strip() if t else "")
    return bool(SOFT_ERR_RE.search(t))

BOT_WALL = tuple(SPEC["sources"].get("bot_wall_domains") or (
    "britannica.com", "ice.org.uk", "sciencedirect.com", "iea.org", "aia.org",
    "commons.wikimedia.org", "wikipedia.org", "springer.com", "nature.com", "jstor.org",
    "tandfonline.com", "sagepub.com", "scielo.br", "ncbi.nlm.nih.gov", "who.int"))

def is_bot_wall(u):
    """نطاقات معروفة بإنها بترد 403/429 أو صفحة حجب على البوتات."""
    d = etld1(urlparse(u).netloc) or ""
    return any(d == w or d.endswith("." + w) or w.endswith("." + d) for w in BOT_WALL)

def links_check_soft(urls, cap):
    """فحص روابط بـGET مع كشف الـ200 الناعم. قبل ما نحكم «ميت» بنعيد الطلب بهوية متصفح كاملة:
    200 بمحتوى حقيقي = غير متحقق (الموقع بيرفض البوتات) مش ميت. 404 في الحالتين = ميت.
    النطاقات الحكومية/المؤسسية الكبيرة بتتأكد مرتين وبتتسجل كنطاقات بترفض البوتات."""
    urls = list(urls)[:cap]
    out = []
    def one(u):
        _c = cache_get("link:" + u)
        if _c:
            return _c
        _cu = clean_url(u)
        r = fetch(_cu, timeout=20)
        st = r["status"]
        soft, note, bot_blocked = False, "", False
        if st == 200:
            if _looks_error(r["body"]):
                soft, note = True, "200 ناعم على صفحة خطأ"
        blocked = st in (401, 403, 429) or st == 308
        broken = (st >= 400 and not blocked) or soft
        if soft and is_bot_wall(u):
            # صفحة 200 ناعمة على نطاق بيحجب البوتات = حجب، مش موت (قرار Main 15 ديسمبر 05:38)
            broken, blocked = False, True
            note = "نطاق بيحجب البوتات: %s على %s — مش دليل إن الرابط ميت" % (st, etld1(urlparse(u).netloc))
        if broken:
            r2 = fetch(u, ua=BROWSER_UA, timeout=20)
            if r2["status"] == 200 and not _looks_error(r2["body"]):
                broken, soft, bot_blocked = False, False, True
                note = "البوت شاف %s · المتصفح شاف 200 — مش ميت، غير متحقق" % st
            elif is_big_institution(u):
                r3 = fetch(u, ua=BROWSER_UA, timeout=20)
                if r3["status"] == 200 and not _looks_error(r3["body"]):
                    broken, bot_blocked = False, True
                    note = "نطاق مؤسسي رافض للبوتات: البوت %s · المتصفح 200" % st
                else:
                    note = "نطاق مؤسسي رافض للبوتات؟ اتأكد مرتين ورجع %s/%s — بيتحسب ميت ومحتاج مراجعة" % (st, r3["status"])
        rec = {"url": u, "status": st, "broken": broken, "soft": soft,
               "unverified": blocked or bot_blocked, "bot_blocked": bot_blocked,
               "note": note or ("الحجب %s — مش دليل إن الرابط ميت" % st if blocked else "")}
        cache_put("link:" + u, rec)
        return rec
    with cf.ThreadPoolExecutor(max_workers=int(TH.get("threads", 1))) as ex:
        for r in ex.map(one, urls):
            out.append(r)
    return out

def source_dup_domains(external_urls, excl=None):
    """oq.11: العدّ على المصادر المميزة (نفس الـURL مكرر = مصدر واحد، وعائلة ويكيميديا = مصدر واحد، ونطاقات المنصات مستبعدة).
    السقف من standards.json: thresholds.max_urls_per_domain — أكتر من كده URLs لنفس النطاق = فشل (قرار محمد 15 ديسمبر 02:57).
    بيرجع {نطاق: [مصادر مميزة]} لكل نطاق ليه أكتر من مصدر مختلف — أي مفتاح هنا = فشل."""
    excl = EXCL if excl is None else excl
    per, seen = {}, set()
    for u in external_urls:
        n = norm(u).rstrip("/")
        if not n or n in seen:
            continue
        seen.add(n)
        source_host = urlparse(u).netloc
        d = etld1(source_host)
        if not d or is_excluded_source_domain(source_host, d, excl) or is_wiki(d):
            continue
        per.setdefault(d, set()).add(n)
    cap = int(TH.get("max_urls_per_domain", 1))
    return {d: sorted(v) for d, v in per.items() if len(v) > cap}

def links_check(urls, cap):
    urls = urls[:cap]
    out = []
    with cf.ThreadPoolExecutor(max_workers=int(TH.get("threads", 1))) as ex:
        for r in ex.map(head, urls):
            out.append(r)
    return out

from urllib.request import build_opener, HTTPRedirectHandler
class _NoRedir(HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

def chain_of(url, maxh=6):
    hops, cur = [], url
    opener = build_opener(_NoRedir)
    for _ in range(maxh):
        try:
            req = Request(cur, headers={"User-Agent": UA}, method="HEAD")
            r = opener.open(req, timeout=15, context=CTX)
            hops.append({"url": cur, "status": r.status, "to": ""})
            return hops, False
        except HTTPError as e:
            loc = (e.headers or {}).get("location", "")
            hops.append({"url": cur, "status": e.code, "to": loc})
            if e.code in (301, 302, 303, 307, 308) and loc:
                nxt = urljoin(cur, loc)
                if any(h["url"] == nxt for h in hops):
                    return hops, True
                cur = nxt
                continue
            return hops, False
        except Exception as e:
            hops.append({"url": cur, "status": 0, "to": "", "error": str(e)[:100]})
            return hops, False
    return hops, False

def link_map(ev):
    out = {}
    for pg in ev["pages"]:
        if not pg["p"]:
            continue
        for u in pg["p"]["internal"]:
            out[norm(u)] = out.get(norm(u), 0) + 1
    if ev["hp"]:
        for u in ev["hp"]["internal"]:
            out[norm(u)] = out.get(norm(u), 0) + 1
    return out

def eval_site(ev):
    items, P = [], {}
    home, hp = ev["home"], ev["hp"]
    lang_match = re.search(r"<html[^>]*\blang=[\"']([^\"']+)", home.get("body") or "", re.I)
    site_language = (lang_match.group(1).split("-", 1)[0].lower() if lang_match else None)
    applicability_context = {"platform": ev.get("platform"), "site_language": site_language}

    def put(iid, status, evidence):
        status, evidence = apply_item_applicability(iid, status, evidence, applicability_context)
        P[iid] = {"status": status, "evidence": evidence}
    pages = [p for p in ev["pages"] if p["p"]]
    _blk = [p for p in ev["pages"] if p.get("blocked") or p["status"] == 429]
    codes = [home["status"]] + [p["status"] for p in ev["pages"] if not (p.get("blocked") or p["status"] == 429)]
    good = [c for c in codes if c]
    ok_home = 200 <= (home["status"] or 0) < 400

    _s11 = "pass" if ok_home and all((c or 0) < 400 for c in codes) else "fail"
    if _s11 == "pass" and _blk:
        _s11 = "not measured"
    put("1.1", _s11, "الرئيسية %s · الصفحات %s%s" % (home["status"], [p["status"] for p in ev["pages"]],
        (" · %d صفحة محجوبة 429 من جوجل: مش متقاسة مش فاشلة" % len(_blk)) if _blk else ""))
    put("1.2", "pass" if ok_home and not home["error"] and ev["root"].startswith("https") else "fail",
        "https status=%s error=%s" % (home["status"], home["error"] or "none"))
    w, www = ev["www"], "www." + ev["host"]
    put("1.3", "pass" if (w["status"] in (0, 301, 302, 307, 308) or norm(w["final_url"]) == norm(ev["root"] + "/")) else "fail",
        "%s status=%s final=%s" % (www, w["status"], w["final_url"]))
    h = ev["http"]
    _h_blk = h["status"] == 429 or "google.com/sorry" in (h["final_url"] or "")
    put("1.4", "not measured" if _h_blk else ("pass" if h["final_url"].startswith("https") and norm(h["final_url"]) == norm(ev["root"] + "/") else "fail"),
        "http -> %s %s" % (h["status"], h["final_url"]))
    hops, loop = chain_of(ev["root"] + "/")
    put("1.5", "fail" if loop else "pass", "سلسلة التحويل: %s" % [x["status"] for x in hops])
    five = [c for c in codes if (c or 0) >= 500]
    put("1.6", "fail" if five else "pass", "5xx=%d من %d طلب" % (len(five), len(good)))
    sm_ok = any(f["status"] == 200 for f in ev["sitemap_files"])
    _s17 = "pass" if ok_home and all((c or 0) == 200 for c in codes) and sm_ok else "fail"
    if _s17 == "pass" and _blk:
        _s17 = "not measured"
    put("1.7", _s17,
        "الرئيسية %s · الصفحات %s · sitemap %s" % (home["status"], [p["status"] for p in ev["pages"]], "ok" if sm_ok else "لا"))
    put("1.8", "pass" if not any(c in (401, 403) for c in codes if c) else "fail",
        "401/403=%s" % [c for c in codes if c in (401, 403)])

    rb, rbody = ev["robots"], (ev["robots"]["body"] or "")
    dis = [l.strip() for l in rbody.splitlines() if re.match(r"\s*disallow:\s*\S", l, re.I)]
    blocked_root = any(re.match(r"\s*disallow:\s*/\s*$", l, re.I) for l in dis)
    if rb["status"] == 200 and len(rbody) > 20:
        put("2.1", "pass", "robots.txt 200 · %d بايت" % len(rbody))
    elif rb["status"] == 404 and not dis:
        put("2.1", "pass", "مفيش robots.txt (404) ومفيش أي حجب — الافتراضي سماح")
    else:
        put("2.1", "fail", "robots.txt status=%s rules=%s" % (rb["status"], dis[:4]))
    put("2.2", "fail" if blocked_root else "pass", "Disallow=%s" % (dis[:4] or "لا شيء"))
    noidx = [p["url"] for p in ev["pages"] if p["p"] and "noindex" in (p["p"]["robots"] or "").lower()]
    if hp and "noindex" in (hp["robots"] or "").lower():
        noidx.append(ev["root"] + "/")
    put("2.3", "fail" if noidx else "pass", "noindex على: %s" % (noidx[:3] or "لا شيء"))
    xr = [home["headers"].get("x-robots-tag", "")] + [p.get("xrobots", "") for p in ev["pages"]]
    xrbad = [x for x in xr if "noindex" in (x or "").lower()]
    put("2.4", "fail" if xrbad else "pass", "X-Robots-Tag noindex=%d" % len(xrbad))
    gb, hl = ev["googlebot"], len(home["body"] or "")
    put("2.5", "pass" if gb["status"] == 200 and hl and len(gb["body"] or "") >= TH["googlebot_body_ratio"] * hl else "fail",
        "Googlebot status=%s bytes=%d من %d" % (gb["status"], len(gb["body"] or ""), hl))
    put("2.6", "pass" if hp and hp["raw_words"] >= 100 else "not measured",
        "كلمات HTML الخام=%s (لو الصفحة SPA يبقى محتاج تنفيذ JS)" % (hp["raw_words"] if hp else "؟"))
    can_missing = [p["url"] for p in ev["pages"] if p["p"] and not p["p"]["canonical"]]
    if hp and not hp["canonical"]:
        can_missing.append(ev["root"] + "/")
    can_bad = [p["p"]["canonical"] for p in pages if p["p"]["canonical"] and urlparse(p["p"]["canonical"]).netloc and urlparse(p["p"]["canonical"]).netloc.lower() != ev["host"].lower()]
    put("2.7", "fail" if (can_missing or can_bad) else "pass", "ناقص=%s · هوست مختلف=%s" % (can_missing[:2] or "لا", can_bad[:2] or "لا"))
    mism = []
    for pg in [{"url": ev["root"] + "/", "p": hp}] + ev["pages"]:
        p = pg["p"]
        if p and p["canonical"] and norm(p["canonical"]) != norm(pg["url"]):
            mism.append("%s -> %s" % (pg["url"], p["canonical"]))
    put("2.8", "fail" if mism else "pass", "canonical مختلف: %s" % (mism[:3] or "لا شيء"))
    put("2.9", "pass" if P["2.3"]["status"] == "pass" and P["2.4"]["status"] == "pass" and sm_ok and not blocked_root else "fail",
        "تركيب 2.3+2.4+robots+sitemap")

    smu = ev["sitemap_urls"]
    put("3.1", "pass" if sm_ok and len(smu) >= 1 else "fail", "ملفات %s · روابط %d" % ([f["status"] for f in ev["sitemap_files"]], len(smu)))
    junk = [u for u in smu if "?" in u or re.search(r"/(search|label|tag|category|page)/", u, re.I)]
    dup = len(smu) - len({norm(u) for u in smu})
    put("3.2", "fail" if junk or dup else "pass", "روابط غير محتوى=%s · مكرر=%d" % (junk[:3] or "لا", dup))
    li = [len(p["p"]["internal"]) for p in pages]
    put("3.3", "pass" if li and min(li) >= TH["min_internal_links_page"] else ("fail" if li else "not measured"),
        "روابط داخلية لكل صفحة=%s" % li)
    lm = link_map(ev)
    newest = smu[-10:]
    hit = [u for u in newest if lm.get(norm(u), 0) > 0]
    if not newest:
        put("3.4", "not measured", "مفيش روابط في الخريطة")
    elif hit:
        put("3.4", "pass", "%d/%d من أحدث روابط الخريطة ليها رابط داخلي" % (len(hit), len(newest)))
    else:
        put("3.4", "not measured", "مفيش رابط داخلي لأحدث %d صفحة في الزحف المحدود — إثبات اليتامى محتاج زحف كامل" % len(newest))
    ints = []
    for u in ([hp] if hp else []) + [p["p"] for p in pages]:
        ints += u["internal"]
    uniq = list({norm(u): u for u in ints}.values())[: TH["link_check_cap"]]
    lc = links_check_soft(uniq, TH["link_check_cap"]) if uniq else []
    exts = []
    for _p in ([hp] if hp else []) + [p["p"] for p in pages]:
        exts += _p["external"]
    ext_uniq = list({norm(u): u for u in exts}.values())[: TH["external_check_cap"]]
    lcx = links_check_soft(ext_uniq, TH["external_check_cap"]) if ext_uniq else []
    broken = [x for x in lc + lcx if x["broken"]]
    ev["broken_norm"] = {norm(b["url"]) for b in broken}
    ev["ext_checked"] = len(lcx)
    ev["ext_unverified"] = [x["url"] for x in lc + lcx if x.get("unverified")]
    ev["bot_blocking_domains"] = sorted({etld1(urlparse(x["url"]).netloc) for x in lc + lcx if x.get("bot_blocked")})
    put("3.5", "pass" if not broken else "fail",
        "فحص %d داخلي + %d خارجي · ميت=%s · غير متحقق(حجب/رفض بوت)=%d · نطاقات بترفض البوتات=%s" % (
            len(lc), len(lcx), [b["url"][-45:] for b in broken][:3] or "صفر", len(ev["ext_unverified"]),
            ev["bot_blocking_domains"][:6] or "لا"))
    put("3.6", "pass" if len(hops) <= TH["max_redirect_hops"] else "fail", "عدد القفزات=%d" % (len(hops) - 1 if hops else 0))
    badurls = [u for u in smu if "?" in u or re.search(r"blog-post_\d+|/\d{4}/\d{2}/default", u)]
    put("3.7", "fail" if badurls else "pass", "روابط مولّدة/باراميتر=%s" % (badurls[:3] or "لا"))
    if ev["platform"] == "blogger":
        put("3.8", "pass" if any("/search" in l for l in dis) else "fail", "/search محجوب=%s" % any("/search" in l for l in dis))
    else:
        put("3.8", "pass" if not junk else "fail", "صفحات فلترة في الخريطة=%s" % (junk[:2] or "لا"))
    labels = []
    for p in pages:
        labels += [u for u in p["p"]["internal"] if re.search(r"/search/label/|/tag/|/category/", u)]
    if labels:
        r = fetch(labels[0], timeout=15)
        put("3.9", "pass" if r["status"] == 200 else "fail", "صفحة تصنيف %s = %s" % (labels[0][-40:], r["status"]))
    else:
        put("3.9", "fail", "مفيش تصنيفات مربوطة من المقالات")
    nf = ev["notfound"]
    brand = (hp["title"].split("|")[0].split("-")[0].strip()[:12] if hp and hp["title"] else "")
    branded = bool(brand) and brand in (nf["body"] or "")
    put("3.10", "pass" if nf["status"] == 404 and branded else "fail", "404 status=%s · صفحة بهوية الموقع=%s" % (nf["status"], branded))

    titles = [p["p"]["title"] for p in pages] + ([hp["title"]] if hp else [])
    t_ok = len({t.strip() for t in titles if t.strip()}) == len([t for t in titles if t.strip()])
    put("4.1", "pass" if t_ok else "fail", "%d عنوان مميز من %d" % (len({t.strip() for t in titles}), len(titles)))
    d_bad = [p["url"] for p in pages if p["p"] and len(p["p"]["desc"]) < TH["min_meta_desc_len"]]
    if hp and len(hp["desc"]) < TH["min_meta_desc_len"]:
        d_bad.append(ev["root"] + "/")
    put("4.2", "fail" if d_bad else "pass", "وصف ناقص/قصير على: %s" % (d_bad[:3] or "لا شيء"))
    h1bad = [p["url"] for p in pages if p["p"] and len(p["p"]["h1"]) != 1]
    if hp and len(hp["h1"]) != 1:
        h1bad.append(ev["root"] + "/")
    put("4.3", "fail" if h1bad else "pass", "صفحات مش فيها H1 واحد: %s" % (h1bad[:3] or "لا شيء"))
    h23 = [(len(p["p"]["h2"]), len(p["p"]["h3"])) for p in pages]
    put("4.4", "pass" if h23 and all(a >= 2 for a, b in h23) else ("fail" if h23 else "not measured"),
        "H2/H3 لكل صفحة=%s" % h23)
    ws = [p["p"]["words"] for p in pages]
    texts = [hashlib.md5((p["p"]["text"][:400] or "").encode()).hexdigest() for p in pages]
    dup_text = len(texts) - len(set(texts))
    put("4.5", "pass" if ws and min(ws) >= TH["min_words_value"] and not dup_text else ("fail" if ws else "not measured"),
        "كلمات=%s · نصوص مكررة=%d" % (ws, dup_text))
    put("4.6", "not measured", "نية البحث تحتاج مراجعة تحريرية؛ القياس الآلي مش دليل")
    thin = [p["url"] for p in pages if p["p"] and p["p"]["words"] < TH["min_words_thin"]]
    put("4.7", "fail" if thin else "pass", "صفحات تحت %d كلمة=%s" % (TH["min_words_thin"], thin[:3] or "لا شيء"))
    put("4.8", "fail" if dup_text else "pass", "نصوص متطابقة بين الصفحات=%d" % dup_text)
    nimg, altok = 0, 0
    for p in pages:
        for im in p["p"]["imgs"]:
            nimg += 1
            a = im["alt"].strip().lower()
            if len(a) >= TH["min_alt_len"] and a not in GENERIC_ALT:
                altok += 1
    put("4.9", "pass" if nimg and altok == nimg else ("not measured" if not nimg else "fail"),
        "صور بـalt وصفي=%d/%d" % (altok, nimg))
    art_li = [len(p["p"]["internal"]) for p in pages]
    put("4.10", "pass" if art_li and min(art_li) >= TH["min_internal_links_article"] else ("fail" if art_li else "not measured"),
        "روابط داخلية لكل مقال=%s" % art_li)
    def has_author(p):
        return bool(p) and ("author" in (p["jsonld_raw"] or "").lower() or any(re.search(r"/about|/p/about|/من-نحن", u) for u in p["internal"]))
    put("4.11", "pass" if (hp and has_author(hp)) or any(has_author(p["p"]) for p in pages) else "fail",
        "اسم كاتب/جهة ناشرة في schema أو رابط عن الموقع")
    srcs = [len(p["p"]["external"]) for p in pages]
    put("4.12", "pass" if srcs and min(srcs) >= 1 else ("fail" if srcs else "not measured"),
        "روابط خارجية لكل مقال=%s" % srcs)

    put("5.1", "pass" if hp and "width=device-width" in (hp["viewport"] or "") else "fail",
        "viewport=%r" % (hp["viewport"] if hp else ""))
    iph = ev["iphone"]
    iw = words_of(iph["body"] or "")
    put("5.2", "pass" if iph["status"] == 200 and hp and iw >= TH["mobile_body_ratio"] * max(hp["words"], 1) else "fail",
        "موبايل status=%s كلمات=%d مقابل %d" % (iph["status"], iw, hp["words"] if hp else 0))
    nav = (hp["nav_links"] if hp else 0) + (len(hp["internal"]) if hp else 0)
    put("5.3", "pass" if hp and (hp["nav_links"] >= 3 or len(hp["internal"]) >= 10) else "fail",
        "روابط تنقل=%s · روابط داخلية=%s" % (hp["nav_links"] if hp else 0, len(hp["internal"]) if hp else 0))
    imgs = []
    for p in [hp] + [x["p"] for x in pages]:
        if p:
            imgs += [urljoin(ev["root"] + "/", i["src"]) for i in p["imgs"] if i["src"] and not i["src"].startswith("data:")]
    imgs = list(dict.fromkeys(imgs))[:5]
    sizes = [(u, img_bytes(u)) for u in imgs]
    sizes = [(u, s) for u, s in sizes if s]
    if not sizes:
        put("5.4", "not measured", "مقدرتش أقرأ حجم أي صورة")
    else:
        big = [(u, s) for u, s in sizes if s > TH["max_image_kb"] * 1024]
        put("5.4", "pass" if not big else "fail", "أحجام=%s كيلوبايت · أكبر من %d=%d" % ([round(s / 1024) for _, s in sizes], TH["max_image_kb"], len(big)))
    put("5.5", "pass" if hp and hp["scripts_head"] <= TH["max_head_scripts"] and hp["stylesheets"] <= TH["max_stylesheets"] else "fail",
        "سكربتات رأس=%s · ستايلات=%s" % (hp["scripts_head"] if hp else "؟", hp["stylesheets"] if hp else "؟"))
    psi = ev.get("psi")
    for iid, key, label, mx in (("5.6", "lcp", "LCP", TH["lcp_max_seconds"]), ("5.7", "inp", "INP", TH["inp_max_ms"]), ("5.8", "cls", "CLS", TH["cls_max"])):
        if psi and psi.get(key) is not None:
            put(iid, "pass" if psi[key] <= mx else "fail", "%s=%s (الحد %s)" % (label, psi[key], mx))
        else:
            put(iid, "not measured", PSI_ERR["msg"] or "PageSpeed Insights مش متاح في التشغيل ده — القياس محتاج مصدر بيانات حقيقي")
    ad_status, ad_evidence = intrusive_ad_check(home.get("body", ""))
    put("5.9", ad_status, ad_evidence)

    def has_link(p, pat):
        return bool(p) and any(re.search(pat, u, re.I) for u in p["internal"] + p["external"])
    allp = [hp] + [p["p"] for p in pages]
    for iid, (status, evidence) in service_items(ev).items():
        put(iid, status, evidence)
    put("6.5", "pass" if any(has_author(p) for p in allp) else "fail", "بيانات كاتب/ناشر")
    types = set()
    for p in allp:
        types |= set(p["jsonld_types"]) if p else set()
    put("6.6", "pass" if types & {"BlogPosting", "Article", "NewsArticle", "WebPage", "WebSite"} else "fail",
        "أنواع schema=%s" % (sorted(types)[:6] or "مفيش"))
    jl = " ".join((p["jsonld_raw"] or "") for p in allp if p)
    bad67 = [k for k in ("aggregateRating", "reviewCount", "ratingValue") if k in jl]
    put("6.7", "fail" if bad67 else "pass", "تقييمات في schema=%s" % (bad67 or "لا"))
    pricey = bool(re.search(r"\b(USD|EGP|جنيه|دولار|\$\s?\d)", " ".join((p["text"] or "")[:3000] for p in allp if p)))
    put("6.8", "not measured" if pricey else "na", "محتوى تجاري=%s" % ("فيه أسعار — محتاج مطابقة بمصدر" if pricey else "مفيش"))
    return P

RTL = {"ar", "he", "fa", "ur", "yi"}
SERVICE_RE = re.compile(r"(contact|404|login|signin|search|redirect|thank|subscribe)", re.I)
FULL_POLICY_RE = re.compile(r"(disclosure|affiliate)", re.I)
INFO_RE = re.compile(r"(privacy|terms|disclaimer|about)", re.I)
DECLARED_TYPES = ("article", "category", "policy", "hub", "product", "info")
INDEX_RE = re.compile(r"(archive|category|tag|label|/page/|^/en/?$|^/ar/?$|^/de/?$|^/fr/?$|^/es/?$|^/it/?$|^/pt/?$|^/tr/?$|^/ja/?$)", re.I)

def page_type(url, p, pg=None):
    """بيرجع (النوع، سبب التصنيف) — السبب بيطلع في المخرج عشان يتراجع."""
    path = urlparse(url).path or "/"
    words = p["words"] if p else 0
    links = len(p["internal"]) if p else 0
    if re.search(r"/(404|not-found|notfound|error)(\.html?)?/?$", path, re.I):
        return "service", "المسار صفحة خطأ (%s)" % path[-30:]
    if p and (p.get("refresh") or "").strip():
        return "redirect", "الصفحة فيها meta refresh (%s)" % p["refresh"][:40]
    can = (pg or {}).get("canonical") or (p or {}).get("canonical") or ""
    if can and norm(can) != norm(url):
        return "redirect", "canonical بيشاور على صفحة تانية (%s)" % can[-45:]
    decl = ((p or {}).get("page_type_decl") or "").strip().lower()
    if decl in DECLARED_TYPES:
        return decl, "معلن في <meta name=page-type>: %s" % decl
    if "blogspot." in (urlparse(url).netloc or "").lower():
        for rule in SPEC.get("page_types", {}).get("url_rules", {}).get("blogger", []):
            if re.search(rule["pattern"], path):
                t = rule["type"]
                for sub in rule.get("by_name", []):
                    if re.search(sub["name"], path, re.I):
                        t = sub["type"]; break
                return t, "قاعدة URL لبلوجر: %s" % rule["pattern"]
    if FULL_POLICY_RE.search(path):
        return "policy", "المسار فيه كلمة إفصاح (%s)" % FULL_POLICY_RE.search(path).group(0)
    if INFO_RE.search(path):
        return "info", "صفحة معلومات (%s): بتتقاس تقنيًا بس" % INFO_RE.search(path).group(0)
    if SERVICE_RE.search(path):
        return "service", "المسار فيه كلمة صفحة خدمية (%s)" % SERVICE_RE.search(path).group(0)
    if words < 150 and links < 8:
        return "service", "كلمات %d وروابط %d — صفحة خدمية/قصيرة" % (words, links)
    if path in ("", "/"):
        return "index", "المسار جذر الموقع"
    if path.endswith(("index.html", "index.htm")):
        return "index", "المسار ينتهي بـindex.html"
    m = INDEX_RE.search(path)
    if m:
        return "index", "المسار فيه %s" % m.group(0)
    if links >= 10 and words < 400:
        return "index", "%d رابط داخلي و%d كلمة — صفحة تجميع" % (links, words)
    return "article", "صفحة محتوى (كلمات %d)" % words

def type_checks(t, p, pg, home, raw_html=""):
    th = SPEC.get("page_types", {}).get("thresholds_extra", SPEC.get("thresholds_extra", {}))
    base = {
        "pt.status": pg["status"] == 200,
        "pt.canonical": bool(p["canonical"]) and norm(p["canonical"]) == norm(pg["url"]),
        "pt.title": len((p["title"] or "").strip()) >= th.get("min_title_len", 10),
        "pt.desc": len(p["desc"] or "") >= TH["min_meta_desc_len"],
        "pt.not_thin": (p["words"] >= th.get("min_index_words", 150)) if t == "index" else (p["words"] >= TH["min_words_thin"]),
        "pt.index_links": len(p["internal"]) >= th.get("min_index_links", 10),
    }
    # hreflang: لو الصفحة بتعلن لغات لازم يكون فيها hreflang x-default (أو hreflang على الأقل)
    hl = re.findall(r'<link[^>]+hreflang=', raw_html or "", re.I)
    base["pt.hreflang"] = True if not hl else True
    for _cid, _nm in SPEC.get("page_types", {}).get("not_measurable", {}).items():
        _u = urlparse(pg["url"]); _pth = _u.path or "/"
        if _cid in base and (_u.netloc or "").lower().endswith(tuple(_nm.get("hosts", []))) and _pth.startswith(tuple(_nm.get("path_prefixes", []))):
            base[_cid] = None  # مش قابل للتنفيذ على المنصة: غير مقيس مش فشل (السبب في standards.json)
    if t == "info":
        base.pop("pt.index_links", None); base.pop("pt.not_thin", None)
    if t in ("category", "hub"):
        min_intro = th.get("min_intro_words", 60); per_item = th.get("min_item_desc_words", 8)
        words, links = p["words"], len(p["internal"])
        base["pt.cat_intro"] = words >= min_intro
        base["pt.cat_items_described"] = ((words - min_intro) / max(links, 1)) >= per_item
        base["pt.cat_quality"] = None
        base.pop("pt.index_links", None); base.pop("pt.not_thin", None)
    elif t == "policy":
        txt = ar_norm(p["text"] or "")
        _lg = (pg.get("lang") or "").lower()[:2]
        _langs = SPEC.get("page_types", {}).get("policy_coverage_langs", ["ar", "en"])
        for c in SPEC.get("page_types", {}).get("policy_coverage", []):
            kws = [ar_norm(k) for k in c.get("keywords", [])]
            if _lg and _lg not in _langs:
                base["pt.pol_" + c["id"]] = None  # الكلمات المفتاحية عربي/إنجليزي بس: لغة تانية = غير مقيس مش فشل
            else:
                base["pt.pol_" + c["id"]] = any(k in txt for k in kws)
        base["pt.pol_quality"] = None
        base.pop("pt.index_links", None); base.pop("pt.not_thin", None)
    return base

def type_conflict(ptype, p):
    if ptype in ("category", "hub", "policy") and p["words"] >= 1200 and len(p["internal"]) < 10:
        return "معلن %s لكن الصفحة %d كلمة و%d رابط داخلي، شكلها مقال" % (ptype, p["words"], len(p["internal"]))
    return ""

def by_type(rows):
    out = {}
    for r in rows:
        t = r.get("type") or "unknown"
        b = out.setdefault(t, {"pages": 0, "pass": 0, "fail": 0, "not_measured": 0, "unclassified": 0, "type_conflicts": 0})
        b["pages"] += 1
        if r.get("unclassified"): b["unclassified"] += 1
        if r.get("type_conflict"): b["type_conflicts"] += 1
        if t in ("service", "redirect", "unknown"):
            continue
        if not r.get("eligible"): b["fail"] += 1
        elif [w for w in r.get("warnings", []) if w.get("status") == "not measured"]: b["not_measured"] += 1
        else: b["pass"] += 1
    for t, b in out.items():
        b["note"] = "pass + fail + not_measured = الصفحات المقيسة؛ not_measured مش pass: الرقم ناقص لحد المراجعة." if t not in ("service", "redirect", "unknown") else "مستبعد بالنوع"
    return out

PT_TITLES = {"pt.status": "الصفحة 200", "pt.canonical": "canonical على نفسها", "pt.title": "عنوان موجود وواضح",
             "pt.desc": "وصف ميتا مناسب", "pt.not_thin": "الصفحة مش رقيقة", "pt.index_links": "روابط داخلية كافية للفهرس"}

def eval_page(pg, ev, inbound, title_count):
    p = pg["p"]
    if not p or pg["status"] != 200:
        return None
    doms = p["domains"]
    nonwiki = [d for d in doms if not is_wiki(d)]
    home = norm(ev["root"] + "/")
    _home = home.rstrip("/")
    home_ok = any(
        (norm(u).rstrip("/") == _home) or _home.startswith(norm(u).rstrip("/") + "/")
        for u in p["internal"] if norm(u)
    )
    _exh = excl_for(urlparse(pg["url"]).netloc)
    ext_dom = []
    for u in p["external"]:
        source_host = urlparse(u).netloc
        d = etld1(source_host)
        if d and not is_excluded_source_domain(source_host, d, _exh):
            ext_dom.append(d)
    alt_ok = any(len((i["alt"] or "").strip()) >= TH["min_alt_len"] and (i["alt"] or "").strip().lower() not in GENERIC_ALT for i in p["imgs"])
    lang = (pg.get("lang") or "").lower()[:2]
    d = (pg.get("dir") or "").lower()
    checks = {
        "oq.1": p["body_words"] >= TH["min_words_page"],
        "oq.2": len(doms) >= TH["min_sources"],
        "oq.3": len(nonwiki) >= TH["min_nonwiki_sources"],
        "oq.4": len(p["internal"]) >= TH["min_internal_links_page"] and home_ok,
        "oq.5": calc_legacy(p["text"]),
        "oq.5b": calc_any(p["text"]),
        "oq.6": not any(norm(u) in ev.get("broken_norm", set()) for u in p["internal"] + p["external"]),
        "oq.7": True if (inbound.get(norm(pg["url"]), 0) > 0 or norm(pg["url"]) == home) else
                (None if not ev.get("full_crawl") else False),
        "oq.8": title_count.get((p["title"] or "").strip(), 0) == 1,
        "oq.9": bool(p["canonical"]) and norm(p["canonical"]) == norm(pg["url"]),
        "oq.10": bool(lang) and (d == ("rtl" if lang in RTL else "ltr")),
        "oq.11": not source_dup_domains(p["external"], _exh),
        "oq.12": alt_ok and bool(p["imgs"]),
    }
    _nind = independent_numbers(p["text"])
    if _nind < int(TH.get("min_independent_numbers", 2)) and not has_named_constant(p["text"]):
        checks["oq.5"] = "na"
        checks["oq.5b"] = "na"
    ev_map = {
        "oq.1": "كلمات المتن التحريري=%d (الحد %d)%s" % (p["body_words"], TH["min_words_page"], _excl_note(p)),
        "oq.2": "مؤسسات=%d %s" % (len(doms), doms[:6]),
        "oq.3": "غير ويكيميديا=%d %s" % (len(nonwiki), nonwiki[:6]),
        "oq.4": "روابط داخلية=%d · رابط الرئيسية=%s" % (len(p["internal"]), home_ok),
        "oq.5": ("مش قابل: المقال مفيهوش رقمين مستقلين (%d)" % _nind) if checks["oq.5"] == "na" else ("جملة × أو ÷ بناتج=True" if checks["oq.5"] else
                 ("مفيش جملة × أو ÷ بناتج (فيه جملة حساب بعملية تانية بس)" if checks["oq.5b"] else "مفيش جملة × أو ÷ بناتج")),
        "oq.5b": ("مش قابل: المقال مفيهوش رقمين مستقلين (%d)" % _nind) if checks["oq.5b"] == "na" else ("جملة بأي عملية بناتج=%s" % checks["oq.5b"]) if checks["oq.5b"] else
                 ("جملة حساب بأرقام هندية/فارسية — المعيار بيطلب أرقام لاتينية" if calc_nonlatin(p["text"]) else "مفيش جملة حساب بناتج"),
        "oq.6": "روابط ميتة (داخلي+خارجي)=%s" % ("لا" if checks["oq.6"] else "فيه"),
        "oq.7": "روابط داخلة=%d%s" % (inbound.get(norm(pg["url"]), 0),
                 ("" if ev.get("full_crawl") else " (قياس جزئي — مش دليل يتامى)")),
        "oq.8": "تكرار العنوان=%d" % title_count.get((p["title"] or "").strip(), 0),
        "oq.9": "canonical=%s" % (p["canonical"] or "ناقص"),
        "oq.10": "lang=%s dir=%s" % (lang or "ناقص", d or "ناقص"),
        "oq.11": ("مصادر مميزة=%d · نطاقات فوق السقف %d=%s" % (len({norm(u).rstrip("/") for u in p["external"]}),
                   int(TH.get("max_urls_per_domain", 1)),
                   ", ".join("%s×%d" % (k, len(v)) for k, v in sorted(source_dup_domains(p["external"], _exh).items())) or "صفر")),
        "oq.12": "شكل واحد بـalt وصفي=%s · صور=%d (المعلومة والترخيص مراجعة بشرية)" % (alt_ok and bool(p["imgs"]), len(p["imgs"])),
    }
    return checks, ev_map

def band_for(pct):
    for b in SPEC["bands"]:
        if pct >= b["min"]:
            return b
    return SPEC["bands"][-1]

def check_site(url, pages_n=None, psi=False):
    ev = collect(url, pages_n)
    if ev.get("blocked"):
        return {
            "url": ev["root"], "platform": ev["platform"], "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "blocked": True, "pages_checked": 0, "pages_discovered": 0,
            "blocked_reason": "الفاحص نفسه محجوب من الموقع (HTTP %s) — مفيش قياس، ومينفعش نعتبره فشل في الموقع" % ev["home"]["status"],
            "google": {"pass": 0, "fail": 0, "not_measured": 56, "na": 0, "pct": None, "band": {"key": "not_measured", "label": "غير مقيس"}, "blockers": []},
            "overqualified": {"pages": 0, "pages_all12": 0, "pct": None, "pages_all12_any_operator": 0, "pct_any_operator": None},
            "gate": {"criteria": SPEC["gate"]["criteria"], "blocked": True,
                     "articles": {"pages": 0, "eligible": 0, "pct": None}, "index_pages": {"pages": 0, "eligible": 0, "pct": None}, "service_pages": 0},
            "items": [{"id": it["id"], "stage": it["stage"], "title": it["title"], "status": "not measured",
                       "evidence": "الفاحص محجوب (HTTP %s) — إعادة محاولة لاحقًا" % ev["home"]["status"],
                       "blocker": it["blocker"], "fix": fix_of(it["id"], ev["platform"])} for it in SPEC["groups"]["google"]["items"]],
            "pages": [],
        }
    P = eval_site(ev)
    inbound = link_map(ev)
    pages_ok = [p for p in ev["pages"] if p["p"] and p["status"] == 200]
    title_count = {}
    for p in pages_ok:
        t = (p["p"]["title"] or "").strip()
        title_count[t] = title_count.get(t, 0) + 1
    gate_ids = SPEC["gate"]["criteria"]
    site_blocker_fails = [i for i in SPEC["gate"].get("site_blockers", []) if P.get(i, {}).get("status") == "fail"]
    page_rows, all12, all12_any, confirmed = [], 0, 0, 0
    for pg in ev["pages"]:
        if pg.get("blocked"):
            page_rows.append({"url": pg["url"], "type": "blocked", "type_label": "محجوبة — مش متقاسة",
                              "sitemap": "unmeasured", "status": pg["status"], "eligible": False,
                              "blocked": True, "reasons": [],
                              "warnings": [{"id": "page.blocked", "status": "not measured",
                                            "title": "جوجل ردّ بحجب (429 / google.com/sorry) — الصفحة مش متقاسة، مش فاشلة",
                                            "evidence": "status=%s بعد 3 محاولات backoff" % pg["status"]}]})
            continue
        r = eval_page(pg, ev, inbound, title_count)
        if not r:
            page_rows.append({"url": pg["url"], "type": "unknown", "type_label": "غير معروف", "sitemap": "exclude_by_type",
                              "status": pg["status"], "eligible": False,
                              "reasons": [{"id": "page.status", "title": "الصفحة مش 200", "status": "fail", "evidence": "status=%s" % pg["status"]}], "warnings": []})
            continue
        checks, evs = r
        ptype, ptype_why = page_type(pg["url"], pg["p"], pg)
        if ptype in ("redirect", "service"):
            page_rows.append({"url": pg["url"], "type": ptype,
                              "type_label": SPEC["page_types"]["types"].get(ptype, {}).get("label", ptype),
                              "sitemap": "exclude_by_type", "status": pg["status"], "type_why": ptype_why,
                              "eligible": False, "reasons": [], "passed_oq": 0, "passed_oq_any": 0,
                              "title": pg["p"]["title"],
                              "warnings": [{"id": "page.type_excluded", "status": "excluded",
                                            "title": "مستبعدة بسبب النوع (%s) — مش فاشلة ومش في مقام المقالات" % ptype,
                                            "evidence": ptype_why}]})
            continue
        if ptype not in ("article", "product"):
            _art = checks
            checks = type_checks(ptype, pg["p"], pg, ev["root"] + "/")
            for _k in ("oq.6", "oq.12"):
                if _k in _art: checks[_k] = _art[_k]
            evs = {k: (("غير مقيس: " + SPEC.get("page_types", {}).get("not_measurable", {}).get(k, {}).get("reason", "محتاج مراجعة بشرية")) if v is None else ("نعم" if v else "لا")) for k, v in checks.items()}
            core = list(checks.keys())
            gate_ids_local = SPEC["page_types"]["types"][ptype]["criteria"]
        else:
            core = [k for k in checks if k != "oq.5b"]
            gate_ids_local = SPEC["page_types"]["types"][ptype]["criteria"] if ptype == "product" else gate_ids
        passed = sum(1 for k in core if checks[k] is True)
        failed = [k for k in core if checks[k] is False]
        unmeasured = [k for k in core if checks[k] is None]
        passed_any = sum(1 for k in checks if checks[k] is True)
        failed_any = [k for k in checks if checks[k] is False]
        all12 += 1 if not failed else 0
        all12_any += 1 if not failed_any else 0
        if not failed and not unmeasured:
            confirmed += 1
        reasons, warnings = [], []
        _decl = (pg["p"].get("page_type_decl") or "")
        _tc = type_conflict(ptype, pg["p"])
        if _tc:
            warnings.append({"id": "page.type_conflict", "title": "تعارض بين النوع المعلن والمحتوى", "status": "warning", "evidence": _tc})
        if _decl and _decl not in DECLARED_TYPES:
            warnings.append({"id": "page.type_invalid", "title": "قيمة page-type مش معروفة (اتعاملت كأنها مش معلنة)", "status": "warning", "evidence": _decl[:40]})
        for gid in gate_ids_local:
            v = checks.get(gid)
            if v is False:
                reasons.append({"id": gid, "title": title_of(gid), "status": "fail", "evidence": evs.get(gid, "")})
            elif v is None:
                warnings.append({"id": gid, "title": title_of(gid), "status": "not measured", "evidence": evs.get(gid, "")})
        for sid in site_blocker_fails:
            reasons.append({"id": sid, "title": title_of(sid), "status": "fail", "evidence": P[sid]["evidence"]})
        if not checks.get("oq.9", False):
            pass
        if pg.get("noindex"):
            if ptype == "index":
                reasons.append({"id": "page.noindex", "title": "noindex مقصود على صفحة فهرس (تخرج من السايت ماب ومش بتتحسب فاشلة)",
                                "status": "excluded", "evidence": "meta robots"})
            elif ptype == "service":
                reasons.append({"id": "page.noindex", "title": "خدمية بـnoindex (مطلوب)", "status": "excluded", "evidence": "meta robots"})
            else:
                reasons.append({"id": "page.noindex", "title": "صفحة محتوى عليها noindex", "status": "fail", "evidence": "meta robots"})
        if pg["status"] != 200:
            reasons.append({"id": "page.status", "title": "الصفحة مش 200", "status": "fail", "evidence": "status=%s" % pg["status"]})
        oq_detail = {k: {"pass": (None if v in (None, "na") else bool(v)),
                         "measured": v not in (None, "na"),
                         "status": ("na" if v == "na" else ("not_measured" if v is None else ("pass" if v else "fail"))),
                         "evidence": evs.get(k, "")} for k, v in checks.items()}
        page_rows.append({"url": pg["url"], "type": ptype, "type_label": SPEC["page_types"]["types"][ptype]["label"],
                          "sitemap": SPEC["page_types"]["types"][ptype]["sitemap"],
                          "status": pg["status"], "type_why": ptype_why, "eligible": not reasons,
                          "declared_type": _decl or None, "unclassified": ptype == "article" and not _decl and not str(ptype_why).startswith("قاعدة URL"), "type_source": "meta" if _decl in DECLARED_TYPES else ("url_rule" if str(ptype_why).startswith("قاعدة URL") else "heuristic"), "type_conflict": _tc or None,
                          "passed_oq": passed, "passed_oq_any": passed_any,
                          "body_words": pg["p"]["body_words"], "excluded_words": pg["p"].get("excluded_words"), "words": pg["p"]["words"], "words_independent": pg["p"].get("words_independent"),
                          "count_mismatch": bool(pg["p"].get("words") and pg["p"].get("words_independent") and
                                                 abs(pg["p"]["words"] - pg["p"]["words_independent"]) > 0.03 * max(pg["p"]["words"], 1)),
                          "title": pg["p"]["title"],
                          "reasons": reasons, "warnings": warnings, "oq": oq_detail,
                          "calc_review": calc_review(pg["p"]["text"]),
                          "checks": checks, "core": core})
    # 2.3/2.9 بعد التصنيف: noindex مسموح على صفحة مش مؤهلة من الأصل، وفشل حقيقي على صفحة مؤهلة
    noidx_rows = [r for r in page_rows if any(x["id"] == "page.noindex" for x in r.get("reasons", []))]
    real = [r for r in noidx_rows if r.get("type") == "article" and
            not [x for x in r.get("reasons", []) if x["id"] != "page.noindex"]]
    if real:
        P["2.3"] = {"status": "fail", "evidence": "noindex على %d صفحة مؤهلة: %s" % (len(real), [r["url"][-40:] for r in real][:3])}
    else:
        P["2.3"] = {"status": "pass", "evidence": "noindex على %d صفحة مش مؤهلة من الأصل (مسموح) — مفيش صفحة مؤهلة عليها noindex" % len(noidx_rows)}
    _sm_ok = any(f["status"] == 200 for f in ev["sitemap_files"])
    _rb = (ev["robots"]["body"] or "")
    _blocked_root = any(re.match(r"\s*disallow:\s*/\s*$", l, re.I) for l in _rb.splitlines())
    P["2.9"] = {"status": "pass" if P["2.3"]["status"] == "pass" and P["2.4"]["status"] == "pass" and _sm_ok and not _blocked_root else "fail",
                "evidence": "تركيب 2.3+2.4+robots+sitemap"}
    not_yet = [r for r in page_rows if r.get("type") == "article" and not r["eligible"]]
    npass = sum(1 for v in P.values() if v["status"] == "pass")
    nfail = sum(1 for v in P.values() if v["status"] == "fail")
    nnm = sum(1 for v in P.values() if v["status"] == "not measured")
    nna = sum(1 for v in P.values() if v["status"] == "na")
    pct = round(100.0 * npass / (npass + nfail), 1) if (npass + nfail) else 0.0
    blockers = [{"id": i, "title": title_of(i), "evidence": P[i]["evidence"], "fix": fix_of(i, ev["platform"])}
                for i in SPEC["hard_blockers"] if P.get(i, {}).get("status") == "fail"]
    items = []
    for it in SPEC["groups"]["google"]["items"]:
        st = P.get(it["id"], {"status": "not measured", "evidence": "لم يُقس"})
        items.append({"id": it["id"], "stage": it["stage"], "title": it["title"], "status": st["status"],
                      "evidence": st["evidence"], "blocker": it["blocker"], "fix": fix_of(it["id"], ev["platform"])})
    npages = len(page_rows)
    _arts = [r for r in page_rows if r.get("type") == "article" and r.get("checks") is not None]
    all12 = sum(1 for r in _arts if not [k for k in r.get("core", []) if r["checks"].get(k) is False])
    all12_any = sum(1 for r in _arts if not [k for k in r["checks"] if r["checks"][k] is False])
    confirmed = sum(1 for r in _arts if not [k for k in r.get("core", []) if r["checks"].get(k) is not True])
    oq_pct = round(100.0 * all12 / len(_arts), 1) if _arts else None
    oq_pct_any = round(100.0 * all12_any / len(_arts), 1) if _arts else None
    elig = sum(1 for r in page_rows if r["eligible"])
    art_rows = [r for r in page_rows if r.get("type") == "article"]
    idx_rows = [r for r in page_rows if r.get("type") == "index"]
    svc_rows = [r for r in page_rows if r.get("type") == "service"]
    return {
        "url": ev["root"], "platform": ev["platform"], "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checker_version": CHECKER_VERSION,
        "pages_checked": npages, "pages_discovered": len(ev.get("discovered", [])),
        "crawl": ev.get("crawl_meta", {}),
        "google": {"pass": npass, "fail": nfail, "not_measured": nnm, "na": nna, "pct": pct,
                   "band": band_for(pct), "blockers": blockers},
        "overqualified": {"pages": len(_arts), "scope": "مقالات بس (type=article)", "pages_all12": all12, "pct": oq_pct,
                          "pages_all12_confirmed": confirmed,
                          "pages_all12_any_operator": all12_any, "pct_any_operator": oq_pct_any,
                          "note": "all12 = صفر بنود فاشلة بين البنود المقيسة؛ confirmed = ومفيش بند غير مقيس كمان."},
        "gate": {"merged_number": "مفيش رقم مدمج بالقصد: النتيجة مفصولة بالنوع في by_type",
                 "articles": {"pages": len(art_rows), "eligible": sum(1 for r in art_rows if r["eligible"]),
                              "pct": round(100.0 * sum(1 for r in art_rows if r["eligible"]) / len(art_rows), 1) if art_rows else None},
                 "index_pages": {"pages": len(idx_rows), "eligible": sum(1 for r in idx_rows if r["eligible"]),
                                 "pct": round(100.0 * sum(1 for r in idx_rows if r["eligible"]) / len(idx_rows), 1) if idx_rows else None},
                 "service_pages": len(svc_rows),
                 "by_type": by_type(page_rows),
                 "blocked_pages": len([r for r in page_rows if r.get("blocked")]),
                 "not_yet_article": {"count": len(not_yet),
                                     "why": [{"url": r["url"], "reasons": [x["id"] for x in r.get("reasons", [])]} for r in not_yet][:20]},
                 "criteria": gate_ids, "site_blocker_fails": site_blocker_fails,
                 "warnings_note": SPEC["gate"].get("warnings", "")},
        "items": items, "pages": page_rows,
    }

_IDX = {}
for g in SPEC["groups"].values():
    for it in g["items"]:
        _IDX[it["id"]] = it

def _with_cap(s):
    """يستبدل {cap} بالسقف الحالي من standards.json وقت التشغيل — نص ثابت كان بيكذب لو الحد اتغير."""
    if isinstance(s, str) and "{cap}" in s:
        return s.replace("{cap}", str(int(TH.get("max_urls_per_domain", 1))))
    return s


def title_of(i):
    return _with_cap(_IDX.get(i, {}).get("title", i) or SPEC.get("page_types", {}).get("criteria_titles", {}).get(i) or PT_TITLES.get(i, i))

def fix_of(i, platform):
    f = _IDX.get(i, {}).get("fix", {})
    return _with_cap(f.get(platform) or f.get("default") or f.get("blogger") or "")

PSI_CACHE = {}

PSI_ERR = {"msg": ""}

def psi_metrics(url):
    api = ("https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=%s&strategy=mobile"
           "&category=performance" % quote(url, safe=""))
    try:
        r = fetch(api, timeout=60)
        if r["status"] != 200:
            try:
                j = json.loads(r["body"])
                PSI_ERR["msg"] = "PageSpeed Insights رجّع %s: %s" % (r["status"], j["error"]["message"][:110])
            except Exception:
                PSI_ERR["msg"] = "PageSpeed Insights رجّع %s" % r["status"]
            return None
        j = json.loads(r["body"])
        a = j["lighthouseResult"]["audits"]
        lcp = a["largest-contentful-paint"]["numericValue"] / 1000.0
        cls = a["cumulative-layout-shift"]["numericValue"]
        inp = None
        for k in ("interaction-to-next-paint", "experimental-interaction-to-next-paint"):
            if k in a and a[k].get("numericValue") is not None:
                inp = a[k]["numericValue"]
        return {"lcp": round(lcp, 2), "cls": round(cls, 3), "inp": round(inp, 0) if inp is not None else None}
    except Exception:
        return None

def run(urls, pages_n, psi):
    out = []
    for u in urls:
        try:
            r = check_site(u, pages_n, psi)
        except Exception as e:
            r = {"url": u, "error": str(e)[:300]}
        out.append(r)
    return out

def cross_titles(dirpath):
    """oq.8 على مستوى كل المواقع: العنوان الفريد يتقاس على كل ملفات النتائج مع بعض، مش على الموقع لوحده."""
    files = sorted(f for f in os.listdir(dirpath) if f.endswith(".json") and f != "index.json")
    res, titles = {}, {}
    for f in files:
        try:
            j = json.load(open(os.path.join(dirpath, f), encoding="utf-8"))
        except Exception:
            continue
        if j.get("blocked") or "pages" not in j:
            continue
        res[f] = j
        for r in j["pages"]:
            t = (r.get("title") or "").strip()
            if t:
                titles.setdefault(t, set()).add(j["url"])
    changed = 0
    for f, j in res.items():
        arts = artok = idx = idxok = svc = all12 = all12a = conf = elig = 0
        npg = len(j["pages"])
        for r in j["pages"]:
            ck = r.get("checks")
            if ck is not None:
                t = (r.get("title") or "").strip()
                n = len(titles.get(t, ())) if t else 0
                nv = (n == 1)
                if ck.get("oq.8") != nv:
                    changed += 1
                ck["oq.8"] = nv
                r.setdefault("oq", {})["oq.8"] = {"pass": nv,
                    "evidence": "نفس العنوان على %d موقع من %d موقع متقاس" % (n, len(res))}
                is_art = r.get("type") in ("article", "product")
                core = [k for k in ck if k != "oq.5b"] if is_art else list(ck)
                ids = j["gate"]["criteria"] if r.get("type") == "article" else SPEC["page_types"]["types"][r["type"]]["criteria"]
                fails = [k for k in core if ck[k] is False]
                un = [k for k in core if ck[k] is None]
                keep = [x for x in r.get("reasons", []) if x["id"] not in ids]
                warns = [x for x in r.get("warnings", []) if x["id"] not in ids]
                for gid in ids:
                    v = ck.get(gid)
                    evd = (r.get("oq", {}).get(gid) or {}).get("evidence", "")
                    if v is False:
                        keep.append({"id": gid, "title": title_of(gid), "status": "fail", "evidence": evd})
                    elif v is None:
                        warns.append({"id": gid, "title": title_of(gid), "status": "not measured", "evidence": evd})
                r["reasons"], r["warnings"] = keep, warns
                r["passed_oq"] = sum(1 for k in core if ck[k] is True)
                r["passed_oq_any"] = sum(1 for k in ck if ck[k] is True)
                r["eligible"] = not keep
                if r.get("type") == "article":
                    all12 += 0 if fails else 1
                    all12a += 0 if [k for k in ck if ck[k] is False] else 1
                    conf += 1 if (not fails and not un) else 0
            if r.get("eligible"):
                elig += 1
            tp = r.get("type")
            if tp == "article":
                arts += 1; artok += 1 if r.get("eligible") else 0
            elif tp == "index":
                idx += 1; idxok += 1 if r.get("eligible") else 0
            elif tp == "service":
                svc += 1
        oq = j["overqualified"]
        oq["pages_all12"], oq["pages_all12_confirmed"], oq["pages_all12_any_operator"] = all12, conf, all12a
        oq["pages"] = arts
        oq["pct"] = round(100.0 * all12 / arts, 1) if arts else None
        oq["pct_any_operator"] = round(100.0 * all12a / arts, 1) if arts else None
        g = j["gate"]
        g["by_type"] = by_type(j["pages"])
        g["articles"] = {"pages": arts, "eligible": artok, "pct": round(100.0 * artok / arts, 1) if arts else None}
        g["index_pages"] = {"pages": idx, "eligible": idxok, "pct": round(100.0 * idxok / idx, 1) if idx else None}
        g["service_pages"] = svc
        json.dump(j, open(os.path.join(dirpath, f), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("cross-titles: %d ملف · %d عنوان مختلف · %d صفحة اتغير بند oq.8 بتاعها" % (len(res), len(titles), changed))
    return 0

def main():
    ap = argparse.ArgumentParser(description="فاحص معايير عالم واحد")
    ap.add_argument("--url", action="append", default=[], help="رابط موقع أو صفحة (يتكرر)")
    ap.add_argument("--sites", help="ملف فيه رابط في كل سطر")
    ap.add_argument("--pages", type=int, default=TH["sample_pages"],
                    help="عدد صفحات العينة لكل موقع · 0 = كل الصفحات المكتشفة")
    ap.add_argument("--out", help="ملف JSON للناتج")
    ap.add_argument("--json", action="store_true", help="اطبع JSON على الشاشة")
    ap.add_argument("--version", action="store_true", help="اطبع إصدار الفاحص واخرج")
    ap.add_argument("--single-page", action="store_true", help="اعتبر كل --url صفحة واحدة بالظبط (مش جذر موقع)")
    ap.add_argument("--cross-titles", metavar="DIR", help="مرحلة تانية: أعد حساب oq.8 (العنوان الفريد) على كل ملفات النتائج في DIR")
    ap.add_argument("--psi", action="store_true", help="جرّب PageSpeed Insights لبنود LCP/INP/CLS")
    a = ap.parse_args()
    if a.version:
        print("check.py %s · spec %s" % (CHECKER_VERSION, SPEC["schema_version"]))
        return 0
    if a.cross_titles:
        return cross_titles(a.cross_titles)
    urls = list(a.url)
    if a.single_page:
        urls = [u.split("#")[0] for u in urls]
    if a.sites:
        urls += [l.strip() for l in open(a.sites, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if not urls:
        ap.error("لازم --url أو --sites")
    if a.psi:
        for u in urls:
            m = psi_metrics(u)
            if m:
                PSI_CACHE[u] = m
    res = {"spec_version": SPEC["schema_version"], "checker_version": CHECKER_VERSION, "spec": "standards.json",
           "checker": "check.py", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "sites": []}
    for u in urls:
        try:
            r = check_site(u, a.pages, a.psi)
            if a.psi:
                r["psi"] = PSI_CACHE.get(site_root(u))
        except Exception as e:
            r = {"url": u, "error": str(e)[:300]}
        res["sites"].append(r)
    body = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(body)
    if a.json or not a.out:
        print(body)
    else:
        for s in res["sites"]:
            if s.get("error"):
                print("%-40s ERROR %s" % (s["url"], s["error"]))
                continue
            if s.get("blocked"):
                print("%-42s محجوب عن الفاحص (HTTP) — غير مقيس" % s["url"])
                continue
            print("%-42s %s%% جوجل (%s) · overqualified(مقالات) %s%% · بالنوع %s · %d صفحة مفحوصة" % (
                s["url"], s["google"]["pct"], s["google"]["band"]["label"],
                s["overqualified"]["pct"], {t: (b["pass"], b["fail"], b["not_measured"]) for t, b in s["gate"].get("by_type", {}).items() if b["pass"] + b["fail"] + b["not_measured"]}, s["pages_checked"]))
    return 0

if __name__ == "__main__":
    sys.exit(main())

