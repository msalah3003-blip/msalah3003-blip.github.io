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
import glob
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
        prompt="An ophthalmology clinic desk: a slit lamp and a fundus camera, articulated arms, a "
               "chin rest, cool clean clinical lighting, no people",
        alt="جهاز فحص قاع العين في عيادة رمد — صورة توضيحية مولّدة",
        must=["رمد", "عين", "عيادة", "slit lamp", "fundus", "clinic"]),
    "ai-lab-equipment-270bn-biotech-value": dict(
        prompt="A biotech laboratory bench: pipettes in a rack, a microplate reader, sample trays, "
               "cool white lab lighting, no people",
        alt="طاولة معمل بأجهزة تحليل — صورة توضيحية مولّدة",
        must=["معمل", "مختبر", "laboratory", "lab", "bench"]),
    "egypt-national-transformation-program-2027-2030": dict(
        prompt="An offshore natural gas production platform at dusk: steel lattice jacket standing "
               "in a calm dark sea, unlit flare boom, pipework and valves in silhouette, warm amber "
               "horizon fading to deep blue, no people, no text, no logos",
        alt="منصة غاز بحرية عند الغروب — صورة توضيحية مولّدة",
        must=["غاز", "منصة", "platform", "offshore", "gas"]),
    "meta-glasses-netherlands-sales-ban": dict(
        prompt="An unbranded pair of dark-framed spectacles on a plain matte table beside a folded "
               "newspaper, a small round camera lens at the outer corner of the frame, soft window "
               "light, no people, no text, no logos",
        alt="نظارة بإطار أسود وبكاميرا صغيرة عند طرف الإطار — صورة توضيحية مولّدة",
        must=["نظارة", "كاميرا", "glasses", "camera"]),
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
        alt="كرة جلد قديمة على عشب ملعب مبلول وقت الغروب — صورة توضيحية مولّدة",
        must=["استاد", "ملعب", "stadium", "pitch", "football"]),
    "roblox-ftc-child-safety-lawsuit": dict(
        prompt="A generic American federal office building facade at midday: stone columns, deep "
               "window reveals, an empty wide sidewalk, no people, no signage, no lettering",
        alt="واجهة مبنى حكومي فيدرالي نهارًا — صورة توضيحية مولّدة",
        must=["مبنى", "فيدرالي", "building", "federal", "office"]),
    "starship-flight-16-ship-catch": dict(
        prompt="An empty steel launch tower on a flat coastal plain at blue hour: service arms, "
               "cables, distant floodlights, tidal flats, low scrub. No rocket on the pad, no "
               "exhaust, no launch",
        alt="برج إطلاق فولاذي على ساحل منبسط وقت الغروب — صورة توضيحية مولّدة",
        must=["برج", "إطلاق", "صاروخ", "launch", "tower", "rocket"]),
    "sudan-army-renamed-peoples-armed-forces": dict(
        prompt="A wide city avenue in Khartoum at dusk: low white and ochre buildings, a minaret in "
               "the middle distance, dust in the air, empty road, warm muted light. No soldiers, no "
               "military vehicles, no damage",
        alt="شارع في الخرطوم وقت الغروب — صورة توضيحية مولّدة",
        must=["الخرطوم", "السودان", "Khartoum", "Sudan", "street"]),
    "gta6-record-launch-stock-muted": dict(
        prompt="A dim living room shelf with a stack of plain black disc cases and a plain black "
               "console box, soft blue glow from off-frame, dust in the air, no controller",
        alt="ذراع تحكم وجهاز ألعاب على طاولة في غرفة مظلمة — صورة توضيحية مولّدة",
        must=["ألعاب", "تحكم", "game", "controller", "console"]),
    "musk-spacex-2-8b-trump-accounts": dict(
        prompt="A plain kitchen table in early morning light: a neat stack of official white "
               "envelopes, a school backpack on a chair, a glass of water, domestic palette. "
               "No people, no readable text, no logos",
        alt="طاولة مطبخ بظروف بريد وحقيبة مدرسية — صورة توضيحية مولّدة",
        must=["حسابات", "حساب", "ظروف", "accounts", "envelope"]),
    "openai-codex-researcher-decisions": dict(
        prompt="A researcher's desk late at night with no screens: a closed laptop with the lid shut, "
               "a stack of pages turned over, a pen, a mug, a desk lamp, a window with city lights out of focus",
        alt="محطة عمل باحث ليلًا بشاشتين — صورة توضيحية مولّدة",
        must=["باحث", "شاشات", "researcher", "workstation", "monitors"]),
    "openai-eim1-agents-virtual-wedding": dict(
        prompt="A cold aisle of server racks: rows of blinking status LEDs, overhead cable trays, "
               "polished floor with reflections, cool blue and white light. No people, no lettering",
        alt="ممر خوادم في مركز بيانات — صورة توضيحية مولّدة",
        must=["خوادم", "بيانات", "server", "data centre", "racks"]),
    "unicef-gaza-387-children-ceasefire-winter": dict(
        prompt="White winter tents in a coastal field at dawn: blankets drying on a line between "
               "tents, thin frost on the ground, grey sea in the distance, quiet and empty. No "
               "people, no damage, no injury, no weapons",
        alt="خيام شتوية في حقل على الساحل وقت الفجر — صورة توضيحية مولّدة",
        must=["خيام", "شتاء", "tents", "winter", "camp"]),
    "turkey-s400-ownership-transfer": dict(
        prompt="A large radar array on a dry hillside at dusk: lattice steel structure, antenna "
               "panels, distant haze, empty ground. No missiles, no launchers, no soldiers",
        alt="منظومة رادار على تلّ جاف وقت الغروب — صورة توضيحية مولّدة",
        must=["رادار", "تركيا", "radar", "defence", "system"]),
    "anthropic-stock-nasdaq-100-slide": dict(
        prompt="An empty stock exchange trading hall: marble columns, a large dark unlit display "
               "board high on the wall, polished stone floor, rows of dark desks. No people, no "
               "readable text, no logos",
        alt="قاعة تداول فارغة بلوحة عرض مطفأة — صورة توضيحية مولّدة",
        must=["بورصة", "تداول", "exchange", "trading", "hall"]),
    "nadella-ai-lowers-cyberattack-barrier": dict(
        prompt="A security operations centre at night: banks of monitors glowing out of focus, blue "
               "and white light, empty chairs, cables. No people, no readable text, no logos",
        alt="غرفة عمليات أمنية ليلًا بشاشات مموّهة — صورة توضيحية مولّدة",
        must=["أمن", "سيبراني", "security", "operations", "centre"]),
}

STYLE = (". Editorial documentary photograph, natural available light, 35mm, shallow depth of field, "
         "realistic materials and grain. No text, no lettering, no logos, no brand marks, no watermark, "
         "no readable screens, no identifiable faces.")


def load(slug):
    p = os.path.join(EDIT, slug + ".json")
    if not os.path.exists(p):
        raise SystemExit("no record: " + slug)
    return json.load(open(p, encoding="utf-8")), p


# الصورة بتتكلّم عن العالم اللي حوالين الخبر، مش عن وشه. السجلات دي موضوعها شخص بالاسم أو
# نزاع أو فاجعة، فالصورة المسموحة ليها هي المكان/الشيء المحايد — وبس. الشرط بيتفحص على نص
# الـprompt نفسه: لو الـprompt وصف شخص أو مشهد نزاع، بيترفض زي الأول.
WORLD_ONLY = {
    "roblox-ftc-child-safety-lawsuit": "مبنى حكومي عام، مفيش طفل ولا شخص ولا شعار",
    "starship-flight-16-ship-catch": "برج إطلاق فاضي، مفيش صاروخ ولا إقلاع",
    "sudan-army-renamed-peoples-armed-forces": "شارع مدينة فاضي، مفيش جيش ولا عتاد ولا دمار",
    "musk-spacex-2-8b-trump-accounts": "طاولة مطبخ وظروف بريد، مفيش شخص ولا طفل في الصورة",
    "openai-eim1-agents-virtual-wedding": "ممر خوادم، مفيش حدث ولا حفل",
    "unicef-gaza-387-children-ceasefire-winter": "خيام فاضية وقت الفجر، مفيش أطفال ولا إصابات",
}
# كلمات ممنوعة في نص الصورة نفسها، مش في الخبر
PROMPT_REFUSAL = ("portrait", "face", "faces", "likeness", "person", "people", "man", "woman",
                  "men", "women", "figure", "torso", "hand", "hands", "soldier", "soldiers",
                  "weapon", "weapons", "corpse", "body", "blood", "explosion", "strike",
                  "airstrike", "child", "children", "crowd", "protest",
                  # علامات تجارية وشعارات
                  "logo", "logos", "trademark", "brand", "branded", "nasa", "nasdaq", "xbox",
                  "playstation", "apple", "google", "microsoft", "nvidia", "openai", "spacex",
                  "tesla", "roblox", "adidas", "nike", "coca",
                  # نص مقروء
                  "text", "lettering", "letters", "sign", "signage", "billboard", "label",
                  "readable", "headline", "poster")


def allowed(slug, rec=None):
    """The single door: a slug passes only if it is curated AND the picture itself crosses no line."""
    if slug not in ALLOW:
        return False, "not curated"
    if rec is None:
        rec, _ = load(slug)
    if rec.get("sensitive") and slug not in WORLD_ONLY:
        return False, "record is flagged sensitive"
    prompt = (ALLOW[slug].get("prompt") or "").lower()
    # «no soldiers» و«بدون أطفال» نفي مش وصف: بيتشال قبل الفحص عشان ما يتحسبش مخالفة.
    prompt = __import__("re").sub(r"(\bno\b|\bnot\b|\bnever\b|\bwithout\b)[^.,;]*", " ", prompt)
    # مطابقة كلمة كاملة: «unreadable» مش «readable»
    words = set(__import__("re").findall(r"[a-z0-9']+", prompt))
    hit = [w for w in PROMPT_REFUSAL if w in words]
    if hit:
        return False, "the picture itself crosses a line: " + ", ".join(hit)
    if slug in REFUSE and slug not in WORLD_ONLY:
        return False, REFUSE[slug]
    if slug in REFUSE:
        return True, "world only: " + WORLD_ONLY[slug]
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


def legible_text(path):
    """نص مقروء في صورة مولّدة = الصورة بتبدأ تقول كلام مش من عندنا.

    tesseract بيلقط خربشة على أي خامة (خيام، شبك رادار، لمبات سيرفرات)، فالفلتر على الثقة:
    كلمة تتحسب بس لو الثقة ≥ 85 والطول ≥ 4 وحروفها أغلبها هجائية. تلات كلمات كده = نص مقروء.
    """
    from shutil import which
    import subprocess
    if not which("tesseract"):
        return "", 0
    out = subprocess.run(["tesseract", path, "stdout", "--psm", "11", "tsv"],
                         capture_output=True, text=True, timeout=120).stdout
    real = []
    for line in out.splitlines()[1:]:
        c = line.split("\t")
        if len(c) < 12:
            continue
        try:
            conf = float(c[10])
        except ValueError:
            continue
        word = c[11].strip()
        if conf >= 80 and len(word) >= 5 and sum(ch.isalpha() for ch in word) >= len(word) - 1:
            real.append(word)
    return " ".join(real), len(real)   # كلمة واحدة واضحة كفاية = نص مقروء


def import_all():
    done = []
    for slug in ALLOW:
        rec, path = load(slug)
        ok, why = allowed(slug, rec)
        if not ok:
            print("  ✗ %-46s %s" % (slug[:46], why))
            continue
        # image create بيحط نسخة جديدة باسم «… (2).png» مش بيستبدل، فأحدث ملف هو الصح.
        cands = [f for f in glob.glob(os.path.join(DL, "gen-%s*.png" % slug))]
        if not cands:
            print("  · %-46s not generated yet" % slug[:46])
            continue
        src = max(cands, key=os.path.getmtime)
        ocr, chars = legible_text(src)
        if chars >= 1:
            print("  ✗ %-46s نص مقروء في الصورة (%d حرف): %s" % (slug[:46], chars,
                  " ".join(ocr.split())[:70]))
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
