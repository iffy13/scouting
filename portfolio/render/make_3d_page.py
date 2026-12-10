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
FILES = ["hero.jpg", "hero2.jpg", "square.jpg", "portrait.jpg", "turntable.mp4"]

GROUPS = [
    ("realistic", "Ray traced renders", "Made in Blender Cycles",
     "Real glass, metal and soft shadows: pieces lit and rendered the way a studio photo is made, in a ray tracer rather than drawn. The brands are invented; the knight is my own sculpt, given a steel material and a museum-style set.",
     [("real-serum", "Lumen serum bottle", "Product", "A dropper bottle with real glass walls, amber serum, a brass collar, a rubber bulb and a printed label, on a plinth."),
      ("real-colourways", "One bottle, three colourways", "Colourways", "The same model in amber, sage and rose: new liquid, new label, no new photo shoot."),
      ("real-skincare", "Skincare range", "Product line", "A pump bottle, a hand cream tube and a night cream jar in matching pastel, shown together as a range."),
      ("real-supplement", "Protein tub with powder and scoop", "Supplements", "A matte tub with an orange lid, a printed label, a powder spill and a scoop on a dark glossy set."),
      ("real-jar", "Cedar & Sage candle", "Lifestyle", "A glazed ceramic jar with a wooden lid and label, an open jar showing the wax, and the lid on a wood board."),
      ("real-knight", "Armoured knight, steel", "Character", "The knight sculpt in dark steel, lit with a warm key and a cold rim light on a stone plinth.")]),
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
    ("models", "Finished character models", "For game developers and studios",
     "Real models, shown the way they are: sculpts, game-ready characters, a rigged runner and a six-character cast that shares one rig. Each has a full-length view and a close-up.",
     [("model-knight", "Armoured knight", "Sculpt", "A high-detail armour sculpt in plain clay so the forms read. Thinned from about 1.5 million triangles to about 100,000 for the web."),
      ("model-anime", "Anime character", "Game-ready", "A light, textured anime-style character of about 9,000 triangles."),
      ("model-harpy", "Harpy", "Game-ready", "A character with colour and normal maps, at about 44,000 triangles."),
      ("model-runner", "Rigged runner", "Rigged and animated", "A rigged character in a run cycle. The same rig also has idle, walk and sit clips. Shown in plain clay."),
      ("model-dress", "Gown character", "Sculpt", "A fully sculpted fantasy gown in plain clay: layered cloth, trim and hair, so the forms read before any colour is added."),
      ("model-naija", "Naija Life cast", "Game characters", "Six city characters on one shared rig with ten shared animations, light enough for budget phones. From a mobile life-sim in development.")]),    ("environment", "Environment and asset kits", "For game developers and studios",
     "A modular kit of medieval buildings, shown textured, as plain clay and placed in a scene, so you can judge the modelling, the texturing and the way the pieces sit together.",
     [("village-scene", "Kit placed in a scene", "Environment", "Timber-frame houses with thatch and shingle roofs on a hillside, with trees, fences and a dirt road."),
      ("village-kit", "Medieval village kit, textured", "Asset kit", "Houses, a gatehouse with a wall and two churches, laid out as a set with materials on."),
      ("village-clay", "The same kit in clay", "Asset kit", "The kit without textures, so the shapes and roof forms can be read on their own."),
      ("origens-town", "Origens, a stylised town", "Animation", "A low-poly Mediterranean town with bunting, cobbles and a church tower, flown through in a short animation that ends on the title card.")]),
    ("interactive", "Interactive 3D", "For product, engineering and education brands",
     "A 3D object a visitor can start, slow down, cut open and take apart in the browser, built in Three.js. These are screenshots of it running.",
     [("engine-v8", "90\u00b0 cross-plane V8", "Interactive 3D", "Start and stop, a live RPM readout, cutaway, exploded view and a part inspector, with the firing order shown per cylinder."),
      ("engine-bench", "V8 on a test bench", "Interactive 3D", "The same engine assembled on a test stand, with slow motion, cutaway, exploded view and a camera reset.")]),
    ("process", "Behind the model", "For VTuber and character buyers",
     "A screen recording of a character being worked on in Blender: the mesh, the material setup and the shaded result.",
     [("blender-process", "Anime character in Blender", "Screen recording", "About a minute in Blender, with the outliner, mesh and material panels open. No sound.")]),
]

CHAR_IDS = ("vtuber", "models", "process")
G3D = [g for g in GROUPS if g[0] not in CHAR_IDS]
GCHAR = [g for g in GROUPS if g[0] in CHAR_IDS]

MAKE_3D = """      <li><b>Product renders.</b> Hero shots, square listing crops and turntables, with the product lit and set like a studio photo.</li>
      <li><b>Colourways and variants.</b> One model, many looks, so a new colour does not need a new shoot.</li>
      <li><b>Miniature display renders.</b> Primer and painted side by side, plus a turntable for a campaign page.</li>
      <li><b>Environment and asset kits.</b> Modular buildings and props, shown textured and in clay, ready to place in a scene.</li>
      <li><b>Interactive 3D.</b> Objects a visitor can start, cut open and take apart in the browser.</li>
      <li><b>Designed layouts.</b> The render set into an ad or a campaign banner, with the type and spacing done for you.</li>
      <li><b>Files for your channels.</b> Stills for your store and ads, and a loop for social.</li>
      <li><b>Characters.</b> Character models and character art have their own page: <a href="characters.html">see the characters</a>.</li>"""
MAKE_CHAR = """      <li><b>Character model art.</b> A character in 3D with a backdrop and a short loop for a stream intro.</li>
      <li><b>Game-ready character models.</b> Sculpts, textured characters and a rigged, animated runner, shown as full-length views, close-ups and turntables.</li>
      <li><b>Sculpts for review.</b> Plain-clay renders so the forms read before any colour or texture is added.</li>
      <li><b>Designed layouts.</b> The character set into a stream screen or a banner, with the type and spacing done for you.</li>
      <li><b>Files for your channels.</b> Stills and a loop for your stream, your store page or social.</li>"""

PAGE_TEXT = {
    "3d": dict(
        title="3D product renders, miniatures and environments | Iffy Studio",
        desc="3D product renders, tabletop miniatures and environment kits for brands and miniature makers. First piece free.",
        eyebrow="3D for brands, game studios and miniature makers", h1='Show it in <span class="hl">3D</span> before it exists',
        lede="Product renders, miniatures and environment kits. Below is a set of sample pieces, so you can judge the quality before you send anything.",
        facts="<span>Product renders</span><span>Miniature turntables</span><span>Environment kits</span><span>Quoted in USD</span>", anchor="#product", make=MAKE_3D,
        contact_h="Send the product or the sculpt"),
    "characters": dict(
        title="3D characters and character models | Iffy Studio",
        desc="3D character models and character art: sculpts, textured and game-ready characters, a rigged runner and VTuber-style art. First piece free.",
        eyebrow="3D characters for games, streams and VTubers", h1='Characters built to be <span class="hl">seen close</span>',
        lede="Sculpts, game-ready models, a rigged runner and character art for streams. Each one is shown full length and in a close-up, so you can judge the modelling before you send anything.",
        facts="<span>Character sculpts</span><span>Game-ready models</span><span>Turntables</span><span>Stream character art</span><span>Quoted in USD</span>", anchor="#models", make=MAKE_CHAR,
        contact_h="Send the character or the idea"),
}


VIDEO_ONLY = {"blender-process", "origens-town"}   # shown as a video card only
VIDEO_LABEL = {"origens-town": "animation"}
STILL_ONLY_NOTE = "pieces with no turntable.mp4 in out_3d are shown as a still only"


BANNERS = {
    "product": ("videos", [("serum-ad", "Lumen vitamin C serum: product ad banner"), ("jar-ad", "Cedar & Sage soy candle: product ad banner"), ("lamp-ad", "Brass desk lamp: product ad banner")]),
    "minis": ("ba", [("knights-ad", "Knights of the Ashen Road: miniatures campaign banner, primer next to painted")]),
    "vtuber": ("videos", [("streamer-ad", "Starting soon stream screen with a pink streamer character"), ("streamer2-ad", "Be right back stream screen with a mint streamer character")]),
}


def banners(gid):
    if gid not in BANNERS:
        return ""
    cls, items = BANNERS[gid]
    imgs = "".join(f'<img src="3d/premium/{f}.jpg" alt="{alt}" loading="lazy" data-zoom style="width:100%;border-radius:10px;display:block;cursor:zoom-in">' for f, alt in items)
    return f'<div class="{cls}" style="margin-bottom:26px">{imgs}</div>'


def figure(slug, title, tag, cap):
    d = f"3d/{slug}"
    return (f'<figure class="piece"><img src="{d}/hero.jpg" alt="{title}: {tag}" loading="lazy" data-zoom>'
            f'<figcaption><span class="name">{title}</span><span class="tag">{tag}</span></figcaption></figure>')


def loop(slug, title, cap, kind):
    d = f"3d/{slug}"
    label = {"motion": "motion loop", "models": "loop"}.get(kind, "turntable")
    secs = "" if kind == "models" else "5 s "
    if slug in VIDEO_ONLY:
        label, secs = VIDEO_LABEL.get(slug, "recording"), ""
    wide = " w" if slug == "model-naija" else ""
    return (f'<figure class="vidcard{wide}"><video src="{d}/turntable.mp4" poster="{d}/hero.jpg" controls loop muted playsinline preload="none" aria-label="{title} {label}"></video>'
            f'<div class="meta"><b>{title}</b><span>{secs}{label}</span></div><p class="cap">{cap}</p></figure>')


def charcards(items):
    """A card per character: full-length render beside a close-up, then the name and a line about it."""
    out = []
    for slug, title, tag, cap in items:
        d = f"3d/{slug}"
        has_p = os.path.exists(os.path.join(OUT, slug, "portrait.jpg"))
        imgs = (f'<img src="{d}/hero.jpg" alt="{title}, full length" loading="lazy" data-zoom>' + (f'<img src="{d}/portrait.jpg" alt="{title}, close-up" loading="lazy" data-zoom>' if has_p else ""))
        out.append(f'<figure class="chcard{"" if has_p else " wide"}"><div class="pair">{imgs}</div><figcaption><div class="row"><span class="name">{title}</span><span class="tag">{tag}</span></div><p>{cap}</p></figcaption></figure>')
    return '<div class="charcards">' + "".join(out) + "</div>"


def section(gid, title, eyebrow, lede, items):
    kind = {"vtuber": "motion", "models": "models"}.get(gid, "turn")
    stills = "".join(figure(*i) for i in items if i[0] not in VIDEO_ONLY)
    if gid == "models":
        stills = ""
    loops = "".join(loop(i[0], i[1], i[3], kind) for i in items if os.path.exists(os.path.join(OUT, i[0], "turntable.mp4")))
    wall = f'<div class="wall swipe">{stills}</div>' if stills else (charcards(items) if gid == "models" else "")
    vids = f'<div class="videos{" turns" if gid == "models" else ""}" style="margin-top:22px">{loops}</div>' if loops else ""
    label = '<p class="eyebrow" style="margin:6px 0 14px">The 3D renders behind them</p>' if gid in BANNERS else ""
    return f'''
  <section id="{gid}" aria-labelledby="{gid}-h">
    <div class="head"><div><p class="eyebrow">{eyebrow}</p><h2 id="{gid}-h">{title}</h2></div><p class="lede" style="max-width:44ch">{lede}</p></div>
    {banners(gid)}
    {label}
    {wall}
    {vids}
  </section>'''


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>3D product renders, miniatures and characters | Iffy Studio</title>
<meta name="description" content="3D product renders, tabletop miniatures and character model art for brands, miniature makers and VTubers. First piece free.">
<link rel="canonical" href="https://portfolio.iffystudio.site/3d.html">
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
    <a href="characters.html">Characters</a>
    <a href="gaming.html" data-needs="gaming" hidden>Fortnite &amp; Valorant</a>
    <a href="thumbnails.html">YouTube</a>
    <a href="animation.html">Animation</a>
  </nav>
  <a class="btn small" href="#contact">Free test piece</a>
</header>

<main class="wrap">
  <section class="hero" aria-labelledby="h1">
    <div class="copy">
      <p class="eyebrow">3D for brands, game studios, miniature makers and VTubers</p>
      <h1 id="h1">Show it in <span class="hl">3D</span> before it exists</h1>
      <p class="lede">Character models, product renders, miniatures and environment kits. Below is a set of sample pieces, so you can judge the quality before you send anything.</p>
      <div class="ctas"><a class="btn" href="#contact">First piece free</a><a class="btn ghost" href="#product">See the work</a></div>
      <div class="facts"><span>Product renders</span><span>Miniature turntables</span><span>Character art</span><span>Game-ready models</span><span>Quoted in USD</span></div>
    </div>
    <figure class="hero-shot"></figure>
  </section>

  <section aria-labelledby="make-h">
    <p class="eyebrow">What I make</p>
    <h2 id="make-h">What I make in 3D</h2>
    <ul class="cols">
      <li><b>Product renders.</b> Hero shots, square listing crops and turntables, with the product lit and set like a studio photo.</li>
      <li><b>Colourways and variants.</b> One model, many looks, so a new colour does not need a new shoot.</li>
      <li><b>Miniature display renders.</b> Primer and painted side by side, plus a turntable for a campaign page.</li>
      <li><b>Character model art.</b> A character in 3D with a backdrop and a short loop for a stream intro.</li>
      <li><b>Game-ready character models.</b> Sculpts, textured characters and a rigged, animated runner, shown as turntables and loops.</li>
      <li><b>Environment and asset kits.</b> Modular buildings and props, shown textured and in clay, ready to place in a scene.</li>
      <li><b>Interactive 3D.</b> Objects a visitor can start, cut open and take apart in the browser.</li>
      <li><b>Designed layouts.</b> The render set into an ad, a campaign banner or a stream screen, with the type and spacing done for you.</li>
      <li><b>Files for your channels.</b> Stills for your store and ads, and a loop for social.</li>
    </ul>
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
NAV_NEW = NAV_OLD + '    <a href="3d.html">3D</a>\n    <a href="characters.html">Characters</a>\n'


def add_nav(path):
    s = open(path).read()
    if 'href="3d.html"' in s or NAV_OLD not in s:
        return False
    open(path, "w").write(s.replace(NAV_OLD, NAV_NEW, 1))
    return True


def render_page(key, groups):
    t = PAGE_TEXT[key]
    html = PAGE.replace("@@SECTIONS@@", "".join(section(*g) for g in groups))
    html = html.replace("<title>3D product renders, miniatures and characters | Iffy Studio</title>", f"<title>{t['title']}</title>")
    html = html.replace('content="3D product renders, tabletop miniatures and character model art for brands, miniature makers and VTubers. First piece free."', f'content="{t["desc"]}"')
    html = html.replace("https://portfolio.iffystudio.site/3d.html", f"https://portfolio.iffystudio.site/{'3d' if key == '3d' else key}.html")
    html = html.replace("3D for brands, game studios, miniature makers and VTubers", t["eyebrow"])
    html = html.replace('Show it in <span class="hl">3D</span> before it exists', t["h1"])
    html = html.replace("Character models, product renders, miniatures and environment kits. Below is a set of sample pieces, so you can judge the quality before you send anything.", t["lede"])
    html = html.replace('<span>Product renders</span><span>Miniature turntables</span><span>Character art</span><span>Game-ready models</span><span>Quoted in USD</span>', t["facts"])
    html = html.replace('href="#product">See the work', f'href="{t["anchor"]}">See the work')
    a = html.index('<ul class="cols">'); b = html.index("</ul>", a)
    html = html[:a] + '<ul class="cols">\n' + t["make"] + "\n    " + html[b:]
    html = html.replace("Send the product, the sculpt or the character", t["contact_h"])
    if key == "characters":
        html = html.replace('<h2 id="make-h">What I make in 3D</h2>', '<h2 id="make-h">What I make in 3D characters</h2>')
    return html


def main():
    from PIL import Image
    for gid, *_rest, items in GROUPS:
        for slug, *_ in items:
            png = os.path.join(OUT, slug, "hero.png")
            if os.path.exists(png) and not os.path.exists(os.path.join(OUT, slug, "hero.jpg")):
                Image.open(png).convert("RGB").save(os.path.join(OUT, slug, "hero.jpg"), quality=90, optimize=True, progressive=True)
            dst = os.path.join(SITE, "3d", slug)
            os.makedirs(dst, exist_ok=True)
            for f in FILES:
                src = os.path.join(OUT, slug, f)
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(dst, f))
    import contactbar, make_favicon, make_hero_reels, make_previews
    for key, groups in (("3d", G3D), ("characters", GCHAR)):
        path = os.path.join(SITE, key + ".html")
        open(path, "w").write(render_page(key, groups))
        contactbar.ensure(path)
        make_favicon.ensure(path)
        make_previews.apply(key)
        make_hero_reels.apply(key)
    changed = [p for p in contactbar.PAGES if p not in ("3d", "characters") and add_nav(os.path.join(SITE, p + ".html"))]
    print("wrote site/3d.html and site/characters.html; nav link added to:", ", ".join(changed) or "(already everywhere)")


if __name__ == "__main__":
    main()
