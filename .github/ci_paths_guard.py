#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ci_paths_guard.py — ووركفلو عنده فلتر `paths:` لازم يشاهد ملفه.

2026-12-29 02:34 (main): إصلاح في ووركفلو ما بيشغّلش الووركفلو لو ملفه مش في قائمة
`paths:` بتاعته. حصل مع `ala-ras-kol-daqiqa.yml` الليلة: الإصلاح قعد على main من غير
ما أي run ينفذه، والموقع فضل بالنص القديم. ١٣ ووركفلو كانوا كده.

الحارس ده بيفشل لو أي ووركفلو عنده `paths:` وملفه مش في القائمة.
"""
import glob
import os
import sys

try:
    import yaml
except ImportError:  # pragma: no cover - runner always has it
    print("::warning::pyyaml مش موجود — الحارس مش قادر يحكم")
    sys.exit(0)

WORKFLOWS = sorted(glob.glob(".github/workflows/*.yml") + glob.glob(".github/workflows/*.yaml"))
bad = []
checked = 0
for path in WORKFLOWS:
    name = os.path.basename(path)
    try:
        doc = yaml.safe_load(open(path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        bad.append((name, "yaml غير مقروء: %s" % str(e)[:80]))
        continue
    if not isinstance(doc, dict):
        continue
    on = doc.get("on", doc.get(True))
    if not isinstance(on, dict):
        continue
    push = on.get("push")
    if not isinstance(push, dict):
        continue
    paths = push.get("paths")
    if paths is None:
        continue
    checked += 1
    own = ".github/workflows/" + name
    if not any(str(p).strip() == own for p in paths):
        bad.append((name, "ملفه مش في paths:"))

print("ci-paths-guard: %d ووركفلو عنده paths: · %d مخالف" % (checked, len(bad)))
for name, why in bad:
    print("::error title=ci paths::%s -> %s" % (name, why))
if bad:
    sys.exit(1)
print("ci-paths-guard: كل ووركفلو بيشاهد ملفه")
