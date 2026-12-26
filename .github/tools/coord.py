#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قناة التنسيق بين الوكلاء: قفل مؤقت + سجل تعديلات.

الملف مقروء علنًا (raw.githubusercontent.com) — ممنوع أي بيانات شخصية أو أسرار.

    python3 .github/tools/coord.py log   "al-aqeedah/index.html" "edit" "سبب التعديل"
    python3 .github/tools/coord.py lock  "al-aqeedah/index.html" "بيحقن بلوكات إعلان"
    python3 .github/tools/coord.py unlock
    python3 .github/tools/coord.py tail [n]

`tail` بيطبع آخر n سطر من السجل، وكل سكربت بيلد لازم يناديه الأول.
"""

import datetime
import os
import sys

AGENT = "ads"
DEFAULT_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "COORDINATION.md")


def path():
    return os.environ.get("COORD_FILE", DEFAULT_FILE)


def read():
    try:
        with open(path(), encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def write(text):
    # 26/12: التنسيق بقى في الريبو الخاص. الكتابة هنا بقت كتابة في ريبو عام، فاتقفلت.
    # بنرفض بهدوء (exit 0) عشان أي سكربت بينادي log/lock ميقفش، والملف مبيتلمسش.
    print("coord: الكتابة في COORDINATION.md العام اتقفلت — التنسيق بقى في msalah3003-blip/coordination",
          file=sys.stderr)


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


def log(file_changed, action, why):
    text = read().rstrip()
    line = "[%s] [%s] [%s] [%s] %s" % (now(), AGENT, file_changed, action, why)
    write(text + "\n" + line + "\n")
    print(line)


def _table_bounds(lines):
    """(header_index, insert_at) لجدول LIVE LOCKS، أو (None, None)."""
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("|") and ("وكيل" in stripped or "agent" in stripped.lower()):
            for j in range(i + 1, min(i + 4, len(lines))):
                if set(lines[j].strip()) <= set("|-: "):
                    return i, j + 1
            return i, i + 1
    return None, None


def lock(file_path, doing):
    lines = read().splitlines()
    _, at = _table_bounds(lines)
    row = "| %s | %s | %s | %s |" % (AGENT, file_path, now(), doing)
    if at is None:
        print("coord: مفيش جدول LIVE LOCKS في %s — أضف القسم الأول" % path())
        return
    lines.insert(at, row)
    write("\n".join(lines) + "\n")
    print(row)


def unlock():
    lines = read().splitlines()
    kept = [l for l in lines if not (l.strip().startswith("|") and AGENT in l)]
    write("\n".join(kept) + "\n")
    print("unlocked (%d row(s) removed)" % (len(lines) - len(kept)))


def tail(n=50):
    lines = read().splitlines()
    print("\n".join(lines[-int(n):]))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    cmd = sys.argv[1]
    if cmd == "log":
        log(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "")
    elif cmd == "lock":
        lock(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    elif cmd == "unlock":
        unlock()
    elif cmd == "tail":
        tail(sys.argv[2] if len(sys.argv) > 2 else 50)
    else:
        print(__doc__)
        sys.exit(2)
