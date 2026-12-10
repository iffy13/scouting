#!/usr/bin/env python3
"""Makes the site icon (browser tab, bookmarks, phone home screen) and adds it to every page.

   python3 make_favicon.py            write the icons into site/ and link them from every page
   python3 make_favicon.py preview    write a comparison sheet of designs to the path given in PREVIEW_OUT

Design: a gold rounded tile with dark chunky stacked lettering (IF over FY) in the Luckiest Guy font, the same colours and lettering as the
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
PAGES = ["index", "games", "minecraft", "steam", "3d", "characters", "ai-video", "thumbnails", "animation", "gaming"]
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


def master(text, size=1024, radius=0.22, bg=GOLD, fg=INK, fill=0.74, gap=0.04):
    """Draw the icon big, then scale down so small sizes stay crisp. Use \n in text for stacked lines."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * radius), fill=bg)
    lines = text.split("\n")
    fs = size
    while True:  # largest font size whose block of lines fits the target share of the tile
        f = ImageFont.truetype(font_path(), fs)
        boxes = [d.textbbox((0, 0), ln, font=f) for ln in lines]
        w = max(bx[2] - bx[0] for bx in boxes)
        hs = [bx[3] - bx[1] for bx in boxes]
        total = sum(hs) + int(size * gap) * (len(lines) - 1)
        if w <= size * fill and total <= size * fill:
            break
        fs -= 8
    y = (size - total) / 2
    for ln, bx, h in zip(lines, boxes, hs):
        x = (size - (bx[2] - bx[0])) / 2 - bx[0]
        d.text((x, y - bx[1]), ln, font=f, fill=fg)
        y += h + int(size * gap)
    return img


def write_icons(text):
    fill = 0.80 if "\n" in text else 0.74
    m = master(text, fill=fill)
    out = {}
    for name, px in [("favicon-16.png", 16), ("favicon-32.png", 32), ("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)]:
        im = m.resize((px, px), Image.LANCZOS)
        if name == "apple-touch-icon.png":  # iOS rounds the corners itself, so give it a full square
            sq = Image.new("RGBA", (px, px), GOLD + (255,))
            sq.alpha_composite(master(text, radius=0, fill=fill).resize((px, px), Image.LANCZOS))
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
        m = master(text, fill=0.88 if label.startswith("IFFY") else 0.80 if "/" in label else 0.74)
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
        preview([("IFFY wide", "IFFY"), ("IF / FY", "IF\nFY"), ("IS (current)", "IS")])
    else:
        text = os.environ.get("ICON_TEXT", "IF\nFY").replace("\\n", "\n")
        print(write_icons(text))
        for p in PAGES:
            print(p, "linked" if ensure(os.path.join(SITE, p + ".html")) else "already linked")
