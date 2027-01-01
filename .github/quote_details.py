#!/usr/bin/env python3
"""Make the pull-quote block interactive: the quote stays visible, the context
and the explanation fold into a <details>.

Records already carry `quote.lead` (why this sentence matters) and
`quote.meaning` (what it means). render_new maps them to `qlead` / `qmean`,
but article_page only printed `qmean` as a flat paragraph. This turns both into
a native disclosure widget: no JavaScript, no layout shift, and the text stays
in the HTML for search engines.

Idempotent: every anchor is asserted, and a second run changes nothing.
Run from the repository root:  python3 .github/quote_details.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "ala-extra.css")

OLD = """        pull = (f'<div class="pull"><span class="qmark">\u201d</span>'
                f'<blockquote>{esc(q["text"])}</blockquote>'
                f'<cite>{cite}</cite>'
                + (f'<p class="mean"><b>\u064a\u0639\u0646\u064a \u0625\u064a\u0647</b>{esc(q.get("qmean") or "")}</p>'
                   if q.get('qmean') else '') + '</div>')
"""

NEW = """        _lead = esc(q.get('qlead') or '')
        _mean = esc(q.get('qmean') or '')
        _fold = ''
        if _lead or _mean:
            _fold = ('<details class="qmore"><summary>'
                     '\u0627\u0642\u0631\u0623 \u0627\u0644\u0633\u064a\u0627\u0642 \u0648\u0627\u0644\u0645\u0639\u0646\u0649</summary>'
                     + (f'<p class="qlead">{_lead}</p>' if _lead else '')
                     + (f'<p class="mean"><b>\u064a\u0639\u0646\u064a \u0625\u064a\u0647</b>{_mean}</p>' if _mean else '')
                     + '</details>')
        pull = (f'<div class="pull"><span class="qmark">\u201d</span>'
                f'<blockquote>{esc(q["text"])}</blockquote>'
                f'<cite>{cite}</cite>' + _fold + '</div>')
"""

CSS_BLOCK = """
/* الاقتباس التفاعلي: النص ظاهر دايمًا، والسياق والمعنى بيتفتحوا بالضغط. */
.pull details.qmore{margin-top:14px;border-top:1px solid var(--rule-2, #e6e1d6);padding-top:10px}
.pull details.qmore summary{font-family:var(--ui);font-size:12px;font-weight:700;color:var(--accent);
  cursor:pointer;list-style:none;display:flex;align-items:center;gap:7px;min-height:44px}
.pull details.qmore summary::-webkit-details-marker{display:none}
.pull details.qmore summary::after{content:"+";font-size:15px;line-height:1;color:var(--accent);
  margin-inline-start:auto;transition:transform .15s ease}
.pull details.qmore[open] summary::after{content:"\\2212"}
.pull details.qmore summary:hover{text-decoration:underline;text-decoration-color:var(--rule-2, #e6e1d6)}
.pull details.qmore .qlead{font-family:var(--body);font-size:16.5px;line-height:1.85;color:var(--ink);
  margin:2px 0 10px}
.pull details.qmore .mean{margin:0}
"""


def main():
    with open(RD, encoding="utf-8") as f:
        src = f.read()
    if 'class="qmore"' in src:
        print("render_design.py: already interactive")
    else:
        if OLD not in src:
            sys.exit("::error::anchor not found in render_design.py — the quote block changed")
        src = src.replace(OLD, NEW, 1)
        with open(RD, "w", encoding="utf-8") as f:
            f.write(src)
        print("render_design.py: quote block is now a <details>")

    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    if ".pull details.qmore" in css:
        print("ala-extra.css: styles already present")
    else:
        with open(CSS, "a", encoding="utf-8") as f:
            f.write(CSS_BLOCK)
        print("ala-extra.css: styles appended")


if __name__ == "__main__":
    main()
