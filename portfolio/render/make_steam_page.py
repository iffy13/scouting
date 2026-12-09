#!/usr/bin/env python3
"""Copies the rendered Steam packs from out_steam/ into site/steam/ and writes site/steam.html.

   python3 make_steam_page.py

Add a game: add it to GAMES below (and to the engine in steam.html / run_steam.js), render it, run this again.
The steam pieces live in site/steam and are NOT in works.json, so they do not open the Unreal / Steam email hold
in roblox_outreach.unreal_ready(). Opening that is a separate, deliberate step.
"""
import json
import os
import shutil

from enhance_refs import PIECES

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
OUT = os.path.join(HERE, "out_steam")

GAMES = [
    ("neon-overdrive", "Neon Overdrive", "Arcade racer", "Synthwave night racing. Hot colours, hard contrast, a logo that glows at thumbnail size."),
    ("hollow-lantern", "Hollow Lantern", "Dark fantasy adventure", "A lone figure, one warm light, a forest that wants her back. Moody without going muddy."),
    ("mossglen", "Mossglen", "Cozy farming sim", "Golden hour, soft shapes, a friendly logo. Built to make a scroll stop and relax."),
    ("starfall-drifters", "Starfall Drifters", "Space roguelike", "Big planet, tight ship, enemies and lasers. Reads in one glance, even as a 231 px capsule."),
    ("ember-deck", "Ember Deck", "Roguelike deckbuilder", "A table, a hand of cards and one burning hero card. Warm light, readable card art, a logo that sits on the cards."),
    ("pale-corridor", "Pale Corridor", "Survival horror", "Long hall, flickering lights, something too tall at the far end. Restraint over gore, with a glitch logo."),
    ("skyhop", "Skyhop", "Cozy platformer", "Floating islands, a round hero mid-hop, coins and a far-off castle. Bright, friendly and easy to read small."),
]
FILES = ["board.jpg", "hero.jpg", "header.jpg", "capsule.jpg", "small.jpg", "vertical.jpg", "library.jpg", "logo.png", "shot2.jpg", "shot3.jpg"]


def gallery(kinds, heading, eyebrow, lede, cls="mason"):
    figs = "".join(
        f'<figure><img src="steam/work/{slug}.jpg" alt="{title}: Steam {kind.lower()}" loading="lazy" data-zoom>'
        f'<figcaption><span class="name">{title}</span><span class="tag">{kind}</span></figcaption></figure>'
        for slug, title, kind in PIECES if kind in kinds)
    return f'''
  <section aria-labelledby="{eyebrow}-h">
    <p class="eyebrow">{eyebrow}</p>
    <h2 id="{eyebrow}-h">{heading}</h2>
    <p class="lede" style="margin-top:12px">{lede}</p>
    <div class="{cls}">{figs}</div>
  </section>'''


def trailers_section():
    """The full-length trailers listed in site/steam/trailers/trailers.json (written by add_trailers.py)."""
    try:
        items = json.load(open(os.path.join(SITE, "steam", "trailers", "trailers.json")))
    except Exception:
        return ""
    cards = "".join(
        f'''<figure class="vidcard"><video src="{t["mp4"]}" poster="{t["poster"]}" controls playsinline preload="none" aria-label="Trailer: {t["title"]}"></video>
        <div class="meta"><b>{t["title"]}</b><span>{t["seconds"] // 60}:{t["seconds"] % 60:02d}</span></div><p class="cap">{t["caption"]}</p></figure>''' for t in items)
    return f'''
  <section id="trailers" aria-labelledby="trailers-h">
    <p class="eyebrow">Steam trailers</p>
    <h2 id="trailers-h">Trailers with sound</h2>
    <p class="lede" style="margin-top:12px">Trailers for indie games. Press play, they have sound.</p>
    <div class="videos" style="margin-top:22px">{cards}</div>
  </section>'''


def poster(gid):
    return f"steam/{gid}/capsule.jpg"


def section(gid, title, genre, blurb):
    d = f"steam/{gid}"
    has_trailer = os.path.exists(os.path.join(SITE, d, "trailer.mp4"))
    vid = (f'''<figure class="vidcard"><video src="{d}/trailer.mp4" poster="{d}/capsule.jpg" controls loop playsinline preload="metadata" aria-label="Concept trailer for {title}"></video>
        <div class="meta"><b>Concept trailer</b><span>16 s, with sound</span></div><p class="cap">Camera move, title beats, logo reveal and a synthesised score, cut for a fictional game.</p></figure>''' if has_trailer else "")
    return f'''
  <section id="{gid}" aria-labelledby="{gid}-h">
    <div class="head"><div><p class="eyebrow">{genre}</p><h2 id="{gid}-h">{title}</h2></div><p class="lede" style="max-width:40ch">{blurb}</p></div>
    <div class="ba" style="margin-top:22px"><img src="{d}/board.jpg" alt="{title} Steam pack: logo, main capsule, vertical capsule and small capsule" loading="lazy" data-zoom></div>
    <div class="wall swipe" style="margin-top:22px">
      <figure class="piece"><img src="{d}/hero.jpg" alt="{title} library hero, no text" loading="lazy" data-zoom><figcaption><span class="name">Library hero</span><span class="tag">3840 x 1240</span></figcaption></figure>
      <figure class="piece"><img src="{d}/header.jpg" alt="{title} header capsule" loading="lazy" data-zoom><figcaption><span class="name">Header capsule</span><span class="tag">460 x 215</span></figcaption></figure>
      <figure class="piece"><img src="{d}/shot2.jpg" alt="{title} store page still" loading="lazy" data-zoom><figcaption><span class="name">Store page still</span><span class="tag">1920 x 1080</span></figcaption></figure>
    </div>
    <div class="videos" style="margin-top:22px">
      {vid}
      <figure class="vidcard"><img src="{d}/library.jpg" alt="{title} library capsule" loading="lazy" style="width:auto;max-height:340px;border-radius:10px;display:block;cursor:zoom-in" data-zoom>
        <div class="meta"><b>Library capsule and logo</b><span>600 x 900 + PNG</span></div><p class="cap">The logo also comes as a transparent PNG for the library overlay.</p></figure>
    </div>
  </section>'''


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Steam capsules, library art and trailers | Iffy Studio</title>
<meta name="description" content="Steam capsule art, library hero, logo and short trailers for indie games, made to Valve's sizes. First piece free.">
<meta property="og:title" content="Steam art by Iffy Studio">
<meta property="og:description" content="Capsules, library art and trailers for Steam indie games.">
<meta property="og:image" content="https://portfolio.iffystudio.site/steam/neon-overdrive/capsule.jpg">
<meta property="og:url" content="https://portfolio.iffystudio.site/steam.html">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://portfolio.iffystudio.site/steam.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body data-gallery="steam">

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
      <p class="eyebrow">For Steam developers</p>
      <h1 id="h1">Your store page gets <span class="hl">one capsule</span> to win the click</h1>
      <p class="lede">Capsules, library art, logos and short trailers for Steam pages, made to Valve's sizes. Below: Steam key art, pack boards, and a full pack with trailer for seven invented games.</p>
      <div class="ctas"><a class="btn" href="#contact">First piece free</a><a class="btn ghost" href="#neon-overdrive">See the packs</a></div>
      <div class="facts"><span>Every Steam size</span><span>Transparent logo PNG</span><span>Concept trailer</span><span>Quoted in USD</span></div>
    </div>
    <figure class="hero-shot"><img src="steam/neon-overdrive/capsule.jpg" alt="Main capsule for the concept game Neon Overdrive" width="1232" height="706"></figure>
  </section>

@@TRAILERS@@
  <section aria-labelledby="make-h">
    <p class="eyebrow">What I make</p>
    <h2 id="make-h">The whole page, not one image</h2>
    <ul class="cols">
      <li><b>Capsules.</b> Header, main, small and vertical, each composed for its own shape and checked at its real size.</li>
      <li><b>Library hero and logo.</b> A clean 3840 x 1240 hero with no text, plus the logo as a transparent PNG.</li>
      <li><b>Library capsule.</b> The 600 x 900 portrait tile.</li>
      <li><b>Store page stills.</b> 1920 x 1080 art for the screenshot slots.</li>
      <li><b>Short trailer.</b> A camera move, a few title beats, the logo reveal.</li>
      <li><b>Pack board.</b> Everything on one sheet to approve in a single look.</li>
    </ul>
  </section>
@@KEYART@@
@@BOARDS@@
  <section aria-labelledby="concepts-h">
    <p class="eyebrow">Full packs, start to finish</p>
    <h2 id="concepts-h">Seven invented games, every asset</h2>
    <p class="lede" style="margin-top:12px">To show the whole kit in one place I made seven games that don't exist, across racing, fantasy, farming, space, deckbuilding, horror and platforming. Each has a complete Steam pack and a trailer with sound.</p>
    <div class="honest">
      <p class="eyebrow">About these seven</p>
      <p>They are invented, so there are no wishlist or conversion numbers behind them. The soundtracks are synthesised, simple scores made for the concept trailers. They are stylised 3D scenes with painted logos. If your game is hand-painted 2D, judge me on the key art above and send a reference, and I'll tell you straight whether I'm the right fit. The first piece is free, so you judge the file, not my claims.</p>
    </div>
  </section>
@@SECTIONS@@
  <section aria-labelledby="steps-h">
    <p class="eyebrow">Ordering</p>
    <h2 id="steps-h">How it works</h2>
    <div class="steps">
      <div class="step"><div><h3>Send the game</h3><p>Your store page or build, the genre, and any art you already have.</p></div></div>
      <div class="step"><div><h3>Two directions in 48 hours</h3><p>Finished capsule concepts to choose between, not rough sketches.</p></div></div>
      <div class="step"><div><h3>Pick, refine, ship</h3><p>Two rounds of changes, then every Steam size, ready to upload.</p></div></div>
    </div>
  </section>

  <section id="contact" aria-labelledby="contact-h">
    <div class="contact">
      <p class="eyebrow">Free first piece</p>
      <h2 id="contact-h">Send the game, get a capsule back</h2>
      <p class="lede">Tell me what the game is and where it is in development. I'll make one finished capsule first, yours to keep. If it isn't the fit, no hard feelings.</p>
      <div class="mail">
        <code id="addr">samuel@iffystudio.site</code>
        <button class="btn small" id="copy" type="button">Copy email</button>
        <span class="dc">Discord <code data-discord>@iffy</code></span>
      </div>
      <p class="small-note" id="copyNote" role="status">Quotes in USD.</p>
    </div>
  </section>
</main>

<footer class="wrap">Iffy Studio &middot; Game art, animation and thumbnails. Seven of the packs shown are invented games. Steam is a trademark of Valve Corporation; not affiliated with Valve, Roblox Corporation or Mojang.</footer>

<dialog id="viewer"><img id="viewerImg" alt=""><video id="viewerVid" muted loop playsinline controls hidden></video><button type="button" id="close">Close</button></dialog>
<script src="config.js"></script>
<script src="app.js" defer></script>
</body>
</html>
"""


def main():
    for gid, *_ in GAMES:
        dst = os.path.join(SITE, "steam", gid)
        os.makedirs(dst, exist_ok=True)
        for f in FILES:
            src = os.path.join(OUT, gid, f)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(dst, f))
        # the trailer: prefer the version with sound, fall back to the silent render
        for name in ("trailer_sound.mp4", "trailer.mp4"):
            src = os.path.join(OUT, gid, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(dst, "trailer.mp4"))
                break
    html = PAGE.replace("@@TRAILERS@@", trailers_section()).replace("@@KEYART@@", gallery({"Key art"}, "Steam key art and capsules", "Steam work", "Header and capsule art with the logo built in, from cozy to creepy to chaotic. Tap any piece to see it large."))
    html = html.replace("@@BOARDS@@", gallery({"Pack board", "Concept options"}, "Pack boards and concept options", "Presentation", "Logo, main capsule, vertical capsule and small capsule on one sheet, so a team can approve the whole page in a single look.", "mason one"))
    html = html.replace("@@SECTIONS@@", "".join(section(*g) for g in GAMES))
    with open(os.path.join(SITE, "steam.html"), "w") as fh:
        fh.write(html)
    import make_hero_reels
    make_hero_reels.apply("steam")
    import contactbar
    contactbar.ensure(os.path.join(SITE, "steam.html"))
    import make_favicon
    make_favicon.ensure(os.path.join(SITE, "steam.html"))
    import make_previews
    make_previews.apply("steam")
    print("wrote site/steam.html with", len(GAMES), "games")


if __name__ == "__main__":
    main()
