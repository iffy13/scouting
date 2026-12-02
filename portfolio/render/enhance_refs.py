#!/usr/bin/env python3
"""Turns the phone screenshots of Steam art into clean portfolio images.

   python3 enhance_refs.py <folder with the screenshots, in the order below>

1. Crop: the largest solid block of art (drops the black bars, the phone status bar and the page counter).
2. Enhance: 2x Lanczos upscale, a light unsharp mask, saved as high quality JPEG.
This cannot add detail the screenshot never had. For the sharpest result, replace a piece with the original
export from the Steam page or the source file and run this again on it.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "site", "steam", "work")

# (file slug, title, kind) in the order the screenshots were sent / sorted
PIECES = [
    ("golem-crafter", "Golem Crafter", "Key art"),
    ("cardinal-descent", "Cardinal Descent", "Pack board"),
    ("giga-digger", "Giga Digger", "Key art"),
    ("president-simulator", "President Simulator", "Key art"),
    ("faryloopa", "Faryloopa", "Pack board"),
    ("super-alignment", "Super Alignment", "Pack board"),
    ("liminal-brutalis-a", "Liminal Brutalis", "Key art"),
    ("mini-tank-mayhem", "Mini Tank Mayhem", "Key art"),
    ("patchkins-party", "Patchkins Party", "Key art"),
    ("liminal-brutalis-b", "Liminal Brutalis", "Key art"),
    ("the-sweet-spot", "The Sweet Spot", "Pack board"),
    ("cardboard-cowboy", "Cardboard Cowboy", "Pack board"),
    ("undertide", "Undertide", "Key art"),
    ("one-coin-museum", "One-Coin Museum", "Key art"),
    ("beneath-the-dying-sun", "Beneath the Dying Sun", "Key art"),
    ("pumpkin-and-patch", "Pumpkin & Patch", "Pack board"),
    ("city-runner", "City runner", "Key art"),
    ("isle-folk", "Isle Folk", "Concept options"),
    ("forests-fields-fortresses", "Forests, Fields & Fortresses", "Key art"),
    ("dungeons-of-paint", "Dungeons of Paint", "Key art"),
    ("massi", "MASSI", "Key art"),
    ("super-destronaut", "Super Destronaut", "Key art"),
]
FULL_BLEED = {"liminal-brutalis-b"}  # art runs to the screen edge, keep every column


def runs(idx, gap):
    out = []
    for y in idx:
        if out and y - out[-1][1] <= gap:
            out[-1][1] = y
        else:
            out.append([y, y])
    return out


def crop(im, keep_width=False):
    a = np.asarray(im.convert("RGB")).astype(int)
    h, w, _ = a.shape
    lum = a.max(axis=2)
    rf = (lum > 38).mean(axis=1)
    r = max(runs([y for y in range(h) if rf[y] > 0.02], 25), key=lambda r: r[1] - r[0])
    y0, y1 = r[0], r[1] + 1
    if keep_width:
        return im.crop((0, y0, w, y1))
    cf = (lum[y0:y1] > 38).mean(axis=0)
    c = max(runs([x for x in range(w) if cf[x] > 0.02], 25), key=lambda r: r[1] - r[0])
    return im.crop((c[0], y0, c[1] + 1, y1))


def enhance(im):
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=3))


def main(folder):
    files = sorted(glob.glob(os.path.join(folder, "*-image.jpg")), key=os.path.getmtime)
    if len(files) != len(PIECES):
        sys.exit(f"expected {len(PIECES)} screenshots, found {len(files)}")
    os.makedirs(OUT, exist_ok=True)
    for (slug, title, kind), f in zip(PIECES, files):
        im = enhance(crop(Image.open(f).convert("RGB"), slug in FULL_BLEED))
        dst = os.path.join(OUT, slug + ".jpg")
        im.save(dst, quality=92, subsampling=0, optimize=True)
        print(f"{title:32s} {im.size} {os.path.getsize(dst) // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/root/.claude/uploads/69baf1e0-3a67-5afe-a82f-d20d6f1361dc")
