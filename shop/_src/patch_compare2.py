import re
p='build.py'
s=open(p,encoding='utf-8').read()

# 1) Buy link only when there is an affiliate/buy url; store page always
old_row = """        trs.append('<tr><th scope="row">%s</th><td>%s%s</td><td>%s</td><td>%s</td>'
                   '<td><a rel="noopener" href="%s">%s</a> · <a rel="sponsored nofollow noopener" href="%s">%s</a></td></tr>' % (
                       bdi(r["store"]), money(r), (" " + e(r["per"])) if r.get("per") else "",
                       '<time datetime="%s">%s</time>%s' % (r["verified_at"], r["verified_at"], "" if is_fresh else ' <span class="ns">(%s)</span>' % e(S["price_stale_tag"])),
                       diff, e(r["url"]), e(S["price_source"]), e(r["buy_url"]), e(S["price_buy"])))"""
new_row = """        links = '<a rel="noopener" href="%s">%s</a>' % (e(r["url"]), e(S["price_source"]))
        if r.get("buy_url"):
            links += ' · <a rel="sponsored nofollow noopener" href="%s">%s</a>' % (e(r["buy_url"]), e(S["price_buy"]))
        trs.append('<tr><th scope="row">%s</th><td>%s%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                       bdi(r["store"]), money(r), (" " + e(r["per"])) if r.get("per") else "",
                       '<time datetime="%s">%s</time>%s' % (r["verified_at"], r["verified_at"], "" if is_fresh else ' <span class="ns">(%s)</span>' % e(S["price_stale_tag"])),
                       diff, links))"""
assert old_row in s
s = s.replace(old_row, new_row)

# 2) Render every product in prices.json, not only shop products
old_loop = '''for p in products:
    match = next((x for x in PRC["products"] if x["slug"] == p["slug"]), None)
    if match:
        path, content = price_page(match)
        PAGES[path] = content'''
new_loop = '''for match in PRC["products"]:
    path, content = price_page(match)
    PAGES[path] = content'''
assert old_loop in s
s = s.replace(old_loop, new_loop)

# 3) price_page: back link + breadcrumb only when it is a shop product
old_back = '''            '<p class="note">%s</p><p>%s</p><p class="source">%s</p></div>') % (
        e(cfg["name"]), p["slug"], e(p["name"]), bdi(p["name"]), e(S["price_lead"]), e(PRC["rule"]["note"]),
        e(S["price_store"]), e(S["price_price"]), e(S["price_checked"]), e(S["price_diff"]), "".join(trs),
        e(verdict), '<a class="btn ghost" href="%s.html">%s</a>' % (p["slug"], e(S["price_back"])), e(PRC["note"]))
    path = "price-%s.html" % p["slug"]
    return path, shell("%s: %s | %s" % (p["name"], S["price_h"], cfg["name"]), S["price_lead"], body, path, "cmpage",
                       crumbs=[(p["name"], p["slug"] + ".html"), (S["price_h"], path)],
                       head_extra='<meta name="robots" content="noindex,follow">\\\\n')'''
new_back = '''            '<p class="note">%s</p><p>%s</p><p class="source">%s</p></div>') % (
        e(cfg["name"]), e(shop_slug), e(p["name"]), bdi(p["name"]), e(S["price_lead"]), e(PRC["rule"]["note"]),
        e(S["price_store"]), e(S["price_price"]), e(S["price_checked"]), e(S["price_diff"]), "".join(trs),
        e(verdict), back, e(PRC["note"]))
    path = "price-%s.html" % p["slug"]
    crumb = [(S["price_h"], path)]
    return path, shell("%s: %s | %s" % (p["name"], S["price_h"], cfg["name"]), S["price_lead"], body, path, "cmpage",
                       crumbs=crumb,
                       head_extra='<meta name="robots" content="noindex,follow">\\\\n')'''
assert old_back in s
s = s.replace(old_back, new_back)

# 4) define shop_slug / back before body, and only index fresh multi-store pages
old_head = '''    if len(fresh) >= 2:
        verdict = S["price_verdict"]'''
new_head = '''    shop_slug = p["slug"] if any(x["slug"] == p["slug"] for x in products) else ""
    back = ('<a class="btn ghost" href="%s.html">%s</a>' % (p["slug"], e(S["price_back"]))) if shop_slug else ""
    indexable = len(fresh) >= 2
    if len(fresh) >= 2:
        verdict = S["price_verdict"]'''
assert old_head in s
s = s.replace(old_head, new_head)

# 5) noindex only when it is not a real multi-store comparison
s = s.replace("""                       head_extra='<meta name="robots" content="noindex,follow">\\\\n')""",
              """                       head_extra=('' if indexable else '<meta name="robots" content="noindex,follow">\\\\n'))""")

open(p,'w',encoding='utf-8').write(s)
print("build.py patched for standalone comparisons")
