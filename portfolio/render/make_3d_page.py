#!/usr/bin/env python3
"""Builds the 3D page (site/3d.html) from the renders in out_3d/ and wires it into the whole site.

   python3 make_3d_page.py

Copies the stills and loops into site/3d/<piece>/, writes site/3d.html, adds a "3D" link to every page's nav, and applies the
shared pieces (contact bar, favicon, link previews, hero reel) so rebuilding never drops them.

The 3D pieces are deliberately NOT in site/works.json. roblox_outreach.threed_ready() counts works.json pieces labelled
minis, product or vtuber, so keeping them out means the 3D emails stay held until you decide the wording of those emails
matches what this page shows. See site/README.md.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
OUT = os.path.join(HERE, "out_3d")
FILES = ["hero.jpg", "hero2.jpg", "square.jpg", "turntable.mp4"]

GROUPS = [
    ("product", "Product renders", "For product and e-commerce brands",
     "Studio-style renders of products that don't need a photo shoot: new colourways, listing images, ad backdrops. Each piece comes as a hero shot, a square crop for listings and a turntable.",
     [("serum", "Lumen serum", "Beauty", "Glass, liquid, a gold collar and a printed label, lit like a studio shot."),
      ("jar", "Cedar & Sage candle", "Home and candles", "A ceramic jar with a wooden lid and a label, set with props for a lifestyle feel."),
      ("lamp", "Brass desk lamp", "Lighting", "A glowing shade in a dark set, to show a light as it looks when it is on.")]),
    ("minis", "Tabletop miniatures", "For miniature and tabletop brands",
     "Display renders for miniature lines: the unpainted primer next to the painted version, the way buyers and backers want to see a sculpt before they pay.",
     [("knight-pair", "Knight, primer and painted", "Primer vs painted", "The same sculpt twice: grey primer on the left, painted on the right."),
      ("knight-solo", "Painted knight", "Turntable", "The painted miniature on its base, turning, with metallic armour and a red tabard.")]),
    ("vtuber", "Character model art", "For VTubers and streamers",
     "Chibi character art in 3D, with a hero shot and a waving loop for a stream intro. Each comes in a set with a backdrop made for the overlay.",
     [("chibi-pink", "Pink cat-ear streamer", "Character", "Twin tails, headphones, a microphone and a wave. Pastel set built for a stream intro."),
      ("chibi-mint", "Mint cat-ear streamer", "Character", "The same build in a second colourway, to show a character with a range of looks.")]),
]


BANNERS = {
    "product": ("videos", [("serum-ad", "Lumen vitamin C serum: product ad banner"), ("jar-ad", "Cedar & Sage soy candle: product ad banner"), ("lamp-ad", "Brass desk lamp: product ad banner")]),
    "minis": ("ba", [("knights-ad", "Knights of the Ashen Road: miniatures campaign banner, primer next to painted")]),
    "vtuber": ("videos", [("streamer-ad", "Starting soon stream screen with a pink streamer character"), ("streamer2-ad", "Be right back stream screen with a mint streamer character")]),
}


def banners(gid):
    cls, items = BANNERS[gid]
    imgs = "".join(f'<img src="3d/premium/{f}.jpg" alt="{alt}" loading="lazy" data-zoom style="width:100%;border-radius:10px;display:block;cursor:zoom-in">' for f, alt in items)
    return f'<div class="{cls}" style="margin-bottom:26px">{imgs}</div>'


def figure(slug, title, tag, cap):
    d = f"3d/{slug}"
    return (f'<figure class="piece"><img src="{d}/hero.jpg" alt="{title}: {tag}" loading="lazy" data-zoom>'
            f'<figcaption><span class="name">{title}</span><span class="tag">{tag}</span></figcaption></figure>')


def loop(slug, title, cap, motion):
    d = f"3d/{slug}"
    label = "motion loop" if motion else "turntable"
    return (f'<figure class="vidcard"><video src="{d}/turntable.mp4" poster="{d}/hero.jpg" controls loop muted playsinline preload="none" aria-label="{title} {label}"></video>'
            f'<div class="meta"><b>{title}</b><span>5 s {label}</span></div><p class="cap">{cap}</p></figure>')


def section(gid, title, eyebrow, lede, items):
    motion = gid == "vtuber"
    stills = "".join(figure(*i) for i in items)
    loops = "".join(loop(i[0], i[1], i[3], motion) for i in items)
    return f'''
  <section id="{gid}" aria-labelledby="{gid}-h">
    <div class="head"><div><p class="eyebrow">{eyebrow}</p><h2 id="{gid}-h">{title}</h2></div><p class="lede" style="max-width:44ch">{lede}</p></div>
    {banners(gid)}
    <p class="eyebrow" style="margin:6px 0 14px">The 3D renders behind them</p>
    <div class="wall swipe">{stills}</div>
    <div class="videos" style="margin-top:22px">{loops}</div>
  </section>'''


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>3D product renders, miniatures and characters | Iffy Studio</title>
<meta name="description" content="3D product renders, tabletop miniatures and character model art for brands, miniature makers and VTubers. First piece free.">
<link rel="canonical" href="https://iffy13.github.io/scouting/3d.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body data-gallery="3d">

<header class="top wrap">
  <a class="logo" href="index.html">IFFY <b>STUDIO</b></a>
  <nav class="nav" aria-label="Portfolio sections">
    <a href="games.html">Roblox</a>
    <a href="minecraft.html">Minecraft</a>
    <a href="steam.html">Steam &amp; Unreal</a>
    <a href="3d.html">3D</a>
    <a href="gaming.html" data-needs="gaming" hidden>Fortnite &amp; Valorant</a>
    <a href="thumbnails.html">YouTube</a>
    <a href="animation.html">Animation</a>
  </nav>
  <a class="btn small" href="#contact">Free test piece</a>
</header>

<main class="wrap">
  <section class="hero" aria-labelledby="h1">
    <div class="copy">
      <p class="eyebrow">3D for brands, miniature makers and VTubers</p>
      <h1 id="h1">Show it in <span class="hl">3D</span> before it exists</h1>
      <p class="lede">Product renders, tabletop miniatures and character art. Below is a set of pieces for invented brands, so you can judge the quality before you send anything.</p>
      <div class="ctas"><a class="btn" href="#contact">First piece free</a><a class="btn ghost" href="#product">See the work</a></div>
      <div class="facts"><span>Product renders</span><span>Miniature turntables</span><span>Character art</span><span>Quoted in USD</span></div>
    </div>
    <figure class="hero-shot"></figure>
  </section>

  <section aria-labelledby="make-h">
    <p class="eyebrow">What I make</p>
    <h2 id="make-h">Three things, done properly</h2>
    <ul class="cols">
      <li><b>Product renders.</b> Hero shots, square listing crops and turntables, with the product lit and set like a studio photo.</li>
      <li><b>Colourways and variants.</b> One model, many looks, so a new colour does not need a new shoot.</li>
      <li><b>Miniature display renders.</b> Primer and painted side by side, plus a turntable for a campaign page.</li>
      <li><b>Character model art.</b> A character in 3D with a backdrop and a short loop for a stream intro.</li>
      <li><b>Designed layouts.</b> The render set into an ad, a campaign banner or a stream screen, with the type and spacing done for you.</li>
      <li><b>Files for your channels.</b> Stills for your store and ads, and a loop for social.</li>
    </ul>
    <div class="honest">
      <p class="eyebrow">Where I'm new</p>
      <p>Everything on this page is concept work for invented brands and characters, so there are no client results to show. These are clean, stylised renders, not photoreal ones. I don't yet make rigged VTuber models for apps like VSeeFace or VTube Studio, and I don't sculpt printable files for miniatures. If you need one of those, ask first and I'll tell you straight whether I can do it. The first piece is free, so you judge the file and not my claims.</p>
    </div>
  </section>
@@SECTIONS@@
  <section aria-labelledby="steps-h">
    <p class="eyebrow">Ordering</p>
    <h2 id="steps-h">How it works</h2>
    <div class="steps">
      <div class="step"><div><h3>Send the product or idea</h3><p>Photos, a reference, a brand colour, or the character you have in mind.</p></div></div>
      <div class="step"><div><h3>A first piece in 48 hours</h3><p>One finished render to judge, not a rough sketch. No payment before it.</p></div></div>
      <div class="step"><div><h3>Refine and deliver</h3><p>Two rounds of changes, then full-size stills and the loop, ready to use.</p></div></div>
    </div>
  </section>

  <section id="contact" aria-labelledby="contact-h">
    <div class="contact">
      <p class="eyebrow">Free first piece</p>
      <h2 id="contact-h">Send the product, the sculpt or the character</h2>
      <p class="lede">Tell me what you sell or make, and what the render has to do. I'll make one finished piece first, yours to keep. If it isn't the fit, no hard feelings.</p>
      <div class="mail">
        <code id="addr">samuel@iffystudio.site</code>
        <button class="btn small" id="copy" type="button">Copy email</button>
        <span class="dc">Discord <code data-discord>@iffy</code></span>
      </div>
      <p class="small-note" id="copyNote" role="status">Quotes in USD.</p>
    </div>
  </section>
</main>

<footer class="wrap">Iffy Studio &middot; 3D renders, game art, animation and thumbnails. The brands and characters on this page are invented for the samples.</footer>

<dialog id="viewer"><img id="viewerImg" alt=""><video id="viewerVid" muted loop playsinline controls hidden></video><button type="button" id="close">Close</button></dialog>
<script src="config.js"></script>
<script src="app.js" defer></script>
</body>
</html>
"""

NAV_OLD = '    <a href="steam.html">Steam &amp; Unreal</a>\n'
NAV_NEW = NAV_OLD + '    <a href="3d.html">3D</a>\n'


def add_nav(path):
    s = open(path).read()
    if 'href="3d.html"' in s or NAV_OLD not in s:
        return False
    open(path, "w").write(s.replace(NAV_OLD, NAV_NEW, 1))
    return True


def main():
    for gid, *_rest, items in GROUPS:
        for slug, *_ in items:
            dst = os.path.join(SITE, "3d", slug)
            os.makedirs(dst, exist_ok=True)
            for f in FILES:
                src = os.path.join(OUT, slug, f)
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(dst, f))
    html = PAGE.replace("@@SECTIONS@@", "".join(section(*g) for g in GROUPS))
    path = os.path.join(SITE, "3d.html")
    open(path, "w").write(html)
    import contactbar, make_favicon, make_hero_reels, make_previews
    contactbar.ensure(path)
    make_favicon.ensure(path)
    make_previews.apply("3d")
    make_hero_reels.apply("3d")
    changed = [p for p in contactbar.PAGES if p != "3d" and add_nav(os.path.join(SITE, p + ".html"))]
    print("wrote site/3d.html; nav link added to:", ", ".join(changed) or "(already everywhere)")


if __name__ == "__main__":
    main()
