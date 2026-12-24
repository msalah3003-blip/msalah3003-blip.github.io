#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""genimage.py — illustrations of a kind of place, for the records whose subject is generic.

A generated image is allowed only where the story is about a kind of thing — a data centre aisle, a
lab bench, a trading floor, a stadium at night — and never where it is about a particular person, a
real conflict, or a moment a reader could take the picture for. The refusals below are a code list,
not a note: the desk cannot override them, and gate_images.py imports the same list so a record on it
can never ship a generated picture.

Every generated image carries a visible caption where a photo credit goes: that it is generated and
that it is not a picture of the event. The caption is the credit field, so it renders in the same
figcaption a photograph's credit does, at the same size.

    python3 tools/genimage.py --plan                 # the prompts, one JSON per record
    python3 tools/genimage.py --import-all           # /downloads/gen-<slug>.png -> site variants + record
"""
import argparse
import json
import os
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EDIT = os.path.join(ROOT, "src", "editorial")
IMGDIR = os.path.join(ROOT, "site", "img")
DL = "/downloads"

WIDTHS = (1200, 800, 400)
RATIO = 3 / 2.0

MARK_GENERATED = "صورة مولّدة بالذكاء الاصطناعي"
MARK_NOT_EVENT = "ليست صورة للحدث"
CREDIT = MARK_GENERATED + " — توضيحية و" + MARK_NOT_EVENT
LICENSE = "مولّدة بالذكاء الاصطناعي (لا حقوق طرف ثالث)"

# HARD REFUSALS — a generated picture is never allowed on these records. Each one is one of the
# three lines: a named person, a real conflict or death, or a moment a reader could take as the event.
REFUSE = {
    "mohamed-mounir-death-aswan": "named person, and the story is his death",
    "musk-spacex-2-8b-trump-accounts": "named person",
    "sudan-army-renamed-peoples-armed-forces": "real conflict, a named army and a named general",
    "unicef-gaza-387-children-ceasefire-winter": "children in a current war",
    "starship-flight-16-ship-catch": "a specific launch and catch: a rocket would read as the moment",
    "openai-eim1-agents-virtual-wedding": "a singular event: any photo-like frame claims it happened",
}

# The same three lines as words, so a new record is caught before anyone writes a prompt for it.
REFUSAL_WORDS = ("قتل", "مقتل", "وفيات", "ضحايا", "حرب", "جيش", "قصف", "مجاعة", "أطفال",
                 "child", "children", "killed", "war", "army", "strike", "dead")

# ALLOWED — generic kinds of place. No faces, no logos, no readable text, nothing that names a brand.
ALLOW = {
    "ai-eye-screening-embaba": dict(
        prompt="Ophthalmology clinic: a slit lamp and a fundus camera on a clinic desk, an examiner's "
               "gloved hands adjusting the instrument, the patient out of frame, clean clinical light",
        alt="جهاز فحص قاع العين في عيادة رمد — صورة توضيحية مولّدة",
        must=["رمد", "عين", "عيادة", "slit lamp", "fundus", "clinic"]),
    "ai-lab-equipment-270bn-biotech-value": dict(
        prompt="A biotech laboratory bench: pipettes in a rack, a microplate reader, sample trays, "
               "cool white lab lighting, no people",
        alt="طاولة معمل بأجهزة تحليل — صورة توضيحية مولّدة",
        must=["معمل", "مختبر", "laboratory", "lab", "bench"]),
    "egx30-record-turnover-quarter-august": dict(
        prompt="A trading floor: rows of monitors showing abstract charts, screens deliberately "
               "blurred and unreadable, no people, warm office light",
        alt="قاعة تداول بشاشات — صورة توضيحية مولّدة",
        must=["تداول", "بورصة", "شاشات", "trading", "exchange"]),
    "gta6-record-launch-stock-muted": dict(
        prompt="A modern game controller resting on a wooden desk beside a dark monitor, evening "
               "window light, no branding or lettering visible",
        alt="ذراع تحكم على مكتب — صورة توضيحية مولّدة",
        must=["تحكم", "لعبة", "controller", "game", "console"]),
    "gulf-ai-datacenters-water-energy-cost": dict(
        prompt="A data centre aisle: tall server racks receding into the distance, cable trays "
               "overhead, cool blue indicator lights, polished industrial floor, no people",
        alt="ممر بين رفوف خوادم في مركز بيانات — صورة توضيحية مولّدة",
        must=["بيانات", "خوادم", "data centre", "data center", "server"]),
    "openai-codex-researcher-decisions": dict(
        prompt="An engineer's desk at night: a laptop showing abstract blocks of code with no "
               "readable characters, a notebook, a cup, warm desk lamp, no people",
        alt="مكتب مطوّر عليه حاسوب — صورة توضيحية مولّدة",
        must=["مطوّر", "حاسوب", "كود", "desk", "laptop", "code"]),
    "roblox-ftc-child-safety-lawsuit": dict(
        prompt="A tablet and a game controller on a family living-room table, soft daylight, screen "
               "showing abstract shapes, no people, no branding",
        alt="تابلت وذراع تحكم على طاولة — صورة توضيحية مولّدة",
        must=["تابلت", "تحكم", "tablet", "controller", "game"]),
    "ahli-nassr-super-cup-final-1976-record": dict(
        prompt="An empty football stadium at night under floodlights: green pitch, tiered stands, "
               "no crowd detail, no signage or lettering",
        alt="استاد كرة قدم ليلًا — صورة توضيحية مولّدة",
        must=["استاد", "ملعب", "stadium", "pitch", "football"]),
}

STYLE = (". Editorial documentary photograph, natural available light, 35mm, shallow depth of field, "
         "realistic materials and grain. No text, no lettering, no logos, no brand marks, no watermark, "
         "no readable screens, no identifiable faces.")


def load(slug):
    p = os.path.join(EDIT, slug + ".json")
    if not os.path.exists(p):
        raise SystemExit("no record: " + slug)
    return json.load(open(p, encoding="utf-8")), p


def allowed(slug, rec=None):
    """The single door: a slug passes only if it is curated AND nothing about the record trips a line."""
    if slug in REFUSE:
        return False, REFUSE[slug]
    if slug not in ALLOW:
        return False, "not curated as a generic subject"
    if rec is None:
        rec, _ = load(slug)
    if rec.get("sensitive"):
        return False, "record is flagged sensitive"
    blob = (rec.get("title") or "") + " " + (rec.get("image") or {}).get("alt", "")
    hit = [w for w in REFUSAL_WORDS if w in blob]
    if hit:
        return False, "record text touches a refusal line: " + ", ".join(hit)
    return True, "generic"


def plan():
    out = []
    for slug, spec in ALLOW.items():
        rec, _ = load(slug)
        ok, why = allowed(slug, rec)
        if not ok:
            print("  · skip %-46s %s" % (slug[:46], why), file=sys.stderr)
            continue
        out.append({"slug": slug, "prompt": spec["prompt"] + STYLE,
                    "filename": "gen-%s.png" % slug, "aspect_ratio": "3:2"})
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print("", file=sys.stderr)
    print("  · %d prompts" % len(out), file=sys.stderr)


def variants(slug, src):
    im = Image.open(src).convert("RGB")
    w = 1200
    h = int(round(w / RATIO))
    # cover-crop to 3:2 rather than letterbox: the site's frames are 1200x800
    sw, sh = im.size
    if sw / float(sh) > RATIO:
        nw = int(round(sh * RATIO))
        im = im.crop(((sw - nw) // 2, 0, (sw + nw) // 2, sh))
    else:
        nh = int(round(sw / RATIO))
        im = im.crop((0, (sh - nh) // 2, sw, (sh + nh) // 2))
    im = im.resize((w, h), Image.LANCZOS)
    files = {}
    for wid in WIDTHS:
        hh = int(round(wid / RATIO))
        im.resize((wid, hh), Image.LANCZOS).save(
            os.path.join(IMGDIR, "%s-%d.webp" % (slug, wid)), "WEBP", quality=86, method=6)
        files[wid] = "%s-%d.webp" % (slug, wid)
    return files


def import_all():
    done = []
    for slug in ALLOW:
        rec, path = load(slug)
        ok, why = allowed(slug, rec)
        if not ok:
            print("  ✗ %-46s %s" % (slug[:46], why))
            continue
        src = os.path.join(DL, "gen-%s.png" % slug)
        if not os.path.exists(src):
            print("  · %-46s not generated yet" % slug[:46])
            continue
        files = variants(slug, src)
        rec["image"] = {
            "src": "img/" + files[1200],
            "alt": ALLOW[slug]["alt"],
            "credit": CREDIT,
            "license": LICENSE,
            "source_page": "",
            "generated": True,
            "fallback": False,
        }
        rec["img_subject_must"] = ALLOW[slug]["must"]
        json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done.append(slug)
        print("  ✓ %-46s %s %dx%d" % (slug[:46], files[1200], 1200, 800))
    print("  · %d illustrations imported" % len(done))
    return done


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--import-all", action="store_true")
    ap.add_argument("--check", metavar="SLUG")
    a = ap.parse_args()
    if a.plan:
        plan()
    elif a.import_all:
        import_all()
    elif a.check:
        rec, _ = load(a.check)
        print(allowed(a.check, rec))
    else:
        ap.print_help()
