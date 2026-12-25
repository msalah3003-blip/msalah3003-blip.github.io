#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tracks.py — يبني قسم «مسارات العمل» في coordination/index.html من coordination/TRACKS.md.

بيتقرا وقت البناء (من pages.yml) وبيتشغّل يدوي كمان. مفيش مسار مكتوب بالإيد في HTML:
كل مسار جديد يتضاف في TRACKS.md وبس.

  python3 .github/tracks.py            # من جذر الريبو
"""
import html
import os
import re
import sys

SRC = os.path.join("coordination", "TRACKS.md")
IDX = os.path.join("coordination", "index.html")


def rows():
    if not os.path.exists(SRC):
        print("::warning::TRACKS.md not found; leaving the section alone")
        return None
    out = []
    for line in open(SRC, encoding="utf-8").read().split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            continue
        c = [x.strip() for x in s.strip("|").split("|")]
        if len(c) < 4 or c[0] in ("#", "---") or set(c[0]) <= set("-: "):
            continue
        out.append(c)
    return out


def card(r):
    e = lambda x: html.escape(x.replace("`", ""), quote=False)
    no_owner = "مش متحدد" in r[2]
    chip = '<span class="chip warn">من غير صاحب</span>' if no_owner else ""
    return ('<li class="card"><div class="row"><span class="chip id">' + e(r[0]) + "</span>" + chip +
            '<span class="date">' + e(r[3]) + "</span></div>" +
            '<div class="body"><b>' + e(r[1]) + "</b></div>" +
            '<div class="row small"><span class="who"><span class="lbl">صاحبه</span> <b class="agent">' +
            e(r[2]) + "</b></span></div></li>")


def main():
    rs = rows()
    if rs is None:
        return 0
    if not os.path.exists(IDX):
        print("::warning::index.html not found")
        return 0
    idx = open(IDX, encoding="utf-8").read()
    parent = ""
    m = re.search(r"\*\*(١٢[^\n*]*)\*\*", open(SRC, encoding="utf-8").read())
    if m:
        parent = m.group(1).strip()
    no_owner = sum(1 for r in rs if "مش متحدد" in r[2])
    sec = ('  <section class="sec" id="tracks">\n'
           '      <div class="sec-head">\n'
           '        <h2>مسارات العمل <span class="count" id="count-tracks">' + str(len(rs)) + '</span></h2>\n'
           '        <a class="filelink" href="https://github.com/msalah3003-blip/msalah3003-blip.github.io/blob/main/coordination/TRACKS.md" target="_blank" rel="noopener">TRACKS.md</a>\n'
           '      </div>\n'
           '      <p class="hint">' + (html.escape(parent, quote=False) + " — فوق كل المسارات · " if parent else "") +
           'مسارات من غير صاحب: ' + str(no_owner) + ' · الأنظمة الخمسة جزء من المسارات دي</p>\n'
           '      <ul class="list" id="list-tracks">' + "".join(card(r) for r in rs) + '</ul>\n'
           '  </section>\n')
    if 'id="tracks"' in idx:
        idx2 = re.sub(r'\s*<section class="sec" id="tracks">.*?</section>\n', "\n" + sec, idx, count=1, flags=re.S)
        action = "replaced"
    else:
        i = idx.find('<section class="sec" id="systems"')
        if i < 0:
            print("::warning::systems section not found; cannot place the tracks section")
            return 0
        idx2 = idx[:i] + sec + "  " + idx[i:]
        action = "inserted"
    if idx2 == idx:
        print("tracks: unchanged (%d rows)" % len(rs))
        return 0
    open(IDX, "w", encoding="utf-8").write(idx2)
    print("tracks: %s · %d rows · %d without an owner · index.html %d -> %d bytes"
          % (action, len(rs), no_owner, len(idx.encode()), len(idx2.encode())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
