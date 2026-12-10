#!/usr/bin/env python3
"""Publishes the cinematic Roblox + Minecraft set: site/work images and captions, the "how they are made" breakdown, and archives the five earlier cartoon-style pieces.
   python3 publish_cine.py"""
import json, os, re, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SITE = os.path.join(ROOT, "site"); OUT = os.path.join(HERE, "out")

NEW = [  # scene, file name, title, format, caption
    ("r_arena", "88-roblox-impossible-boss-fight", "Impossible boss fight", "Roblox boss", "A tiny hero, a giant guardian and a low sun behind it. Scale tells the story before a word is read."),
    ("r_horror", "89-roblox-its-watching", "It's watching", "Roblox horror", "A torch beam, a pale figure at the end of it and nothing else lit: horror that reads in a thumbnail."),
    ("r_alley", "90-roblox-hacker-in-my-server", "Hacker in my server", "Roblox cyber", "A wet neon alley, one hooded figure walking away and a glitch title. A different world from the boss fight, same polish."),
    ("m_days", "91-minecraft-100-days", "100 days", "Minecraft hardcore", "A golden-hour block world and a lone player facing the sun. Quiet, big type, no clutter."),
    ("m_nether", "92-minecraft-surviving-the-nether", "Surviving the Nether", "Minecraft Nether", "Lava, embers, an obsidian portal and a fire-gradient title set in a serif face for an epic feel."),
]
OLD = ["83-roblox-noob-vs-pro-duel", "84-roblox-rarest-sword", "85-roblox-escape-the-lava", "86-roblox-pro-vs-hacker", "87-minecraft-1-heart-left"]


def git(*a): subprocess.run(["git", *a], cwd=ROOT, check=True)


def main():
    work = os.path.join(SITE, "work")
    caps_path = os.path.join(SITE, "captions.json"); caps = json.load(open(caps_path))
    for scene, name, title, fmt, cap in NEW:
        Image.open(os.path.join(OUT, f"{scene}_thumb.jpg")).convert("RGB").resize((1280, 720), Image.LANCZOS).save(os.path.join(work, name + ".jpg"), quality=90, optimize=True, progressive=True)
        caps["work"][name + ".jpg"] = {"title": title, "format": fmt, "caption": cap}
        print("published", name)
    arch = os.path.join(ROOT, "portfolio", "archive", "cartoon-characters"); os.makedirs(arch, exist_ok=True)
    for o in OLD:
        caps["work"].pop(o + ".jpg", None)
        if os.path.exists(os.path.join(work, o + ".jpg")):
            git("mv", os.path.join(work, o + ".jpg"), os.path.join(arch, o + ".jpg")); print("archived", o)
    json.dump(caps, open(caps_path, "w"), indent=1, ensure_ascii=False)

    pd = os.path.join(SITE, "thumbs-process")
    for f in ("vs-1-render.jpg", "vs-2-background.jpg", "vs-3-final.jpg"):
        if os.path.exists(os.path.join(pd, f)):
            git("mv", os.path.join(pd, f), os.path.join(arch, f))
    for src, dst in (("r_arena_scene.png", "boss-1-render.jpg"), ("r_arena_final.png", "boss-2-atmosphere.jpg"), ("r_arena_thumb.jpg", "boss-3-final.jpg")):
        Image.open(os.path.join(OUT, src)).convert("RGB").resize((960, 540), Image.LANCZOS).save(os.path.join(pd, dst), quality=86, optimize=True, progressive=True)
    print("process images written")

    # the pages that show the pieces
    def sub(path, pairs):
        t = open(path, encoding="utf-8").read(); n = t
        for a, b in pairs: n = n.replace(a, b)
        if n != t: open(path, "w", encoding="utf-8").write(n)
    def drop_line(path, key):
        L = open(path, encoding="utf-8").read().split("\n"); open(path, "w", encoding="utf-8").write("\n".join(l for l in L if key not in l))
    H = lambda pg: os.path.join(SITE, pg)
    # slide-label / alt text per kind of page
    for pg, kind in (("games.html", "Roblox thumbnail"), ("index.html", None), ("minecraft.html", "Minecraft thumbnail"), ("thumbnails.html", "YouTube thumbnail")):
        k = kind or "Roblox thumbnail"
        sub(H(pg), [("83-roblox-noob-vs-pro-duel.jpg", "88-roblox-impossible-boss-fight.jpg"), ("Noob vs Pro · " + k, "Impossible Boss Fight · " + k),
                    ("84-roblox-rarest-sword.jpg", "89-roblox-its-watching.jpg"), ("Rarest Sword · " + k, "It's Watching · " + k),
                    ("85-roblox-escape-the-lava.jpg", "90-roblox-hacker-in-my-server.jpg"), ("Escape · " + k, "Hacker in My Server · " + k),
                    ("87-minecraft-1-heart-left.jpg", "91-minecraft-100-days.jpg"), ("1 Heart Left · " + ("Minecraft thumbnail" if pg != "thumbnails.html" else "YouTube thumbnail"), "100 Days · " + ("Minecraft thumbnail" if pg != "thumbnails.html" else "YouTube thumbnail"))])
    sub(H("index.html"), [("Roblox thumbnail: Noob vs Pro", "Roblox thumbnail: Impossible Boss Fight"), ("Minecraft thumbnail: 1 Heart Left", "Minecraft thumbnail: 100 Days"), ("YouTube thumbnail: Rarest Sword", "YouTube thumbnail: It's Watching"),
                          ("Minecraft thumbnail", "Minecraft thumbnail")])
    drop_line(H("games.html"), "86-roblox-pro-vs-hacker.jpg")
    # thumbnails page: the old "pro vs hacker" slot becomes the Nether piece; minecraft page gets the Nether next to 100 days
    sub(H("thumbnails.html"), [("86-roblox-pro-vs-hacker.jpg", "92-minecraft-surviving-the-nether.jpg"), ("Pro vs Hacker · YouTube thumbnail", "Surviving the Nether · YouTube thumbnail"),
        ("thumbs-process/vs-1-render.jpg", "thumbs-process/boss-1-render.jpg"), ("thumbs-process/vs-2-background.jpg", "thumbs-process/boss-2-atmosphere.jpg"), ("thumbs-process/vs-3-final.jpg", "thumbs-process/boss-3-final.jpg"),
        ("The two 3D characters on a transparent background", "The raw 3D render: the hero, the boss and the arena, before any finishing"),
        ("<b>1 &middot; The characters</b><span>3D, in Blender</span>", "<b>1 &middot; The 3D scene</b><span>modelled and lit in Blender</span>"),
        ("Original characters, modelled, posed and lit by hand. Face, outfit, pose and lit by hand.", ""),
        ("Original characters, modelled, posed and lit by hand. Face, outfit, pose and lighting can each be changed on their own.", "The hero, the boss and the arena are modelled, posed and lit by hand. Move the camera, the sun or a pose and it renders again, so one note never means starting over."),
        ("The split blue and red background with a lightning bolt", "The same scene after depth haze, light shafts, bloom and colour grade"),
        ("<b>2 &middot; The scene</b><span>colour and light</span>", "<b>2 &middot; The atmosphere</b><span>haze, light and colour</span>"),
        ("The colour split, rays, glow and lightning, set to match the channel's colours and to stand out in a busy feed.", "Distance haze, light shafts, bloom, a colour grade and film grain are added as separate passes, so the mood can be turned up or down without touching the model."),
        ("The finished Noob vs Pro thumbnail", "The finished Impossible Boss Fight thumbnail"),
        ("Hand-set type with a clean outline, so a word is spelled right and still reads at the size of a phone thumbnail.", "Hand-set type placed where the picture has room for it, spelled exactly as you wrote it and still readable at the size of a phone thumbnail.")])
    mc = open(H("minecraft.html"), encoding="utf-8").read()
    line = [l for l in mc.split("\n") if "91-minecraft-100-days.jpg" in l][0]
    new = line.replace("91-minecraft-100-days.jpg", "92-minecraft-surviving-the-nether.jpg").replace("100 Days", "Surviving the Nether").replace(" data-zoom>", " loading=\"lazy\" data-zoom>") if "loading" not in line else line.replace("91-minecraft-100-days.jpg", "92-minecraft-surviving-the-nether.jpg").replace("100 Days", "Surviving the Nether")
    open(H("minecraft.html"), "w", encoding="utf-8").write(mc.replace(line, line + "\n" + new))

    # generators
    reels = os.path.join(ROOT, "portfolio", "render", "make_hero_reels.py")
    t = open(reels, encoding="utf-8").read()
    t = t.replace('img("83-roblox-noob-vs-pro-duel", "Noob vs Pro \\u00b7 Roblox thumbnail")', 'img("88-roblox-impossible-boss-fight", "Impossible Boss Fight \\u00b7 Roblox thumbnail")')
    t = t.replace('img("84-roblox-rarest-sword", "Rarest Sword \\u00b7 Roblox thumbnail")', 'img("89-roblox-its-watching", "It\'s Watching \\u00b7 Roblox thumbnail")')
    t = t.replace('img("85-roblox-escape-the-lava", "Escape \\u00b7 Roblox thumbnail")', 'img("90-roblox-hacker-in-my-server", "Hacker in My Server \\u00b7 Roblox thumbnail")')
    t = t.replace('img("86-roblox-pro-vs-hacker", "Pro vs Hacker \\u00b7 Roblox thumbnail"), ', '')
    t = t.replace('img("87-minecraft-1-heart-left", "1 Heart Left \\u00b7 Minecraft thumbnail")', 'img("91-minecraft-100-days", "100 Days \\u00b7 Minecraft thumbnail"), img("92-minecraft-surviving-the-nether", "Surviving the Nether \\u00b7 Minecraft thumbnail")')
    t = t.replace('img("83-roblox-noob-vs-pro-duel", "Noob vs Pro \\u00b7 YouTube thumbnail")', 'img("88-roblox-impossible-boss-fight", "Impossible Boss Fight \\u00b7 YouTube thumbnail")')
    t = t.replace('img("84-roblox-rarest-sword", "Rarest Sword \\u00b7 YouTube thumbnail")', 'img("89-roblox-its-watching", "It\'s Watching \\u00b7 YouTube thumbnail")')
    t = t.replace('img("85-roblox-escape-the-lava", "Escape \\u00b7 YouTube thumbnail")', 'img("90-roblox-hacker-in-my-server", "Hacker in My Server \\u00b7 YouTube thumbnail")')
    t = t.replace('img("86-roblox-pro-vs-hacker", "Pro vs Hacker \\u00b7 YouTube thumbnail"), img("87-minecraft-1-heart-left", "1 Heart Left \\u00b7 YouTube thumbnail")', 'img("91-minecraft-100-days", "100 Days \\u00b7 YouTube thumbnail"), img("92-minecraft-surviving-the-nether", "Surviving the Nether \\u00b7 YouTube thumbnail")')
    open(reels, "w", encoding="utf-8").write(t)
    prev = os.path.join(ROOT, "portfolio", "render", "make_previews.py")
    sub(prev, [("work/83-roblox-noob-vs-pro-duel.jpg", "work/88-roblox-impossible-boss-fight.jpg"), ("work/87-minecraft-1-heart-left.jpg", "work/91-minecraft-100-days.jpg"), ("work/84-roblox-rarest-sword.jpg", "work/89-roblox-its-watching.jpg")])
    left = subprocess.run("grep -rn -E '83-roblox|84-roblox|85-roblox|86-roblox|87-minecraft|thumbs-process/vs-' site portfolio/render --include=*.html --include=*.py --include=*.js --include=*.json | grep -v node_modules | grep -v publish | cut -c1-160", shell=True, cwd=ROOT, capture_output=True, text=True).stdout
    print("leftover references:\n" + (left or "none"))


if __name__ == "__main__":
    main()
