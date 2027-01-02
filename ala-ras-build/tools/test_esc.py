#!/usr/bin/env python3
"""Regression guard for quote escaping in both Blogger image generators.

Run from the repository root with: python3 test_esc.py
"""
from html.parser import HTMLParser
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[2]   # repo root: the test lives in ala-ras-build/tools/
BASELINE_COMMIT = "2417d5a565ddf963053bd26317af7340592873d8"
ALT_TEXT = 'A description with a "quoted phrase", plus <angle brackets> & ampersand.'
IMAGE_PATH = "images/escape-test.webp"


class ImageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            self.images.append((dict(attrs), self.get_starttag_text()))


def fail(message):
    raise SystemExit("FAIL: " + message)


def load_module(name, path):
    spec = spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        fail("cannot load " + str(path))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_baseline_module(name, relpath, current_path):
    """Use the actual parent-commit source when available in the local Git history."""
    try:
        result = subprocess.run(
            ["git", "show", BASELINE_COMMIT + ":" + relpath],
            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    module = types.ModuleType(name)
    module.__file__ = str(current_path)
    exec(compile(result.stdout, str(current_path), "exec"), module.__dict__)
    return module


def sample_record():
    return {
        "slug": "escape-test",
        "property": "ala-ras-kol-daqiqa",
        "published_at": "2027-01-02T00:00:00+02:00",
        "image": {
            "src": IMAGE_PATH,
            "alt": ALT_TEXT,
            "credit": "test",
            "original_width": 1200,
            "original_height": 675,
        },
        "langs": {
            "ar": {
                "title": "اختبار تهريب الاقتباس",
                "dek": "",
                "body": [],
            }
        },
    }


def generate(module, generator):
    record = sample_record()
    if hasattr(module, "origin_page_is_live"):
        module.origin_page_is_live = lambda _url: False
    if generator == "blogger.py":
        return module.payload(record)["content"]
    return module.payload_for(record, host="ala-ras-kol-daqiqa")["content"]


def parse_image(html):
    parser = ImageParser()
    parser.feed(html)
    parser.close()
    if len(parser.images) != 1:
        fail("expected one generated image, got %d" % len(parser.images))
    attrs, tag = parser.images[0]
    if not tag or not tag.endswith(">"):
        fail("generated img start tag does not end with >")
    return attrs, tag


def assert_current_output(name, html):
    attrs, tag = parse_image(html)
    if attrs.get("alt") != ALT_TEXT:
        fail(name + ": parsed alt differs from the source description")
    if "&quot;" not in tag:
        fail(name + ": quote is not HTML-escaped in the alt attribute")


def legacy_esc(value):
    """The esc() behavior in 84d5bcf2's parent, used if shallow history is absent."""
    return (value or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def assert_legacy_failure(name, html):
    attrs, tag = parse_image(html)
    if "&quot;" in tag or attrs.get("alt") == ALT_TEXT:
        fail(name + ": negative control did not reproduce the unescaped-quote bug")


def main():
    modules = [
        ("ala-ras-build/tools/blogger.py", "blogger.py"),
        ("empire-app/tools/blogspot_publish.py", "blogspot_publish.py"),
    ]
    for relpath, name in modules:
        source_path = ROOT / relpath
        if not source_path.is_file():
            fail("missing generator: " + relpath)
        current = load_module("current_" + name.replace(".py", ""), source_path)
        assert_current_output(name, generate(current, name))

        baseline = load_baseline_module("baseline_" + name.replace(".py", ""), relpath, source_path)
        if baseline is None:
            # The only relevant change in 84d5bcf2 was esc() in these files.
            baseline = current
            baseline.esc = legacy_esc
        assert_legacy_failure(name, generate(baseline, name))

    print("PASS: both current generators escape quoted alt text; the pre-fix control reproduces the broken attribute")


if __name__ == "__main__":
    main()
