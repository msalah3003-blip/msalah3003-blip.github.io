#!/usr/bin/env python3
"""One audio player on the homepage, and no orphan audio files.

Main's call (25 Dec, 11:16): the bulletin player built and verified here stays;
the second daily-brief player that another writer added to the same homepage goes,
because two players for one idea on one page is a defect nobody asked for.

Kept on purpose: the three article players. Their audio is a narration of the
published article, so the article text itself is the transcript — the condition
main set ("a player without a transcript is not a service") is already met, and
the recording is declared in the record's own `audio` field.

Removed: the daily-brief player call in home_page, its data file, and the audio
files no page references.

Run from the repository root:  python3 .github/audio_cleanup.py
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")
DATA = os.path.join(ROOT, "ala-ras-build", "data", "brief-audio.json")
AUDIO = os.path.join(ROOT, "ala-ras-kol-daqiqa", "audio")
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")

OLD = """    _brief = brief_player(prefix)
    if _brief:
        body.append(_brief)
"""

DELETE_FILES = [
    "audio/daily-brief-2026-12-25.mp3",
    "audio/ala-ras-bulletin-2026-12-25.mp3",
]


def referenced(name):
    """هل في كود أو بيانات البناء حاجة لسه بتنتج لينك للملف ده؟

    الفحص على المصدر (ala-ras-build) مش على الصفحات المبنية: الصفحة القديمة لسه
    فيها اللينك لحد ما البناء الجديد يكتبها، ولو اعتمدنا عليها الملف عمره ما هيتشال.
    """
    for base, _dirs, files in os.walk(os.path.join(ROOT, "ala-ras-build")):
        for f in files:
            if not f.endswith((".py", ".json", ".html")):
                continue
            try:
                with open(os.path.join(base, f), encoding="utf-8", errors="ignore") as fh:
                    if name in fh.read():
                        return True
            except OSError:
                continue
    return False


def main():
    with open(RD, encoding="utf-8") as f:
        src = f.read()
    if OLD in src:
        src = src.replace(OLD, "", 1)
        with open(RD, "w", encoding="utf-8") as f:
            f.write(src)
        print("render_design.py: the second homepage player is no longer called")
    else:
        print("render_design.py: already clean")

    if os.path.exists(DATA):
        os.remove(DATA)
        print("removed data/brief-audio.json")

    for rel in DELETE_FILES:
        p = os.path.join(SITE, rel)
        name = os.path.basename(rel)
        if not os.path.exists(p):
            print("already gone:", name)
            continue
        if referenced(name):
            print("KEPT, still referenced by a page:", name)
            continue
        os.remove(p)
        print("deleted:", name)

    left = sorted(f for f in os.listdir(AUDIO) if f.endswith(".mp3")) if os.path.isdir(AUDIO) else []
    print("audio files left:", len(left), left)


if __name__ == "__main__":
    main()
