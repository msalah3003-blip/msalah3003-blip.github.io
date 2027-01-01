#!/usr/bin/env python3
"""Render an optional second picture (or an embedded video) inside the article body.

The record carries it under `langs.ar.media`:

    "media": {
      "file": "img/<slug>-b1-1200.webp",      # local, under the served tree
      "widths": [400, 800, 1200],              # optional, defaults to these
      "alt": "وصف الصورة نفسها",
      "caption": "سطر تحت الصورة يقول إيه اللي فيها",
      "credit": "اسم المصوّر · رخصة CC BY-SA 4.0",
      "source_page": "https://commons.wikimedia.org/wiki/File:..."
    }

or, for a video (only a clip of the same event, from an official channel):

    "media": {"video": "https://www.youtube-nocookie.com/embed/VIDEOID",
              "caption": "...", "credit": "القناة الرسمية على يوتيوب"}

Rules this encodes: a picture needs alt text that describes it, a visible credit,
and a link to its source page; a video is embedded through youtube-nocookie with
a reserved 16:9 box so it cannot shift the layout, and `loading="lazy"`.

The figure goes after the third paragraph, or at the end when the body is short.
Idempotent: anchors asserted, second run changes nothing.
Run from the repository root:  python3 .github/body_media.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
RN = os.path.join(ROOT, "ala-ras-build", "tools", "render_new.py")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "ala-extra.css")

RN_OLD = """        "angle": ar.get("angle", ""),"""

RN_NEW = """        "media": ar.get("media") or None,
        "angle": ar.get("angle", ""),"""

RD_OLD = """    if not a.get('sensitive'):
        prose.append(adsense_unit(lazy=True))"""

RD_NEW = """    # \u0635\u0648\u0631\u0629 \u062a\u0627\u0646\u064a\u0629 \u0623\u0648 \u0641\u064a\u062f\u064a\u0648 \u0645\u062f\u0645\u062c \u0641\u064a \u0627\u0644\u0645\u062a\u0646: \u0628\u062a\u062a\u062d\u0637 \u0628\u0639\u062f \u0627\u0644\u0641\u0642\u0631\u0629 \u0627\u0644\u062a\u0627\u0644\u062a\u0629\u060c \u0623\u0648 \u0641\u064a \u0627\u0644\u0622\u062e\u0631 \u0644\u0648 \u0627\u0644\u0646\u0635 \u0642\u0635\u064a\u0631.
    # \u0627\u0644\u0641\u064a\u062f\u064a\u0648 \u0628\u0645\u0631\u0628\u0639 16:9 \u0645\u062d\u062c\u0648\u0632 \u0642\u0628\u0644 \u0627\u0644\u062a\u062d\u0645\u064a\u0644 \u0639\u0634\u0627\u0646 \u0645\u0627\u064a\u062d\u0635\u0644\u0634 \u0625\u0632\u0627\u062d\u0629\u060c \u0648lazy \u0639\u0634\u0627\u0646 \u0645\u0627\u064a\u062a\u062d\u0645\u0644\u0634 \u063a\u064a\u0631 \u0644\u0645\u0627 \u064a\u0642\u0631\u0628 \u0645\u0646 \u0627\u0644\u0634\u0627\u0634\u0629.
    body_media = ''
    _m = a.get('media') or {}
    if _m.get('video'):
        body_media = ('<figure class="bodyvid"><div class="vbox">'
                      f'<iframe src="{attr(_m["video"])}" title="{attr(_m.get("caption") or "\\u0641\\u064a\\u062f\\u064a\\u0648")}" '
                      'loading="lazy" frameborder="0" allow="accelerometer; clipboard-write; encrypted-media; '
                      'gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
                      f'<figcaption>{esc(_m.get("caption") or "")}'
                      + (f' · <span class="credit">{esc(_m.get("credit"))}</span>' if _m.get('credit') else '')
                      + '</figcaption></figure>')
    elif _m.get('file'):
        _src = esc(_m['file'])
        _w = _m.get('widths') or [400, 800, 1200]
        _base = _m['file'].rsplit('-', 1)[0]
        _srcset = ', '.join(f'{prefix}{_base}-{w}.webp {w}w' for w in _w)
        body_media = ('<figure class="bodyfig">'
                      f'<img src="{prefix}{_src}" srcset="{_srcset}" '
                      f'sizes="(max-width:760px) 100vw, 720px" width="{_w[-1]}" height="{(int(_w[-1])*2)//3}" '
                      f'alt="{attr(_m.get("alt") or _m.get("caption") or "")}" loading="lazy" decoding="async"/>'
                      f'<figcaption>{esc(_m.get("caption") or "")}'
                      + (f' · <span class="credit">{esc(_m.get("credit"))}</span>' if _m.get('credit') else '')
                      + (f' · <a href="{attr(_m["source_page"])}" rel="noopener nofollow" target="_blank">\u0635\u0641\u062d\u0629 \u0627\u0644\u0645\u0635\u062f\u0631</a>'
                         if _m.get('source_page') else '')
                      + '</figcaption></figure>')
    if body_media:
        _at = 3 if len(paras) > 4 else len(paras)
        _parts = []
        for _i, _p in enumerate(prose):
            _parts.append(_p)
        # \u0628\u0646\u062d\u0633\u0628 \u0645\u0648\u0636\u0639 \u0627\u0644\u0625\u062f\u062e\u0627\u0644 \u0628\u0639\u062f \u0639\u062f\u062f \u0641\u0642\u0631\u0627\u062a \u0645\u0634 \u0628\u0639\u062f \u0639\u062f\u062f \u0639\u0646\u0627\u0635\u0631\u060c \u0644\u0623\u0646 \u0641\u064a \u0639\u0646\u0627\u0635\u064a\u0631 \u0625\u0639\u0644\u0627\u0646 \u0648\u0627\u0642\u062a\u0628\u0627\u0633 \u0645\u062a\u062f\u0627\u062e\u0644\u0629.
        _seen = 0
        _ins = None
        for _i, _p in enumerate(prose):
            if _p.startswith('<p'):
                _seen += 1
                if _seen == _at:
                    _ins = _i + 1
                    break
        if _ins is None:
            _ins = len(prose)
        prose.insert(_ins, body_media)

    if not a.get('sensitive'):
        prose.append(adsense_unit(lazy=True))"""

CSS_BLOCK = """
/* صورة تانية أو فيديو داخل المتن — بعرض النص نفسه، وبكابشن فيه credit ومصدر. */
.prose .bodyfig,.prose .bodyvid{margin:clamp(22px,2.6vw,32px) 0}
.prose .bodyfig img{width:100%;height:auto;border-radius:2px;display:block}
.prose .bodyfig figcaption,.prose .bodyvid figcaption{margin-top:9px;font-family:var(--ui);
  font-size:12px;line-height:1.7;color:var(--muted)}
.prose .bodyfig figcaption .credit,.prose .bodyvid figcaption .credit{color:var(--ink-2)}
.prose .bodyfig figcaption a{color:var(--ink-2);text-decoration:underline;
  text-decoration-color:var(--rule-2, #e6e1d6)}
.prose .bodyvid .vbox{position:relative;padding-top:56.25%;background:#0d0d0d;border-radius:2px;overflow:hidden}
.prose .bodyvid .vbox iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
"""


def patch(path, old, new, marker):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker in src:
        print(os.path.basename(path) + ": already patched")
        return
    if old not in src:
        sys.exit("::error::anchor not found in %s" % os.path.basename(path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new, 1))
    print(os.path.basename(path) + ": patched")


def main():
    # إصلاح: النسخة الأولى كتبت srcset من غير prefix، فالمتصفح كان بيطلب /slug/img/… وياخد 404.
    with open(RD, encoding="utf-8") as f:
        _src = f.read()
    if _src.count("f'{_base}-{w}.webp {w}w'") == 1:
        _src = _src.replace("f'{_base}-{w}.webp {w}w'", "f'{prefix}{_base}-{w}.webp {w}w'", 1)
        with open(RD, "w", encoding="utf-8") as f:
            f.write(_src)
        print("render_design.py: srcset repaired with the page prefix")
    patch(RN, RN_OLD, RN_NEW, '"media": ar.get("media")')
    patch(RD, RD_OLD, RD_NEW, "body_media = ''")
    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    if ".bodyfig" in css:
        print("ala-extra.css: styles already present")
    else:
        with open(CSS, "a", encoding="utf-8") as f:
            f.write(CSS_BLOCK)
        print("ala-extra.css: styles appended")


if __name__ == "__main__":
    main()
