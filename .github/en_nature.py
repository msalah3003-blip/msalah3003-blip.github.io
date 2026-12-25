#!/usr/bin/env python3
"""The Nature story gets its English page: attach `en_content` to the record.

`render_new.write_pages()` writes `/<slug>/en/index.html` for any record that
carries `en_content`, so the page is produced by the same build that produces
the Arabic one. Nothing else about the record changes.
Run from the repository root:  python3 .github/en_nature.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REC = os.path.join(ROOT, "ala-ras-build", "editorial",
                   "nature-ai-hallucinated-citations-100000.json")
EN = os.path.join(ROOT, ".github", "en-nature.json")


def main():
    with open(EN, encoding="utf-8") as f:
        en = json.load(f)
    assert en.get("title") and en.get("body") and en.get("sources"), "incomplete en content"
    with open(REC, encoding="utf-8") as f:
        rec = json.load(f)
    if rec.get("en_content") == en:
        print("record already carries this en_content")
        return
    rec["en_content"] = en
    with open(REC, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print("en_content attached: %d paragraphs, %d sources" % (len(en["body"]), len(en["sources"])))


if __name__ == "__main__":
    main()
