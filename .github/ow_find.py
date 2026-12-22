#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add an in-page find bar to a section index that has grown past scanning.

The bar is chrome, not content: one search field, one live count, and a filter
that hides the list items that do not match. It is added only to pages listed
below, only where the list is long enough that a reader has to hunt.

  python3 .github/ow_find.py            # add where missing
  python3 .github/ow_find.py --check    # exit 1 if any page is missing the bar
"""
import os, re, sys

# page -> CSS selector list naming the lists this bar filters
PAGES = {
    "ashum": "section#all-pages ul, #all-pages ul",
    "news": ".grid, ul.article-list",
    "awraq": "ul.docs",
}

MARK = 'id="ow-q"'

BLOCK = """<div class="ow-find" role="search">
<style>
.ow-find{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0 10px}}
.ow-find input{{flex:1 1 240px;min-width:0;padding:10px 12px;border:1px solid #c9d3d0;border-radius:10px;
  font:inherit;background:#fff;color:#12211d}}
.ow-find input:focus{{outline:2px solid #0b6b52;outline-offset:1px}}
.ow-find .ow-n{{font:inherit;font-size:.92rem;color:#3c4a46;white-space:nowrap}}
.ow-hide{{display:none !important}}
</style>
<input id="ow-q" type="search" autocomplete="off" data-ow-scope="{scope}" placeholder="ابحث في هذه الصفحة" aria-label="ابحث في هذه الصفحة">
<span class="ow-n" id="ow-n" aria-live="polite"></span>
</div>
<script>
(function(){{
  function init(){{
  var box=document.getElementById('ow-q'), out=document.getElementById('ow-n');
  if(!box||!out) return;
  var scope=box.getAttribute('data-ow-scope')||'';
  var items=[], seen=[];
  scope.split(',').forEach(function(sel){{
    var c=document.querySelector(sel.trim());
    if(!c||seen.indexOf(c)>=0) return;
    seen.push(c);
    var lis=[].slice.call(c.querySelectorAll('li'));
    var units=lis.length?lis:[].slice.call(c.querySelectorAll('article,.card'));
    items=items.concat(units);
  }});
  items=items.filter(function(e){{return e.querySelector('a')}});
  if(!items.length) return;
  var total=items.length;
  function norm(s){{
    return (s||'').replace(/[\\u064B-\\u065F\\u0670\\u06D6-\\u06ED]/g,'')
      .replace(/[\\u0623\\u0625\\u0622]/g,'\\u0627').replace(/\\u0649/g,'\\u064A')
      .replace(/\\u0629/g,'\\u0647').replace(/\\u0640/g,'').toLowerCase();
  }}
  var text=items.map(function(e){{return norm(e.textContent)}});
  function apply(){{
    var q=norm(box.value.trim());
    var shown=0;
    items.forEach(function(e,i){{
      var hit=!q||text[i].indexOf(q)>=0;
      e.classList.toggle('ow-hide',!hit);
      if(hit) shown++;
    }});
    out.textContent=q?(shown+' من '+total):(total+' عنصر');
  }}
  box.addEventListener('input',apply);
  out.textContent=total+' عنصر';
  }}
  // The bar sits above the list it filters, so the list is not parsed yet when
  // this runs. Wait for the document, then wire it up.
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',init);
  else init();
}})();
</script>
"""


def main():
    check = "--check" in sys.argv
    missing, added = [], []
    for page, scope in PAGES.items():
        p = os.path.join(page, "index.html")
        if not os.path.exists(p):
            missing.append(p)
            continue
        s = open(p, encoding="utf-8").read()
        if MARK in s:
            if check:
                continue  # already carries the bar
            s = re.sub(r'<div class="ow-find".*?</script>\n?', '', s, count=1, flags=re.S)
        m = re.search(r"<(ul|ol)[^>]*>", s)
        anchor = None
        for sel in scope.split(","):
            sel = sel.strip()
            tag = re.match(r"[a-z]+", sel)
            cls = re.search(r"\.([\w-]+)", sel)
            idm = re.search(r"#([\w-]+)", sel)
            if idm:
                mm = re.search(r'<[a-z]+[^>]*id="' + re.escape(idm.group(1)) + r'"[^>]*>', s)
                if mm:
                    after = s[mm.end():]
                    u = re.search(r"<(ul|ol)[^>]*>", after)
                    if u:
                        anchor = mm.end() + u.start()
                        break
            if cls:
                mm = re.search(r'<[a-z]+[^>]*class="[^"]*\b' + re.escape(cls.group(1)) + r'\b[^"]*"[^>]*>', s)
                if mm:
                    anchor = mm.start()
                    break
        if anchor is None:
            missing.append(p)
            continue
        # Guard: the bar must sit on the page's main list, not on a side block
        # that happens to match the selector. Two pages shipped with the bar on
        # a three-item promo list before this check existed.
        def anchored_lis(fragment):
            return len([m for m in re.finditer(r"<li[^>]*>(.*?)</li>", fragment, re.S) if "<a " in m.group(1)])

        lists = []
        for mm in re.finditer(r"<(ul|ol)[^>]*>", s):
            tail = s[mm.start():]
            end = tail.find("</" + mm.group(1) + ">")
            lists.append(anchored_lis(tail[: end if end > 0 else len(tail)]))
        biggest = max(lists) if lists else 0
        scoped = anchored_lis(s[anchor: s.find("</ul>", anchor) + 5]) if "</ul>" in s[anchor:] else 0
        if biggest and scoped < biggest * 0.7:
            print(f"refused {p}: the scoped list has {scoped} linked items, the page's biggest has {biggest}")
            missing.append(p)
            continue
        block = BLOCK.format(scope=scope)
        s2 = s[:anchor] + block + s[anchor:]
        added.append(p)
        if not check:
            open(p, "w", encoding="utf-8").write(s2)
    for p in added:
        print(("would add" if check else "added") + ": " + p)
    for p in missing:
        print("no list found: " + p)
    print(f"{len(added)} page(s) {'missing the bar' if check else 'updated'}")
    if check and added:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
