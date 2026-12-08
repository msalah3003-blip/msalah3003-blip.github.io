# Open Shelf template
Run `python3 build.py <id>` from this folder. `global` writes to /shop/. Any other id writes to /shop/<id>/.
New country: copy config/global.json to config/<id>.json and set id, base, lang, dir, country, currency, name, tagline, intro, categories and the `s` strings in that language. Give it data/<id>.products.json with products that country's buyers can read about from the maker.
A product is a plain review until it has an `affiliate` block: {network, url, price:{amount,currency,read_at,source}}. Then the card shows a seller link and the price with its date.
Rules: no product without a maker page read in full; no price without a seller page read that day; no images hot-linked from makers; one stylesheet, no inline styles.
