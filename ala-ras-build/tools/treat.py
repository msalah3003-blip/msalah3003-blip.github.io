#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""treat.py — our treatment for pictures we are licensed to use.

A deliberate crop, one tone, one framing, so the site does not look like the same stock frame as
everyone else. Attribution is untouched: the caption and licence stay exactly as the source gave them,
and treatment only changes pixels.

The licence check is the door: a candidate whose licence we cannot use is refused here, before any
pixel is touched. Cropping or recolouring a publisher's photograph is a derivative work of their
picture, not a way around their rights, so the function refuses rather than trusts the caller.
"""
import re

from PIL import Image, ImageEnhance

GOOD = ("cc0", "cc by", "cc-by", "public domain", "pd-", "pd ", "no restrictions",
        "no known copyright", "copyrighted free use", "pexels", "unsplash", "pixabay")
BAD = re.compile(r"(\bnc\b|-nc|non[- ]?commercial|\bnd\b|-nd|no ?deriv|fair use|non[- ]free|"
                 r"all rights reserved|©|صورة الناشر)", re.I)

# One tone for the whole site: a touch warmer than neutral, a touch calmer than the original.
WARM = (252, 247, 238)
WARM_MIX = 0.07
SATURATION = 0.94
CONTRAST = 1.04


def licensed(licence):
    lic = (licence or "").strip()
    if not lic or BAD.search(lic):
        return False
    return lic.lower().startswith(GOOD)


def treat(im, licence, focus=0.5, ratio=3 / 2):
    """Crop to the site ratio around `focus`, then one tone. Refuses anything unlicensed."""
    if not licensed(licence):
        raise ValueError("treat(): licence not usable — %r" % (licence,))
    im = im.convert("RGB")

    # 1) deliberate crop: fill the 3:2 frame, focus decides what survives
    w, h = im.size
    target = ratio
    if w / h > target:
        nw = int(round(h * target))
        x = int(round((w - nw) * min(max(focus, 0.0), 1.0)))
        im = im.crop((x, 0, x + nw, h))
    else:
        nh = int(round(w / target))
        y = int(round((h - nh) * 0.42))
        im = im.crop((0, y, w, y + nh))

    # 2) one tone for every photograph on the site
    im = ImageEnhance.Contrast(im).enhance(CONTRAST)
    im = ImageEnhance.Color(im).enhance(SATURATION)
    warm = Image.new("RGB", im.size, WARM)
    im = Image.blend(im, warm, WARM_MIX)
    return im


if __name__ == "__main__":
    print("licences allowed:", " ".join(GOOD))
    for test in ("CC BY-SA 4.0", "Pexels License (free, commercial use)", "© Reuters",
                 "صورة الناشر", "CC BY-NC-ND 2.0"):
        print("%-40s %s" % (test, "TREAT" if licensed(test) else "REFUSE"))
