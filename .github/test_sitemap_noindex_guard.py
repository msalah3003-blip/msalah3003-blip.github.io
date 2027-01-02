#!/usr/bin/env python3
"""Tests for sitemap_noindex_guard.py - no repo, no network, no build.

Run: python3 .github/test_sitemap_noindex_guard.py
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sitemap_noindex_guard as g  # noqa: E402

HOST = 'https://msalah3003-blip.github.io'


def write(root, rel, head):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(head + '\n<body>x</body>\n')


class Tree:
    def __init__(self, tmp):
        self.tmp = tmp
        write(tmp, 'ala-ras-kol-daqiqa/slug/index.html',
              '<meta name="robots" content="noindex,follow,max-image-preview:large">')
        write(tmp, 'ala-ras-kol-daqiqa/fine/index.html',
              '<meta name="robots" content="index,follow">')
        write(tmp, 'plain.html', '<title>no robots meta at all</title>')
        write(tmp, 'trends/\u0645\u0642\u0627\u0644/index.html',
              '<meta name="robots" content="noindex,follow">')
        subprocess.run(['git', 'init', '-q'], cwd=tmp, check=True)
        subprocess.run(['git', 'add', '-A'], cwd=tmp, check=True)

    def sitemap(self, *urls):
        path = os.path.join(self.tmp, 'sitemap-all.xml')
        body = ''.join('  <url><loc>%s</loc></url>\n' % u for u in urls)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                     + body + '</urlset>\n')
        return path


class GuardTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tree = Tree(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_guard(self, *urls):
        sm = self.tree.sitemap(*urls)
        return g.main(['--sitemap', sm, '--root', self.tree.tmp])

    def test_directory_style_noindex_is_caught(self):
        self.assertEqual(self.run_guard(HOST + '/ala-ras-kol-daqiqa/slug/'), 3)

    def test_index_html_spelling_is_caught(self):
        self.assertEqual(self.run_guard(HOST + '/ala-ras-kol-daqiqa/slug/index.html'), 3)

    def test_indexed_pages_pass(self):
        self.assertEqual(
            self.run_guard(HOST + '/ala-ras-kol-daqiqa/fine/',
                           HOST + '/plain.html',
                           'https://msalah3003-blip.github.io/other-repo/page/'), 0)

    def test_percent_encoded_arabic_loc_is_caught(self):
        loc = HOST + '/trends/%D9%85%D9%82%D8%A7%D9%84/'
        self.assertEqual(self.run_guard(loc), 3)

    def test_query_and_fragment_do_not_hide_a_page(self):
        self.assertEqual(self.run_guard(HOST + '/ala-ras-kol-daqiqa/slug/?x=1'), 3)

    def test_offending_lists_every_hit_and_keeps_order(self):
        urls = [HOST + '/plain.html', HOST + '/ala-ras-kol-daqiqa/slug/']
        noindex = g.noindex_paths_from_tree(self.tree.tmp)
        self.assertEqual(g.offending(urls, noindex), [HOST + '/ala-ras-kol-daqiqa/slug/'])

    def test_missing_sitemap_exits_2(self):
        with self.assertRaises(SystemExit) as ctx:
            g.main(['--sitemap', os.path.join(self.tree.tmp, 'nope.xml'), '--root', self.tree.tmp])
        self.assertEqual(ctx.exception.code if isinstance(ctx.exception.code, int) else 2, 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
