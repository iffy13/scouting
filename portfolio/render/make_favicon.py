#!/usr/bin/env python3
"""Makes the site icon (browser tab, bookmarks, phone home screen) and adds it to every page.

   python3 make_favicon.py            write the icons into site/ and link them from every page
   python3 make_favicon.py preview    write a comparison sheet of designs to the path given in PREVIEW_OUT

Design: a gold rounded tile with dark chunky lettering in the Luckiest Guy font, the same colours and lettering as the
site logo. The font is downloaded at run time (it is open source, SIL OFL) and is not stored in the repo.
Files written to site/: favicon.ico, favicon-16.png, favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png, site.webmanifest
"""
import json
import os
import re
import sys
import tempfile
import urllib.request

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
PAGES = ["index", "games", "minecraft", "steam", "thumbnails", "animation", "gaming"]
GOLD, INK, STAGE = (255, 210, 31), (29, 22, 0), (13, 14, 20)
PREVIEW_OUT = os.environ.get("PREVIEW_OUT", "favicon_preview.png")

HEAD = '''<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="favicon-16.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="site.webmanifest">
<meta name="theme-color" content="#0d0e14">
'''


def font_path():
    d = os.path.join(tempfile.gettempdir(), "iffy_favicon_font")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "LuckiestGuy.ttf")
    if not os.path.exists(p):
        css = urllib.request.urlopen("https://fonts.googleapis.com/css2?family=Luckiest+Guy").read().decode()
        url = re.search(r"https://[^)]*\.ttf", css).group(0)
        open(p, "wb").write(urllib.request.urlopen(url).read())
    return p


def master(text, size=1024, radius=0.22, bg=GOLD, fg=INK, fill=0.74):
    """Draw the icon big, then scale down so small sizes stay crisp."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * radius), fill=bg)
    fs = size
    while True:  # largest font size whose text fits the target share of the tile
        f = ImageFont.truetype(font_path(), fs)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if (r - l) <= size * fill and (b - t) <= size * fill:
            break
        fs -= 8
    x = (size - (r - l)) / 2 - l
    y = (size - (b - t)) / 2 - t
    d.text((x, y), text, font=f, fill=fg)
    return img


def write_icons(text):
    m = master(text)
    out = {}
    for name, px in [("favicon-16.png", 16), ("favicon-32.png", 32), ("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)]:
        im = m.resize((px, px), Image.LANCZOS)
        if name == "apple-touch-icon.png":  # iOS rounds the corners itself, so give it a full square
            sq = Image.new("RGBA", (px, px), GOLD + (255,))
            sq.alpha_composite(master(text, radius=0).resize((px, px), Image.LANCZOS))
            im = sq.convert("RGB")
        im.save(os.path.join(SITE, name))
        out[name] = px
    m.resize((48, 48), Image.LANCZOS).save(os.path.join(SITE, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    json.dump({"name": "Iffy Studio", "short_name": "Iffy Studio", "start_url": "./", "display": "browser", "background_color": "#0d0e14", "theme_color": "#0d0e14",
               "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]},
              open(os.path.join(SITE, "site.webmanifest"), "w"), indent=1)
    return out


def ensure(path):
    """Link the icons from one page's <head>. Safe to run again."""
    s = open(path).read()
    if 'rel="apple-touch-icon"' in s:
        return False
    assert s.count("</head>") == 1, f"expected one head in {path}"
    open(path, "w").write(s.replace("</head>", HEAD + "</head>", 1))
    return True


def preview(options):
    tile = 160
    sheet = Image.new("RGB", (len(options) * (tile + 20) + 20, 2 * (tile + 20) + 150), (40, 40, 40))
    for i, (label, text) in enumerate(options):
        x = 20 + i * (tile + 20)
        m = master(text)
        sheet.paste(m.resize((tile, tile), Image.LANCZOS), (x, 20), m.resize((tile, tile), Image.LANCZOS))
        for j, bg in enumerate([STAGE, (240, 240, 240)]):
            strip = Image.new("RGB", (tile, 44), bg)
            for k, px in enumerate([16, 32]):
                ic = m.resize((px, px), Image.LANCZOS)
                strip.paste(ic, (10 + k * 50, 6 if px == 32 else 14), ic)
            sheet.paste(strip, (x, 20 + tile + 12 + j * 52))
        ImageDraw.Draw(sheet).text((x, 20 + tile + 118), label, fill=(255, 210, 31))
    sheet.save(PREVIEW_OUT)
    print("preview written to", PREVIEW_OUT)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        preview([("IS", "IS"), ("I", "I"), ("IFFY", "IFFY"), ("iS", "iS")])
    else:
        text = os.environ.get("ICON_TEXT", "IS")
        print(write_icons(text))
        for p in PAGES:
            print(p, "linked" if ensure(os.path.join(SITE, p + ".html")) else "already linked")
