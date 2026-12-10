#!/usr/bin/env python3
"""Builds the AI video page (site/ai-video.html) and wires it into the whole site.

   python3 make_ai_video_page.py

The clips live in site/ai-video/ (poster frame next to each .mp4). Edit GROUPS to change what is shown. The page says plainly that
the clips are AI generated concept and spec work, so no buyer is led to think they are paid campaigns. Applies the shared pieces
(contact bar, favicon, link preview, hero reel, nav link) so rebuilding never drops them.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")

# real aspect ratio of each clip (width, height); clips not listed use 16:9 (wide cards) or 9:16 (tall cards)
RATIO = {"venice": (960, 540), "tech-launch": (960, 540), "cool-or-sweet": (960, 538), "can-reveal": (16, 9), "culturepop": (960, 486),
         "nacho": (720, 1080), "action-scene": (960, 450), "sci-fi-short": (960, 458), "sera-short": (960, 540)}

# clips shown whole inside a wider frame (square clip in a 16:9 player)
CONTAIN = {"can-reveal"}

# id, title, tag, length, caption
GROUPS = [
    ("spots", "Product spots", "For drinks, gadgets and consumer brands", "wide",
     "Short hero spots for a product that has no shoot behind it: a reveal, close-ups of the product in use, and a closing line.",
     [("voltx", "VoltX Fuel can reveal", "Concept spot", "10 s", "A moody pre-workout can in a gym, with a glowing lightning logo, water drops and a slow push-in."),
      ("ugc-bottle", "Water bottle ad", "Spec ad", "40 s", "A creator-style demo of an insulated bottle: the pour, the grip, the finish and the benefit, in a bright kitchen.")]),
    ("drinks", "Drink and food ads", "For beverage, snack and DTC food brands", "wide",
     "Splashes, ingredient bursts, branded cans and close-ups made to stop the scroll, built around a product that exists only as a design.",
     [("culturepop", "Culture Pop soda", "Concept ad", "25 s", "A probiotic soda range in several flavours: strawberry, berry and citrus, each with its own colour world, ice, fruit and splash."),
      ("cool-or-sweet", "Cool or Sweet?", "Concept ad", "17 s", "A loud pop-collage ad with a presenter, cut-up TV frames and graffiti type, written for a youth flavour launch."),
      ("tech-launch", "Product launch montage", "Concept reel", "63 s", "A longer reel that moves between products and settings: a smartwatch reveal, a street party, a beach bottle, a coffee table and a tech flat-lay. Real brand names appear as a concept test only."),
      ("can-reveal", "Strawberry can reveal", "Concept spot", "14 s", "Fruit and cream splashes resolve into a clean can on a pastel set. Square, for the feed.")]),
    ("ugc", "UGC-style ads", "For ecommerce and DTC brands", "tall",
     "Vertical ads that look like a creator filmed them: a hook in the first second, the product in use, one benefit and a call to action. Ready for TikTok, Reels and Meta.",
     [("ugc-watch", "Smartwatch ad", "Spec ad", "10 s", "A presenter talks to camera and shows the watch on her wrist. A short hook-first cut."),
      ("ugc-icecream", "Ice cream ad", "Spec ad", "16 s", "Product in hand, close on the tub and the taste, with on-screen text and a voice."),
      ("ugc-yogurt", "Yogurt bowl ad", "Spec ad", "40 s", "A recipe-style ad: the product goes into a bowl, step by step, with a voice and pacing for a longer feed video."),
      ("nacho", "Nacho chips ad", "Concept ad", "15 s", "Macro shots of cheese, salsa and the crunch, ending on the bag and the full spread.")]),
    ("cinematic", "Cinematic scenes", "For trailers, music videos and short films", "wide",
     "Live-action-style scenes with real camera language: lenses, lighting, movement and a beat of story.",
     [("venice", "Venice love story", "Cinematic short", "20 s", "A couple on a gondola and along a canal in golden light, with a close-up, a walk-and-talk and a closing smile."),
      ("action-scene", "Corridor fight", "Action scene", "82 s", "A masked fighter takes on a corridor of armed men, cut between wide, close and hand-to-hand angles, with a motion-graphic opening."),
      ("sci-fi-short", "Sci-fi horror short", "Short film, mature", "107 s", "A crew member wakes in a damaged ship, then a chase, a breach and a flooded corridor of creatures. Dark and graphic, so this one is for horror and game-trailer buyers."),
      ("sera-short", "Sera short film", "Character short", "129 s", "A character-led short that opens on a set and a clapperboard, then moves through quiet portrait shots to a big emotional beat. Subtitled."),
      ("roblox-noir", "Roblox noir cinematic", "Cinematic", "109 s", "Blocky Roblox-style characters in a film-noir world: a candle-lit bar, a card table, a night drift and a rain-soaked street, graded like a trailer."),
      ("city-story", "City story", "Cinematic short", "185 s", "A near-future city story: a worn-out desk, a crowd with raised hands, an old man's face, a skyline under a glowing ring and a closing close-up. The speaker's name is credited on screen."),
      ("dark-fantasy", "Dark fantasy short", "Story short, mature", "226 s", "A snowbound village story: a hooded torch-bearer, a frightened woman by the fire, a crowd in the snow and a closing close-up. Dark and intense, for drama and trailer buyers.")]),
    ("vertical", "Vertical shorts and music video", "For Reels, TikTok and music artists", "tall",
     "Full-height clips for the phone feed: surreal short-form visuals and a music-video-style piece with a strong colour palette.",
     [("surreal-shorts", "Surreal vertical shorts", "Vertical short", "128 s", "A beanstalk garden, an armoured owl king and a very relaxed cat, cut for the feed."),
      ("music-video", "Red and black music video", "Music video, mature", "205 s", "A masked guitarist, a red-lit car and a stitched skull mask in a red and black palette. Suggestive styling, so this one is for music and nightlife buyers.")]),
    ("stories", "Animated story shorts", "For brands and storytellers", "wide",
     "Short scenes in an animated-film style, with expressive characters, warm lighting and a beat of story: setup, reaction, payoff.",
     [("anim-breakfast", "Kitchen scene", "Story short", "10 s", "One character in a warm kitchen. Written, generated and cut as a single small scene."),
      ("anim-terrace", "Terrace party", "Story short", "38 s", "Two characters meet at a string-light party, with a crowd, a reaction shot and a closing beat.")]),
]


def card(vid, title, tag, length, cap, tall):
    cls = "vidcard tall" if tall else "vidcard"
    r = RATIO.get(vid)
    st = f' style="aspect-ratio:{r[0]} / {r[1]}{"; object-fit:contain" if vid in CONTAIN else ""}"' if r else ""
    return (f'<figure class="{cls}"><video{st} src="ai-video/{vid}.mp4" poster="ai-video/{vid}.jpg" controls loop playsinline preload="none" aria-label="{title}, {tag.lower()}"></video>'
            f'<div class="meta"><b>{title}</b><span>{length} &middot; {tag}</span></div><p class="cap">{cap}</p></figure>')


def section(gid, title, eyebrow, kind, lede, items):
    tall = kind == "tall"
    grid = ("videos tall" + (" four" if len(items) == 4 else "")) if tall else "videos"
    cards = "".join(card(*i, tall) for i in items)
    return f'''
  <section id="{gid}" aria-labelledby="{gid}-h">
    <div class="head"><div><p class="eyebrow">{eyebrow}</p><h2 id="{gid}-h">{title}</h2></div><p class="lede" style="max-width:44ch">{lede}</p></div>
    <div class="{grid}">{cards}</div>
  </section>'''


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>AI video ads, product spots and story shorts | Iffy Studio</title>
<meta name="description" content="AI-made product spots, UGC-style ads and animated story shorts for brands and creators. First test clip free.">
<link rel="canonical" href="https://portfolio.iffystudio.site/ai-video.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body data-gallery="ai-video">

<header class="top wrap">
  <a class="logo" href="index.html">IFFY <b>STUDIO</b></a>
  <nav class="nav" aria-label="Portfolio sections">
    <a href="games.html">Roblox</a>
    <a href="minecraft.html">Minecraft</a>
    <a href="steam.html">Steam &amp; Unreal</a>
    <a href="3d.html">3D</a>
    <a href="ai-video.html">AI Video</a>
    <a href="gaming.html" data-needs="gaming" hidden>Fortnite &amp; Valorant</a>
    <a href="thumbnails.html">YouTube</a>
    <a href="animation.html">Animation</a>
  </nav>
  <a class="btn small" href="#contact">Free test clip</a>
</header>

<main class="wrap">
  <section class="hero" aria-labelledby="h1">
    <div class="copy">
      <p class="eyebrow">AI video for brands and creators</p>
      <h1 id="h1">Ads and stories without a <span class="hl">film shoot</span></h1>
      <p class="lede">Product spots, drink and food ads, creator-style ads, cinematic scenes and animated story shorts, written, generated and edited by one person. Press play on any clip below to hear it with its sound.</p>
      <div class="ctas"><a class="btn" href="#contact">First test clip free</a><a class="btn ghost" href="#spots">See the clips</a></div>
      <div class="facts"><span>Product spots</span><span>UGC-style ads</span><span>Cinematic scenes</span><span>Story shorts</span><span>Quoted in USD</span></div>
    </div>
    <figure class="hero-shot"></figure>
  </section>

  <section aria-labelledby="make-h">
    <p class="eyebrow">What I make</p>
    <h2 id="make-h">Short video that sells or tells</h2>
    <ul class="cols">
      <li><b>Product spots.</b> A hero reveal for a product, with effects, a push-in and a closing line.</li>
      <li><b>UGC-style ads.</b> Vertical, hook-first ads with a presenter, in several versions so you can test angles.</li>
      <li><b>Cinematic scenes.</b> Trailer-style and music-video-style scenes with real camera language and a clear beat.</li>
      <li><b>Animated story shorts.</b> Original characters in an animated-film look, planned as a tiny storyboard.</li>
      <li><b>Script and voice.</b> The hook, the lines and the voice-over, written for the clip and not bolted on.</li>
      <li><b>Edit and sound.</b> Cuts, pacing, on-screen text and sound, so the clip is ready to post.</li>
      <li><b>Every format.</b> 9:16 for Reels and TikTok, plus landscape cuts for the web and pre-roll.</li>
    </ul>
    <div class="honest">
      <p class="eyebrow">Read this first</p>
      <p>Every clip on this page was made with AI video tools. The people, characters and products in them are generated or invented, and most brands are invented too. A few concept pieces use well-known brand names as a test; none of them are commissioned or endorsed by those brands. The clips are concept and sample work, not paid client campaigns, so I have no client results to show here. I write, direct, generate, edit and add the sound. AI video can wobble on small details, so I check every clip and regenerate what does not hold. A few clips are dark or mature in tone and are labelled that way. The first test clip is free, so you judge the file and not my claims.</p>
    </div>
  </section>
@@SECTIONS@@
  <section aria-labelledby="steps-h">
    <p class="eyebrow">Ordering</p>
    <h2 id="steps-h">How it works</h2>
    <div class="steps">
      <div class="step"><div><h3>Send the product or idea</h3><p>Photos, a link, the audience and the angle you want to test.</p></div></div>
      <div class="step"><div><h3>A test clip in 48 hours</h3><p>One finished clip to judge, not a storyboard. No payment before it.</p></div></div>
      <div class="step"><div><h3>Refine and deliver</h3><p>Two rounds of changes, then the final files in the sizes you post in.</p></div></div>
    </div>
  </section>

  <section id="contact" aria-labelledby="contact-h">
    <div class="contact">
      <p class="eyebrow">Free test clip</p>
      <h2 id="contact-h">Send the product or the story idea</h2>
      <p class="lede">Tell me what you sell or want to tell, and where the clip will run. I'll make one finished test clip first, yours to keep. If it isn't the fit, no hard feelings.</p>
      <div class="mail">
        <code id="addr">samuel@iffystudio.site</code>
        <button class="btn small" id="copy" type="button">Copy email</button>
        <span class="dc">Discord <code data-discord>@iffy</code></span>
      </div>
      <p class="small-note" id="copyNote" role="status">Quotes in USD.</p>
    </div>
  </section>
</main>

<footer class="wrap">Iffy Studio &middot; game art, animation, 3D and AI video. The clips on this page are AI generated concept samples, not commissioned brand work.</footer>

<dialog id="viewer"><img id="viewerImg" alt=""><video id="viewerVid" muted loop playsinline controls hidden></video><button type="button" id="close">Close</button></dialog>
<script src="config.js"></script>
<script src="app.js" defer></script>
</body>
</html>
"""

NAV_OLD = '    <a href="3d.html">3D</a>\n'
NAV_NEW = NAV_OLD + '    <a href="ai-video.html">AI Video</a>\n'


def add_nav(path):
    s = open(path).read()
    if 'href="ai-video.html"' in s or NAV_OLD not in s:
        return False
    open(path, "w").write(s.replace(NAV_OLD, NAV_NEW, 1))
    return True


def main():
    path = os.path.join(SITE, "ai-video.html")
    open(path, "w").write(PAGE.replace("@@SECTIONS@@", "".join(section(*g) for g in GROUPS)))
    import contactbar, make_favicon, make_hero_reels, make_previews
    contactbar.ensure(path)
    make_favicon.ensure(path)
    make_previews.apply("ai-video")
    make_hero_reels.apply("ai-video")
    changed = [p for p in contactbar.PAGES if p != "ai-video" and add_nav(os.path.join(SITE, p + ".html"))]
    print("wrote site/ai-video.html; nav link added to:", ", ".join(changed) or "(already everywhere)")


if __name__ == "__main__":
    main()
