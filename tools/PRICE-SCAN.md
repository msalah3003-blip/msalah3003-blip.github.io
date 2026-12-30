# Price scan

How the "no price without approval" rule is measured, and what has gone wrong measuring it.

## The rule

A number on a page that reads like a promise to a buyer needs, on the same page:

1. **Attribution** — the page says whose price it is (the store, the maker, the official body).
2. **A read date** — when that number was read from the source. Written by hand it is not a date.
3. **A buy route that says where it goes** — a button that names the store it leaves for.

A price of ours needs Mohammed's word. A price of someone else's needs the three above.
A number that is neither — an example in a calculator, a threshold in a regulation — is not a price
and the rule does not touch it, but it must say what it is.

## Measure from the served page

The served page is the evidence. The repository is not: `adawatik/` and
`khatawat-alsafha/page-19.html` are served under this domain and are **not in this tree**.

    sitemap -> every <loc> -> fetch -> classify -> then READ THE CONTEXT of each hit

## The lesson, in the tool's own head

**العدّ بيتصلح لما تقرا السياق، مش لما توسّع الـregex.**

Three counts on 30 Dec were wrong in the same way — the pattern was narrower than the meaning:

| what was counted | what the pattern missed | the wrong number it produced |
| --- | --- | --- |
| buy buttons | «اشترك في القناة» (subscribe) matched as a buy button | 92 products instead of 50 |
| merchant attribution | `Price read on 2026-12-28` — English, not Arabic | 89 pages "with no source" instead of 39 |
| buy buttons again | `<a>Buy</a>` — the bare word, not "buy now" | 13 pages "with no buy route" that had one |

So: a count is a claim about the site, not about the regex. Read one page of each shape before
trusting any total, and never delete a number on the strength of a pattern alone.
