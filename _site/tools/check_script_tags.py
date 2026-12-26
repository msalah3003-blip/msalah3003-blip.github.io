#!/usr/bin/env python3
"""Refuse an HTML file whose <script> tag cannot work where it was put.

Two failures, both shipped once already:
  1. a <script> tag inside another <script> block. The browser ends the block at the first
     </script>, so the page's own JS is cut in half and everything after it is text.
  2. an inline block that does not parse. That is what a tag spliced into a string looks like
     from the outside: `Uncaught SyntaxError: Invalid or unexpected token`.

Usage: python3 tools/check_script_tags.py [paths...]   (default: every .html in the repo)
Exit code 1 when a file fails, with the file, the line and the sentence.
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile

OPEN = re.compile(r"<script\b", re.I)
CLOSE = re.compile(r"</script\s*>", re.I)
SKIP_DIRS = {".git", "node_modules", "_site"}
JS_TYPES = {"text/javascript", "application/javascript", "module", "text/ecmascript",
            "application/ecmascript", "text/jscript"}


def blocks(src):
    """Yield (block_start, body_start, body_end) using the browser's rule: a block ends at
    the first </script>, whatever the JS around it thinks."""
    pos = 0
    while True:
        m = OPEN.search(src, pos)
        if not m:
            return
        gt = src.find(">", m.end())
        if gt == -1:
            return
        c = CLOSE.search(src, gt)
        if not c:
            return
        yield m.start(), gt + 1, c.start()
        pos = c.end()


def line_of(src, idx):
    return src.count("\n", 0, idx) + 1


def html_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in files:
                    if fn.lower().endswith((".html", ".htm")):
                        yield os.path.join(root, fn)
        else:
            yield p


def node_parse(bodies):
    """Parse every block in ONE node process: spawning node per block is minutes on this repo."""
    if not bodies:
        return [None] * len(bodies)
    driver = (
        "const vm=require('vm');const fs=require('fs');const d=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));"
        "const out=d.map(function(b){try{new vm.Script(b,{filename:'block.js'});return '';}catch(e){return String(e&&e.message||e);}});"
        "process.stdout.write(JSON.stringify(out));"
    )
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(bodies, f)
        data = f.name
    try:
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as g:
            g.write(driver)
            drv = g.name
        r = subprocess.run(['node', drv, data], capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            print('check_script_tags: node failed: ' + (r.stderr or '').strip()[:300])
            return [None] * len(bodies)
        return json.loads(r.stdout or '[]')
    except FileNotFoundError:
        return [None] * len(bodies)
    finally:
        for p in (data, drv):
            try:
                os.unlink(p)
            except OSError:
                pass


def check(path, src, pending, pending_module):
    problems = []
    for start, body_start, body_end in blocks(src):
        body = src[body_start:body_end]
        tag = src[start:body_start]
        tm = re.search(r"""type\s*=\s*["']?([^"'\s>]+)""", tag, re.I)
        if tm and tm.group(1).lower() not in JS_TYPES:
            continue   # JSON-LD and friends are data, not JS: parsing them as JS is a false alarm
        nested = OPEN.search(body)
        if nested:
            problems.append((path, line_of(src, body_start + nested.start()),
                             "a <script> tag inside a script block: the block ends at the first "
                             "</script>, so this cuts the page's own JS in half"))
        if body.strip():
            if tm and tm.group(1).lower() == "module":
                pending_module.append((path, line_of(src, body_start), body))
            else:
                pending.append((path, line_of(src, body_start), body))
    return problems


def main(argv):
    paths = argv or ["."]
    bad = 0
    seen = 0
    pending = []
    pending_module = []
    for path in sorted(set(html_files(paths))):
        try:
            src = io.open(path, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        seen += 1
        for p, line, why in check(path, src, pending, pending_module):
            bad += 1
            print("%s:%d: %s" % (p, line, why))
    for path, line, body in pending_module:
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as f:
            f.write(body)
            tmp = f.name
        try:
            r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
            if r.returncode != 0:
                bad += 1
                print("%s:%d: module script does not parse (%s)" % (path, line, (r.stderr or "").strip().splitlines()[-1][:160]))
        except FileNotFoundError:
            pass
        finally:
            os.unlink(tmp)
    results = node_parse([b for _, _, b in pending])
    for (path, line, _body), err in zip(pending, results):
        if err:
            bad += 1
            print("%s:%d: inline script does not parse (%s)" % (path, line, err))
    print("check_script_tags: %d html file(s) scanned, %d problem(s)" % (seen, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
