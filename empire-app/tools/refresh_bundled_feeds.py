#!/usr/bin/env python3
"""Refresh the feeds bundled inside the app, once a day.

The app carries its data, so a new number reaches the phone only through a new APK. That is the
owner's chosen design: nothing about his project sits on a public host. The cost is that the bundled
copy ages, so this script refreshes it on a daily cadence and refuses anything that is not a real
measurement.

It refuses when: the source file is missing, its generated_at/read timestamp is older than --max-age
hours, or it carries no channels. A stale or empty file is not copied over a good one.

Usage: refresh_bundled_feeds.py --source /tmp/h8/channel-stats.json [--max-age 30]
"""
import argparse, json, pathlib, shutil, sys
from datetime import datetime, timedelta, timezone

CAIRO = timezone(timedelta(hours=2))
# One source of truth on main, and the app's copy taken from it. The gap engine reads the first;
# the APK carries the second. Writing them in any other order lets the two disagree.
SOURCE_OF_TRUTH = pathlib.Path('empire-app/data/channel-stats.json')
DEST = pathlib.Path('android/app/src/main/assets/feeds/channel-stats.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', required=True)
    ap.add_argument('--dest', default=str(DEST))
    ap.add_argument('--max-age', type=float, default=30)
    a = ap.parse_args()

    src = pathlib.Path(a.source)
    if not src.exists():
        sys.exit('refusing: source missing at %s' % src)
    d = json.loads(src.read_text(encoding='utf-8'))
    ch = d.get('channels') or []
    if not ch:
        sys.exit('refusing: source carries no channels')
    stamp = d.get('generated_at') or ''
    try:
        t = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        if t.tzinfo is None:
            t = t.replace(tzinfo=CAIRO)
    except Exception:
        sys.exit('refusing: source has no usable generated_at (%r)' % stamp)
    age = (datetime.now(CAIRO) - t).total_seconds() / 3600
    if age > a.max_age:
        sys.exit('refusing: source is %.1f hours old (limit %.0f)' % (age, a.max_age))

    truth = SOURCE_OF_TRUTH
    truth.parent.mkdir(parents=True, exist_ok=True)
    if not truth.exists() or truth.read_bytes() != src.read_bytes():
        shutil.copy2(src, truth)
        print('wrote source of truth %s' % truth)

    dest = pathlib.Path(a.dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    before = dest.read_bytes() if dest.exists() else b''
    if before == src.read_bytes():
        print('unchanged · %d channels · %s' % (len(ch), stamp))
        return 0
    shutil.copy2(src, dest)
    print('refreshed %s · %d channels · read %s · %.1f hours old' % (dest, len(ch), stamp, age))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
