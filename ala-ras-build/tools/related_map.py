#!/usr/bin/env python3
"""اختيار «صفحات ذات صلة» من خريطة محسوبة، بدل «نفس القسم + الأحدث».

الخريطة في `ala-ras-build/data/related-map.json`: {slug: [slug, slug, slug]}.
اتحسبت من نص الصفحات نفسها (عنوان + عنوان رئيسي + slug)، والقاعدة:
مصطلحين مميزين مشتركين على الأقل، أو نفس القسم + مصطلح مشترك، أو تشابه ≥ 0.40.
أي صفحة مش في الخريطة بترجع None، والرندر بيرجع للقاعدة القديمة.

الاستخدام:
    from related_map import pick
    related = pick(a['slug'], others) or old_rule(...)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_PATH = os.path.join(os.path.dirname(HERE), 'data', 'related-map.json')
_CACHE = {}


def load(path=MAP_PATH):
    if path not in _CACHE:
        try:
            with open(path, encoding='utf-8') as f:
                _CACHE[path] = json.load(f)
        except FileNotFoundError:
            _CACHE[path] = {}
    return _CACHE[path]


def pick(slug, others, n=3):
    """بيرجع لحد n صفحة من others بترتيب الخريطة. None لو الصفحة مش في الخريطة."""
    m = load()
    want = m.get(slug)
    if not want:
        return None
    by_slug = {x['slug']: x for x in others}
    out = [by_slug[s] for s in want if s in by_slug]
    return out[:n] or None
