#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail the deploy when one page carries both AdSense and a third-party ad network.

main, 2026-12-26 13:18: «ممنوع AdSense وAdsterra/Monetag على نفس الصفحة … حماية حساب.»
main, 2026-12-29 21:20: مطابقة الـhost مش الكلمة. اسم شبكة في نص أو في لينك مقال مش إعلان؛
الإعلان بيتحمّل من src/iframe. فالبوابة بتقرا الـhosts اللي الصفحة بتحمّل منها فعلاً + رموز
كود الإعلان + attributes أدسنس. صفحة بتتكلم عن الشبكات بتعدّي.

Usage: python3 .github/check_ad_conflict.py _site (exit 0 clean, exit 1 a page has both)
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '_site')

# Hosts that only serve ad code. Matched against the hostname a page actually loads
# from (script/iframe/data-src), never against prose or a plain link.
ADSENSE_HOSTS = {'pagead2.googlesyndication.com', 'googlesyndication.com', 'googleads.g.doubleclick.net'}
# 2027-01-02 (main): `data-ad-slot` alone is not AdSense. Measured on the deploy of 11:59:46Z:
# _site/android/app/src/main/assets/index.html was failed as "adsense(data-ad-attr) + network(nap5k)"
# while it carries no AdSense at all - its `data-ad-slot="b"` / `data-ad-slot="footer"` are the app's
# own placeholder slots holding Adsterra atOptions. An AdSense page names a client id (ca-pub-...) and
# loads the adsbygoogle unit; those are the two things this looks for now, so the guard stops flagging
# a page for a generic attribute name and keeps flagging the real coexistence.
ADSENSE_ATTR = re.compile(r'data-ad-client\s*=\s*["\']?ca-pub-\d+|\badsbygoogle\b', re.I)

NETWORK_HOSTS = {
    'adsterra.com',
    'adsterratech.com',   # Adsterra's ad-serving domain (urlscan.io: seen 139 times)
    'monetag.com',
}
NETWORK_CODE = re.compile(r'nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm', re.I)

# Only resource attributes: what the page loads. <a href> is deliberately excluded so a
# page that talks about a network is not treated as carrying it.
RESOURCE = re.compile(r'\b(?:src|data-src)\s*=\s*["\']((?:https?:)?//[^"\'\s>]+)', re.I)
HOST = re.compile(r'^(?:https?:)?//([^/?#]+)', re.I)


def loaded_hosts(html):
    out = set()
    for url in RESOURCE.findall(html):
        m = HOST.match(url)
        if m:
            out.add(m.group(1).split(':')[0].lower())
    return out


def host_match(hosts, domains):
    for h in hosts:
        for d in domains:
            if h == d or h.endswith('.' + d):
                return h
    return None


def main():
    bad = []
    pages = 0
    for f in sorted(ROOT.rglob('*.html')):
        s = f.read_text(encoding='utf-8', errors='surrogateescape')
        pages += 1
        hosts = loaded_hosts(s)
        a = host_match(hosts, ADSENSE_HOSTS) or (ADSENSE_ATTR.search(s) and 'data-ad-attr')
        n = host_match(hosts, NETWORK_HOSTS) or (NETWORK_CODE.search(s) and NETWORK_CODE.search(s).group(0))
        if a and n:
            bad.append((str(f), str(a)[:40], str(n)[:40]))

    print('checked %d pages; both networks on %d' % (pages, len(bad)))
    for path, a, n in bad[:25]:
        print('::error title=ad-conflict::%s -> adsense(%s) + network(%s)' % (path, a, n))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
