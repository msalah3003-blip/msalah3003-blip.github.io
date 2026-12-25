#!/usr/bin/env python3
"""The duplicate verdict must not veto a story on its own.

Measured 26 Dec on the 18:09:46Z feed: 17 of 44 rows sat under verdict CHECK with a mean title overlap
of 0.07 and a maximum of 0.11, comparing unrelated stories - a baby born in flight against a report on
BBC bomb-making instructions. The verdict was never a duplicate; it was the checker comparing a news
story with a title the network had already planned.

The test reads the real decision functions out of trends-publish.py rather than re-implementing them, so
a change to the publisher that this test does not know about fails here instead of in the feed. The
three "not a duplicate" rows are the real titles and the real overlaps from that feed.

Run: python3 empire-app/tools/test_trends_publish_dupcheck.py
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHER = os.path.join(HERE, "trends-publish.py")

WANTED = ("dup_overlap", "dup_blocking", "dup_note")


def load_functions(path=PUBLISHER):
    """Pull the duplicate-decision functions (and the constant they read) out of the publisher."""
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    parts = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANTED:
            parts.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "DUP_BLOCK_OVERLAP":
                    parts.append(ast.get_source_segment(src, node))
    missing = [n for n in WANTED if ("def %s(" % n) not in "\n".join(parts)]
    if missing:
        raise SystemExit("publisher no longer defines: %s" % ", ".join(missing))
    if "DUP_BLOCK_OVERLAP" not in "\n".join(parts):
        raise SystemExit("publisher no longer defines DUP_BLOCK_OVERLAP")
    ns = {"os": os}
    exec("\n\n".join(parts), ns)
    return ns


def item(verdict, overlap=None, matched="a story"):
    dc = {"verdict": verdict}
    if overlap is not None:
        dc["title_overlap"] = overlap
    if matched is not None:
        dc["match"] = {"title": matched}
    return {"dupcheck": dc}


CASES = [
    # (label, item, should_block)
    ("baby born in flight vs BBC bomb report, overlap 0.0",
     item("CHECK", 0.0, "جروك وجيميني أعطيا بي بي سي تعليمات صنع قنبلة"), False),
    ("Alexandria engineering delegation vs an AI fatwa piece, overlap 0.0",
     item("CHECK", 0.0, "ليه ما تسألش تطبيق ذكاء اصطناعي عن فتوى؟"), False),
    ("price map vs an explainer on inflation, overlap 0.067",
     item("CHECK", 0.067, "ما هو التضخم؟ ولماذا ترتفع الأسعار"), False),
    ("child labour case vs a child labour explainer, overlap 0.111",
     item("CHECK", 0.111, "إيه اللي بيخلي طفل يشتغل في القاهرة"), False),
    ("the same story twice, overlap 0.5", item("CHECK", 0.5, "نفس العنوان"), True),
    ("the same story twice, overlap 0.9", item("CHECK", 0.9, "نفس العنوان"), True),
    ("a verdict with no number keeps the old behaviour", item("CHECK", None), True),
    ("already taken", item("TAKEN", 0.02), True),
    ("clear", item("CLEAR"), False),
    ("no duplicate block at all", {}, False),
]


def main():
    ns = load_functions()
    blocking = ns["dup_blocking"]
    note = ns["dup_note"]
    failures = []
    for label, it, want in CASES:
        got = blocking(it)
        mark = "ok  " if got == want else "FAIL"
        if got != want:
            failures.append(label)
        print("%s %-58s blocked=%s expected=%s" % (mark, label, got, want))
        if want and got:
            n = note(it)
            if not n:
                failures.append(label + " (no note)")
                print("     FAIL no dupcheck_note for a blocked row")
    print("\n%d/%d passed" % (len(CASES) - len(failures), len(CASES)))
    if failures:
        print("failed: %s" % "; ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
