#!/usr/bin/env python3
"""Turns the finished character renders (out_cycles/<name>_hero_final.png, _portrait_final.png) into the page images and rebuilds the 3D page.
   python3 build_chars.py"""
import os, shutil
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "out_cycles"); OUT = os.path.join(HERE, "out_3d")
MAP = {"knight": "model-knight", "anime": "model-anime", "harpy": "model-harpy", "runner": "model-runner", "dress": "model-dress"}
for n, slug in MAP.items():
    for shot, dst in (("hero", "hero.jpg"), ("portrait", "portrait.jpg")):
        f = os.path.join(SRC, f"{n}_{shot}_final.png")
        if not os.path.exists(f):
            print("missing", f); continue
        os.makedirs(os.path.join(OUT, slug), exist_ok=True)
        im = Image.open(f).convert("RGB")
        if im.size != (1200, 1500): im = im.resize((1200, 1500), Image.LANCZOS)
        im.save(os.path.join(OUT, slug, dst), quality=88, optimize=True, progressive=True)
        print("wrote", slug, dst)
