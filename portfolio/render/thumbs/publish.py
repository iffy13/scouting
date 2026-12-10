#!/usr/bin/env python3
"""Puts the finished thumbnails on the site: site/work (with captions), the "how it is made" breakdown, and archives the weakest old template pieces.

   python3 publish.py
"""
import json
import os
import shutil
import subprocess

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SITE = os.path.join(ROOT, "site")
OUT = os.path.join(HERE, "out")

NEW = [  # scene, file name on the site, title, format, caption
    ("vs", "83-roblox-noob-vs-pro-duel", "Noob vs Pro duel", "VS duel", "Two characters, one colour each, a lightning split and one question. Reads in a second on a phone."),
    ("loot", "84-roblox-rarest-sword", "Rarest sword?!", "Loot reveal", "A shocked reaction, the item ringed and an arrow to it, with a legendary tag."),
    ("escape", "85-roblox-escape-the-lava", "Escape!", "Countdown", "A scared runner, a 9 second clock and a lava floor: tension in one glance."),
    ("hacker", "86-roblox-pro-vs-hacker", "Pro vs Hacker", "VS duel", "A hooded hacker against a crowned pro with a diamond sword, split green and gold."),
    ("mc_hearts", "87-minecraft-1-heart-left", "1 heart left", "Hardcore survival", "A game UI story: one pixel heart, a scared player and two mobs closing in."),
]
WEAK = ["02", "05", "06", "12", "14", "18", "20", "25", "27", "29", "30", "32", "34", "37", "39", "41", "43", "50", "51", "53"]   # repeated layouts and tiny figures


def main():
    work = os.path.join(SITE, "work")
    caps_path = os.path.join(SITE, "captions.json")
    caps = json.load(open(caps_path))
    for scene, name, title, fmt, cap in NEW:
        im = Image.open(os.path.join(OUT, f"{scene}_thumb.jpg")).convert("RGB").resize((1280, 720), Image.LANCZOS)
        im.save(os.path.join(work, name + ".jpg"), quality=90, optimize=True, progressive=True)
        caps.setdefault("work", {})[name + ".jpg"] = {"title": title, "format": fmt, "caption": cap}
        print("published", name)
    json.dump(caps, open(caps_path, "w"), indent=1, ensure_ascii=False)

    # how it is made: render layer, background, finished piece
    spec = json.load(open(os.path.join(OUT, "vs.json")))
    bg = dict(spec); bg["layers"] = [L for L in spec["layers"] if L.get("type") not in ("img", "text", "box")]
    json.dump(bg, open(os.path.join(OUT, "vs_bg.json"), "w"))
    subprocess.run(["node", "compose.js", "out/vs_bg.json", "out/vs_bg.jpg"], cwd=HERE, check=True)
    pd = os.path.join(SITE, "thumbs-process"); os.makedirs(pd, exist_ok=True)
    sub = Image.open(os.path.join(OUT, "vs_subject.png")).convert("RGBA").resize((960, 540), Image.LANCZOS)
    chk = Image.new("RGBA", (960, 540), (225, 225, 230, 255)); d = ImageDraw.Draw(chk)
    for y in range(0, 540, 30):
        for x in range(0, 960, 30):
            if (x // 30 + y // 30) % 2:
                d.rectangle((x, y, x + 29, y + 29), fill=(190, 192, 200, 255))
    chk.alpha_composite(sub)
    chk.convert("RGB").save(os.path.join(pd, "vs-1-render.jpg"), quality=86, optimize=True)
    Image.open(os.path.join(OUT, "vs_bg.jpg")).convert("RGB").resize((960, 540), Image.LANCZOS).save(os.path.join(pd, "vs-2-background.jpg"), quality=86, optimize=True)
    Image.open(os.path.join(OUT, "vs_thumb.jpg")).convert("RGB").resize((960, 540), Image.LANCZOS).save(os.path.join(pd, "vs-3-final.jpg"), quality=88, optimize=True)
    print("process images written")

    # archive the weak, repeated template pieces (kept in the repo, not on the site)
    arch = os.path.join(ROOT, "portfolio", "archive", "weak-templates"); os.makedirs(arch, exist_ok=True)
    for f in sorted(os.listdir(work)):
        if f[:2] in WEAK and f.lower().endswith(".jpg") and f[2] == "-":
            subprocess.run(["git", "mv", os.path.join(work, f), os.path.join(arch, f)], cwd=ROOT, check=True)
            print("archived", f)


if __name__ == "__main__":
    main()
