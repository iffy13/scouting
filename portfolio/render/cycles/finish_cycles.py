#!/usr/bin/env python3
"""Turns the full-size Cycles renders in ../out_cycles into the pieces make_3d_page.py shows.

   python3 finish_cycles.py

For each <name>_final.png this writes ../out_3d/real-<name>/hero.jpg (1920 wide), then run make_3d_page.py.
A very light vignette and fine grain take the digital edge off; nothing is painted over the render.
"""
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "out_cycles")
DST = os.path.join(HERE, "..", "out_3d")
NAMES = ["serum", "colourways", "skincare", "supplement", "jar", "knight"]


def finish(im):
    a = np.asarray(im.convert("RGB"), dtype=np.float32) / 255
    h, w, _ = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a *= (1 - 0.10 * np.clip(d - 0.55, 0, 1) ** 1.5)[..., None]
    a += np.random.default_rng(7).normal(0, 0.006, a.shape)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def main():
    for n in NAMES:
        p = os.path.join(SRC, f"{n}_final.png")
        if not os.path.exists(p):
            print("missing", p)
            continue
        out = os.path.join(DST, f"real-{n}")
        os.makedirs(out, exist_ok=True)
        finish(Image.open(p)).save(os.path.join(out, "hero.jpg"), quality=90, optimize=True, progressive=True)
        print("wrote", out)


if __name__ == "__main__":
    main()
