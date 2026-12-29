#!/usr/bin/env python3
"""Run the publisher end to end on a tiny payload before spending twenty minutes of engine work on it.

26 Dec: a commit of mine put a constant 300 lines below the place that read it. The engine ran for
twenty minutes, published, and then the workflow died at the commit step with a NameError that the log
presented as a push rejection. The unit tests all passed, because they read functions out of the file
with ast and never ran the file. This runs the file.

It builds a throwaway tree with the four inputs the publisher reads, runs it as a subprocess, and checks
the feed it wrote. No network: the sources carry no URL and the fetch cap is zero, so a probe returns
immediately and the row is kept.

Run: python3 empire-app/tools/test_trends_publish_smoke.py
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHER = os.path.join(HERE, "trends-publish.py")
FAILS = []


def check(label, ok):
    print("%s %s" % ("ok  " if ok else "FAIL", label))
    if not ok:
        FAILS.append(label)


def now_iso(hours=0.0):
    import datetime
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_tree(root):
    os.makedirs(os.path.join(root, ".engine", "data"), exist_ok=True)
    os.makedirs(os.path.join(root, "data", "trends"), exist_ok=True)
    os.makedirs(os.path.join(root, "empire-app", "tools"), exist_ok=True)
    items = [
        {"title_ar": "خبر طازة للاختبار", "title": "fresh test story", "topic_id": "smoke-fresh",
         "field": "world", "outlets": ["a", "b"], "outlet_count": 2, "source_url": "",
         "published_at": now_iso(0.5), "story_first_seen": now_iso(0.25), "languages": ["ar"]},
        {"title_ar": "خبر قديم للاختبار", "title": "old test story", "topic_id": "smoke-old",
         "field": "world", "outlets": ["a", "b"], "outlet_count": 2, "source_url": "",
         "published_at": now_iso(20), "story_first_seen": now_iso(19), "languages": ["ar"]},
    ]
    # the publisher refuses to run without the engine's own state files, on purpose: a green publish
    # that carried yesterday's translations would be worse than a red one.
    json.dump({"schema": "trends.topics/1", "count": 0, "topics": {}},
              open(os.path.join(root, ".engine", "data", "topics.json"), "w", encoding="utf-8"))
    json.dump({}, open(os.path.join(root, ".engine", "data", "translations.json"), "w", encoding="utf-8"))
    json.dump({"generated_at": now_iso(0.1), "items": items},
              open(os.path.join(root, ".engine", "data", "latest.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    json.dump({"generated_at": now_iso(3), "items": []},
              open(os.path.join(root, "data", "trends", "latest.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    json.dump({"properties": [{"slug": "akhbar", "language": "العربية", "url": "https://example.invalid/"}]},
              open(os.path.join(root, "empire-app", "tools", "properties.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    json.dump({"schema": "trends.global/1", "fetched_at": now_iso(0.2), "count": 1,
               "age_minutes": {"n": 1, "median": 5, "fastest": 5, "under_60": 1},
               "sources": [{"name": "google-trends", "geo": "EG", "status": 200, "count": 1}],
               "trends": [{"source": "google-trends", "geo": "EG", "term": "اختبار", "traffic": "200+",
                           "published_at": now_iso(0.1), "age_minutes": 5, "link": "https://example.invalid/"}]},
              open(os.path.join(root, "data", "trends", "global.json"), "w", encoding="utf-8"),
              ensure_ascii=False)


def duplicate_dict_keys(path):
    """String keys a dict literal repeats, which Python silently collapses to the last one.

    27 Dec, main 15:16: the brief count was reported under "briefs" twice in the same literal - the
    old shortlist-only count and the new total. The last one won, so the payload said five while the
    items carried twenty-eight. Every unit test passed; the number was simply not the number.
    """
    tree = ast.parse(open(path, encoding="utf-8").read())
    dups = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        seen = set()
        for k in node.keys:
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                if k.value in seen:
                    dups.append((k.value, node.lineno))
                seen.add(k.value)
    return dups


def main():
    root = tempfile.mkdtemp(prefix="smoke-trends-")
    try:
        build_tree(root)
        env = dict(os.environ)
        env.update({"FEED_SOURCE_FETCH_MAX": "0", "FEED_SOURCE_TIMEOUT": "1",
                    "FEED_PROPERTY_TIMEOUT": "1", "FEED_BRIEF_TIMEOUT": "1"})
        p = subprocess.run([sys.executable, PUBLISHER], cwd=root, env=env,
                           capture_output=True, text=True, timeout=120)
        check("the publisher runs to a clean exit", p.returncode == 0)
        if p.returncode != 0:
            print(p.stdout[-1500:])
            print(p.stderr[-1500:])
        out = os.path.join(root, "data", "trends", "latest.json")
        check("it wrote a feed", os.path.exists(out))
        if os.path.exists(out):
            d = json.load(open(out, encoding="utf-8"))
            fe = d.get("feed_enrichment") or {}
            check("the feed carries items", len(d.get("items") or []) > 0)
            check("the speed block is written", isinstance(fe.get("speed"), dict))
            check("the source block is written", isinstance(fe.get("sources"), dict))
            sl = fe.get("shortlist") or {}
            check("the shortlist block carries the age cutoff", sl.get("max_age_hours") == 12.0)
            # the field a reader counts, not the field the publisher hopes it wrote
            briefs_on_items = sum(1 for i in (d.get("items") or []) if i.get("brief"))
            check("the brief count and the brief_max are in the shortlist block",
                  "briefs" in sl and "brief_max" in sl)
            check("the reported brief count equals the briefs a reader can count",
                  sl.get("briefs") == briefs_on_items)
            # 27 Dec: a thin brief was one number with three different causes behind it. The three
            # counters have to reach the feed, or the next cycle again reports "thin" and guesses.
            check("the three causes of a thin brief reach the feed",
                  all(k in sl for k in ("brief_no_facts_extracted", "brief_thin_few_facts",
                                        "brief_thin_single_outlet")))
            # 27 Dec, 19:58: a blocked page and a page with no prose are not the same cause, and
            # neither is a parser that found nothing on a page that had something.
            check("a blocked fetch and a prose-less page are counted apart",
                  "brief_blocked" in sl and "brief_thin_short_page" in sl)
            # 27 Dec, 20:02: the alternate-outlet search was returning nothing and saying nothing.
            # "Google rate-limited us" and "nobody else covered it" are different facts.
            check("the alternate-outlet search reports its own result",
                  isinstance(sl.get("brief_alternates"), dict))
            # 27 Dec, 21:00: main's rule that a republished story is not new news needs a counter,
            # or the next cycle cannot say whether the rule caught anything.
            check("the republished-old count reaches the feed",
                  isinstance(sl.get("republished_old"), int))
            check("the thin-brief causes are counts, not flags",
                  all(isinstance(sl.get(k), int) for k in ("brief_no_facts_extracted",
                                                           "brief_thin_few_facts",
                                                           "brief_thin_single_outlet")))
            dups = duplicate_dict_keys(PUBLISHER)
            check("no dict literal in the publisher repeats a key", not dups)
            if dups:
                print("  repeated keys: %s" % dups[:5])
            check("the global read reaches the feed", (fe.get("global") or {}).get("count") == 1)
            # 27 Dec, 21:40: a fixture that produced no rows made several of these checks pass by
            # agreeing with themselves. The run has to have produced rows before any of it counts.
            check("the fixture produced rows to check", len(d.get("items") or []) > 0)
            it = (d.get("items") or [{}])[0]
            check("each row carries event_at and fetched_at",
                  "event_at" in it and "fetched_at" in it)
            check("each row carries a latency", "latency_minutes" in it)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("\n%d failed" % len(FAILS) if FAILS else "\nsmoke passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
