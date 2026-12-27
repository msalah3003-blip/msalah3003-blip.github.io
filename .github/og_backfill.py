#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give every published page an og:image, from its section's card.

main, 2026-12-27 02:19: twenty-five pages born after the og:image work carried no card at all -
they were written as standalone HTML by people with no access to the site, so nothing added one.
Fixing twenty-five files fixes today; this fixes the next batch too, at the layer that publishes.

Rules:
  * a page that already declares og:image is left alone, byte for byte
  * the card is /img/og/<section>.jpg when that file exists, else /img/og/default.jpg
  * og:title/description/url/alt come from the page's own <title> and description
  * og:url is the page's own url, never a shared one

main, 2026-12-27 09:20: a card with no og:image:width/height is the unpredictable-render case -
some platforms guess, some crop. The numbers are read from the image file itself at build time,
never pasted: 1,026 served pages declared og:image with no dimensions, and 48 of the section pages
had none at all. A page that already carries a number that does not match its file gets corrected,
and both cases are counted in the output so the build log shows what changed.
"""
import html
import pathlib
import urllib.parse
import urllib.request
import re
import sys

HOST = 'https://msalah3003-blip.github.io'
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
DESC = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
OG_IMAGE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]*>', re.I)
OG_URL_IN_TAG = re.compile(r'content=["\']([^"\']+)["\']', re.I)
OG_W = re.compile(r'<meta[^>]+property=["\']og:image:width["\'][^>]*>', re.I)
OG_H = re.compile(r'<meta[^>]+property=["\']og:image:height["\'][^>]*>', re.I)
NUM_IN_TAG = re.compile(r'content=["\']\s*(\d+)')


def image_size_bytes(buf):
    """(width, height) read from an image header in memory, or None. Standard library only."""
    if buf[:8] == b'\x89PNG\r\n\x1a\n' and buf[12:16] == b'IHDR':
        return int.from_bytes(buf[16:20], 'big'), int.from_bytes(buf[20:24], 'big')
    if buf[:6] in (b'GIF87a', b'GIF89a'):
        return int.from_bytes(buf[6:8], 'little'), int.from_bytes(buf[8:10], 'little')
    if buf[:4] == b'RIFF' and buf[8:12] == b'WEBP':
        if buf[12:16] == b'VP8X':
            return (1 + int.from_bytes(buf[24:27], 'little'),
                    1 + int.from_bytes(buf[27:30], 'little'))
        if buf[12:16] == b'VP8 ':
            return (int.from_bytes(buf[26:28], 'little') & 0x3fff,
                    int.from_bytes(buf[28:30], 'little') & 0x3fff)
    if buf[:2] == b'\xff\xd8':
        i = 2
        while i < len(buf) - 9:
            if buf[i] != 0xff:
                i += 1
                continue
            m = buf[i + 1]
            i += 2
            while m == 0xff and i < len(buf):
                m = buf[i]
                i += 1
            if m in (0xd8, 0xd9) or 0xd0 <= m <= 0xd7:
                continue
            ln = int.from_bytes(buf[i:i + 2], 'big')
            if m in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                h = int.from_bytes(buf[i + 3:i + 5], 'big')
                w = int.from_bytes(buf[i + 5:i + 7], 'big')
                return w, h
            i += ln
        return None
    txt = buf.decode('utf-8', 'ignore')
    if '<svg' in txt:
        m = re.search(r'<svg[^>]*>', txt, re.S | re.I)
        if m:
            tag = m.group(0)
            w = re.search(r'\bwidth=["\'](\d+(?:\.\d+)?)', tag)
            h = re.search(r'\bheight=["\'](\d+(?:\.\d+)?)', tag)
            if w and h:
                return int(float(w.group(1))), int(float(h.group(1)))
            vb = re.search(r'viewBox=["\']\s*[\d.]+[\s,]+[\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', tag)
            if vb:
                return int(float(vb.group(1))), int(float(vb.group(2)))
    return None


def image_size(path):
    try:
        with open(path, 'rb') as f:
            return image_size_bytes(f.read(262144))
    except (OSError, ValueError):
        return None


REMOTE_SIZE = {}


def remote_size(url):
    """Read the header of an image the tree does not hold, over http(s). Cached per url.

    A card can live in a sibling repository that is not part of this build (the brand cards in
    oneworld-explained are one example). Reading it over the host is still reading the real file;
    a failure leaves the tag alone rather than inventing a number.
    """
    if url in REMOTE_SIZE:
        return REMOTE_SIZE[url]
    size = None
    try:
        safe = urllib.parse.quote(url, safe=':/?&=%~+#')
        req = urllib.request.Request(safe, headers={'User-Agent': 'og-backfill/1'})
        with urllib.request.urlopen(req, timeout=8) as r:
            size = image_size_bytes(r.read(262144))
    except Exception:
        size = None
    REMOTE_SIZE[url] = size
    return size


def resolve_image(url, site):
    """Map a declared og:image url to the file the build is about to publish."""
    u = url.split('?')[0].split('#')[0]
    if u.startswith(HOST):
        u = u[len(HOST):]
    if u.startswith('http://') or u.startswith('https://') or u.startswith('//'):
        return None
    u = urllib.parse.unquote(u).lstrip('/')
    if not u:
        return None
    p = site / u
    return p if p.is_file() else None


UNRESOLVED_SAMPLE = []


def fill_dimensions(p, site):
    """Return (added, corrected, unresolved) for one page."""
    s = p.read_text(encoding='utf-8', errors='surrogateescape')
    tag = OG_IMAGE.search(s)
    if not tag:
        return 0, 0, 0
    m = OG_URL_IN_TAG.search(tag.group(0))
    if not m:
        return 0, 0, 1
    url = html.unescape(m.group(1))
    f = resolve_image(url, site)
    size = image_size(f) if f is not None else None
    if not size and url.startswith(HOST):
        size = remote_size(url)
    if not size:
        if len(UNRESOLVED_SAMPLE) < 3:
            UNRESOLVED_SAMPLE.append(url)
        return 0, 0, 1
    w, h = size
    has_w, has_h = OG_W.search(s), OG_H.search(s)
    if has_w and has_h:
        dw = NUM_IN_TAG.search(has_w.group(0))
        dh = NUM_IN_TAG.search(has_h.group(0))
        if dw and dh and (int(dw.group(1)), int(dh.group(1))) == (w, h):
            return 0, 0, 0
        s2 = s
        if dw:
            s2 = s2.replace(has_w.group(0), '<meta property="og:image:width" content="%d">' % w, 1)
        if dh:
            s2 = s2.replace(has_h.group(0), '<meta property="og:image:height" content="%d">' % h, 1)
        if s2 != s:
            p.write_text(s2, encoding='utf-8')
            return 0, 1, 0
        return 0, 0, 0
    ins = tag.group(0) + ('\n<meta property="og:image:width" content="%d">'
                          '\n<meta property="og:image:height" content="%d">' % (w, h))
    s2 = s.replace(tag.group(0), ins, 1)
    if s2 != s:
        p.write_text(s2, encoding='utf-8')
        return 1, 0, 0
    return 0, 0, 0


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    og_dir = site / 'img' / 'og'
    cards = {p.stem: p for p in og_dir.glob('*.jpg')} if og_dir.is_dir() else {}
    default = cards.get('default')
    added, already, skipped = 0, 0, 0
    seen = []
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(('_design/', 'print/')):
            skipped += 1
            continue
        s = p.read_text(encoding='utf-8', errors='surrogateescape')
        if 'property="og:image"' in s:
            already += 1
            seen.append(p)
            continue
        if NOINDEX.search(s[:8000]):
            skipped += 1
            continue
        sec = rel.split('/')[0] if '/' in rel else ''
        card = cards.get(sec) or default
        if card is None:
            skipped += 1
            continue
        url = HOST + '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        title = html.escape((TITLE.search(s).group(1).strip() if TITLE.search(s) else sec), quote=True)
        desc = html.escape((DESC.search(s).group(1).strip() if DESC.search(s) else ''), quote=True)
        card_url = HOST + '/' + card.relative_to(site).as_posix()
        block = (
            '<meta property="og:type" content="article">\n'
            '<meta property="og:title" content="%s">\n'
            '<meta property="og:description" content="%s">\n'
            '<meta property="og:url" content="%s">\n'
            '<meta property="og:image" content="%s">\n'
            '<meta property="og:image:width" content="1200">\n'
            '<meta property="og:image:height" content="630">\n'
            '<meta property="og:image:alt" content="%s">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            '<meta name="twitter:image" content="%s">\n' % (title, desc, url, card_url, title, card_url))
        if '</head>' not in s:
            skipped += 1
            continue
        p.write_text(s.replace('</head>', block + '</head>', 1), encoding='utf-8')
        added += 1
        seen.append(p)
    dims_added, dims_fixed, unresolved = 0, 0, 0
    for p in seen:
        a, c, u = fill_dimensions(p, site)
        dims_added += a
        dims_fixed += c
        unresolved += u
    print('og:image added to %d page(s); %d already had one; %d skipped' % (added, already, skipped))
    print('og:image:width/height read from the file: added to %d page(s); corrected on %d; unreadable image on %d'
          % (dims_added, dims_fixed, unresolved))
    for u in UNRESOLVED_SAMPLE:
        print('  not readable in this tree (left without dimensions): %s' % u)


if __name__ == '__main__':
    main()
