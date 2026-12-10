#!/usr/bin/env python3
"""يجمع أنماط /trends/ و/portfolio/ في ملف واحد مشترك، ويحوّل كل ورقة لورقة محصورة.

الكلاس بيتحط على عنصر html (pg-trends / pg-portfolio)، فـ :root و html بقوا الكلاس نفسه،
وباقي المحددات اتقدم لها الكلاس. النتيجة ملف واحد في الكاش، والصفحتين ما بيتعارضوش.
"""
import hashlib
import os
import re


def extract(path):
    s = open(path, encoding='utf-8').read()
    m = re.search(r'<style[^>]*>(.*?)</style>\n?', s, re.S)
    assert m, path
    return s, m.group(1), m.group(0)


def split_sel(sel, scope):
    res = []
    for p in [x.strip() for x in sel.split(',')]:
        if not p:
            continue
        if p in (':root', 'html'):
            res.append(scope)
        elif p.startswith('html '):
            res.append(scope + p[4:])
        else:
            res.append(scope + ' ' + p)
    return ', '.join(res)


def scope_css(css, scope):
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find('{', i)
        if j == -1:
            out.append(css[i:])
            break
        sel = css[i:j]
        head = sel.strip()
        if head.startswith('@media') or head.startswith('@supports'):
            depth, k = 0, j
            while k < n:
                if css[k] == '{':
                    depth += 1
                elif css[k] == '}':
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            out.append(css[i:j + 1] + scope_css(css[j + 1:k], scope) + '}')
            i = k + 1
            continue
        if head.startswith('@'):
            k = css.find('}', j)
            out.append(css[i:k + 1])
            i = k + 1
            continue
        k = css.find('}', j)
        lead = sel[:len(sel) - len(sel.lstrip())]
        out.append(lead + split_sel(head, scope) + css[j:k + 1])
        i = k + 1
    return ''.join(out)


def main():
    pages = [('/tmp/gh/trends/index.html', '.pg-trends', 'نبض الترند'),
             ('/tmp/gh/portfolio/index.html', '.pg-portfolio', 'ملف الأعمال')]
    parts = []
    for path, scope, name in pages:
        _, css, _ = extract(path)
        # التعليقات في الأصل بتقع جوه المحدد بعد التقديم، فبنشيلها وبعدين نحط عناويننا
        css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
        parts.append('/* %s · %s */\n%s\n' % (name, scope, scope_css(css, scope)))

    all_css = ('/* عالم واحد · أنماط مشتركة لصفحتي نبض الترند وملف الأعمال.\n'
               '   كل ورقة محصورة تحت كلاس على عنصر html، فالصفحتين بيتشاركوا نفس الملف من غير تعارض. */\n\n'
               + '\n'.join(parts))
    os.makedirs('/tmp/gh/assets/css', exist_ok=True)
    open('/tmp/gh/assets/css/estate.css', 'w', encoding='utf-8').write(all_css)
    ver = hashlib.sha1(all_css.encode()).hexdigest()[:8]

    for path, scope, _ in pages:
        s, _, block = extract(path)
        scope_cls = scope[1:]
        s2 = s.replace(block, '<link rel="stylesheet" href="/assets/css/estate.css?v=%s">\n' % ver, 1)
        if 'class="%s"' % scope_cls not in s2.split('</head>')[0]:
            s2 = s2.replace('<html lang="ar" dir="rtl">', '<html lang="ar" dir="rtl" class="%s">' % scope_cls, 1)
        assert '<style' not in s2.split('</head>')[0], path
        open(path, 'w', encoding='utf-8').write(s2)
    print('css', len(all_css), 'bytes | v', ver)


if __name__ == '__main__':
    main()
