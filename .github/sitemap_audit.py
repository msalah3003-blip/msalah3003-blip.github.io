#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch every loc in the map and record the ones that must not be in it.

main, 2026-12-26 23:10: a sitemap google cannot trust is the door shut. The map merged section
sitemaps verbatim, so dead urls sat in it. This runs in the daily job (not on every deploy - the
site deploys about 1500 times a day) and writes the lists sitemap_finalize.py applies on the next
build.

2026-12-28 (agent-01MAVAQEGFY027E91946DHW2GY, coordination#1298): the audit read the map in the
checkout, but the file google is given is written again at every deploy - sitemap_include_generated
unions the staged tree into it - so the two are not the same file, and a bad loc that only the
deploy step adds was never audited. That is how /molakhas/all.html stayed 404 inside the published
map, and how three noindex oneworld pages came back through their own section map. Audit both: the
file in the checkout and the served map, over the union of their locs.

Three outcomes, three places:
  * dead     404/410, a 500 twice, or the page's own header says noindex -> dead_sitemap_paths.txt
             (a redirect is NOT death - the loc still reaches a live page; see check())
  * alias    the page's canonical points at another page that answers 200 and is indexable
             -> canonical_elsewhere.txt. REPORT ONLY: it is printed by name and decided one at a
             time, because a canonical on another path is sometimes the right answer
  * broken   the canonical points at a page that is noindex or dead: the page itself is the one
             google should index, so it stays in the map and is printed for a human to fix

Only 404, 410 and a 5xx that answers the same twice are dead. A 403, a 429, any other 5xx or a
connection error is "we could not tell", and nothing is dropped on a could-not-tell - a
rate-limited audit must not empty the map.

RULE (main, 2026-12-28 09:22): the map in the repo is not the map google is given - the deploy
step writes it again. So the check always reads the served map as well, and both over the union of
their locs. A check that reads only the checkout audits a file nobody fetches.

Usage:  python3 .github/sitemap_audit.py [source ...] [--workers 8]
        a source is a local xml path or an http url; with none, the served map is used.
Exit 1 if the sources hold no locs at all (a broken audit must not look like a clean one).
"""
import concurrent.futures as cf
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sitemap_finalize as fin  # noqa: E402

HOST = fin.HOST
UA = {'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'}
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
CANON = re.compile(r'<link[^>]+rel=["\']?canonical["\']?[^>]*>', re.I)
HREF = re.compile(r'href\s*=\s*["\']([^"\']+)["\']', re.I)
READ = 200_000
OUT = Path(__file__).with_name('dead_sitemap_paths.txt')
ALIAS_OUT = Path(__file__).with_name('canonical_elsewhere.txt')


# main, 2026-12-28 09:30 and 09:31: these are the aliases he approved one by one, after the audit
# named them and the pages were measured. A path lands here only by name and only with his word -
# the audit never drops an alias on its own, because a canonical on another path is sometimes the
# right answer. /brands/ and /petro/ are here because they are meta-refresh hops, not pages.
REVIEWED_ALIASES = (
    '/simple-science/Yrj7p1fONvA.html',
    '/simple-science/xbJka8lSjv4.html',
    '/simple-science/why-ocean-salty.html',
    '/simple-science/tides-twice-a-day.html',
    '/simple-science/why-two-tides-a-day.html',
    '/simple-explainers/why-is-the-sea-salty.html',
    '/simple-explainers/why-thunder-comes-after-lightning.html',
    '/simple-explainers/reading-unfamiliar-physics-question.html',
    '/sharh-bebasata/lightning-body.html',
    '/oneworld-explained/8-disclaimer.html',
    '/little-hearts-world/Nrva6A6kebU.html',
    '/lisan/toefl.html',
    '/brands/',
    '/petro/',
)

def fetch(url, cap=READ):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.geturl(), r.read(cap).decode('utf-8', 'ignore')


def check(url):
    """(verdict, why, canonical) for one loc. verdict is 'ok', 'dead' or 'unknown'."""
    try:
        code, final, body = fetch(url)
    except urllib.error.HTTPError as e:
        # 500 is dead (main, 2026-12-30) - but one 500 is often a bad minute, so a 5xx is asked
        # twice before the loc is dropped. 403, 429 and everything else is "could not tell".
        if 500 <= e.code < 600:
            try:
                code2, _f2, _b2 = fetch(url)
            except urllib.error.HTTPError as e2:
                return ('dead' if e2.code == e.code else 'unknown'), str(e2.code), None
            except Exception as exc2:
                return 'unknown', type(exc2).__name__, None
            return ('ok', '', None) if code2 == 200 else ('unknown', str(code2), None)
        return ('dead' if e.code in (404, 410) else 'unknown'), str(e.code), None
    except Exception as exc:
        return 'unknown', type(exc).__name__, None
    if code != 200:
        return 'unknown', str(code), None
    # 2026-12-30 (coordination#1760): a redirect is not death. The daily job dropped 55 locs on
    # 30/12 and an 8-of-8 sample of the dropped ones answered 200 index,follow after their hop.
    # A loc that redirects still reaches a live page, so it stays in the map. Only 404, 410 and a
    # repeated 500 are dead. The final url is available in `final` and is never acted on.
    if NOINDEX.search(body):
        return 'dead', 'noindex', None
    m = CANON.search(body)
    canon = None
    if m:
        h = HREF.search(m.group(0))
        if h:
            canon = h.group(1).strip()
    return 'ok', '', canon


def locs_of(src):
    if src.startswith('http'):
        try:
            return LOC.findall(fetch(src, cap=4_000_000)[2])
        except Exception as exc:
            print('::warning title=sitemap audit::could not read %s (%s)' % (src, exc))
            return []
    p = Path(src)
    if not p.exists():
        print('::warning title=sitemap audit::%s not found' % src)
        return []
    return LOC.findall(p.read_text(encoding='utf-8'))


def short(u):
    return u[len(HOST):] if u.startswith(HOST) else u


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    workers = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 8
    sources = args or ['sitemap-all.xml']
    if HOST + '/sitemap-all.xml' not in sources:
        sources.append(HOST + '/sitemap-all.xml')
    locs = []
    for s in sources:
        got = locs_of(s)
        print('audit source %s: %d locs' % (s, len(got)))
        locs += got
    locs = sorted(set(locs))
    if not locs:
        print('::error title=sitemap audit::no locs in %s' % ' '.join(sources))
        return 1

    dead, unknown, reasons, aliases = [], 0, {}, []
    dead_why = {}   # 2026-12-29 (main): اسم + سبب لكل مسار خارج الخريطة، مش رقم وبس
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(check, locs))
    for u, (verdict, why, canon) in zip(locs, results):
        if verdict == 'dead':
            dead.append(short(u))
            reasons[why] = reasons.get(why, 0) + 1
            dead_why[short(u)] = why or 'dead_no_reason'
        elif verdict == 'unknown':
            unknown += 1
        elif canon:
            target = fin.normalize(canon)
            if target != fin.normalize(u):
                aliases.append((u, target))

    # A canonical that points at a page which is noindex or dead is this page's own bug: the page
    # is the one google should index, so it stays in the map and is printed instead of dropped.
    keep_alias, broken = [], []
    if aliases:
        targets = sorted({t for _u, t in aliases})
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            verdicts = dict(zip(targets, ex.map(check, targets)))
        for u, t in aliases:
            verdict, why, _c = verdicts.get(t, ('unknown', '', None))
            if verdict == 'ok':
                keep_alias.append(short(u))
            else:
                broken.append('%s -> %s (%s %s)' % (short(u), short(t), verdict, why))

    # only the paths main approved leave the map as aliases; the rest stay and stay visible
    dead = sorted(set(dead) | {a for a in keep_alias if a in REVIEWED_ALIASES})
    # 2026-12-28 19:35 (A-03, main): القائمة كانت بتتكتب ومحدش بيراجعها. الصفحة اللي بتترجع ٢٠٠
    # من غير noindex كانت تفضل محرومة من الخريطة للأبد — قِيس ١٩:٣٤: ١٢ من ١٥ مدخل بيرجعوا ٢٠٠
    # ومفيهمش noindex، وواحد منهم بس كان ميت فعلًا. بنعيد فحص كل مدخل قديم في كل تشغيل:
    #   · رجع حيّ ومش alias   → يتشال من القائمة ويرجع للخريطة
    #   · رجع حيّ بس canonical على صفحة تانية → يفضل بره (ده تكرار، والصح واحدة تفضل)
    #   · لسه ميت أو مش عارفين → يفضل زي ما هو (الشك مش سبب حذف)
    try:
        _old = [l.strip() for l in OUT.read_text(encoding='utf-8').splitlines()
                if l.strip() and not l.startswith('#')]
    except OSError:
        _old = []
    _revived, _alias_kept = [], []
    if _old:
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            _verdicts = dict(zip(_old, ex.map(
                lambda _p: check('https://msalah3003-blip.github.io' + _p), _old)))
        for _p in _old:
            _v, _w, _c = _verdicts.get(_p, ('unknown', '', None))
            if _v != 'ok':
                # الصفوف القديمة اللي فضلت بره الخريطة: بنسجّل سبب بقاءها بالاسم.
                dead_why.setdefault(_p, (_w or _v or 'legacy_no_reason'))
                continue
            if _c and fin.normalize(_c) != fin.normalize('https://msalah3003-blip.github.io' + _p):
                _alias_kept.append(_p)
            else:
                _revived.append(_p)
    dead = sorted((set(dead) | {p for p in _old if p not in _revived}) - set(_revived))
    if _revived:
        print('dead list: %d صفحة رجعت حيّة وخرجت من القائمة: %s'
              % (len(_revived), ', '.join(_revived[:5])))
    if _alias_kept:
        print('dead list: %d صفحة حيّة بس canonical على صفحة تانية — فضلت بره: %s'
              % (len(_alias_kept), ', '.join(_alias_kept[:5])))
    keep_alias = [a for a in keep_alias if a not in REVIEWED_ALIASES]
    OUT.write_text('# written by .github/sitemap_audit.py - urls that are gone, noindex or a redirect\n'
                   '# %d locs, %d could-not-tell (kept), reasons %s\n' % (len(locs), unknown, reasons)
                   + ''.join(p + '\n' for p in dead), encoding='utf-8')
    # An alias is reported, not dropped (main, 2026-12-28 09:22): a page whose canonical points at
    # another path can be right - a print copy, a section root - and can be wrong. The list is
    # written out by name and decided one at a time; nothing here changes the map.
    keep_alias = sorted(set(keep_alias))
    ALIAS_OUT.write_text('# written by .github/sitemap_audit.py - pages whose canonical points at another\n'
                         '# page that answers 200 and is indexable. REPORT ONLY: nothing drops these.\n'
                         '# %d locs, %d aliases\n' % (len(locs), len(keep_alias))
                         + ''.join(p + '\n' for p in keep_alias), encoding='utf-8')
    for a in keep_alias:
        print('  alias, report only (not approved): %s' % a)
    print('sitemap audit: %d locs, %d dropped %s, %d aliases, %d broken canonical, %d could-not-tell'
          % (len(locs), len(dead), reasons, len(keep_alias), len(broken), unknown))
    # 2026-12-29 (main): الرقم من غير أسماء مش قابل للتصديق ولا للتصليح. أول خمسة بالاسم،
    # والقايمة الكاملة في .github/dead_sitemap_paths.txt.
    for _d in dead[:10]:
        print('  dropped (not in the map): %s [%s]' % (_d, dead_why.get(_d, 'legacy_no_reason')))
    for b in broken:
        print('  needs a content fix, kept in the map: %s' % b)
    return 0


if __name__ == '__main__':
    sys.exit(main())
