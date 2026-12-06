#!/usr/bin/env python3
"""Premium finishing and designed compositions for the 3D pieces.

   python3 premium.py            builds every banner into out_3d/premium/ and copies the finished ones to site/3d/premium/

Steps: a 4K plate from run_plates.js is downscaled to 1920x1080 (supersampling for clean edges), finished with a soft highlight
bloom, a gentle contrast curve, a vignette and fine film grain, then laid out with real typography. Fonts are open source
(SIL OFL) and downloaded at run time. Every banner carries a small "Concept render" line, because the brands are invented.
"""
import os
import re
import shutil
import tempfile
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PLATES = os.path.join(HERE, "out_3d", "plates")
OUT = os.path.join(HERE, "out_3d", "premium")
SITE = os.path.join(HERE, "..", "..", "site", "3d", "premium")
W, H = 1920, 1080
INTER = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
_cache = {}


def gfont(family, wght, size):
    key = (family, wght)
    if key not in _cache:
        d = os.path.join(tempfile.gettempdir(), "iffy_premium_fonts")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"{family.replace(' ', '')}-{wght}.ttf")
        if not os.path.exists(p):
            css = urllib.request.urlopen(urllib.request.Request(f"https://fonts.googleapis.com/css2?family={family.replace(' ', '+')}:wght@{wght}", headers={"User-Agent": "Mozilla/4.0"})).read().decode()
            url = re.search(r"https://[^)]*\.ttf", css).group(0)
            open(p, "wb").write(urllib.request.urlopen(url).read())
        _cache[key] = p
    return ImageFont.truetype(_cache[key], size)


def finish(img, bloom=.30, vig=.28, grain=.018, contrast=1.06, warm=(1.0, 1.0, 1.0)):
    a = np.asarray(img.convert("RGB")).astype("float32") / 255
    lum = a @ np.array([.2126, .7152, .0722], dtype="float32")
    hi = np.clip((lum - .80) / .2, 0, 1)[..., None] * a
    glow = np.asarray(Image.fromarray((hi * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(22))).astype("float32") / 255
    a = 1 - (1 - a) * (1 - glow * bloom)                      # screen-blend the highlight glow
    a = np.clip((a - .5) * contrast + .5, 0, 1)               # gentle contrast
    a = a * np.array(warm, dtype="float32")
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    v = 1 - vig * (((xx - a.shape[1] / 2) / (a.shape[1] / 1.1)) ** 2 + ((yy - a.shape[0] / 2) / (a.shape[0] / 1.1)) ** 2)
    a = a * np.clip(v, .55, 1)[..., None]
    a = a + np.random.RandomState(1).normal(0, grain, a.shape[:2])[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8"))


def plate(name):
    return finish(Image.open(os.path.join(PLATES, name + ".jpg")).convert("RGB").resize((W, H), Image.LANCZOS))


def tracked(d, xy, text, font, fill, track=0, anchor="l"):
    x, y = xy
    widths = [d.textlength(c, font=font) + track for c in text]
    total = sum(widths) - track
    if anchor == "m":
        x -= total / 2
    for c, w in zip(text, widths):
        d.text((x, y), c, font=font, fill=fill)
        x += w
    return total


def pill(d, xy, text, font, bg, fg, padx=34, pady=16, radius=None):
    x, y = xy
    w = d.textlength(text, font=font) + padx * 2
    h = font.size + pady * 2
    d.rounded_rectangle((x, y, x + w, y + h), radius=radius or h // 2, fill=bg)
    d.text((x + padx, y + pady - 3), text, font=font, fill=fg)
    return w, h


def footer(d, text, fill, x=150, anchor_right=False):
    f = ImageFont.truetype(INTER_M, 17)
    tw = d.textlength(text, font=f)
    d.text((W - 60 - tw if anchor_right else x, H - 52), text, font=f, fill=fill)


def product_ad(plate_name, eyebrow, head, body, cta, colors, footer_text, out, cta_extra=None):
    bg, ink, accent, sub, ctabg, ctafg = colors
    im = plate(plate_name)
    d = ImageDraw.Draw(im)
    x = 150
    tracked(d, (x, 250), eyebrow, ImageFont.truetype(INTER, 22), accent, track=7)
    y = 310
    hf = gfont("Cormorant Garamond", 700, 124)
    for line in head:
        d.text((x, y), line, font=hf, fill=ink)
        y += 112
    d.line((x, y + 26, x + 90, y + 26), fill=accent, width=4)
    bf = ImageFont.truetype(INTER_M, 27)
    for i, ln in enumerate(body):
        d.text((x, y + 62 + i * 40), ln, font=bf, fill=sub)
    by = y + 62 + len(body) * 40 + 36
    w, h = pill(d, (x, by), cta, ImageFont.truetype(INTER, 24), ctabg, ctafg)
    if cta_extra:
        d.text((x + w + 28, by + 22), cta_extra, font=ImageFont.truetype(INTER_M, 22), fill=sub)
    footer(d, footer_text, sub)
    im.save(out, quality=94)


def knights_ad(out):
    im = plate("knights-ad")
    d = ImageDraw.Draw(im)
    tf = gfont("Cinzel", 800, 92)
    title = "KNIGHTS OF THE ASHEN ROAD"
    tw = d.textlength(title, font=tf)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text(((W - tw) / 2, 92), title, font=tf, fill=255)
    grad = Image.new("RGB", (W, H))
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        t = min(1, max(0, (y - 92) / 110))
        gd.line((0, y, W, y), fill=(int(255 - 40 * t), int(236 - 80 * t), int(170 - 90 * t)))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text(((W - tw) / 2 + 3, 98), title, font=tf, fill=(0, 0, 0, 170))
    im = Image.alpha_composite(im.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(4))).convert("RGB")
    im.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(im)
    tracked(d, (W / 2, 214), "32 MM RESIN MINIATURES  |  KICKSTARTER PREVIEW", ImageFont.truetype(INTER, 24), (206, 214, 232), track=8, anchor="m")
    tag = ImageFont.truetype(INTER, 22)
    for label, cx in (("UNPAINTED PRIMER", 560), ("PAINTED", 1370)):
        w = sum(d.textlength(c, font=tag) + 5 for c in label) - 5 + 70
        d.rounded_rectangle((cx - w / 2, 958, cx + w / 2, 1014), radius=28, fill=(20, 22, 28) if label == "PAINTED" else (20, 22, 28), outline=(255, 214, 120) if label == "PAINTED" else (150, 156, 170), width=2)
        tracked(d, (cx, 972), label, tag, (255, 226, 150) if label == "PAINTED" else (200, 205, 215), track=5, anchor="m")
    footer(d, "Concept render  |  Iffy Studio", (140, 148, 164), x=60)
    im.save(out, quality=94)


def streamer_ad(plate_name, title, sub, count, handle_cols, hair, out, left=False):
    im = plate(plate_name)
    d = ImageDraw.Draw(im)
    x0 = 150 if left else 1010
    big = gfont("Fredoka", 700, 128)
    y = 250
    for line in title:
        for off, col in (((7, 8), (0, 0, 0, 0)),):
            pass
        d.text((x0, y), line, font=big, fill=(255, 255, 255), stroke_width=10, stroke_fill=hair)
        y += 138
    cf = gfont("Fredoka", 600, 70)
    cw = d.textlength(count, font=cf) + 90
    d.rounded_rectangle((x0, y + 18, x0 + cw, y + 124), radius=53, fill=(255, 255, 255), outline=hair, width=6)
    d.text((x0 + 45, y + 30), count, font=cf, fill=hair)
    sf = gfont("Fredoka", 600, 38)
    d.text((x0, y + 160), sub, font=sf, fill=(255, 255, 255), stroke_width=3, stroke_fill=hair)
    hx = x0
    hf = ImageFont.truetype(INTER, 24)
    for label, col in handle_cols:
        w = d.textlength(label, font=hf) + 64
        d.rounded_rectangle((hx, y + 240, hx + w, y + 298), radius=29, fill=col)
        d.text((hx + 32, y + 253), label, font=hf, fill=(255, 255, 255))
        hx += w + 16
    footer(d, "Concept stream screen  |  Iffy Studio", hair, x=W - 460)
    im.save(out, quality=94)


def main():
    os.makedirs(OUT, exist_ok=True)
    product_ad("serum-ad", "LUMEN  |  VITAMIN C SERUM", ["Radiance,", "bottled."], ["A lightweight daily serum", "for a brighter-looking glow."], "Shop Lumen",
               ((0, 0, 0), (42, 33, 24), (150, 112, 58), (98, 82, 64), (42, 33, 24), (246, 239, 228)), "30 ml  |  Concept render  |  Iffy Studio", f"{OUT}/serum-ad.jpg", "Free shipping over $40")
    product_ad("jar-ad", "CEDAR & SAGE  |  SOY CANDLE", ["Slow evenings,", "lit by hand."], ["Hand-poured soy wax in a", "ceramic jar. 55-hour burn."], "Shop the candle",
               ((0, 0, 0), (243, 236, 222), (214, 178, 106), (190, 198, 188), (232, 200, 130), (36, 30, 22)), "8 oz  |  Concept render  |  Iffy Studio", f"{OUT}/jar-ad.jpg", "Hand-poured in small batches")
    product_ad("lamp-ad", "BRASS DESK LAMP", ["Light, on", "your terms."], ["A solid brass arm and a warm", "glow that reads on camera."], "See the lamp",
               ((0, 0, 0), (246, 240, 228), (222, 182, 104), (196, 190, 178), (232, 200, 130), (30, 26, 20)), "Concept render  |  Iffy Studio", f"{OUT}/lamp-ad.jpg")
    knights_ad(f"{OUT}/knights-ad.jpg")
    streamer_ad("streamer-ad", ["STARTING", "SOON"], "chill games  |  chat  |  good vibes", "00:05:00", [("twitch.tv/yourhandle", (145, 70, 255)), ("@yourhandle", (230, 60, 110))], (222, 70, 150), f"{OUT}/streamer-ad.jpg")
    streamer_ad("streamer2-ad", ["BE RIGHT", "BACK"], "grabbing a snack, don't go anywhere", "~ 3 min", [("twitch.tv/yourhandle", (145, 70, 255)), ("@yourhandle", (30, 150, 180))], (30, 150, 180), f"{OUT}/streamer2-ad.jpg", left=True)
    os.makedirs(SITE, exist_ok=True)
    for f in os.listdir(OUT):
        shutil.copy2(os.path.join(OUT, f), os.path.join(SITE, f))
    print("built:", ", ".join(sorted(os.listdir(OUT))))


if __name__ == "__main__":
    main()
