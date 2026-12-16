#!/usr/bin/env python3
"""Makes the link-preview cards (what Discord, WhatsApp, X and others show when the link is pasted) and writes the
matching meta tags into every page.

   python3 make_previews.py
   OG_BASE=https://portfolio.iffystudio.site python3 make_previews.py     (after a custom domain is live)

One 1200x630 card per page in site/og/, built from that page's best work, with the page headline, the Iffy Studio mark
and the Discord handle. Edit PAGES to change the picture, headline or text. Messaging apps cache previews, so after
changing a card, paste the link with a new ending (for example ?v=2) to see the new one straight away.
"""
import os
import re

from PIL import Image, ImageDraw, ImageFont

import make_favicon

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
BASE = os.environ.get("OG_BASE", "https://portfolio.iffystudio.site").rstrip("/")
DISCORD = "iffy_studio"
OG_VERSION = "20261216"
W, H = 1200, 630
INTER_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"

TRIPTYCH = ["steam/work/giga-digger.jpg", "steam/work/dungeons-of-paint.jpg", "steam/work/golem-crafter.jpg", "steam/work/forests-fields-fortresses.jpg", "3d/premium/knights-ad.jpg", "3d/premium/serum-ad.jpg"]
PAGES = {
    "index": dict(src=TRIPTYCH, head="Games, animation and art that ship", title="Iffy Studio | Game development, animation, 3D and game art",
                  desc="Game development for Roblox, FiveM, UEFN, Minecraft and Unreal, plus animation, 3D, AI video, thumbnails and Steam art. Fixed quotes.",
                  alt="Roblox, Minecraft and Steam artwork by Iffy Studio"),
    "games": dict(src=["work/56-roblox-pizza-delivery.jpg"], head="Roblox thumbnails, icons and key art", title="Roblox thumbnails, icons and key art | Iffy Studio",
                  desc="Game thumbnails, icons and key art for Roblox experiences, built to be read small in the charts. Fixed quotes.", alt="Roblox animation still: a pizza delivery chase"),
    "minecraft": dict(src=["work/36-minecraft-server-new-season.jpg"], fy=0.12, head="Minecraft key art and thumbnails", title="Minecraft key art and thumbnails | Iffy Studio",
                      desc="Server art for listings and Discord, thumbnails for Minecraft channels and short showcase animation. Fixed quotes.", alt="New Season Minecraft server key art"),
    "steam": dict(src=["steam/work/president-simulator.jpg"], head="Steam capsules, key art and trailers", title="Steam capsules, key art and trailers | Iffy Studio",
                  desc="Capsules, library art, logos and trailers made to Valve's sizes. Fixed quotes. DM iffy_studio on Discord.", alt="President Simulator Steam capsule"),
    "thumbnails": dict(src=["work/44-minecraft-who-s-stronger.jpg"], head="YouTube thumbnails that get the click", title="YouTube thumbnails that get the click | Iffy Studio",
                       desc="Thumbnails for Roblox and Minecraft channels, built to be read in the phone feed. Fixed quotes.", alt="Who's Stronger YouTube thumbnail"),
    "animation": dict(src=["hero/noir.jpg"], head="Roblox animation and cinematics", title="Roblox animation and cinematics | Iffy Studio",
                      desc="Roblox cinematics, combat and VFX animation for Shorts, trailers and channels. Fixed quotes.", alt="Frame from a Roblox cinematic in the rain"),
    "3d": dict(src=["3d/real-serum/hero.jpg", "3d/premium/serum-ad.jpg", "3d/premium/knights-ad.jpg"], head="3D renders, miniatures and environments", title="3D product renders, miniatures and environments | Iffy Studio",
               desc="Product renders, tabletop miniatures and environment kits for brands and miniature makers. Fixed quotes. DM iffy_studio on Discord.", alt="3D product, miniature and environment renders by Iffy Studio"),
    "characters": dict(src=["3d/model-anime/portrait.jpg", "3d/model-knight/portrait.jpg", "3d/model-harpy/portrait.jpg"], head="3D characters and character models", title="3D characters and character models | Iffy Studio",
                       desc="Character sculpts, game-ready models, a rigged runner and character art, shown full length and in close-up. Fixed quotes. DM iffy_studio on Discord.", alt="3D character renders by Iffy Studio"),
    "ai-video": dict(src=["ai-video/voltx.jpg", "ai-video/ugc-bottle.jpg", "ai-video/anim-terrace.jpg"], head="AI video ads and story shorts", title="AI video ads, product spots and story shorts | Iffy Studio",
                     desc="AI-made product spots, UGC-style ads and animated story shorts for brands and creators. Fixed quotes. DM iffy_studio on Discord.", alt="AI product spot, UGC ad and animated story short frames by Iffy Studio"),
    "gaming": dict(src=["work/44-minecraft-who-s-stronger.jpg"], head="Fortnite and Valorant thumbnails", title="Fortnite and Valorant thumbnails | Iffy Studio",
                   desc="Thumbnails for Fortnite and Valorant channels, built for the phone feed. Fixed quotes.", alt="Game thumbnails by Iffy Studio"),
}


def cover(path, w, h, fy=0.5):
    im = Image.open(os.path.join(SITE, path)).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * fy)
    return im.crop((x, y, x + w, y + h))


def card(spec):
    """Artwork on top, a solid dark band underneath for the headline, so text never fights the art."""
    AREA = 470
    img = Image.new("RGB", (W, H), (13, 14, 20))
    n = len(spec["src"])
    if n == 1:
        img.paste(cover(spec["src"][0], W, AREA, spec.get("fy", 0.5)), (0, 0))
    elif n >= 6:  # a full mosaic, three across and two down, edge to edge
        cols, rows, g = 3, 2, 4
        tw, th = (W - g * (cols - 1)) // cols, (AREA - g * (rows - 1)) // rows
        mos = Image.new("RGB", (W, AREA), (13, 14, 20))
        for i, p in enumerate(spec["src"][:cols * rows]):
            mos.paste(cover(p, tw, th), ((i % cols) * (tw + g), (i // cols) * (th + g)))
        img.paste(mos, (0, 0))
    else:  # show every piece whole, side by side, instead of cropping each one
        bg = Image.new("RGB", (W, AREA), (18, 20, 30))
        d0 = ImageDraw.Draw(bg)
        for y in range(AREA):
            d0.line((0, y, W, y), fill=(18 + y // 18, 20 + y // 20, 34 + y // 14))
        gap, pad = 24, 30
        tw = (W - 2 * pad - gap * (n - 1)) // n
        th = int(tw * 9 / 16)
        top = (AREA - th) // 2 + 18
        for i, p in enumerate(spec["src"]):
            t = cover(p, tw, th)
            mask = Image.new("L", (tw, th), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=16, fill=255)
            bg.paste(t, (pad + i * (tw + gap), top), mask)
        img.paste(bg, (0, 0))
    img = img.convert("RGBA")
    d = ImageDraw.Draw(img)
    d.rectangle((0, AREA, W, AREA + 5), fill=(255, 210, 31))
    tile = make_favicon.master("IF\nFY", size=240, fill=0.80).resize((76, 76), Image.LANCZOS)
    img.alpha_composite(tile, (36, 30))
    size = 62
    luck = ImageFont.truetype(make_favicon.font_path(), size)
    while d.textlength(spec["head"], font=luck) > W - 96 and size > 40:  # one line: shrink to fit
        size -= 2
        luck = ImageFont.truetype(make_favicon.font_path(), size)
    d.text((48, AREA + 26), spec["head"], font=luck, fill=(255, 255, 255))
    sub = ImageFont.truetype(INTER_BOLD, 30)
    y = AREA + 26 + size + 22
    d.text((48, y), "Fixed quotes", font=sub, fill=(255, 210, 31))
    x = 48 + d.textlength("Fixed quotes", font=sub) + 28
    d.text((x, y), f"Discord: {DISCORD}", font=sub, fill=(205, 210, 225))
    return img.convert("RGB")


def tags(page, spec):
    url = f"{BASE}/" if page == "index" else f"{BASE}/{page}.html"
    img = f"{BASE}/og/{page}.jpg?v={OG_VERSION}"   # a new number makes WhatsApp and others fetch the new picture instead of their cached one
    t, ds, alt = spec["title"], spec["desc"], spec["alt"]
    return (f'<!-- social:start -->\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="Iffy Studio">\n'
            f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{ds}">\n<meta property="og:url" content="{url}">\n'
            f'<meta property="og:image" content="{img}">\n<meta property="og:image:width" content="{W}">\n<meta property="og:image:height" content="{H}">\n'
            f'<meta property="og:image:alt" content="{alt}">\n<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{t}">\n<meta name="twitter:description" content="{ds}">\n<meta name="twitter:image" content="{img}">\n<!-- social:end -->\n')


def apply(page):
    """Write one page's card and meta tags (used by make_steam_page.py, which rebuilds steam.html from a template)."""
    spec = PAGES[page]
    os.makedirs(os.path.join(SITE, "og"), exist_ok=True)
    out = os.path.join(SITE, "og", page + ".jpg")
    card(spec).save(out, quality=86, optimize=True, progressive=True)
    path = os.path.join(SITE, page + ".html")
    s = open(path).read()
    s = re.sub(r"<!-- social:start -->.*?<!-- social:end -->\n?", "", s, flags=re.S)
    s = re.sub(r'[ \t]*<meta (?:property="og:|name="twitter:)[^>]*>\n', "", s)
    assert s.count('<link rel="canonical"') == 1, f"canonical link missing in {page}.html"
    s = s.replace('<link rel="canonical"', tags(page, spec) + '<link rel="canonical"', 1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + (f"{BASE}/" if page == "index" else f"{BASE}/{page}.html") + m.group(2), s)
    open(path, "w").write(s)
    return os.path.getsize(out) // 1024


def main():
    for p in PAGES:
        print(p, f"{apply(p)} KB")


if __name__ == "__main__":
    main()
