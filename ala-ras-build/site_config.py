# -*- coding: utf-8 -*-
"""Per-site config for the publishing engine (main 31/12 20:28).

Rule: one JSON file per prefix under config/sites/<prefix>.json, so adding a site is
a file, not an edit to the engine. ala-ras-kol-daqiqa is config #1 and its values are
byte-identical to the constants that used to be hardcoded here.

Selected by, in order: --site <prefix>, env SITE_PREFIX, else "ala-ras-kol-daqiqa".
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CONFIG_DIR = os.path.join(REPO, "config", "sites")
DEFAULT_PREFIX = "ala-ras-kol-daqiqa"

# The values that were hardcoded before this module existed. Kept as the fallback so a
# missing or unreadable config can never change how ala-ras builds.
_FALLBACK = {
    "prefix": "ala-ras-kol-daqiqa",
    "brand": "على رأس كل دقيقة",
    "site": "https://msalah3003-blip.github.io",
    "editorial_dir": "ala-ras-build/editorial",
    "feed_set": "data/trends/latest.json",
}


def load(prefix=None):
    prefix = prefix or os.environ.get("SITE_PREFIX") or DEFAULT_PREFIX
    cfg = dict(_FALLBACK)
    path = os.path.join(CONFIG_DIR, prefix + ".json")
    try:
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    cfg["prefix"] = cfg.get("prefix") or prefix
    cfg["site"] = (cfg.get("site") or _FALLBACK["site"]).rstrip("/")
    cfg["base"] = cfg["site"] + "/" + cfg["prefix"]
    return cfg


def base(prefix=None):
    return load(prefix)["base"]


def brand(prefix=None):
    return load(prefix)["brand"]
