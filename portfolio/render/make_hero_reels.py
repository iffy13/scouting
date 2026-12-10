#!/usr/bin/env python3
"""Puts a reel of that page's best work in the hero of every portfolio page.

   python3 make_hero_reels.py

Edit REELS below to change what leads each page (best first). Each slide is
  ("img", src, label)                          a still, opens large on click
  ("vid", preview, poster, label, full)        a short silent loop; click opens `full` with sound
Previews live in site/hero (cut from the full pieces). The block replaces the page's first <figure class="hero-shot">
and is safe to run again. gaming.html fills its own hero from the Fortnite and Valorant gallery, so it is left alone.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")

NOIR = ("vid", "hero/noir.mp4", "hero/noir.jpg", "Noir cinematic · Roblox animation", "animation/noir-cinematic.mp4")
UNEX = ("vid", "hero/unextinction.mp4", "hero/unextinction.jpg", "UNEXTINCTION · Steam trailer", "steam/trailers/unextinction.mp4")
TRAKS = ("vid", "hero/traks.mp4", "hero/traks.jpg", "TRAKS · Steam trailer", "steam/trailers/traks.mp4")
TOILET = ("vid", "hero/toilet.mp4", "hero/toilet.jpg", "Toilet Empire Story · Steam trailer", "steam/trailers/toilet-empire-story.mp4")
CLOSE = ("vid", "animation/close-combat.mp4", "animation/close-combat.jpg", "Close combat · Roblox animation", None)
LAVA = ("vid", "animation/lava-arena-fight.mp4", "animation/lava-arena-fight.jpg", "Lava arena fight · Roblox animation", None)
NETHERITE = ("vid", "work/22-minecraft-netherite-showcase.mp4", "frames/22-minecraft-netherite-showcase.jpg", "Netherite showcase · Minecraft animation", None)


def img(n, label):
    return ("img", f"work/{n}.jpg", label)


REELS = {
    "index": [("vid", "dev/sword-duel.mp4", "dev/sword-duel.jpg", "Sword duel arena \u00b7 a Roblox game we built", None), NOIR, UNEX, img("88-roblox-impossible-boss-fight", "Impossible Boss Fight \u00b7 Roblox thumbnail"), img("91-minecraft-100-days", "100 Days \u00b7 Minecraft thumbnail"), img("92-minecraft-surviving-the-nether", "Surviving the Nether \u00b7 Minecraft thumbnail"),
              ("img", "steam/work/giga-digger.jpg", "Giga Digger \u00b7 Steam capsule"), ("img", "steam/work/massi.jpg", "Massi \u00b7 Steam key art"), ("img", "steam/work/president-simulator.jpg", "President Simulator \u00b7 Steam capsule")],
    "games": [img("88-roblox-impossible-boss-fight", "Impossible Boss Fight \u00b7 Roblox thumbnail"), img("89-roblox-its-watching", "It's Watching \u00b7 Roblox thumbnail"), img("90-roblox-hacker-in-my-server", "Hacker in My Server \u00b7 Roblox thumbnail"), NOIR,
              img("56-roblox-pizza-delivery", "Pizza delivery \u00b7 Roblox animation still")],
    "minecraft": [img("91-minecraft-100-days", "100 Days \u00b7 Minecraft thumbnail"), img("92-minecraft-surviving-the-nether", "Surviving the Nether \u00b7 Minecraft thumbnail"), img("48-minecraft-day-100", "Day 100 \u00b7 Minecraft thumbnail"), img("44-minecraft-who-s-stronger", "Who's Stronger \u00b7 Minecraft thumbnail"), NETHERITE,
                  img("36-minecraft-server-new-season", "New Season \u00b7 Minecraft server key art")],
    "thumbnails": [img("88-roblox-impossible-boss-fight", "Impossible Boss Fight \u00b7 YouTube thumbnail"), img("89-roblox-its-watching", "It's Watching \u00b7 YouTube thumbnail"), img("90-roblox-hacker-in-my-server", "Hacker in My Server \u00b7 YouTube thumbnail"),
                   img("91-minecraft-100-days", "100 Days \u00b7 YouTube thumbnail"), img("92-minecraft-surviving-the-nether", "Surviving the Nether \u00b7 YouTube thumbnail"), img("24-minecraft-the-end", "The End? \u00b7 YouTube thumbnail")],
    "animation": [NOIR, CLOSE, LAVA],
    "3d": [("img", "3d/real-serum/hero.jpg", "Lumen serum \u00b7 ray traced in Blender"), ("img", "3d/real-knight/hero.jpg", "Armoured knight \u00b7 ray traced in Blender"),
           ("img", "3d/premium/serum-ad.jpg", "Lumen serum \u00b7 product ad"), ("img", "3d/premium/knights-ad.jpg", "Knights of the Ashen Road \u00b7 miniatures campaign"),
           ("img", "3d/village-scene/hero.jpg", "Medieval village kit \u00b7 environment"), ("img", "3d/premium/jar-ad.jpg", "Cedar & Sage \u00b7 product ad"),
           ("img", "3d/premium/lamp-ad.jpg", "Brass desk lamp \u00b7 product ad")],
    "characters": [("img", "3d/model-anime/portrait.jpg", "Anime character \u00b7 close-up"), ("img", "3d/model-knight/hero.jpg", "Armoured knight \u00b7 sculpt"),
                   ("img", "3d/model-harpy/portrait.jpg", "Harpy \u00b7 game-ready"), ("img", "3d/model-dress/hero.jpg", "Gown character \u00b7 sculpt"),
                   ("img", "3d/model-runner/portrait.jpg", "Rigged runner \u00b7 sculpt"), ("img", "3d/premium/streamer-ad.jpg", "Starting soon \u00b7 stream screen"),
                   ("vid", "hero/blender.mp4", "hero/blender.jpg", "Anime character \u00b7 modelled in Blender", "3d/blender-process/turntable.mp4")],
    "ai-video": [("vid", "hero/culturepop.mp4", "hero/culturepop.jpg", "Culture Pop soda \u00b7 AI drink ad", "ai-video/culturepop.mp4"),
                 ("vid", "hero/venice.mp4", "hero/venice.jpg", "Venice \u00b7 AI cinematic short", "ai-video/venice.mp4"),
                 ("vid", "hero/cool-or-sweet.mp4", "hero/cool-or-sweet.jpg", "Cool or Sweet? \u00b7 AI pop ad", "ai-video/cool-or-sweet.mp4"),
                 ("vid", "hero/voltx.mp4", "hero/voltx.jpg", "VoltX Fuel \u00b7 AI product spot", "ai-video/voltx.mp4"),
                 ("vid", "hero/anim-terrace.mp4", "hero/anim-terrace.jpg", "Terrace party \u00b7 AI animated short", "ai-video/anim-terrace.mp4"),
                 ("vid", "hero/ugc-bottle.mp4", "hero/ugc-bottle.jpg", "Water bottle \u00b7 AI UGC ad", "ai-video/ugc-bottle.mp4"),
                 ("vid", "hero/anim-breakfast.mp4", "hero/anim-breakfast.jpg", "Breakfast \u00b7 AI animated short", "ai-video/anim-breakfast.mp4")],
    "steam": [("img", "steam/work/president-simulator.jpg", "President Simulator · Steam capsule"), ("img", "steam/work/golem-crafter.jpg", "Golem Crafter · Steam capsule"),
              ("img", "steam/work/mini-tank-mayhem.jpg", "Mini Tank Mayhem · Steam capsule"), ("img", "steam/work/giga-digger.jpg", "Giga Digger · Steam capsule"),
              UNEX, ("img", "steam/work/dungeons-of-paint.jpg", "Dungeons of Paint · Steam capsule")],
}


def slide(s, first):
    kind = s[0]
    if kind == "img":
        _, src, label = s
        load = "" if first else ' loading="lazy"'
        return (f'<div class="slide" data-label="{label}"><img src="{src}" alt="{label}" width="1280" height="720"{load} data-zoom></div>')
    _, src, poster, label, full = s
    fullattr = f' data-full="{full}"' if full else ""
    pre = "metadata" if first else "none"
    return (f'<div class="slide" data-label="{label}"><video src="{src}" poster="{poster}" muted loop playsinline preload="{pre}" aria-label="{label}"{fullattr} data-zoom></video></div>')


def reel(slides):
    body = "\n        ".join(slide(s, i == 0) for i, s in enumerate(slides))
    return ('<figure class="hero-shot reel" data-reel aria-roledescription="carousel" aria-label="Best work">\n'
            '      <div class="reel-stage">\n        ' + body + '\n      </div>\n'
            '      <figcaption class="reel-bar"><span class="reel-label"></span><span class="reel-dots" role="group" aria-label="Choose a piece"></span></figcaption>\n'
            '    </figure>')


def apply(page):
    """Put the reel in one page's hero (used by make_steam_page.py, which rewrites steam.html from a template)."""
    if True:
        slides = REELS[page]
        path = os.path.join(SITE, page + ".html")
        s = open(path).read()
        new, n = re.subn(r'<figure class="hero-shot[^"]*"[^>]*>.*?</figure>', lambda m: reel(slides), s, count=1, flags=re.S)
        assert n == 1, f"hero figure not found in {page}.html"
        missing = [x[1] for x in slides if not os.path.exists(os.path.join(SITE, x[1]))]
        assert not missing, f"missing files for {page}: {missing}"
        open(path, "w").write(new)
        print(f"{page}: {len(slides)} slides")


def main():
    for page in REELS:
        apply(page)


if __name__ == "__main__":
    main()
